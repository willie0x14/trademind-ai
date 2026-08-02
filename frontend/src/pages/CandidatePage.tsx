import { useState } from "react";

import { ErrorMessage } from "../components/ErrorMessage";
import { api, describeApiError } from "../lib/api";
import {
  formatNumber,
  formatPercent,
  optionalNumber,
  parseCommaList,
  parseJsonObject,
} from "../lib/format";
import type {
  CandidateCheckResponse,
  CandidateTradePayload,
  TradeDirection,
} from "../lib/types";

interface CandidateForm {
  asset: string;
  direction: TradeDirection;
  timeframe: string;
  strategy: string;
  setupTags: string;
  thesis: string;
  observedSignals: string;
  entryPrice: string;
  stopLoss: string;
  takeProfit: string;
  topK: string;
}

const initialForm: CandidateForm = {
  asset: "BTCUSDT",
  direction: "long",
  timeframe: "15m",
  strategy: "ICT",
  setupTags: "liquidity_sweep, mss",
  thesis: "",
  observedSignals: "{}",
  entryPrice: "",
  stopLoss: "",
  takeProfit: "",
  topK: "20",
};

export function CandidatePage({ userId }: { userId: string }) {
  const [form, setForm] = useState<CandidateForm>(initialForm);
  const [result, setResult] = useState<CandidateCheckResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const setField = (field: keyof CandidateForm, value: string) => {
    setForm({ ...form, [field]: value });
  };

  async function evaluate() {
    const payload = buildCandidatePayload(form);
    if (!payload.ok) {
      setError(payload.error);
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.evaluateCandidate(userId, payload.value));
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
            <p className="eyebrow">Candidate</p>
            <h2>Candidate Check</h2>
          </div>
        </div>
        <ErrorMessage message={error} />
        <form className="draft-form" onSubmit={(event) => event.preventDefault()}>
          <div className="form-grid">
            <TextField label="Asset" value={form.asset} onChange={(value) => setField("asset", value)} />
            <label className="field">
              <span>Direction</span>
              <select
                value={form.direction}
                onChange={(event) => setField("direction", event.target.value)}
              >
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
            <TextField label="Top K" value={form.topK} onChange={(value) => setField("topK", value)} />
            <TextField
              label="Entry Price"
              value={form.entryPrice}
              onChange={(value) => setField("entryPrice", value)}
            />
            <TextField
              label="Stop Loss"
              value={form.stopLoss}
              onChange={(value) => setField("stopLoss", value)}
            />
            <TextField
              label="Take Profit"
              value={form.takeProfit}
              onChange={(value) => setField("takeProfit", value)}
            />
          </div>
          <label className="field">
            <span>Thesis</span>
            <textarea value={form.thesis} onChange={(event) => setField("thesis", event.target.value)} />
          </label>
          <label className="field">
            <span>Observed Signals JSON</span>
            <textarea
              className="code-input"
              value={form.observedSignals}
              onChange={(event) => setField("observedSignals", event.target.value)}
            />
          </label>
          <button
            className="button primary"
            disabled={loading || !userId}
            onClick={evaluate}
            type="button"
          >
            {loading ? "Evaluating..." : "Evaluate Candidate"}
          </button>
        </form>
      </div>

      <div className="panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Result</p>
            <h2>Historical Conditional Estimate</h2>
          </div>
        </div>
        <p className="muted">
          Historical statistics describe the retrieved cohort and do not predict the outcome of the
          next trade.
        </p>
        {result ? <CandidateResult result={result} /> : <p className="muted">No evaluation yet.</p>}
      </div>
    </section>
  );
}

function CandidateResult({ result }: { result: CandidateCheckResponse }) {
  return (
    <div className="candidate-result">
      <dl className="metrics-grid">
        <Metric label="Sample Size" value={String(result.sample_size)} />
        <Metric label="Effective Sample" value={formatNumber(result.effective_sample_size)} />
        <Metric label="Raw Win Rate" value={formatPercent(result.raw_win_rate)} />
        <Metric label="Smoothed Estimate" value={formatPercent(result.estimated_win_rate)} />
        <Metric label="Confidence" value={result.confidence} />
        <Metric
          label="Interval"
          value={`${formatPercent(result.interval_low)} to ${formatPercent(result.interval_high)}`}
        />
        <Metric label="Average R" value={formatNumber(result.average_r)} />
        <Metric label="Expectancy R" value={formatNumber(result.expectancy_r)} />
      </dl>
      {result.warnings.length > 0 ? (
        <div className="warning-list">
          {result.warnings.map((warning) => (
            <p key={warning}>{warning}</p>
          ))}
        </div>
      ) : null}
      <h3>Matched Historical Trades</h3>
      <div className="list compact">
        {result.matched_trades.map((trade) => (
          <div className="list-item passive" key={trade.trade_id}>
            <span>
              <strong>{trade.asset} {trade.direction}</strong>
              <small>{trade.trade_id}</small>
            </span>
            <span className="badge">{trade.outcome}</span>
            <span className="count">sim {formatPercent(trade.similarity)}</span>
          </div>
        ))}
        {result.matched_trades.length === 0 ? (
          <p className="muted">No matched reviewed trades found.</p>
        ) : null}
      </div>
      <h3>Explanation</h3>
      <p className="explanation">{result.explanation}</p>
    </div>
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

function buildCandidatePayload(
  form: CandidateForm,
): { ok: true; value: CandidateTradePayload } | { ok: false; error: string } {
  if (!form.asset.trim()) {
    return { ok: false, error: "Asset is required." };
  }
  if (!form.thesis.trim()) {
    return { ok: false, error: "Thesis is required." };
  }
  const observed = parseJsonObject(form.observedSignals);
  if (!observed.ok) {
    return { ok: false, error: observed.error ?? "Invalid observed signals JSON." };
  }
  const payload: CandidateTradePayload = {
    asset: form.asset.trim(),
    direction: form.direction,
    timeframe: form.timeframe.trim() || null,
    strategy: form.strategy.trim() || null,
    setup_tags: parseCommaList(form.setupTags),
    thesis: form.thesis.trim(),
    observed_signals: observed.value,
    entry_price: optionalNumber(form.entryPrice),
    stop_loss: optionalNumber(form.stopLoss),
    take_profit: optionalNumber(form.takeProfit),
    top_k: optionalNumber(form.topK),
  };
  return { ok: true, value: payload };
}
