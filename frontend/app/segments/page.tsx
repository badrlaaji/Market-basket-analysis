import { connection } from "next/server";
import SegmentsView from "@/components/SegmentsView";
import { fetchApi } from "@/lib/fastapi";
import { segmentsAnswer } from "@/lib/insights";
import { parseSegment } from "@/lib/queries";
import type { CallPage, GridCell, KReport, MapPoint, SegmentProfile, Transitions } from "@/lib/types";

const MAP_POINTS = 1500; // enough to see the shapes, light enough for the browser

export default async function SegmentsPage({ searchParams }: PageProps<"/segments">) {
  await connection(); // render at request time: no FastAPI call during next build
  const [profiles, points, cells, kReport, transitions] = await Promise.all([
    fetchApi<SegmentProfile[]>("/segments"),
    fetchApi<MapPoint[]>(`/segments/map?n=${MAP_POINTS}`),
    fetchApi<GridCell[]>("/segments/grid"),
    fetchApi<KReport>("/segments/k"),
    fetchApi<Transitions>("/segments/transitions"),
  ]);
  // How many customers to call in each group (the counts only: one row asked)
  const calls = await Promise.all(
    profiles.map((p) => fetchApi<CallPage>(`/calls?segment=${p.segment}&limit=1`)),
  );
  const toCall = Object.fromEntries(
    profiles.map((p, i) => [p.segment, calls[i].counts.call]),
  );
  const requested = parseSegment((await searchParams).segment);
  const initialSegment = profiles.some((p) => p.segment === requested) ? requested : null;

  return (
    <main>
      <header className="page-head">
        <h1 className="question">Who are the customers?</h1>
        <p className="answer">{segmentsAnswer(profiles)}</p>
        <p className="lede">
          Pick a group to see what it buys and who to call in it.
        </p>
      </header>
      <SegmentsView
        profiles={profiles}
        toCall={toCall}
        points={points}
        cells={cells}
        kReport={kReport}
        transitions={transitions}
        initialSegment={initialSegment}
      />
    </main>
  );
}
