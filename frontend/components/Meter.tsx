// No hooks and no "use client": usable in server and client components.

/** A thin bar filled from 0 to 1; decorative, the figure is always written beside it. */
export default function Meter({ share, tone = "accent" }: { share: number; tone?: string }) {
  const filled = Math.min(1, Math.max(0, share));
  return (
    <span className={`bar tone-${tone}`} aria-hidden="true">
      <span style={{ width: `${filled * 100}%` }} />
    </span>
  );
}
