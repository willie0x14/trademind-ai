import type {
  CandidateCheckResponse,
  CandidateTradePayload,
  ImportSession,
  JournalEvidence,
  JournalRecordApproveResponse,
  JournalRecordDetail,
  JournalRecordListResponse,
  NormalizedTradeDraft,
  NotionImportResponse,
  TradeDraftPatchPayload,
} from "./types";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(
  path: string,
  userId: string,
  init: RequestInit = {},
): Promise<T> {
  if (!userId.trim()) {
    throw new ApiError("Set a Development User ID before calling the API.", 401, {
      detail: "Missing Development User ID.",
    });
  }

  const headers = new Headers(init.headers);
  headers.set("X-User-Id", userId.trim());

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  });
  const body = await readBody(response);
  if (!response.ok) {
    throw new ApiError(errorMessage(body, response.status), response.status, body);
  }
  return body as T;
}

async function readBody(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

function errorMessage(body: unknown, status: number): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") {
      return detail;
    }
    return `Request failed with HTTP ${status}.`;
  }
  return `Request failed with HTTP ${status}.`;
}

export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    if (typeof error.detail === "object" && error.detail !== null && "detail" in error.detail) {
      const detail = (error.detail as { detail: unknown }).detail;
      if (
        typeof detail === "object" &&
        detail !== null &&
        "missing_required_fields" in detail
      ) {
        const fields = (detail as { missing_required_fields: unknown }).missing_required_fields;
        if (Array.isArray(fields)) {
          return `Cannot approve. Missing required fields: ${fields.join(", ")}.`;
        }
      }
      if (typeof detail === "string") {
        return detail;
      }
    }
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Unexpected error.";
}

export const api = {
  async importNotion(userId: string, file: File): Promise<NotionImportResponse> {
    const form = new FormData();
    form.append("file", file);
    return request<NotionImportResponse>("/imports/notion", userId, {
      method: "POST",
      body: form,
    });
  },

  listImports(userId: string): Promise<ImportSession[]> {
    return request<ImportSession[]>("/imports", userId);
  },

  listJournalRecords(
    userId: string,
    params: { reviewStatus?: string; importId?: string | null; limit: number; offset: number },
  ): Promise<JournalRecordListResponse> {
    const query = new URLSearchParams();
    if (params.reviewStatus) {
      query.set("review_status", params.reviewStatus);
    }
    if (params.importId) {
      query.set("import_id", params.importId);
    }
    query.set("limit", String(params.limit));
    query.set("offset", String(params.offset));
    return request<JournalRecordListResponse>(`/journal-records?${query.toString()}`, userId);
  },

  getJournalRecord(userId: string, recordId: string): Promise<JournalRecordDetail> {
    return request<JournalRecordDetail>(`/journal-records/${recordId}`, userId);
  },

  listJournalRecordEvidence(userId: string, recordId: string): Promise<JournalEvidence[]> {
    return request<JournalEvidence[]>(`/journal-records/${recordId}/evidence`, userId);
  },

  normalizeJournalRecord(userId: string, recordId: string): Promise<NormalizedTradeDraft> {
    return request<NormalizedTradeDraft>(`/journal-records/${recordId}/normalize`, userId, {
      method: "POST",
    });
  },

  saveDraft(
    userId: string,
    recordId: string,
    payload: TradeDraftPatchPayload,
  ): Promise<NormalizedTradeDraft> {
    return request<NormalizedTradeDraft>(`/journal-records/${recordId}/draft`, userId, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  approveJournalRecord(userId: string, recordId: string): Promise<JournalRecordApproveResponse> {
    return request<JournalRecordApproveResponse>(`/journal-records/${recordId}/approve`, userId, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ overrides: {} }),
    });
  },

  ignoreJournalRecord(userId: string, recordId: string): Promise<{ id: string; review_status: string }> {
    return request<{ id: string; review_status: string }>(`/journal-records/${recordId}/ignore`, userId, {
      method: "POST",
    });
  },

  evaluateCandidate(
    userId: string,
    payload: CandidateTradePayload,
  ): Promise<CandidateCheckResponse> {
    return request<CandidateCheckResponse>("/candidate-checks/evaluate", userId, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },
};
