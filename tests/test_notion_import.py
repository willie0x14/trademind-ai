import io
import zipfile

from trademind.services.importers.notion import (
    MAX_IMAGE_EVIDENCE_BYTES,
    parse_notion_export,
)


def test_parse_notion_markdown_and_csv_rows() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Trades/BTC trade.md", "# BTC long\nWaited for sweep.")
        archive.writestr("Trades/table.csv", "Asset,Direction\nETH,Short\nXAUUSD,Long\n")

    records, warnings = parse_notion_export(buffer.getvalue())

    assert len(records) == 3
    assert not warnings
    assert any("BTC long" in record.text for record in records)
    assert any("Asset: ETH" in record.text for record in records)
    assert any(record.raw_fields.get("Asset") == "XAUUSD" for record in records)


def test_parse_nested_directory_csv_rows() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "Trading Journal Export/Trading Journal database.csv",
            "Symbol,Direction,Unknown Column\nXAUUSD,SHORT,kept\nEURUSD,LONG,also kept\n",
        )

    records, warnings = parse_notion_export(buffer.getvalue())

    assert len(records) == 2
    assert not warnings
    assert records[0].source_path == "Trading Journal Export/Trading Journal database.csv#row=1"
    assert records[0].raw_fields["Unknown Column"] == "kept"
    assert "Unknown Column: kept" in records[0].text


def test_parse_html_record_when_no_csv_is_present() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "Trading Journal Export/Trading Journal.html",
            "<html><body><h1>Trading Journal</h1><p>Readable review text.</p></body></html>",
        )

    records, warnings = parse_notion_export(buffer.getvalue())

    assert len(records) == 1
    assert not warnings
    assert records[0].source_path == "Trading Journal Export/Trading Journal.html"
    assert "Trading Journal" in records[0].text
    assert "Readable review text." in records[0].text


def test_parse_csv_filename_with_chinese_and_spaces() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Trading Journal Export/交易 日誌 資料庫.csv", "商品,方向\nXAUUSD,SHORT\n")

    records, warnings = parse_notion_export(buffer.getvalue())

    assert len(records) == 1
    assert not warnings
    assert records[0].source_path == "Trading Journal Export/交易 日誌 資料庫.csv#row=1"
    assert records[0].raw_fields["商品"] == "XAUUSD"


def test_parse_csv_row_detects_supported_image_evidence_references() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "Export-Part-1.zip",
            _notion_part_zip(
                {
                    "Journal.csv": (
                        "Asset,HTF sc,LTF sc\n"
                        "EURUSD,"
                        "Trading%20Journal/105219%2072/EURUSD_1.png,"
                        "Trading%20Journal/105219%2072/EURUSD_2.jpg\n"
                    ),
                    "Trading Journal/105219 72/EURUSD_1.png": b"png-bytes",
                    "Trading Journal/105219 72/EURUSD_2.jpg": b"jpg-bytes",
                }
            ),
        )

    records, warnings = parse_notion_export(buffer.getvalue())

    assert not warnings
    assert len(records) == 1
    assert [evidence.filename for evidence in records[0].evidence] == [
        "EURUSD_1.png",
        "EURUSD_2.jpg",
    ]
    assert [evidence.content_type for evidence in records[0].evidence] == [
        "image/png",
        "image/jpeg",
    ]
    assert [evidence.data for evidence in records[0].evidence] == [b"png-bytes", b"jpg-bytes"]


def test_parse_csv_row_splits_multiple_attachment_paths_without_breaking_comma_in_folder() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "Export-Part-1.zip",
            _notion_part_zip(
                {
                    "Journal.csv": (
                        "Asset,After\n"
                        "XAUUSD,\"Trading%20Journal%20100,000U/104286%2059/first.png, "
                        "Trading%20Journal%20100,000U/104286%2059/second.png\"\n"
                    ),
                    "Trading Journal 100,000U/104286 59/first.png": b"first",
                    "Trading Journal 100,000U/104286 59/second.png": b"second",
                }
            ),
        )

    records, warnings = parse_notion_export(buffer.getvalue())

    assert not warnings
    assert len(records[0].evidence) == 2
    assert [evidence.filename for evidence in records[0].evidence] == ["first.png", "second.png"]


def test_parse_ignores_unsupported_and_oversized_image_evidence() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "Export-Part-1.zip",
            _notion_part_zip(
                {
                    "Journal.csv": "Asset,HTF sc,LTF sc\nBTC,chart.svg,large.png\n",
                    "chart.svg": b"<svg></svg>",
                    "large.png": b"x" * (MAX_IMAGE_EVIDENCE_BYTES + 1),
                },
                compression=zipfile.ZIP_STORED,
            ),
        )

    records, warnings = parse_notion_export(buffer.getvalue())

    assert records[0].evidence == []
    assert any("unsupported image attachment" in warning for warning in warnings)
    assert any("oversized image attachment" in warning for warning in warnings)


def test_parse_nested_zip_containing_database_csv() -> None:
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("Part 1/Trading Journal.csv", "Symbol,Direction\nXAUUSD,SHORT\n")

    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w") as archive:
        archive.writestr("Export/Part-1.zip", inner.getvalue())

    records, warnings = parse_notion_export(outer.getvalue())

    assert len(records) == 1
    assert not warnings
    assert records[0].source_path == "Export/Part-1.zip/Part 1/Trading Journal.csv#row=1"


def test_parse_oversized_nested_zip_before_applying_text_record_limit() -> None:
    from trademind.services.importers.notion import MAX_RECORD_BYTES

    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("padding.bin", b"x" * (MAX_RECORD_BYTES + 1))
        archive.writestr("Trading Journal.csv", "Symbol,Direction\nXAUUSD,SHORT\n")

    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w") as archive:
        archive.writestr("ExportBlock-Part-1.zip", inner.getvalue())

    records, warnings = parse_notion_export(outer.getvalue())

    assert len(records) == 1
    assert warnings == []
    assert records[0].source_path == "ExportBlock-Part-1.zip/Trading Journal.csv#row=1"


def test_csv_primary_source_avoids_html_duplicate_when_both_exist() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("root/journal.csv", "Symbol,Direction\nXAUUSD,SHORT\nEURUSD,LONG\n")
        archive.writestr("root/journal.html", "<html><body>Database page</body></html>")

    records, warnings = parse_notion_export(buffer.getvalue())

    assert len(records) == 2
    assert not warnings
    assert all(record.source_path.endswith(("#row=1", "#row=2")) for record in records)


def test_empty_zip_returns_warning() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w"):
        pass

    records, warnings = parse_notion_export(buffer.getvalue())

    assert records == []
    assert warnings == ["No Markdown, text, HTML, or CSV records were found in the archive."]


def test_rejects_zip_path_traversal() -> None:
    import pytest

    from trademind.services.importers.notion import NotionImportError

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("../secret.md", "not allowed")

    with pytest.raises(NotionImportError, match="Unsafe ZIP member path"):
        parse_notion_export(buffer.getvalue())


def test_rejects_nested_zip_path_traversal() -> None:
    import pytest

    from trademind.services.importers.notion import NotionImportError

    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("../../secret.csv", "Symbol\nXAUUSD\n")

    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w") as archive:
        archive.writestr("Export/Part-1.zip", inner.getvalue())

    with pytest.raises(NotionImportError, match="Unsafe ZIP member path"):
        parse_notion_export(outer.getvalue())


def _notion_part_zip(
    entries: dict[str, str | bytes],
    *,
    compression: int = zipfile.ZIP_DEFLATED,
) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=compression) as archive:
        for path, content in entries.items():
            archive.writestr(path, content)
    return buffer.getvalue()
