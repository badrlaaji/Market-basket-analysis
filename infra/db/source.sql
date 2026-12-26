-- shop_source: the shop's own sales, as its till software would store them.
-- The pipeline only reads this table (role shop_reader).
CREATE TABLE sales (
    invoice_no text,
    product_code text,
    product_name text,
    qty integer,
    sold_at timestamp,
    unit_price double precision,
    client_id bigint, -- empty: customer not identified
    country text
);
CREATE INDEX sales_sold_at ON sales (sold_at);
