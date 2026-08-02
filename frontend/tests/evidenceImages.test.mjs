import assert from "node:assert/strict";
import test from "node:test";

import {
  emptyEvidenceMessage,
  evidenceAltText,
  fetchEvidenceImageBlob,
} from "../.tmp-tests/lib/evidenceImages.js";

test("renders evidence metadata with filename and byte size", () => {
  assert.equal(
    evidenceAltText({
      id: "ev-1",
      filename: "EURUSD_2026-07-15.png",
      content_type: "image/png",
      byte_size: 247084,
    }),
    "Chart evidence EURUSD_2026-07-15.png, 247084 bytes",
  );
});

test("empty evidence state is explicit", () => {
  assert.equal(emptyEvidenceMessage([]), "No chart images.");
});

test("authenticated blob fetch sends X-User-Id", async () => {
  const calls = [];
  const blob = new Blob(["image-bytes"], { type: "image/png" });
  const fakeFetch = async (url, init) => {
    calls.push({ url, init });
    return new Response(blob, { status: 200, headers: { "content-type": "image/png" } });
  };

  const result = await fetchEvidenceImageBlob({
    apiBaseUrl: "http://localhost:8000/api/v1",
    userId: "user-1",
    recordId: "record-1",
    evidenceId: "evidence-1",
    fetchImpl: fakeFetch,
  });

  assert.equal(result.type, "image/png");
  assert.equal(
    calls[0].url,
    "http://localhost:8000/api/v1/journal-records/record-1/evidence/evidence-1",
  );
  assert.equal(calls[0].init.headers["X-User-Id"], "user-1");
});
