-- shop_results: what the pipeline computes, and what the merchant does with it.
-- Every table except runs, call_history and customer_actions is replaced by each load.

-- One row per pipeline run; the API serves the last one with status 'ok'
CREATE TABLE runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    finished_at timestamptz NOT NULL DEFAULT now(),
    status text NOT NULL CHECK (status IN ('ok', 'failed')),
    as_of date, -- day after the last sale: the clock of every "days ago"
    error text,
    stats jsonb,
    model_report jsonb,
    k_report jsonb
);

CREATE TABLE customers (
    customer_id bigint PRIMARY KEY,
    country text NOT NULL,
    first_order date NOT NULL,
    recency integer NOT NULL, -- days since the last order
    frequency integer NOT NULL, -- invoices
    n_order_days integer NOT NULL,
    usual_gap_days double precision, -- median; empty with one order day
    monetary double precision NOT NULL,
    monetary_net double precision NOT NULL,
    spend_12m double precision NOT NULL,
    spend_prev_12m double precision NOT NULL,
    q4_share double precision NOT NULL,
    segment integer NOT NULL,
    proba_90d double precision NOT NULL,
    stake double precision NOT NULL,
    call_list text CHECK (call_list IN ('call', 'lost', 'one_order')),
    call_rank integer
);

CREATE TABLE customer_orders (
    customer_id bigint NOT NULL,
    day date NOT NULL,
    amount double precision NOT NULL,
    PRIMARY KEY (customer_id, day)
);

CREATE TABLE customer_products (
    customer_id bigint NOT NULL,
    rank integer NOT NULL,
    stock_code text NOT NULL,
    n_orders integer NOT NULL,
    usual_gap_days double precision,
    days_since integer NOT NULL,
    PRIMARY KEY (customer_id, rank)
);

CREATE TABLE lost_products (
    customer_id bigint NOT NULL,
    stock_code text NOT NULL,
    n_orders integer NOT NULL,
    usual_gap_days double precision NOT NULL,
    days_since integer NOT NULL,
    PRIMARY KEY (customer_id, stock_code)
);

CREATE TABLE products (
    stock_code text PRIMARY KEY,
    description text NOT NULL,
    n_invoices integer NOT NULL,
    in_rules boolean NOT NULL
);

CREATE TABLE rules (
    antecedent text[] NOT NULL,
    consequent text NOT NULL,
    support double precision NOT NULL,
    confidence double precision NOT NULL,
    lift double precision NOT NULL,
    PRIMARY KEY (antecedent, consequent)
);

CREATE TABLE segments (
    segment integer PRIMARY KEY,
    segment_name text NOT NULL,
    n_customers integer NOT NULL,
    customer_share double precision NOT NULL,
    revenue_share double precision NOT NULL,
    recency_mean double precision NOT NULL,
    frequency_mean double precision NOT NULL,
    monetary_mean double precision NOT NULL
);

CREATE TABLE segment_top_products (
    segment integer NOT NULL,
    rank integer NOT NULL,
    stock_code text NOT NULL,
    description text NOT NULL,
    customer_share double precision NOT NULL,
    preference double precision NOT NULL,
    PRIMARY KEY (segment, rank)
);

CREATE TABLE segment_transitions (
    segment_before integer NOT NULL, -- -1: new customer
    segment_now integer NOT NULL,
    n_customers integer NOT NULL,
    date_before date NOT NULL,
    date_now date NOT NULL,
    PRIMARY KEY (segment_before, segment_now)
);

CREATE TABLE monthly_sales (
    month text PRIMARY KEY, -- "2011-12"
    revenue double precision NOT NULL,
    n_invoices integer NOT NULL,
    n_customers integer NOT NULL,
    complete boolean NOT NULL
);

-- Who was on the call list at each run: the comparison group of the follow-up report
CREATE TABLE call_history (
    as_of date NOT NULL,
    customer_id bigint NOT NULL,
    call_rank integer NOT NULL,
    PRIMARY KEY (as_of, customer_id)
);

-- Written by the merchant through the API, never by the pipeline.
-- No link to customers on purpose: that table is replaced by each load.
-- No phone, e-mail, address or free note here, on purpose too.
CREATE TABLE customer_actions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id bigint NOT NULL,
    status text NOT NULL
        CHECK (status IN ('to_call', 'called', 'no_answer', 'do_not_contact')),
    as_of date NOT NULL, -- date of the data shown to the merchant
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX customer_actions_customer ON customer_actions (customer_id, id);
