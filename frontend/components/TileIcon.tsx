// No hooks and no "use client": rendered on the server.

// 24 × 24 filled icons in two layers: "soft" is the light one behind, "cut" is carved in the front.
type Layer = { d: string; kind?: "soft" | "cut" | "line" | "soft-line" };

const ICONS = {
  phone: [
    { d: "M14.6 3.6a6.3 6.3 0 0 1 5.8 5.8M14.4 7.3a2.7 2.7 0 0 1 2.3 2.3", kind: "soft-line" },
    { d: "M6.3 3.5h2.2c.6 0 1.1.4 1.3.9l1.2 3.2c.2.6 0 1.2-.4 1.5l-1.5 1.2a11.5 11.5 0 0 0 4.6 4.6l1.2-1.5c.4-.5 1-.6 1.5-.4l3.2 1.2c.6.2.9.7.9 1.3v2.2a2.8 2.8 0 0 1-3 2.8A15.2 15.2 0 0 1 3.5 6.5a2.8 2.8 0 0 1 2.8-3z" },
  ],
  clock: [
    { d: "M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19z", kind: "soft" },
    { d: "M12 5.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13z" },
    { d: "M12 8.6V12l2.3 1.5", kind: "cut" },
  ],
  bag: [
    { d: "M8.3 9V7a3.7 3.7 0 0 1 7.4 0v2", kind: "soft-line" },
    { d: "M5.9 8h12.2c.6 0 1 .4 1.1 1l1 10.3a1.7 1.7 0 0 1-1.7 1.9h-13a1.7 1.7 0 0 1-1.7-1.9L4.8 9c.1-.6.5-1 1.1-1z" },
    { d: "M10.6 12.7l1.7-1.2v6.2", kind: "cut" },
  ],
  crown: [
    { d: "M6 18.3h12a1.2 1.2 0 0 1 0 2.4H6a1.2 1.2 0 0 1 0-2.4zM12 2.6a1.7 1.7 0 1 0 0 3.4 1.7 1.7 0 0 0 0-3.4zM3.6 6a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zM20.4 6a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3z", kind: "soft" },
    { d: "M4.3 9.2l3.9 2.7L12 6.2l3.8 5.7 3.9-2.7-1.5 7.7H5.8z" },
  ],
  sprout: [
    { d: "M11.5 13.6C5.8 13.8 3.2 10.8 3 6.6c5.3-.2 8.3 2.3 8.5 7z", kind: "soft" },
    { d: "M12.5 11.3c0-5 3.2-7.9 8.6-7.8 0 5.2-3.2 8-8.6 7.8z" },
    { d: "M12 21v-7.5c0-2 .9-3.7 2.8-5", kind: "line" },
  ],
  hourglass: [
    { d: "M6.8 4.5h10.4v2.3c0 2.2-1.4 3.7-3.5 5.2 2.1 1.5 3.5 3 3.5 5.2v2.3H6.8v-2.3c0-2.2 1.4-3.7 3.5-5.2-2.1-1.5-3.5-3-3.5-5.2z", kind: "soft" },
    { d: "M6 2.5h12a1.2 1.2 0 0 1 0 2.4H6a1.2 1.2 0 0 1 0-2.4zM6 19.1h12a1.2 1.2 0 0 1 0 2.4H6a1.2 1.2 0 0 1 0-2.4zM8.9 7.9h6.2c-.6 1.2-1.7 2.1-3.1 3-1.4-.9-2.5-1.8-3.1-3zM12 14.3c1.9 1 3 2.2 3.3 4.8H8.7c.3-2.6 1.4-3.8 3.3-4.8z" },
  ],
  moon: [
    { d: "M17.6 2.8l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8zM20 10.5l.5 1.4 1.4.5-1.4.5-.5 1.4-.5-1.4-1.4-.5 1.4-.5z", kind: "soft" },
    { d: "M10.8 3.5a7.8 7.8 0 0 0 8.9 11.7A9 9 0 1 1 10.8 3.5z" },
  ],
  repeat: [
    { d: "M20 12.5v1.3a3.4 3.4 0 0 1-3.4 3.4H4.5M7.8 13.7l-3.5 3.5 3.5 3.5", kind: "soft-line" },
    { d: "M4 11.5v-1.3a3.4 3.4 0 0 1 3.4-3.4h12.1M16.2 3.3l3.5 3.5-3.5 3.5", kind: "line" },
  ],
  calendar: [
    { d: "M5.8 4.5h12.4a2.6 2.6 0 0 1 2.6 2.6v2.7H3.2V7.1a2.6 2.6 0 0 1 2.6-2.6z", kind: "soft" },
    { d: "M3.2 10.8h17.6v7.4a2.8 2.8 0 0 1-2.8 2.8H6a2.8 2.8 0 0 1-2.8-2.8z" },
    { d: "M8.2 3v3.5M15.8 3v3.5", kind: "line" },
    { d: "M9 15.8l2.2 2.1 3.9-4", kind: "cut" },
  ],
  coin: [
    { d: "M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19z", kind: "soft" },
    { d: "M12 4.8a7.2 7.2 0 1 0 0 14.4 7.2 7.2 0 0 0 0-14.4z" },
    { d: "M14.2 9.6a2 2 0 0 0-3.8.9v5.2M9.2 15.7h5.3M9.2 12.5h3.8", kind: "cut" },
  ],
  person: [
    { d: "M12 13.5c4.7 0 7.8 2.7 8.2 6.3.1.9-.6 1.7-1.5 1.7H5.3c-.9 0-1.6-.8-1.5-1.7.4-3.6 3.5-6.3 8.2-6.3z", kind: "soft" },
    { d: "M12 2.7a4.7 4.7 0 1 0 0 9.4 4.7 4.7 0 0 0 0-9.4z" },
  ],
  box: [
    { d: "M12 2.6l8.6 4.3L12 11.2 3.4 6.9z", kind: "soft" },
    { d: "M3 8.4l8.3 4.2v8.9l-7.4-3.7a1.7 1.7 0 0 1-.9-1.5zM21 8.4l-8.3 4.2v8.9l7.4-3.7a1.7 1.7 0 0 0 .9-1.5z" },
  ],
  cart: [
    { d: "M9.5 18a1.8 1.8 0 1 0 0 3.6 1.8 1.8 0 0 0 0-3.6zM17 18a1.8 1.8 0 1 0 0 3.6 1.8 1.8 0 0 0 0-3.6z", kind: "soft" },
    { d: "M2.8 3.6h1.7c.8 0 1.4.5 1.6 1.3L6.7 8", kind: "line" },
    { d: "M5.7 6.5h14.2c.9 0 1.5.8 1.3 1.7l-1.3 6.2a2.4 2.4 0 0 1-2.4 1.9H9.4A2.4 2.4 0 0 1 7 14.4z" },
  ],
  check: [
    { d: "M12 2.3l7.7 2.9v6c0 5-3.2 8.6-7.7 10.5-4.5-1.9-7.7-5.5-7.7-10.5v-6z", kind: "soft" },
    { d: "M8 12l3 3 5.2-5.7", kind: "line" },
  ],
  cross: [
    { d: "M12 2.3l7.7 2.9v6c0 5-3.2 8.6-7.7 10.5-4.5-1.9-7.7-5.5-7.7-10.5v-6z", kind: "soft" },
    { d: "M9 9l6 6M15 9l-6 6", kind: "line" },
  ],
} satisfies Record<string, Layer[]>;

export type TileIconName = keyof typeof ICONS;

/** A white two-layer icon on a tile of its colour; decorative, the text beside it says the same. */
export default function TileIcon({ name, tone = "accent" }: { name: TileIconName; tone?: string }) {
  const layers: Layer[] = ICONS[name];
  return (
    <span className={`tile-icon tone-${tone}`} aria-hidden="true">
      <svg viewBox="0 0 24 24" focusable="false">
        {layers.map(({ d, kind }) => (
          <path key={d} className={kind} d={d} />
        ))}
      </svg>
    </span>
  );
}
