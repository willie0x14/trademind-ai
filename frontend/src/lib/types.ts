export type JsonObject = Record<string, unknown>;

export type TradeDirection = "long" | "short";
export type TradeOutcome = "win" | "loss" | "breakeven" | "open";
export type JournalReviewStatus = "pending" | "reviewed" | "ignored";

export interface NotionImportResponse {
  import_id: string;
  status: string;
  filename: string;
  record_count: number;
  created_count: number;
  duplicate_count: number;
  evidence_count: number;
  idempotent: boolean;
  warnings: string[];
}

export interface ImportSession {
  id: string;
  user_id: string;
  source_type: string;
  filename: string;
  source_hash: string;
  status: string;
  record_count: number;
  created_at: string;
  completed_at: string | null;
}

export interface NormalizedTradeDraft {
  source_journal_record_id: string;
  asset: string | null;
  direction: TradeDirection | null;
  timeframe: string | null;
  strategy: string | null;
  setup_tags: string[];
  mistake_tags: string[];
  entry_price: string | null;
  stop_loss: string | null;
  take_profit: string | null;
  result_r: number | null;
  outcome: TradeOutcome | null;
  thesis: string | null;
  review: string | null;
  market_context: JsonObject;
  normalization_warnings: string[];
  missing_required_fields: string[];
}

export interface JournalRecordSummary {
  id: string;
  import_session_id: string | null;
  source_type: string;
  source_path: string;
  source_record_key: string | null;
  title: string;
  review_status: JournalReviewStatus;
  normalized_summary: Partial<NormalizedTradeDraft> | null;
  normalized_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface JournalRecordListResponse {
  items: JournalRecordSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface JournalEvidence {
  id: string;
  filename: string;
  content_type: string;
  byte_size: number;
}

export interface JournalRecordDetail {
  id: string;
  user_id: string;
  import_session_id: string | null;
  source_type: string;
  source_path: string;
  source_record_key: string | null;
  title: string;
  raw_text: string | null;
  raw_fields: JsonObject;
  normalized_data: NormalizedTradeDraft | null;
  normalization_warnings: string[] | null;
  source_hash: string;
  review_status: JournalReviewStatus;
  normalized_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TradeDraftPatchPayload {
  asset?: string | null;
  direction?: TradeDirection | null;
  timeframe?: string | null;
  strategy?: string | null;
  setup_tags?: string[];
  mistake_tags?: string[];
  result_r?: number | null;
  outcome?: TradeOutcome | null;
  thesis?: string | null;
  review?: string | null;
  market_context?: JsonObject;
}

export interface TradeRead {
  id: string;
  user_id: string;
  journal_record_id: string | null;
  asset: string;
  direction: TradeDirection;
  timeframe: string | null;
  strategy: string | null;
  setup_tags: string[];
  mistake_tags: string[];
  result_r: number | null;
  outcome: TradeOutcome;
  thesis: string | null;
  review: string | null;
  market_context: JsonObject;
  created_at: string;
  updated_at: string;
}

export interface JournalRecordApproveResponse {
  trade: TradeRead;
  review_status: JournalReviewStatus;
  idempotent: boolean;
}

export interface CandidateTradePayload {
  asset: string;
  direction: TradeDirection;
  timeframe?: string | null;
  strategy?: string | null;
  setup_tags: string[];
  thesis: string;
  observed_signals: JsonObject;
  entry_price?: number | null;
  stop_loss?: number | null;
  take_profit?: number | null;
  top_k?: number | null;
}

export interface MatchedTrade {
  trade_id: string;
  asset: string;
  direction: TradeDirection;
  outcome: TradeOutcome;
  result_r: number | null;
  similarity: number;
  setup_tags: string[];
  mistake_tags: string[];
}

export interface CandidateCheckResponse {
  check_id: string;
  candidate_trade_id: string;
  sample_size: number;
  decisive_sample_size: number;
  effective_sample_size: number;
  raw_win_rate: number | null;
  estimated_win_rate: number | null;
  interval_low: number | null;
  interval_high: number | null;
  average_r: number | null;
  expectancy_r: number | null;
  confidence: string;
  matched_trades: MatchedTrade[];
  warnings: string[];
  explanation: string;
  calculation_version: string;
}
