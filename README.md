# Market Basket Analysis

[![CI](https://github.com/badrlaaji/market-basket-analysis/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/badrlaaji/market-basket-analysis/actions/workflows/ci.yml)

An end-to-end retail analytics project on two years of orders from a UK online gift shop (1,067,371 invoice lines): a PySpark pipeline finds which products sell together, groups the customers, and scores who is about to stop buying; a FastAPI service and a Next.js app turn the results into answers a shop manager can act on. The sales are read from the shop's PostgreSQL database, the results are written to a second one, and what the merchant does (called, no answer, do not contact) is kept there.

## The problem

An online gift retailer wants three answers from its transaction history:

1. **Which products are bought together?** Association rules (FP-Growth) feed a "customers also bought" feature and the placement of products.
2. **Who are the customers?** RFM features (recency, frequency, monetary) and KMeans split them into four named groups.
3. **Who will stop buying?** A model gives each customer a chance of ordering again within 90 days, so the team knows whom to contact first.

## Demo

[![The app explained: the rhythm of the orders, a call recorded, a basket suggestion, the score check](docs/demo/demo.gif)](docs/demo/demo.mp4)

[Watch the full demo](docs/demo/demo.mp4) (2 min 58 s, no sound, each screen is explained).

What you see in the demo:

- **This week:** the 25 customers to call. Each line of the drawing is a day they ordered, red is the silence since.
- **At stake:** what a customer spent in the last 12 months × the risk that they do not order again within 90 days.
- **Customer card:** why to call, and a first sentence about a product they used to buy.
- **Called:** one click records the call, and the customer leaves the list for 30 days.
- **Win back:** three lists: to call (late or unlikely to order again), lost (silent for a year), one order only.
- **Sell more:** what customers often add to a basket, learned from 39,213 past orders.
- **Customers:** four groups with similar habits, from the best customers to the lost ones.
- **Can I trust these numbers?** The score was tested on 90 days it had never seen, and its limit is shown.

| Basket helper (association rules) | Customer groups (clustering) | Score reliability (classification) |
| --- | --- | --- |
| [![The basket as a till receipt, with the products customers often add](docs/img/web-basket.png)](docs/img/web-basket.png) | [![The four customer groups in a table, and the profile of the chosen one](docs/img/web-segments.png)](docs/img/web-segments.png) | [![Can I trust these numbers: ten groups of ten people, those who ordered again in green](docs/img/web-model.png)](docs/img/web-model.png) |

<details>
<summary>More screenshots: this week, win back with the customer card, buying patterns, dark theme, phone</summary>

![This week: the calls left as a loyalty card, the last full month, who to call first with the rhythm of their orders, the three lists and who brings the sales](docs/img/web-overview.png)

![All buying patterns: the patterns that match and the selected one in plain words](docs/img/web-rules.png)

![Win back: the calls of the week, and the card of customer 13093 with what to say first](docs/img/web-win-back.png)

![This week, dark theme](docs/img/web-overview-dark.png)

![Customer groups in the dark theme](docs/img/web-segments-dark.png)

<img src="docs/img/web-win-back-mobile.png" alt="Win back on a phone: customers as cards, menu at the thumb" width="260"> <img src="docs/img/web-card-mobile.png" alt="Customer card full screen on a phone, with Called, No answer and Do not contact" width="260"> <img src="docs/img/web-rules-mobile.png" alt="Buying patterns on a phone" width="260">

</details>

## Architecture

```
OFFLINE   python -m pipeline.run_all                    (about 7 min on a laptop, Spark local[2])

  shop_source (PostgreSQL)                                              shop_results (PostgreSQL)
  sales, read only                                                      13 tables
        │ extract (COPY)                                                      ▲ load: one transaction,
        ▼                                                                     │ all or nothing
  raw.parquet ─► cleaning ─► clean.parquet ─┬─► FP-Growth ──► rules ──────────┤
  (pandas,       (PySpark)   + quality      ├─► RFM + KMeans ► segments ──────┤
   psycopg)                                 ├─► XGBoost ────► scores ─────────┤
                                            └─► call lists, customer cards ───┘
  dataset.toml: where the sales are and what their columns are called (PostgreSQL, Excel or CSV)
  experiments (thresholds, k, silhouettes, AUCs) ─► MLflow, local SQLite store

ONLINE    docker compose (infra/docker-compose.yml)

  Browser ─► web: Next.js, port 3000 ─► api: FastAPI, internal only ─► db: PostgreSQL
             pages + /api/* routes        results in memory, reloaded     results (read)
             (the browser never calls     when a new run appears;         customer_actions (added)
              FastAPI directly)           actions read at each request

CI        GitHub Actions on every push: API tests, pipeline tests + ruff (both on a real PostgreSQL),
          Next.js lint + build, both Docker images
```

**Loading.** Each run replaces the results in a single transaction. If a step fails, nothing changes, the API keeps serving the last good results and the failure is listed by `GET /runs`. Running it twice creates no duplicate. An empty source is refused.

**The merchant's actions** are only written by the API, one row per action, never changed. The role used by the pipeline has no right to write or delete them.

**Three database roles**, each with the least rights: `shop_reader` (reads the sales), `results_loader` (writes the results), `results_app` (reads the results, adds actions). Their passwords are generated by `infra/make_env.sh` into `infra/.env`, ignored by Git.

**Who is on the call list.** Rules that can be checked by hand, computed by [`pipeline/calls.py`](pipeline/calls.py):

- *To call*: ordered on 2 days or more, the last one within a year, and either late on their own rhythm (4 order days or more, silent for more than twice their usual gap and 14 days at least), or with a chance under 30 % of ordering within 90 days although an order was expected.
- *Lost*: silent for more than a year. *One order*: a single order day, 90 days ago or more.
- Biggest money at stake first (spend of the last 12 months × (1 − chance)); 25 calls a week.
- A customer called leaves the list for 30 days, one who did not answer for 7 days. **Do not contact** excludes the customer from every list and every export; a test covers each route that names customers.

## Results

All figures are measured by the code of this repository.

| Step | Result |
| --- | --- |
| Cleaning (PySpark) | 1,067,371 → 996,411 rows (6.6 % set aside, each rule counted and shown on `/model`): 34,335 exact duplicates, 26,171 lines of cancelled orders (the cancellation and the order it undoes: an 80,995-unit order cancelled the same day is not a sale), 6,017 with a quantity or price ≤ 0, 4,344 non-products, 93 prices over 20 × the product's usual price (60 picnic baskets at £649.50 instead of £5.95). 39,213 invoices, 4,717 products, 5,832 customers. The source and its columns are described in `dataset.toml` (PostgreSQL, Excel or CSV). |
| Call list | 711 customers to call, 673 lost, 1,294 with one order. Checked on the past (10 September 2011): 55 % of the regular customers late by this rule ordered again within 90 days, against 74 % of the others. |
| Follow-up report | Replayed on two real dates (10 November and 10 December 2011) **with no call at all**: the 25 first customers of the list ordered again more often (40 %) than the rest of it (23 %). So the report compares the customers called with their neighbours on the list only, and says when the difference can be luck. |
| Association rules (FP-Growth) | minSupport 0.01, confidence ≥ 0.2, lift ≥ 1.5: **1,167 rules covering 226 products** (minSupport 0.005 gave 10,586). The strongest has a lift of 51. 5 rules recomputed with pandas: difference 0.0. |
| Customer segments (RFM + KMeans) | log1p on frequency and monetary, standardization, **k = 4** for 4 actionable groups (silhouette 0.531; 0.538 at k = 5, squared distance): Champions 920, Promising 1,873, At risk 1,408, Lost 1,631 customers. Champions are 16 % of the customers and bring 70 % of their spending. |
| Repurchase within 90 days (XGBoost) | Out-of-time validation: trained on features before 2011-06-12, tested on features before 2011-09-10 (5,242 customers, 43.6 % buy again). **PR-AUC 0.770 / ROC-AUC 0.795** against a recency baseline at 0.685 / 0.762. Among the tenth of customers with the highest score, 92 % ordered again. An anti-leak test checks that purchases after the reference date never change a feature. |
| REST API (FastAPI) | 23 endpoints; `/recommend` answers in about 9 ms (in-process); invalid parameters return `422`. |
| Web app (Next.js) | 7 pages, one business question each, written for non-specialists: lists and tables to act on first, one chart on the home page, the technical charts in a closed analyst block. A call is recorded and the list updated in about 0.7 s. A scripted browser run in light, dark and phone width: 0 console errors, every request sent to the Next.js server only. |
| Packaging | Docker images `mba-api` 445 MB and `mba-web` 389 MB; about 116 MiB of memory for the API and 150 MiB for the database; `compose up --build` in 57 s; only the web port is published. |
| Tests and CI | 190 pytest tests on tiny hand-made datasets and a real PostgreSQL (load all or nothing, no duplicates, "do not contact" on every list and export), plus 20 web tests (20 product pairs checked by hand, the call list kept in the address, the month figures, the numbers drawn on the trust page, actions refused from another site) with Node's test runner; 4 parallel CI jobs. |

## Quick start

Needs Linux or WSL2, Python 3.14, Java 21 (for Spark), Docker with Compose, and about 3 GB of free memory (peak measured: 2.4 GB).

```bash
git clone https://github.com/badrlaaji/market-basket-analysis.git && cd market-basket-analysis

python3.14 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
infra/make_env.sh && set -a && . infra/.env && set +a         # random passwords, then the settings
docker compose -f infra/docker-compose.yml up -d --build      # databases, API, web app
python -m scripts.seed_source                                 # demo only: downloads the UCI data (45.6 MB), fills shop_source
python -m pipeline.run_all                                    # shop_source -> shop_results, about 7 min
```

Then open http://localhost:3000. The app finds the new results by itself, within 30 seconds. For another shop, skip `seed_source`: set `DATABASE_URL` and describe the sales table in `dataset.toml`. To refresh the lists every Monday, run `run_all` from cron.

PySpark is built from source during `pip install`; if `/tmp` is a small tmpfs, set `TMPDIR` to a folder on disk first. Stop the app with `docker compose -f infra/docker-compose.yml down`.

<details>
<summary>Run without Docker, run the tests, open MLflow</summary>

```bash
source .venv/bin/activate
pip install -r api/requirements.txt                  # FastAPI and httpx, needed by tests/test_api.py
docker compose -f infra/docker-compose.yml up -d db  # PostgreSQL, needed by the API and by its tests
set -a && . infra/.env && set +a                     # connection strings
pytest -q                                            # every test (Java needed for the Spark ones)
python -m scripts.seed_source --until 2011-11-10     # replay the past: only the sales before a day
uvicorn api.main:app                                 # API on http://localhost:8000/docs (Swagger UI)
cd frontend && npm ci && npm run dev                 # web app on http://localhost:3000
mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db   # experiments on http://127.0.0.1:5000
```

`API_URL` (server side only) tells Next.js where FastAPI is: `http://localhost:8000` by default, `http://api:8000` inside Compose. See [`.env.example`](.env.example).

</details>

<details>
<summary>REST API endpoints</summary>

| Endpoint | Description |
| --- | --- |
| `GET /health` | Liveness check, date and size of the results (`empty` before the first run) |
| `GET /runs` | Last pipeline runs, failures included |
| `GET /calls?list=&segment=&this_week=&sort=&limit=` | One call list (`call`, `lost` or `one_order`), best first, without the customers already treated: why, usual rhythm, orders missed, what to ask about, money at stake, order days; `sort=rank` (most at stake), `spent` or `recent`; progress of the week |
| `GET /calls/export?...` | The same list as a CSV file; text cells that a spreadsheet would run as a formula are neutralised |
| `POST /customers/{id}/status` | `{"status": "called"}`, `no_answer`, `do_not_contact`, or `to_call` to undo; any other field is refused (no free note) |
| `GET /follow-up` | Orders within 30 days after the calls, against the next customers of the same lists, nobody called (3 per call); `clear` says if the difference is more than luck. A comparison, not a proof |
| `GET /rules?min_confidence=&min_lift=&product=&sort=&other_range=&limit=` | Rules filtered by thresholds and by product (code or name), sorted by lift, confidence or support; `other_range=true` hides the obvious pairs (names that share 2 words) |
| `GET /rules/export?...` | Every rule matching the `/rules` filters, as a CSV file |
| `GET /products?q=&limit=` | Product search; an empty query returns the most bought products |
| `POST /recommend` | `{"items": [...], "k": 5}` → products to suggest, from the rules whose antecedent is in the basket; unknown codes are listed, not rejected |
| `GET /scenarios` | Example baskets: the product pairs that start the most rules |
| `GET /segments` | Profile of each segment (size, share, means and medians, preferred products) |
| `GET /segments/map?n=` | A sample of customers (recency, frequency, spend, segment), no customer ID |
| `GET /segments/grid` | Customers per recency fifth × invoice band (1, 2, 3–4, 5–9, 10+) |
| `GET /segments/k` | Silhouette for k = 2 to 8 and the k kept |
| `GET /segments/transitions` | Customers moving between segments in the last 90 days |
| `GET /at-risk?threshold=&top=&segment=&sort=&group=` | Customers below a repurchase probability, with the days since their last order and the money at stake (spend of the last 12 months × (1 − probability)); `group=now` (orders on 2+ days, the last within a year), `lost` (none for a year) or `one_order` (a first order under 90 days old is left out: too early); `sort=spend` (default) or `sort=stake` (ties, such as the lost customers at 0, by net spend); plus the total net spend and the count per group |
| `GET /at-risk/export?threshold=&segment=&sort=&group=&top=` | Every customer matching the `/at-risk` filters, or only the first `top` (this week's calls), as a CSV file; text cells that a spreadsheet would run as a formula are neutralised |
| `GET /customers/{id}` | Customer card: why on the list (up to 3 plain reasons: overdue or one order, spend down against the year before, products due, seasonal customer), usual rhythm and whether the customer is overdue, risk level (chance under 30 %, 60 %, or more), money at stake, last action, order days, products still bought with their own rhythm (the ones due for reorder first), products no longer bought, what to offer (buying patterns first, best sellers labelled as such) |
| `GET /at-risk/histogram?segment=` | Customers and net spend per probability band of 0.05 |
| `GET /model` | Model metrics, precision-recall and ROC curves against the baseline, calibration per decile, feature importances |
| `GET /timeline` | Revenue, invoices and customers per month; partial months flagged |
| `GET /stats` | Key figures of the data, the rules and the model |

Parameters are validated (for example `min_confidence` and `threshold` in [0, 1], `limit` ≤ 500, or ≤ 2,000 for `/rules`, at most 50 basket items).

</details>

<details>
<summary>Web app pages</summary>

| Page (menu) | Question | What you can do |
| --- | --- | --- |
| `/` This week | How is the shop doing, and who do I call? | The last full month against the year before; the first calls of the week with *Called* / *No answer* on each row, a loyalty card of 25 stamps and one button to start; products to sell together; customer groups; monthly sales |
| `/rules` (Sell more, tab "All buying patterns") | Which products sell together? | Filter by product, how often and strength; read a pattern in plain words; CSV download. Analysts: map of every rule, flows, one product's rules, distributions |
| `/basket` Sell more | What else goes in this basket? | Example baskets, popular products, search; the basket as a receipt with "customers often add"; a "Same range" badge on variants of a basket product and a switch to hide them; best sellers, labelled, when the basket leads to no pattern |
| `/segments` Customers | Who are the customers? | One table: size, share of the sales, typical spending and last order, customers to call in each group (a link to their list). Profile and favourite products of the chosen group. Analysts: shares, scatter, radar, RFM grid, treemap, 90-day moves, silhouette per k |
| `/win-back` Win back | Who do I call, and what do I say? | Four lists: this week, all to call, lost, one order only; filter by group, three orders, download for Excel; *Undo* after each action. The card says what to talk about first, why, the last orders, what they buy and what to offer; it records *Called*, *No answer* or *Do not contact*, then opens the next customer. "Customer number" in the header finds anybody. List, group, order and open card stay in the address; links of the older version still work |
| `/results` Results | Did the calls work? | Orders within 30 days after a call, against the next customers of the list; says when the difference can be luck; last data updates |
| `/model` (Can I trust these numbers?) | Can we trust the score? | A yes or no for each kind of number, then drawings: how it was checked, ten groups of ten people (pick a group), the score against a simple rule on 100 customers, expected against real, the rows set aside. Analysts: PR and ROC curves, calibration |

</details>

## Repository structure

```
pipeline/      run_all.py (every step), dataset.py (reads dataset.toml), ingest.py (extract),
               etl.py (cleaning, cancelled orders, quality report), rules.py (FP-Growth),
               segments.py (RFM + KMeans), customers.py (rhythm, favourite and lost products),
               calls.py (who to call), export.py, load.py (one transaction to shop_results),
               spark_session.py (shared Spark settings), tracking.py (MLflow)
ml/            repurchase.py: features before a date, XGBoost vs baseline, final scores
api/           main.py (routes), store.py (database), calls.py (lists and statuses), card.py,
               follow_up.py, products.py (rules, suggestions), segments.py, csv_export.py,
               schemas.py (Pydantic), Dockerfile
frontend/      Next.js app: app/ (7 pages, /api/* routes to FastAPI), components/, lib/, Dockerfile
infra/         docker-compose.yml, make_env.sh, db/ (tables of both databases, roles)
tests/         pytest on tiny hand-made datasets and a real PostgreSQL
scripts/       seed_source.py (demo sales), download_data.py, check_spark.py, check_rules.py
.github/       workflows/ci.yml
docs/          img/ (screenshots), demo/ (video and GIF)
```

## Limitations

- **Partial returns in the segments.** A cancelled order is removed with the order it undoes, but a partial return (6 bought, 1 returned) is only deducted from the net spend, not from the value used by KMeans.
- **Seasonal shift of the probabilities.** On the test period the model predicted 0.317 on average while 0.435 of the customers came back (the Christmas season): the scores are reliable as a ranking, not as exact probabilities.
- **Few products have a rule.** Only 226 of the 4,717 products appear in a rule, so most products get no suggestion.
- **Final scores without retraining.** The scores of today come from the model validated on the earlier period; retraining on all the data is left to review.
- **Not deployed yet.** The app runs locally with Docker Compose; the AWS deployment (S3 + EC2) is planned but postponed.
- **Static data.** The dataset ends on 9 December 2011; the pipeline is a batch job, rerun by hand, and reads the whole source each time (no incremental load). The clock of every "days ago" is the date of the last sale, not today.
- **No sign-in.** Anyone who can open the app can record an action. Accounts come before any real shop's data.

## Data

[Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii): 1,067,371 transactions from a UK-based online retailer, December 2009 to December 2011. The data is not stored in this repository; `python -m scripts.seed_source` downloads it.

Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Only numeric customer IDs are displayed. No re-identification is attempted.

## Design credit

The layout (side menu, card with its figures, tiles, icon and bar lists) is inspired by the "Financial Dashboard (Community)" file on Figma. Colours, drawings and code are this project's own.

## License

Code released under the [MIT License](LICENSE).
