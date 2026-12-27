// No hooks and no "use client": rendered on the server.
import { outOf } from "@/lib/trust";

/** 100 customers as dots, the ones who ordered again in colour. */
export default function HundredDots({
  rate,
  title,
  text,
  strong = false,
}: {
  rate: number;
  title: string;
  text: string;
  strong?: boolean; // the score of the app, against the simple rule
}) {
  const came = outOf(rate, 100);
  return (
    <figure className={strong ? "hundred is-strong" : "hundred"}>
      <div aria-hidden="true">
        {Array.from({ length: 100 }, (_, i) => (
          <i key={i} className={i < came ? "is-on" : undefined} />
        ))}
      </div>
      <figcaption>
        <strong>{came}</strong> <span>of 100</span>
        <b>{title}</b>
        <span className="note">{text}</span>
      </figcaption>
    </figure>
  );
}
