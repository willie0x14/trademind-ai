from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import unquote

MAX_UPLOAD_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_NESTED_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_EXTRACTED_ENTRY_BYTES = 25 * 1024 * 1024
MAX_TEXT_RECORD_BYTES = 2 * 1024 * 1024
MAX_IMAGE_EVIDENCE_BYTES = 5 * 1024 * 1024
MAX_TOTAL_IMAGE_EVIDENCE_BYTES = 50 * 1024 * 1024
MAX_TOTAL_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 2_000
MAX_ARCHIVE_BYTES = MAX_UPLOAD_ARCHIVE_BYTES
MAX_RECORD_BYTES = MAX_TEXT_RECORD_BYTES
MAX_RECORDS = 500
MAX_NESTED_ZIP_DEPTH = 3
SUPPORTED_TEXT_SUFFIXES = {".md", ".txt"}
SUPPORTED_HTML_SUFFIXES = {".html", ".htm"}
SUPPORTED_CSV_SUFFIXES = {".csv"}
SUPPORTED_ZIP_SUFFIXES = {".zip"}
SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
UNSUPPORTED_IMAGE_SUFFIXES = {".gif", ".svg"}
IMAGE_CONTENT_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class NotionImportError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedNotionEvidence:
    evidence_type: str
    filename: str
    content_type: str
    source_path: str
    source_hash: str
    byte_size: int
    data: bytes


@dataclass(frozen=True)
class ParsedNotionRecord:
    source_path: str
    title: str
    text: str
    raw_fields: dict[str, str] = field(default_factory=dict)
    content_type: str = "text"
    evidence: list[ParsedNotionEvidence] = field(default_factory=list)


@dataclass
class _ParseState:
    entry_count: int = 0
    total_uncompressed_bytes: int = 0
    total_image_evidence_bytes: int = 0
    images: dict[str, ParsedNotionEvidence] = field(default_factory=dict)

    def track_entry(self, info: zipfile.ZipInfo) -> None:
        self.entry_count += 1
        if self.entry_count > MAX_ARCHIVE_ENTRIES:
            raise NotionImportError(
                f"Notion ZIP contains more than {MAX_ARCHIVE_ENTRIES} entries."
            )

        self.total_uncompressed_bytes += info.file_size
        if self.total_uncompressed_bytes > MAX_TOTAL_UNCOMPRESSED_BYTES:
            limit_mb = MAX_TOTAL_UNCOMPRESSED_BYTES // 1024 // 1024
            raise NotionImportError(f"Notion ZIP exceeds the {limit_mb} MB extracted data limit.")

    def track_image(self, safe_path: str, info: zipfile.ZipInfo, raw_bytes: bytes) -> None:
        if info.file_size > MAX_IMAGE_EVIDENCE_BYTES:
            limit_mb = MAX_IMAGE_EVIDENCE_BYTES // 1024 // 1024
            raise NotionImportError(
                f"Image attachment exceeds the {limit_mb} MB per-image limit: {safe_path}"
            )
        self.total_image_evidence_bytes += info.file_size
        if self.total_image_evidence_bytes > MAX_TOTAL_IMAGE_EVIDENCE_BYTES:
            limit_mb = MAX_TOTAL_IMAGE_EVIDENCE_BYTES // 1024 // 1024
            raise NotionImportError(
                f"Notion image attachments exceed the {limit_mb} MB per-import limit."
            )

        suffix = PurePosixPath(safe_path).suffix.lower()
        self.images[safe_path] = ParsedNotionEvidence(
            evidence_type="image",
            filename=PurePosixPath(safe_path).name,
            content_type=IMAGE_CONTENT_TYPES[suffix],
            source_path=safe_path,
            source_hash=hashlib.sha256(raw_bytes).hexdigest(),
            byte_size=len(raw_bytes),
            data=raw_bytes,
        )


class _ReadableHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._skip_depth += 1
        elif tag.lower() in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4"}:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag.lower() in {"p", "div", "li", "tr", "h1", "h2", "h3", "h4"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def text(self) -> str:
        text = "".join(self._parts)
        text = re.sub(r"[ \t\r\f\v]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def _safe_member_name(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise NotionImportError(f"Unsafe ZIP member path: {name}")
    return str(path)


def _join_archive_path(prefix: str, name: str) -> str:
    safe_name = _safe_member_name(name)
    return f"{prefix}/{safe_name}" if prefix else safe_name


def _is_ignored_member(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return any(part == "__MACOSX" or part.startswith(".") for part in parts)


def _decode_text(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _extract_attachment_paths(value: str) -> list[str]:
    paths: list[str] = []
    cursor = 0
    while cursor < len(value):
        lower_value = value.lower()
        matches = [
            position
            for suffix in SUPPORTED_IMAGE_SUFFIXES | UNSUPPORTED_IMAGE_SUFFIXES
            if (position := lower_value.find(suffix, cursor)) != -1
        ]
        if not matches:
            break
        suffix_start = min(matches)
        suffix = next(
            extension
            for extension in SUPPORTED_IMAGE_SUFFIXES | UNSUPPORTED_IMAGE_SUFFIXES
            if lower_value.startswith(extension, suffix_start)
        )
        end = suffix_start + len(suffix)
        raw_path = value[cursor:end].strip(" \t\r\n,")
        if raw_path:
            paths.append(unquote(raw_path))
        cursor = end
        while cursor < len(value) and value[cursor] in {",", " ", "\t", "\r", "\n"}:
            cursor += 1
    return paths


def _row_to_text(row_index: int, row: dict[str, str]) -> str:
    fields = [f"{key}: {value}" for key, value in row.items() if value not in (None, "")]
    return f"Row {row_index}\n" + "\n".join(fields) if fields else f"Row {row_index}"


def _csv_to_records(
    source_path: str,
    raw: str,
    image_lookup_prefix: str,
    warnings: list[str],
    state: _ParseState,
) -> list[ParsedNotionRecord]:
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames:
        return []

    records: list[ParsedNotionRecord] = []
    title_base = PurePosixPath(source_path).stem
    for row_index, row in enumerate(reader, start=1):
        raw_fields = {str(key): value for key, value in row.items() if key is not None}
        if not any(value not in (None, "") for value in raw_fields.values()):
            continue

        title = (
            raw_fields.get("Name")
            or raw_fields.get("Title")
            or raw_fields.get("title")
            or f"{title_base} row {row_index}"
        )
        evidence = _resolve_row_evidence(
            raw_fields=raw_fields,
            image_lookup_prefix=image_lookup_prefix,
            warnings=warnings,
            state=state,
        )
        records.append(
            ParsedNotionRecord(
                source_path=f"{source_path}#row={row_index}",
                title=title,
                text=_row_to_text(row_index, raw_fields),
                raw_fields=raw_fields,
                content_type="csv_row",
                evidence=evidence,
            )
        )
    return records


def _resolve_row_evidence(
    *,
    raw_fields: dict[str, str],
    image_lookup_prefix: str,
    warnings: list[str],
    state: _ParseState,
) -> list[ParsedNotionEvidence]:
    evidence: list[ParsedNotionEvidence] = []
    seen_hashes: set[str] = set()
    for value in raw_fields.values():
        if not value:
            continue
        for decoded_path in _extract_attachment_paths(value):
            try:
                safe_ref = _safe_member_name(decoded_path)
            except NotionImportError:
                warnings.append(f"Skipped unsafe image attachment reference: {decoded_path}")
                continue

            suffix = PurePosixPath(safe_ref).suffix.lower()
            if suffix in UNSUPPORTED_IMAGE_SUFFIXES:
                warnings.append(f"Skipped unsupported image attachment: {safe_ref}")
                continue
            if suffix not in SUPPORTED_IMAGE_SUFFIXES:
                continue

            lookup_path = f"{image_lookup_prefix}/{safe_ref}" if image_lookup_prefix else safe_ref
            parsed = state.images.get(lookup_path)
            if parsed is None:
                warnings.append(f"Skipped missing image attachment: {safe_ref}")
                continue
            if parsed.source_hash in seen_hashes:
                continue
            evidence.append(parsed)
            seen_hashes.add(parsed.source_hash)
    return evidence


def _html_to_text(raw: str) -> str:
    parser = _ReadableHTMLParser()
    parser.feed(raw)
    parser.close()
    return parser.text()


def _parse_zip_bytes(
    data: bytes, prefix: str, depth: int, warnings: list[str], state: _ParseState
) -> list[ParsedNotionRecord]:
    if depth > MAX_NESTED_ZIP_DEPTH:
        warnings.append(f"Skipped nested ZIP beyond depth limit: {prefix}")
        return []

    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise NotionImportError("Uploaded file is not a valid ZIP archive.") from exc

    records: list[ParsedNotionRecord] = []
    with archive:
        members: list[tuple[zipfile.ZipInfo, str, str]] = []
        for info in archive.infolist():
            safe_path = _join_archive_path(prefix, info.filename)
            if info.is_dir() or _is_ignored_member(safe_path):
                continue
            state.track_entry(info)
            suffix = PurePosixPath(safe_path).suffix.lower()
            members.append((info, safe_path, suffix))

        for info, safe_path, suffix in members:
            if suffix in SUPPORTED_IMAGE_SUFFIXES:
                if info.file_size == 0:
                    continue
                if info.file_size > MAX_IMAGE_EVIDENCE_BYTES:
                    warnings.append(f"Skipped oversized image attachment: {safe_path}")
                    continue
                raw_bytes = archive.read(info)
                state.track_image(safe_path, info, raw_bytes)
                continue

            if suffix in UNSUPPORTED_IMAGE_SUFFIXES:
                warnings.append(f"Skipped unsupported image attachment: {safe_path}")
                continue

        for info, safe_path, suffix in members:
            if suffix in SUPPORTED_IMAGE_SUFFIXES | UNSUPPORTED_IMAGE_SUFFIXES:
                continue

            if suffix not in (
                SUPPORTED_TEXT_SUFFIXES
                | SUPPORTED_HTML_SUFFIXES
                | SUPPORTED_CSV_SUFFIXES
                | SUPPORTED_ZIP_SUFFIXES
            ):
                continue

            if info.file_size == 0:
                continue

            if suffix in SUPPORTED_ZIP_SUFFIXES:
                if info.file_size > MAX_NESTED_ARCHIVE_BYTES:
                    warnings.append(f"Skipped oversized nested ZIP archive: {safe_path}")
                    continue

                raw_bytes = archive.read(info)
                records.extend(_parse_zip_bytes(raw_bytes, safe_path, depth + 1, warnings, state))
                if len(records) >= MAX_RECORDS:
                    warnings.append(f"Stopped after {MAX_RECORDS} records.")
                    return records[:MAX_RECORDS]
                continue

            if info.file_size > MAX_EXTRACTED_ENTRY_BYTES:
                warnings.append(f"Skipped oversized ZIP entry: {safe_path}")
                continue
            if info.file_size > MAX_TEXT_RECORD_BYTES:
                warnings.append(f"Skipped oversized record: {safe_path}")
                continue
            raw_bytes = archive.read(info)

            raw = _decode_text(raw_bytes)
            if suffix in SUPPORTED_CSV_SUFFIXES:
                records.extend(_csv_to_records(safe_path, raw, prefix, warnings, state))
            elif suffix in SUPPORTED_HTML_SUFFIXES:
                text = _html_to_text(raw)
                if text:
                    records.append(
                        ParsedNotionRecord(
                            source_path=safe_path,
                            title=PurePosixPath(safe_path).stem,
                            text=text,
                            content_type="html",
                        )
                    )
            else:
                if raw.strip():
                    records.append(
                        ParsedNotionRecord(
                            source_path=safe_path,
                            title=PurePosixPath(safe_path).stem,
                            text=raw,
                            content_type="text",
                        )
                    )

            if len(records) >= MAX_RECORDS:
                warnings.append(f"Stopped after {MAX_RECORDS} records.")
                return records[:MAX_RECORDS]

    return records


def parse_notion_export(data: bytes) -> tuple[list[ParsedNotionRecord], list[str]]:
    if len(data) > MAX_UPLOAD_ARCHIVE_BYTES:
        raise NotionImportError("Notion ZIP exceeds the 25 MB MVP limit.")

    warnings: list[str] = []
    records = _parse_zip_bytes(
        data,
        prefix="",
        depth=0,
        warnings=warnings,
        state=_ParseState(),
    )

    has_csv_records = any(record.content_type == "csv_row" for record in records)
    if has_csv_records:
        records = [record for record in records if record.content_type != "html"]

    if not records:
        warnings.append("No Markdown, text, HTML, or CSV records were found in the archive.")
    return records, warnings
