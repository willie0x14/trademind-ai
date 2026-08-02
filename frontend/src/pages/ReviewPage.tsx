import { useEffect, useMemo, useState } from "react";

import { ErrorMessage } from "../components/ErrorMessage";
import { API_BASE_URL, api, describeApiError } from "../lib/api";
import {
  emptyEvidenceMessage,
  evidenceAltText,
  fetchEvidenceImageBlob,
} from "../lib/evidenceImages";
import {
  formatDateTime,
  optionalNumber,
  parseCommaList,
  parseJsonObject,
  stringifyList,
} from "../lib/format";
import type {
  JournalEvidence,
  JournalRecordDetail,
  JournalRecordSummary,
  NormalizedTradeDraft,
  TradeDirection,
  TradeDraftPatchPayload,
  TradeOutcome,
} from "../lib/types";

interface ReviewPageProps {
  userId: string;
  importId: string | null;
  onClearImportFilter: () => void;
}

interface DraftForm {
  asset: string;
  direction: "" | TradeDirection;
  timeframe: string;
  strategy: string;
  setupTags: string;
  mistakeTags: string;
  resultR: string;
  outcome: "" | TradeOutcome;
  thesis: string;
  review: string;
  marketContext: string;
}

const emptyDraftForm: DraftForm = {
  asset: "",
  direction: "",
  timeframe: "",
  strategy: "",
  setupTags: "",
  mistakeTags: "",
  resultR: "",
  outcome: "",
  thesis: "",
  review: "",
  marketContext: "{}",
};

export function ReviewPage({ userId, importId, onClearImportFilter }: ReviewPageProps) {
  const limit = 20;
  const [offset, setOffset] = useState(0);
  const [queue, setQueue] = useState<JournalRecordSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<JournalRecordDetail | null>(null);
  const [form, setForm] = useState<DraftForm>(emptyDraftForm);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [action, setAction] = useState<string | null>(null);

  useEffect(() => {
    setOffset(0);
  }, [importId]);

  useEffect(() => {
    if (!userId) {
      setQueue([]);
      setTotal(0);
      return;
    }
    void loadQueue(offset);
  }, [userId, importId, offset]);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    }
  }, [selectedId]);

  const hasNext = offset + limit < total;

  async function loadQueue(nextOffset = offset) {
    setLoading(true);
    setError(null);
    try {
      const response = await api.listJournalRecords(userId, {
        reviewStatus: "pending",
        importId,
        limit,
        offset: nextOffset,
      });
      setQueue(response.items);
      setTotal(response.total);
      if (selectedId && !response.items.some((item) => item.id === selectedId)) {
        setSelectedId(null);
        setDetail(null);
      }
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setLoading(false);
    }
  }

  async function loadDetail(recordId: string) {
    setAction("Loading...");
    setError(null);
    setMessage(null);
    try {
      const response = await api.getJournalRecord(userId, recordId);
      setDetail(response);
      setForm(draftToForm(response.normalized_data));
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setAction(null);
    }
  }

  async function normalize() {
    if (!detail) {
      return;
    }
    setAction("Normalizing...");
    setError(null);
    try {
      const draft = await api.normalizeJournalRecord(userId, detail.id);
      setDetail({ ...detail, normalized_data: draft, normalized_at: new Date().toISOString() });
      setForm(draftToForm(draft));
      setMessage("Draft ready.");
      await loadDetail(detail.id);
      await loadQueue();
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setAction(null);
    }
  }

  async function saveDraft() {
    if (!detail) {
      return;
    }
    const payload = buildDraftPayload(form);
    if (!payload.ok) {
      setError(payload.error);
      return;
    }
    setAction("Saving...");
    setError(null);
    setMessage(null);
    try {
      const draft = await api.saveDraft(userId, detail.id, payload.value);
      setDetail({ ...detail, normalized_data: draft, normalized_at: new Date().toISOString() });
      setForm(draftToForm(draft));
      setMessage("Draft saved.");
      await loadDetail(detail.id);
      await loadQueue();
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setAction(null);
    }
  }

  async function approve() {
    if (!detail) {
      return;
    }
    setAction("Approving...");
    setError(null);
    setMessage(null);
    try {
      const response = await api.approveJournalRecord(userId, detail.id);
      setMessage(`Trade approved. Trade ID: ${response.trade.id}`);
      setSelectedId(null);
      setDetail(null);
      await loadQueue();
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setAction(null);
    }
  }

  async function ignore() {
    if (!detail || !window.confirm("Ignore this journal record?")) {
      return;
    }
    setAction("Ignoring...");
    setError(null);
    try {
      await api.ignoreJournalRecord(userId, detail.id);
      setMessage("Ignored.");
      setSelectedId(null);
      setDetail(null);
      await loadQueue();
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setAction(null);
    }
  }

  const rawFieldsText = useMemo(
    () => JSON.stringify(detail?.raw_fields ?? {}, null, 2),
    [detail],
  );

  return (
    <section className="review-layout">
      <div className="panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Review</p>
            <h2>Pending Reviews: {total}</h2>
            {importId ? <p className="muted">Filtered by import {importId}</p> : null}
          </div>
          {importId ? (
            <button className="button secondary" onClick={onClearImportFilter} type="button">
              Clear Filter
            </button>
          ) : null}
        </div>
        <ErrorMessage message={error} />
        {message ? <div className="alert success">{message}</div> : null}
        {loading ? <p className="muted">Loading...</p> : null}
        <div className="list">
          {queue.map((record) => (
            <button
              className={record.id === selectedId ? "list-item selected" : "list-item"}
              key={record.id}
              onClick={() => setSelectedId(record.id)}
              type="button"
            >
              <span>
                <strong>{record.title}</strong>
                <small>{record.source_path}</small>
              </span>
              <span className="badge">{record.normalized_at ? "Draft ready" : "Raw"}</span>
              <span className="count">{formatDateTime(record.created_at)}</span>
            </button>
          ))}
          {queue.length === 0 ? <p className="muted">No pending records.</p> : null}
        </div>
        <div className="pagination">
          <button
            className="button secondary"
            disabled={offset === 0 || loading}
            onClick={() => setOffset(Math.max(0, offset - limit))}
            type="button"
          >
            Previous
          </button>
          <span>
            {total === 0 ? 0 : offset + 1}-{Math.min(offset + limit, total)} of {total}
          </span>
          <button
            className="button secondary"
            disabled={!hasNext || loading}
            onClick={() => setOffset(offset + limit)}
            type="button"
          >
            Next
          </button>
        </div>
      </div>

      <div className="panel detail-panel">
        {detail ? (
          <>
            <div className="section-heading">
              <div>
                <p className="eyebrow">Record Detail</p>
                <h2>{detail.title}</h2>
                <p className="muted">{detail.source_path}</p>
              </div>
              <span className="badge">{detail.review_status}</span>
            </div>
            {action ? <p className="muted">{action}</p> : null}
            <div className="two-column">
              <section>
                <h3>Original Evidence</h3>
                <h4>Chart Images</h4>
                <ChartImages userId={userId} recordId={detail.id} />
                <h4>Raw Fields</h4>
                <pre>{rawFieldsText}</pre>
                <h4>Raw Text</h4>
                <pre>{detail.raw_text || "No raw text."}</pre>
              </section>
              <section>
                <div className="draft-heading">
                  <h3>Normalized Draft</h3>
                  {detail.normalized_data ? (
                    <span className="badge">Draft ready</span>
                  ) : (
                    <button
                      className="button primary"
                      disabled={Boolean(action)}
                      onClick={normalize}
                      type="button"
                    >
                      {action === "Normalizing..." ? "Normalizing..." : "Normalize"}
                    </button>
                  )}
                </div>
                {detail.normalized_data ? (
                  <DraftForm
                    form={form}
                    onChange={setForm}
                    onSave={saveDraft}
                    onApprove={approve}
                    onIgnore={ignore}
                    disabled={Boolean(action)}
                    warnings={detail.normalization_warnings ?? []}
                  />
                ) : (
                  <p className="muted">Normalize this record to create an editable draft.</p>
                )}
              </section>
            </div>
          </>
        ) : (
          <div className="empty-detail">
            <h2>Select a Pending Record</h2>
            <p className="muted">Open a journal record to normalize, edit, approve, or ignore.</p>
          </div>
        )}
      </div>
    </section>
  );
}

function ChartImages({ userId, recordId }: { userId: string; recordId: string }) {
  const [evidence, setEvidence] = useState<JournalEvidence[]>([]);
  const [images, setImages] = useState<Record<string, ImageState>>({});
  const [preview, setPreview] = useState<ImagePreview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const objectUrls: string[] = [];
    setEvidence([]);
    setImages({});
    setPreview(null);
    setError(null);

    async function loadEvidence() {
      try {
        const items = await api.listJournalRecordEvidence(userId, recordId);
        if (cancelled) {
          return;
        }
        setEvidence(items);
        setImages(
          Object.fromEntries(items.map((item) => [item.id, { status: "loading" as const }])),
        );
        await Promise.all(
          items.map(async (item) => {
            try {
              const blob = await fetchEvidenceImageBlob({
                apiBaseUrl: API_BASE_URL,
                userId,
                recordId,
                evidenceId: item.id,
              });
              const objectUrl = URL.createObjectURL(blob);
              objectUrls.push(objectUrl);
              if (cancelled) {
                URL.revokeObjectURL(objectUrl);
                return;
              }
              setImages((current) => ({
                ...current,
                [item.id]: { status: "loaded", objectUrl },
              }));
            } catch {
              if (!cancelled) {
                setImages((current) => ({
                  ...current,
                  [item.id]: { status: "error" },
                }));
              }
            }
          }),
        );
      } catch (caught) {
        if (!cancelled) {
          setError(describeApiError(caught));
        }
      }
    }

    void loadEvidence();

    return () => {
      cancelled = true;
      objectUrls.forEach((objectUrl) => URL.revokeObjectURL(objectUrl));
    };
  }, [userId, recordId]);

  if (error) {
    return <p className="image-error">Unable to load image metadata.</p>;
  }

  if (evidence.length === 0) {
    return <p className="muted">{emptyEvidenceMessage(evidence)}</p>;
  }

  return (
    <>
      <div className="evidence-grid">
        {evidence.map((item) => {
          const image = images[item.id] ?? { status: "loading" };
          return (
            <div className="evidence-image" key={item.id}>
              {image.status === "loaded" ? (
                <button
                  className="image-button"
                  onClick={() => setPreview({ evidence: item, objectUrl: image.objectUrl })}
                  type="button"
                >
                  <img alt={evidenceAltText(item)} src={image.objectUrl} />
                </button>
              ) : image.status === "error" ? (
                <div className="image-placeholder error">Unable to load image</div>
              ) : (
                <div className="image-placeholder">Loading...</div>
              )}
              <p title={item.filename}>{item.filename}</p>
              <small>{item.content_type} · {item.byte_size} bytes</small>
            </div>
          );
        })}
      </div>
      {preview ? (
        <div className="image-modal" role="dialog" aria-modal="true">
          <button
            aria-label="Close image preview"
            className="modal-backdrop"
            onClick={() => setPreview(null)}
            type="button"
          />
          <div className="image-modal-content">
            <div className="modal-heading">
              <strong>{preview.evidence.filename}</strong>
              <button className="button secondary" onClick={() => setPreview(null)} type="button">
                Close
              </button>
            </div>
            <img alt={evidenceAltText(preview.evidence)} src={preview.objectUrl} />
          </div>
        </div>
      ) : null}
    </>
  );
}

type ImageState =
  | { status: "loading" }
  | { status: "error" }
  | { status: "loaded"; objectUrl: string };

interface ImagePreview {
  evidence: JournalEvidence;
  objectUrl: string;
}

function DraftForm({
  form,
  onChange,
  onSave,
  onApprove,
  onIgnore,
  disabled,
  warnings,
}: {
  form: DraftForm;
  onChange: (form: DraftForm) => void;
  onSave: () => void;
  onApprove: () => void;
  onIgnore: () => void;
  disabled: boolean;
  warnings: string[];
}) {
  const setField = (field: keyof DraftForm, value: string) => {
    onChange({ ...form, [field]: value });
  };

  return (
    <form className="draft-form" onSubmit={(event) => event.preventDefault()}>
      <div className="form-grid">
        <TextField label="Asset" value={form.asset} onChange={(value) => setField("asset", value)} />
        <label className="field">
          <span>Direction</span>
          <select
            value={form.direction}
            onChange={(event) => setField("direction", event.target.value)}
          >
            <option value="">Not set</option>
            <option value="long">Long</option>
            <option value="short">Short</option>
          </select>
        </label>
        <TextField
          label="Timeframe"
          value={form.timeframe}
          onChange={(value) => setField("timeframe", value)}
        />
        <TextField
          label="Strategy"
          value={form.strategy}
          onChange={(value) => setField("strategy", value)}
        />
        <TextField
          label="Setup Tags"
          value={form.setupTags}
          onChange={(value) => setField("setupTags", value)}
        />
        <TextField
          label="Mistake Tags"
          value={form.mistakeTags}
          onChange={(value) => setField("mistakeTags", value)}
        />
        <TextField
          label="Result R"
          value={form.resultR}
          onChange={(value) => setField("resultR", value)}
        />
        <label className="field">
          <span>Outcome</span>
          <select value={form.outcome} onChange={(event) => setField("outcome", event.target.value)}>
            <option value="">Not set</option>
            <option value="win">Win</option>
            <option value="loss">Loss</option>
            <option value="breakeven">Breakeven</option>
            <option value="open">Open</option>
          </select>
        </label>
      </div>
      <label className="field">
        <span>Thesis</span>
        <textarea value={form.thesis} onChange={(event) => setField("thesis", event.target.value)} />
      </label>
      <label className="field">
        <span>Review</span>
        <textarea value={form.review} onChange={(event) => setField("review", event.target.value)} />
      </label>
      <label className="field">
        <span>Market Context JSON</span>
        <textarea
          className="code-input"
          value={form.marketContext}
          onChange={(event) => setField("marketContext", event.target.value)}
        />
      </label>
      {warnings.length > 0 ? (
        <div className="warning-list">
          {warnings.map((warning) => (
            <p key={warning}>{warning}</p>
          ))}
        </div>
      ) : null}
      <div className="actions">
        <button className="button secondary" disabled={disabled} onClick={onIgnore} type="button">
          Ignore
        </button>
        <button className="button primary" disabled={disabled} onClick={onSave} type="button">
          {disabled ? "Saving..." : "Save Draft"}
        </button>
        <button className="button primary" disabled={disabled} onClick={onApprove} type="button">
          {disabled ? "Approving..." : "Approve Trade"}
        </button>
      </div>
    </form>
  );
}

function TextField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <input value={value} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}

function draftToForm(draft: NormalizedTradeDraft | null): DraftForm {
  if (!draft) {
    return emptyDraftForm;
  }
  return {
    asset: draft.asset ?? "",
    direction: draft.direction ?? "",
    timeframe: draft.timeframe ?? "",
    strategy: draft.strategy ?? "",
    setupTags: stringifyList(draft.setup_tags),
    mistakeTags: stringifyList(draft.mistake_tags),
    resultR: draft.result_r === null ? "" : String(draft.result_r),
    outcome: draft.outcome ?? "",
    thesis: draft.thesis ?? "",
    review: draft.review ?? "",
    marketContext: JSON.stringify(draft.market_context ?? {}, null, 2),
  };
}

function buildDraftPayload(
  form: DraftForm,
): { ok: true; value: TradeDraftPatchPayload } | { ok: false; error: string } {
  const parsedContext = parseJsonObject(form.marketContext);
  if (!parsedContext.ok) {
    return { ok: false, error: parsedContext.error ?? "Invalid market context JSON." };
  }
  return {
    ok: true,
    value: {
      asset: form.asset.trim() || null,
      direction: form.direction || null,
      timeframe: form.timeframe.trim() || null,
      strategy: form.strategy.trim() || null,
      setup_tags: parseCommaList(form.setupTags),
      mistake_tags: parseCommaList(form.mistakeTags),
      result_r: optionalNumber(form.resultR),
      outcome: form.outcome || null,
      thesis: form.thesis.trim() || null,
      review: form.review.trim() || null,
      market_context: parsedContext.value,
    },
  };
}
