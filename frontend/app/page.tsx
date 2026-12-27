import { connection } from "next/server";
import CallDesk from "@/components/CallDesk";
import GroupTable from "@/components/GroupTable";
import MonthFigures from "@/components/MonthFigures";
import PairList from "@/components/PairList";
import SalesPanel from "@/components/SalesPanel";
import { callsQuery, PAGE_SIZE, parseCalls } from "@/lib/calls";
import { monthFigures, pairs } from "@/lib/dashboard";
import { fetchApi } from "@/lib/fastapi";
import type { CallPage, Month, RulesPage, SegmentProfile } from "@/lib/types";

const PAIRS = 4;
// The most frequent patterns first, without the variants of one product
const PAIRS_QUERY = "/rules?other_range=true&sort=support&limit=40";

export default async function ThisWeekPage({ searchParams }: PageProps<"/">) {
  await connection(); // render at request time: no FastAPI call during next build
  const { customer } = parseCalls(await searchParams);
  const state = { ...parseCalls({}), customer };
  const [calls, months, profiles, rules] = await Promise.all([
    fetchApi<CallPage>(`/calls${callsQuery(state, PAGE_SIZE)}`),
    fetchApi<Month[]>("/timeline"),
    fetchApi<SegmentProfile[]>("/segments"),
    fetchApi<RulesPage>(PAIRS_QUERY),
  ]);
  const figures = monthFigures(months);

  return (
    <main className="dashboard">
      <CallDesk
        home
        initialState={state}
        initialPage={calls}
        profiles={profiles}
        summary={figures && <MonthFigures figures={figures} />}
      >
        <PairList rules={pairs(rules.rules, PAIRS)} />
        <GroupTable profiles={profiles} />
      </CallDesk>
      <SalesPanel months={months} />
    </main>
  );
}
