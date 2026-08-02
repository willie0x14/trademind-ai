import { useEffect, useState } from "react";

import { ErrorMessage } from "../components/ErrorMessage";
import { api, describeApiError } from "../lib/api";
import { formatDateTime } from "../lib/format";
import type { ImportSession, NotionImportResponse } from "../lib/types";

interface ImportPageProps {
  userId: string;
  onReviewImport: (importId: string) => void;
}

export function ImportPage({ userId, onReviewImport }: ImportPageProps) {
  const [file, setFile] = useState<File | null>(null);
  const [imports, setImports] = useState<ImportSession[]>([]);
  const [result, setResult] = useState<NotionImportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);

  useEffect(() => {
    if (!userId) {
      setImports([]);
      return;
    }
    void loadImports();
  }, [userId]);

  async function loadImports() {
    setHistoryLoading(true);
    setError(null);
    try {
      setImports(await api.listImports(userId));
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setHistoryLoading(false);
    }
  }

  async function submitImport() {
    if (!file) {
      setError("Choose a Notion ZIP export first.");
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await api.importNotion(userId, file);
      setResult(response);
      await loadImports();
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="page-grid">
      <div className="panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Import</p>
            <h2>Import Trading Journal</h2>
          </div>
        </div>
        <ErrorMessage message={error} />
        <label className="field">
          <span>Choose Notion Export ZIP</span>
          <input
            type="file"
            accept=".zip,application/zip"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <p className="muted">Selected: {file ? file.name : "None"}</p>
        <button
          className="button primary"
          disabled={loading || !userId}
          onClick={submitImport}
          type="button"
        >
          {loading ? "Importing..." : "Import"}
        </button>
        {result ? (
          <div className="result-box">
            <h3>{result.idempotent ? "Already imported" : "Import completed"}</h3>
            <dl className="metrics-grid">
              <Metric label="Status" value={result.status} />
              <Metric label="Records" value={String(result.record_count)} />
              <Metric label="Created" value={String(result.created_count)} />
              <Metric label="Duplicates" value={String(result.duplicate_count)} />
              <Metric label="Evidence" value={String(result.evidence_count)} />
            </dl>
            {result.warnings.length > 0 ? (
              <ul className="warning-list">
                {result.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            ) : null}
            <button
              className="button secondary"
              onClick={() => onReviewImport(result.import_id)}
              type="button"
            >
              Review This Import
            </button>
          </div>
        ) : null}
      </div>

      <div className="panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">History</p>
            <h2>Import History</h2>
          </div>
          <button
            className="button secondary"
            disabled={historyLoading || !userId}
            onClick={loadImports}
            type="button"
          >
            {historyLoading ? "Loading..." : "Refresh"}
          </button>
        </div>
        <div className="list">
          {imports.map((item) => (
            <button
              className="list-item"
              key={item.id}
              onClick={() => onReviewImport(item.id)}
              type="button"
            >
              <span>
                <strong>{item.filename}</strong>
                <small>{formatDateTime(item.created_at)}</small>
              </span>
              <span className="badge">{item.status}</span>
              <span className="count">{item.record_count} records</span>
            </button>
          ))}
          {imports.length === 0 ? <p className="muted">No imports loaded.</p> : null}
        </div>
      </div>
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
