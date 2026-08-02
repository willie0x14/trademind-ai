import type { JsonObject } from "./types";

export interface ParseJsonObjectResult {
  ok: boolean;
  value: JsonObject;
  error: string | null;
}

export function parseCommaList(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter((item) => item.length > 0);
}

export function stringifyList(value: string[] | null | undefined): string {
  return (value ?? []).join(", ");
}

export function parseJsonObject(value: string): ParseJsonObjectResult {
  const trimmed = value.trim();
  if (!trimmed) {
    return { ok: true, value: {}, error: null };
  }

  try {
    const parsed: unknown = JSON.parse(trimmed);
    if (parsed === null || Array.isArray(parsed) || typeof parsed !== "object") {
      return { ok: false, value: {}, error: "JSON must be an object." };
    }
    return { ok: true, value: parsed as JsonObject, error: null };
  } catch {
    return { ok: false, value: {}, error: "Invalid JSON object." };
  }
}

export function optionalNumber(value: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

export function formatDateTime(value: string | null): string {
  if (!value) {
    return "Not set";
  }
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export function formatNumber(value: number | null, digits = 2): string {
  return value === null ? "N/A" : value.toFixed(digits);
}

export function formatPercent(value: number | null): string {
  return value === null ? "N/A" : `${(value * 100).toFixed(1)}%`;
}
