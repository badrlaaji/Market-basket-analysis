// Mirrors api/schemas.py (the FastAPI responses).

export type Rule = {
  antecedent: string[]; // stock codes, sorted
  antecedent_names: string[];
  consequent: string;
  consequent_name: string;
  support: number;
  confidence: number;
  lift: number;
};

export type RulesPage = {
  total: number; // rules matching the filters, before the limit
  rules: Rule[];
};

export type RuleSort = "lift" | "confidence" | "support";

export type Product = {
  stock_code: string;
  description: string;
  n_invoices: number;
  in_rules: boolean;
};

export type Recommendation = {
  stock_code: string;
  description: string;
  lift: number;
  confidence: number; // P(product | basket)
  support: number;
  base_rate: number; // P(product) in all baskets = confidence / lift
  because: string[]; // stock codes of the rule antecedent
};

export type Recommendations = {
  recommendations: Recommendation[];
  unknown_codes: string[];
};

export type Scenario = {
  items: string[]; // stock codes of an antecedent with 2+ products
  names: string[];
  n_rules: number;
};

export type SegmentProduct = {
  rank: number;
  stock_code: string;
  description: string;
  customer_share: number; // share of the segment's customers who bought it
  preference: number; // share in the segment's purchases / share in all purchases
};

export type BandRevenue = {
  frequency_band: string; // "1", "2", "3-4", "5-9" or "10+" invoices
  n_customers: number;
  revenue: number;
};

export type SegmentProfile = {
  segment: number;
  segment_name: string;
  n_customers: number;
  customer_share: number;
  revenue_share: number;
  recency_mean: number;
  frequency_mean: number;
  monetary_mean: number;
  recency_median: number;
  frequency_median: number;
  monetary_median: number;
  // Mean percentile rank of the customers (0-100, higher = better)
  score_recency: number;
  score_frequency: number;
  score_monetary: number;
  score_basket: number;
  score_repurchase: number;
  top_products: SegmentProduct[];
  revenue_by_band: BandRevenue[];
};

export type MapPoint = {
  recency: number;
  frequency: number;
  monetary: number;
  segment: number;
};

export type GridCell = {
  recency_quintile: number; // 1 = most recent fifth of the customers
  recency_min: number;
  recency_max: number;
  frequency_band: string;
  n_customers: number;
  top_segment: number | null;
};

export type KReport = {
  k: number;
  metric: string;
  scores: { k: number; silhouette: number }[];
};

export type Flow = {
  segment_before: number; // -1: no purchase before date_before (new customer)
  segment_now: number;
  n_customers: number;
};

export type Transitions = {
  date_before: string;
  date_now: string;
  flows: Flow[];
};

export type Month = {
  month: string; // "2011-11"
  revenue: number;
  n_invoices: number;
  n_customers: number;
  complete: boolean; // false: the data covers only part of the month
};

export type ModelMetrics = {
  train_date: string;
  test_date: string;
  score_date: string;
  horizon_days: number;
  n_train: number;
  n_test: number;
  positive_rate_train: number;
  positive_rate_test: number;
  pr_auc_model: number;
  roc_auc_model: number;
  pr_auc_baseline: number;
  roc_auc_baseline: number;
  mean_proba_test: number;
};

export type CurvePoint = { x: number; y: number };

export type CurvePair = { model: CurvePoint[]; baseline: CurvePoint[] };

export type CalibrationBin = {
  proba_mean: number;
  rate: number;
  n: number;
  ci95: number; // half-width of the 95 % interval of rate
};

export type ModelReport = {
  metrics: ModelMetrics;
  pr: CurvePair; // x = recall, y = precision
  roc: CurvePair; // x = false positive rate, y = true positive rate
  calibration: CalibrationBin[];
  importances: { feature: string; importance: number }[];
};

export type Quality = {
  raw_rows: number;
  removed: Record<string, number>; // rows removed by each cleaning rule, in order
  clean_rows: number;
  clean_rows_without_customer: number;
};

export type Stats = {
  raw_rows: number;
  clean_rows: number;
  invoices: number;
  customers: number;
  products: number;
  rules: number;
  products_in_rules: number;
  first_date: string;
  last_date: string;
  quality: Quality | null; // null: outputs written before the report existed
  model: ModelMetrics;
};

// now: orders on 2+ days, the last within a year; lost: none for a year; one_order: one day
export type CallGroup = "now" | "lost" | "one_order";

export type AtRiskCustomer = {
  customer_id: number;
  proba_90d: number;
  segment: number;
  segment_name: string;
  monetary: number; // gross: purchases only
  monetary_net: number; // gross + cancellations
  recency: number; // days since the last order, at the date of the data
  spend_12m: number; // purchases in the last 12 months
  stake: number; // money at stake = spend_12m × (1 − proba_90d)
  call_group: CallGroup;
};

export type AtRiskSort = "stake" | "spend";

export type AtRiskPage = {
  total: number; // customers below the threshold, before the limit
  revenue_at_risk: number; // their total net spend over the 2 years of data
  orders: number; // their total number of orders
  groups: Record<CallGroup, number>; // customers per list, before the list filter
  customers: AtRiskCustomer[];
};

export type HistogramBin = {
  start: number; // probability bin [start, end)
  end: number;
  n_customers: number;
  monetary_net: number;
};

export type CardProduct = {
  stock_code: string;
  description: string;
  n_orders: number;
  usual_gap_days: number | null; // median days between two orders of it; null: once
  days_since: number; // days since the customer last bought it
  due: boolean; // last bought more than 1.5 × its usual gap ago: time to reorder
};

export type LostProduct = {
  stock_code: string;
  description: string;
  n_orders: number;
  usual_gap_days: number; // median days between two orders of the product
  days_since: number; // days since the customer last bought it
};

export type Offer = {
  stock_code: string;
  description: string;
  kind: "pattern" | "best_seller"; // best seller: not a buying pattern
  confidence: number | null;
  lift: number | null;
  because: string[]; // names of the products that lead to it (pattern only)
};

export type RiskLevel = "high" | "medium" | "low";

export type CustomerCard = {
  customer_id: number;
  segment: number;
  segment_name: string;
  country: string;
  first_order: string; // "2010-03-08"
  n_orders: number;
  n_order_days: number;
  recency: number;
  usual_gap_days: number | null; // null: one order day only
  overdue: boolean | null; // last order > 1.5 × usual gap ago
  rough_rhythm: boolean; // fewer than 4 order days
  proba_90d: number;
  risk_decile: number; // 1 = lowest tenth of the scores
  risk_level: RiskLevel;
  monetary: number;
  monetary_net: number;
  stake: number;
  spend_12m: number; // purchases in the last 12 months
  spend_prev_12m: number; // purchases in the 12 months before
  call_group: CallGroup;
  reasons: string[]; // why on the list, in plain sentences
  average_order: number;
  products: CardProduct[];
  lost_products: LostProduct[];
  offers: Offer[];
};
