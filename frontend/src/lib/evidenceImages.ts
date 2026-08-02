import type { JournalEvidence } from "./types";

export interface FetchEvidenceImageBlobOptions {
  apiBaseUrl: string;
  userId: string;
  recordId: string;
  evidenceId: string;
  fetchImpl?: typeof fetch;
}

export function evidenceAltText(evidence: JournalEvidence): string {
  return `Chart evidence ${evidence.filename}, ${evidence.byte_size} bytes`;
}

export function emptyEvidenceMessage(evidence: JournalEvidence[]): string {
  return evidence.length === 0 ? "No chart images." : "";
}

export async function fetchEvidenceImageBlob({
  apiBaseUrl,
  userId,
  recordId,
  evidenceId,
  fetchImpl = fetch,
}: FetchEvidenceImageBlobOptions): Promise<Blob> {
  const response = await fetchImpl(
    `${apiBaseUrl}/journal-records/${recordId}/evidence/${evidenceId}`,
    {
      headers: {
        "X-User-Id": userId.trim(),
      },
    },
  );
  if (!response.ok) {
    throw new Error(`Unable to load image. HTTP ${response.status}.`);
  }
  return response.blob();
}
