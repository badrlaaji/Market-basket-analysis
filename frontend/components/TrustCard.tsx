import Link from "next/link";
import TrustDrawing from "@/components/TrustDrawing";
import { outOf } from "@/lib/trust";

/** The way to the proof: one figure of the test, and the page that explains it. */
export default function TrustCard({ topRate }: { topRate: number }) {
  return (
    <Link href="/model" className="trust-card">
      <TrustDrawing />
      <span>
        <strong>Can I trust these numbers?</strong>
        {outOf(topRate, 10)} in 10 of the customers with the best score did order again. See the
        test.
      </span>
    </Link>
  );
}
