from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from trademind.models.entities import JournalRecord
from trademind.models.enums import TradeDirection, TradeOutcome
from trademind.schemas.journal_records import NormalizedTradeDraft

_ASSET_TOKEN_RE = re.compile(r"(?<![A-Z0-9])([A-Z]{3,10}(?:USDT|USD)?)(?=_[0-9]{4}|[._/-])")
_TIMEFRAME_RE = re.compile(r"^(\d+)\s*([mMhHdD])$")


class JournalRecordNormalizer:
    def normalize(self, record: JournalRecord) -> NormalizedTradeDraft:
        warnings: list[str] = []
        fields = _NormalizedFields(record.raw_fields or {})

        asset = self._asset(record, fields, warnings)
        direction = self._direction(fields, warnings)
        timeframe = self._timeframe(fields, warnings)
        outcome = self._outcome(fields, warnings)
        result_r = self._result_r(fields, warnings)

        draft = NormalizedTradeDraft(
            source_journal_record_id=record.id,
            asset=asset,
            direction=direction,
            timeframe=timeframe,
            strategy=None,
            setup_tags=self._setup_tags(fields),
            mistake_tags=[],
            entry_price=self._decimal(
                fields.first("ENTRY PRICE", "entry_price"),
                "entry_price",
                warnings,
            ),
            stop_loss=self._decimal(fields.first("STOP LOSS", "stop_loss"), "stop_loss", warnings),
            take_profit=self._decimal(
                fields.first("TARGET PRICE", "TAKE PROFIT", "take_profit"),
                "take_profit",
                warnings,
            ),
            result_r=result_r,
            outcome=outcome,
            thesis=fields.first("ENTRY REASON", "thesis"),
            review=self._review(fields),
            market_context=self._market_context(fields),
            normalization_warnings=warnings,
        )
        draft.missing_required_fields.extend(self._missing_required_fields(draft))
        return draft

    def _asset(
        self,
        record: JournalRecord,
        fields: _NormalizedFields,
        warnings: list[str],
    ) -> str | None:
        explicit = fields.first("asset", "symbol", "pair", "instrument", "ticker")
        if explicit:
            return explicit.strip().upper()

        for candidate in [record.source_path, record.source_ref]:
            match = _ASSET_TOKEN_RE.search(candidate or "")
            if match:
                warnings.append("asset inferred from source path token.")
                return match.group(1).upper()

        for key in ("HTF sc", "LTF sc", "After"):
            value = fields.first(key)
            if not value:
                continue
            match = _ASSET_TOKEN_RE.search(value.upper())
            if match:
                warnings.append(f"asset inferred from {key} reference token.")
                return match.group(1).upper()

        warnings.append("asset missing; provide an override before approval.")
        return None

    def _direction(
        self, fields: _NormalizedFields, warnings: list[str]
    ) -> TradeDirection | None:
        value = fields.first("DIRECTION", "direction")
        if value is None:
            warnings.append("direction missing; provide an override before approval.")
            return None
        normalized = value.strip().lower()
        if normalized == "long":
            return TradeDirection.LONG
        if normalized == "short":
            return TradeDirection.SHORT
        warnings.append(f"direction value is not recognized: {value}")
        return None

    def _timeframe(self, fields: _NormalizedFields, warnings: list[str]) -> str | None:
        value = fields.first("TIME ZONE", "timeframe", "time frame")
        if value is None:
            warnings.append("timeframe missing.")
            return None
        match = _TIMEFRAME_RE.match(value.strip())
        if match is None:
            warnings.append(f"timeframe value is not recognized: {value}")
            return None
        return f"{match.group(1)}{match.group(2).lower()}"

    def _outcome(self, fields: _NormalizedFields, warnings: list[str]) -> TradeOutcome | None:
        value = fields.first("Outcome", "outcome", "RESULT", "result")
        if value is None:
            warnings.append("outcome missing; provide an override before approval.")
            return None
        normalized = value.strip().lower()
        if normalized in {"win", "clean win", "yes"}:
            return TradeOutcome.WIN
        if normalized in {"loss", "clean loss", "no"}:
            return TradeOutcome.LOSS
        if normalized in {"breakeven", "break even", "break-even", "be"}:
            return TradeOutcome.BREAKEVEN
        warnings.append(f"outcome value is not recognized: {value}")
        return None

    def _result_r(self, fields: _NormalizedFields, warnings: list[str]) -> float | None:
        value = fields.first("RR", "result_r", "result r")
        if value is None:
            return None
        try:
            return float(value)
        except ValueError:
            warnings.append(f"result_r value is not numeric: {value}")
            return None

    def _decimal(
        self,
        value: str | None,
        field_name: str,
        warnings: list[str],
    ) -> Decimal | None:
        if value is None:
            return None
        try:
            return Decimal(value)
        except InvalidOperation:
            warnings.append(f"{field_name} value is not numeric: {value}")
            return None

    def _setup_tags(self, fields: _NormalizedFields) -> list[str]:
        value = fields.first("SETUP TYPE", "setup_tags", "setup tags")
        if value is None:
            return []
        return [tag.strip() for tag in value.split(",") if tag.strip()]

    def _review(self, fields: _NormalizedFields) -> str | None:
        review = fields.first("REVIEW", "review")
        if review:
            return review
        after = fields.first("AFTER", "After")
        if after and not _looks_like_attachment_reference(after):
            return after
        return None

    def _market_context(self, fields: _NormalizedFields) -> dict[str, Any]:
        context: dict[str, Any] = {}
        for source, target in (
            ("HTF Bias", "htf_bias"),
            ("DECISION", "decision"),
            ("TRIGGER", "trigger"),
            ("TRADE TYPE", "trade_type"),
            ("Emotional", "emotional"),
        ):
            value = fields.first(source)
            if value:
                context[target] = value
        return context

    def _missing_required_fields(self, draft: NormalizedTradeDraft) -> list[str]:
        missing: list[str] = []
        if draft.asset is None:
            missing.append("asset")
        if draft.direction is None:
            missing.append("direction")
        if draft.outcome is None:
            missing.append("outcome")
        return missing


class _NormalizedFields:
    def __init__(self, raw_fields: dict[str, Any]) -> None:
        self._fields = {
            str(key).strip().casefold(): str(value).strip()
            for key, value in raw_fields.items()
            if value not in (None, "")
        }

    def first(self, *keys: str) -> str | None:
        for key in keys:
            value = self._fields.get(key.strip().casefold())
            if value:
                return value
        return None


def _looks_like_attachment_reference(value: str) -> bool:
    lowered = value.lower()
    return any(suffix in lowered for suffix in (".png", ".jpg", ".jpeg", ".webp", ".gif"))
