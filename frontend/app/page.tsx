import { connection } from "next/server";
import CallDesk from "@/components/CallDesk";
import GroupMeters from "@/components/GroupMeters";
import ListTiles from "@/components/ListTiles";
import MonthFigures from "@/components/MonthFigures";
import PairList from "@/components/PairList";
import SalesPanel from "@/components/SalesPanel";
import TrustCard from "@/components/TrustCard";
import { callsQuery, PAGE_SIZE, parseCalls } from "@/lib/calls";
import { monthFigures, pairs } from "@/lib/dashboard";
import { fetchApi } from "@/lib/fastapi";
import { scoreGroups } from "@/lib/trust";
import type { CallPage, ModelReport, Month, RulesPage, SegmentProfile } from "@/lib/types";

const PAIRS = 4;
// The most frequent patterns first, without the variants of one product
const PAIRS_QUERY = "/rules?other_range=true&sort=support&limit=40";

export default async function ThisWeekPage({ searchParams }: PageProps<"/">) {
  await connection(); // render at request time: no FastAPI call during next build
  const { customer } = parseCalls(await searchParams);
  const state = { ...parseCalls({}), customer };
  const [calls, months, profiles, rules, model] = await Promise.all([
    fetchApi<CallPage>(`/calls${callsQuery(state, PAGE_SIZE)}`),
    fetchApi<Month[]>("/timeline"),
    fetchApi<SegmentProfile[]>("/segments"),
    fetchApi<RulesPage>(PAIRS_QUERY),
    fetchApi<ModelReport>("/model"),
  ]);
  const figures = monthFigures(months);

  return (
    <main className="dashboard">
      <header>
        <h1>This week</h1>
        <p className="page-sub">Who to call, what to sell, and how the shop is doing.</p>
      </header>
      <CallDesk
        home
        initialState={state}
        initialPage={calls}
        profiles={profiles}
        summary={figures && <MonthFigures figures={figures} />}
      >
        <ListTiles counts={calls.counts} />
        <GroupMeters profiles={profiles} />
        <PairList rules={pairs(rules.rules, PAIRS)} />
        <TrustCard topRate={scoreGroups(model.calibration)[0].rate} />
      </CallDesk>
      <SalesPanel months={months} />
    </main>
  );
}
