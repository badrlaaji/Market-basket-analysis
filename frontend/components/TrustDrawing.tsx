// No hooks and no "use client": rendered on the server.

/** A shopping bag under a magnifying glass with a check mark; decorative. */
export default function TrustDrawing() {
  return (
    <svg className="trust-drawing" viewBox="0 0 120 96" aria-hidden="true" focusable="false">
      <path className="ink" d="M34 34V26a14 14 0 0 1 28 0v8" />
      <path className="ink" d="M20 34h56l5 50H15z" />
      <circle className="spot" cx="30" cy="47" r="3.4" />
      <circle className="spot" cx="46" cy="47" r="3.4" />
      <circle className="spot" cx="38" cy="59" r="3.4" />
      <circle className="spot" cx="27" cy="71" r="3.4" />
      <circle className="spot" cx="45" cy="73" r="3.4" />
      <circle className="lens" cx="78" cy="50" r="19" />
      <path className="ink" d="M92 64l15 16" />
      <path className="check" d="M69 50.5l6.5 6.5 12-13" />
    </svg>
  );
}
