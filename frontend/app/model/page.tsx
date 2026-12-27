import { connection } from "next/server";
import Link from "next/link";
import CheckTimeline from "@/components/CheckTimeline";
import DataQuality from "@/components/DataQuality";
import ExpectedReal from "@/components/ExpectedReal";
import HundredDots from "@/components/HundredDots";
import Icon from "@/components/Icon";
import ModelCharts from "@/components/ModelCharts";
import PeopleGroups from "@/components/PeopleGroups";
import Signals from "@/components/Signals";
import { fetchApi } from "@/lib/fastapi";
import { formatInt, formatPercent } from "@/lib/format";
import { seasonNote } from "@/lib/insights";
import { cameBackAmong, outOf } from "@/lib/trust";
import type { ModelReport, Month, Stats } from "@/lib/types";

const FIRST_CALLS = 500; // customers contacted first, to compare the score with a simple rule

export default async function ModelPage() {
  await connection(); // render at request time: no FastAPI call during next build
  const [report, months, stats] = await Promise.all([
    fetchApi<ModelReport>("/model"),
    fetchApi<Month[]>("/timeline"),
    fetchApi<Stats>("/stats"),
  ]);
  const m = report.metrics;
  const buyers = m.positive_rate_test * m.n_test;
  const quality = stats.quality; // null: results written before the report existed

  return (
    <main className="dashboard trust">
      <header>
        <h1>Can I trust these numbers?</h1>
        <p className="page-sub">
          Yes to choose who to call first, no as an exact forecast. Here is the test.
        </p>
      </header>

      <ul className="verdicts">
        <li>
          <a href="#order" className="tile">
            <span className="tile-icon tone-accent">
              <Icon name="check" />
            </span>
            <strong>Who comes first</strong>
            <span>Reliable. Customers with a better score order again more often.</span>
          </a>
        </li>
        <li>
          <a href="#chances" className="tile">
            <span className="tile-icon tone-coral">
              <Icon name="missed" />
            </span>
            <strong>The exact chance</strong>
            <span>Too low before Christmas: read it as a rank, not as a promise.</span>
          </a>
        </li>
        {quality && (
          <li>
            <a href="#rows" className="tile">
              <span className="tile-icon tone-accent">
                <Icon name="check" />
              </span>
              <strong>The sales rows</strong>
              <span>
                {formatPercent(quality.clean_rows / quality.raw_rows, 0)} are used. The others are
                set aside for a known reason.
              </span>
            </a>
          </li>
        )}
      </ul>

      <section className="panel" aria-labelledby="check-title">
        <h2 id="check-title">How was it checked?</h2>
        <p className="explain">
          Like an exam. The score read the past orders and guessed who would come back. Then we
          opened the {m.horizon_days} days it had never seen and counted.
        </p>
        <CheckTimeline firstDate={stats.first_date} m={m} />
      </section>

      <section className="panel" id="order" aria-labelledby="order-title">
        <h2 id="order-title">Does it put the right customers first?</h2>
        <p className="explain">
          The {formatInt(m.n_test)} customers of the test, in ten groups from the best score to the
          lowest. Choose a group.
        </p>
        <PeopleGroups bins={report.calibration} />
      </section>

      <div className="split">
        <section className="panel" aria-labelledby="rule-title">
          <h2 id="rule-title">Is it better than a simple rule?</h2>
          <p className="explain">
            Take the first {FIRST_CALLS} customers of each method. How many ordered again?
          </p>
          <div className="hundreds">
            <HundredDots
              strong
              rate={cameBackAmong(report.pr.model, buyers, FIRST_CALLS)}
              title="With the score"
              text="It reads seven facts about each customer."
            />
            <HundredDots
              rate={cameBackAmong(report.pr.baseline, buyers, FIRST_CALLS)}
              title="With a simple rule"
              text="It takes those who ordered most recently."
            />
          </div>
        </section>
        <section className="panel" aria-labelledby="facts-title">
          <h2 id="facts-title">What does it look at?</h2>
          <p className="explain">Seven facts, and how much each one helps the score.</p>
          <Signals importances={report.importances} />
        </section>
      </div>

      <section className="panel" id="chances" aria-labelledby="chances-title">
        <h2 id="chances-title">Where is it wrong?</h2>
        <p className="explain">
          It is too careful: it expected {outOf(m.mean_proba_test, 100)} customers of 100, and{" "}
          {outOf(m.positive_rate_test, 100)} came back. The order of the groups stays right.
        </p>
        <div className="chances">
          <div>
            <ExpectedReal bins={report.calibration} />
          </div>
          <p className="callout">
            <strong>Why?</strong> {seasonNote(m, months)}
          </p>
        </div>
      </section>

      {quality && (
        <section className="panel" id="rows" aria-labelledby="rows-title">
          <h2 id="rows-title">Are the sales rows clean?</h2>
          <p className="explain">
            The shop sent {formatInt(quality.raw_rows)} rows. The few with a problem were set aside
            before any number was computed.
          </p>
          <DataQuality quality={quality} />
        </section>
      )}

      <p>
        <Link href="/win-back" className="button button-primary">
          See who to win back
        </Link>
      </p>
      <ModelCharts report={report} />
    </main>
  );
}
