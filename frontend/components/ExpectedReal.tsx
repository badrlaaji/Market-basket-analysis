// No hooks and no "use client": rendered on the server.
import { outOf, scoreGroups } from "@/lib/trust";
import type { CalibrationBin } from "@/lib/types";

/** For each group: customers expected back (ring) and customers who came back (dot), of 100. */
export default function ExpectedReal({ bins }: { bins: CalibrationBin[] }) {
  return (
    <>
      <ul className="legend">
        <li>
          <span className="mark is-expected" aria-hidden="true" /> Expected by the score
        </li>
        <li>
          <span className="mark is-real" aria-hidden="true" /> Really came back
        </li>
      </ul>
      <table className="dumbbells">
        <caption className="visually-hidden">Customers who came back, of 100, by group</caption>
        <thead>
          <tr>
            <th scope="col">Group</th>
            <th scope="col">
              <span className="dumbbell-axis" aria-hidden="true">
                <span>0</span>
                <span>50</span>
                <span>100</span>
              </span>
              <span className="visually-hidden">Drawing</span>
            </th>
            <th scope="col" className="num">Expected</th>
            <th scope="col" className="num">Real</th>
          </tr>
        </thead>
        <tbody>
          {scoreGroups(bins).map((bin, i) => {
            const [from, to] = [bin.proba_mean, bin.rate].sort((a, b) => a - b);
            return (
              <tr key={i}>
                <th scope="row">{i + 1}</th>
                <td>
                  <span className="dumbbell" aria-hidden="true">
                    <span className="link" style={{ left: `${from * 100}%`, width: `${(to - from) * 100}%` }} />
                    <span className="mark is-expected" style={{ left: `${bin.proba_mean * 100}%` }} />
                    <span className="mark is-real" style={{ left: `${bin.rate * 100}%` }} />
                  </span>
                </td>
                <td className="num">{outOf(bin.proba_mean, 100)}</td>
                <td className="num strong">{outOf(bin.rate, 100)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </>
  );
}
