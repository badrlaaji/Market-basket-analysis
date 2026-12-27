import { connection } from "next/server";
import CallDesk from "@/components/CallDesk";
import { callsQuery, PAGE_SIZE, parseCalls } from "@/lib/calls";
import { fetchApi } from "@/lib/fastapi";
import type { CallPage, SegmentProfile } from "@/lib/types";

export default async function WinBackPage({ searchParams }: PageProps<"/win-back">) {
  await connection(); // render at request time: no FastAPI call during next build
  const asked = parseCalls(await searchParams);
  const profiles = await fetchApi<SegmentProfile[]>("/segments");
  // An unknown group (old link) falls back to every group
  const known = profiles.some((profile) => profile.segment === asked.segment);
  const state = known ? asked : { ...asked, segment: null };
  const page = await fetchApi<CallPage>(`/calls${callsQuery(state, PAGE_SIZE)}`);

  return (
    <main className="dashboard">
      <h1>Win back</h1>
      <CallDesk initialState={state} initialPage={page} profiles={profiles} />
    </main>
  );
}
