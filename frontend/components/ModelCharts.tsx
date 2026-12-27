"use client"; // the PR / ROC switch is local state; Recharts handles hover

import { useState } from "react";
import {
  CartesianGrid,
  ErrorBar,
  Line,
  LineChart,
  ReferenceLine,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import AnalystDetails from "@/components/AnalystDetails";
import Tabs from "@/components/Tabs";
import Term from "@/components/Term";
import { formatInt, formatPercent } from "@/lib/format";
import type { ModelReport } from "@/lib/types";

const pct = (value: number) => formatPercent(value, 0);

/** PR or ROC curves of the model and the baseline, with the random level. */
function Curves({ report }: { report: ModelReport }) {
  const [kind, setKind] = useState<"pr" | "roc">("pr");
  const m = report.metrics;
  const pr = kind === "pr";
  const curves = report[kind];

  return (
    <>
      <div className="segment-picker" role="group" aria-label="Curve">
        <button type="button" aria-pressed={pr} onClick={() => setKind("pr")}>
          Precision-recall
        </button>
        <button type="button" aria-pressed={!pr} onClick={() => setKind("roc")}>
          ROC
        </button>
      </div>
      <ul className="legend" aria-label="Lines">
        <li>
          <span className="swatch series-1" aria-hidden="true" />
          XGBoost, {pr ? "PR-AUC" : "ROC-AUC"}{" "}
          {(pr ? m.pr_auc_model : m.roc_auc_model).toFixed(3)}
        </li>
        <li>
          <span className="swatch series-2" aria-hidden="true" />
          Recency baseline {(pr ? m.pr_auc_baseline : m.roc_auc_baseline).toFixed(3)}
        </li>
      </ul>
      <LineChart
        responsive
        style={{ width: "100%", maxWidth: 520, aspectRatio: 1.15 }}
        margin={{ top: 8, right: 16, bottom: 24, left: 0 }}
      >
        <CartesianGrid className="grid" />
        <XAxis
          type="number"
          dataKey="x"
          domain={[0, 1]}
          ticks={[0, 0.25, 0.5, 0.75, 1]}
          tickFormatter={pct}
          label={{
            value: pr ? "Recall: share of real buyers found" : "False positive rate",
            position: "insideBottom",
            offset: -16,
          }}
        />
        <YAxis
          type="number"
          domain={[0, 1]}
          ticks={[0, 0.25, 0.5, 0.75, 1]}
          tickFormatter={pct}
          width={64}
          label={{
            value: pr ? "Precision" : "True positive rate",
            angle: -90,
            position: "insideLeft",
            offset: 12,
          }}
        />
        {pr ? (
          <ReferenceLine
            y={m.positive_rate_test}
            className="threshold-line"
            label={{ value: "Random", position: "insideBottomLeft", className: "threshold-label" }}
          />
        ) : (
          <ReferenceLine
            segment={[
              { x: 0, y: 0 },
              { x: 1, y: 1 },
            ]}
            className="threshold-line"
            label={{ value: "Random", position: "insideTop", className: "threshold-label" }}
          />
        )}
        <Line
          data={curves.baseline}
          dataKey="y"
          className="series-2"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
        <Line
          data={curves.model}
          dataKey="y"
          className="series-1"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
      </LineChart>
    </>
  );
}

/** Mean predicted probability against the observed rate, per decile, with 95 % intervals. */
function Calibration({ report }: { report: ModelReport }) {
  return (
    <ScatterChart
      responsive
      style={{ width: "100%", maxWidth: 520, aspectRatio: 1.15 }}
      margin={{ top: 8, right: 16, bottom: 24, left: 0 }}
    >
      <CartesianGrid className="grid" />
      <XAxis
        type="number"
        dataKey="proba_mean"
        domain={[0, 1]}
        ticks={[0, 0.25, 0.5, 0.75, 1]}
        tickFormatter={pct}
        label={{ value: "Predicted probability (mean)", position: "insideBottom", offset: -16 }}
      />
      <YAxis
        type="number"
        dataKey="rate"
        domain={[0, 1]}
        ticks={[0, 0.25, 0.5, 0.75, 1]}
        tickFormatter={pct}
        width={64}
        label={{ value: "Really bought again", angle: -90, position: "insideLeft", offset: 12 }}
      />
      <ZAxis range={[60, 60]} />
      <ReferenceLine
        segment={[
          { x: 0, y: 0 },
          { x: 1, y: 1 },
        ]}
        className="threshold-line"
        label={{ value: "Perfect calibration", position: "insideTop", className: "threshold-label" }}
      />
      <Tooltip
        formatter={(value, name) => [pct(Number(value)), name === "rate" ? "Observed" : "Predicted"]}
        cursor={false}
      />
      <Scatter
        data={report.calibration}
        className="dot-series-1"
        line
        isAnimationActive={false}
      >
        <ErrorBar dataKey="ci95" direction="y" width={4} className="error-bar" />
      </Scatter>
    </ScatterChart>
  );
}

/** The measures behind the drawings, for analysts: curves and calibration. */
export default function ModelCharts({ report }: { report: ModelReport }) {
  const above = report.calibration.filter((b) => b.rate - b.ci95 > b.proba_mean).length;
  const tested = report.calibration.reduce((sum, b) => sum + b.n, 0);
  return (
    <AnalystDetails>
      <Tabs
        label="Score details"
        tabs={[
          {
            id: "curves",
            label: "PR and ROC curves",
            content: (
              <>
                <h3 className="tab-title">
                  Finding the future buyers (<Term id="prAuc">PR-AUC</Term>,{" "}
                  <Term id="rocAuc">ROC-AUC</Term>) against the recency baseline
                </h3>
                <Curves report={report} />
              </>
            ),
          },
          {
            id: "calibration",
            label: "Calibration",
            content: (
              <>
                <h3 className="tab-title">
                  Are the chances right? (<Term id="calibration">calibration</Term>)
                </h3>
                <Calibration report={report} />
                <p className="note">
                  Each point is a tenth of the {formatInt(tested)} test customers. In {above}{" "}
                  of {report.calibration.length} tenths the real rate is above the prediction,
                  beyond the 95% interval.
                </p>
              </>
            ),
          },
        ]}
      />
    </AnalystDetails>
  );
}
