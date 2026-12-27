"use client"; // error boundaries must be client components (Next.js rule)

/** Shown when a page cannot load its data, usually because FastAPI is not running. */
export default function Error({ retry }: { error: unknown; retry: () => void }) {
  return (
    <main>
      <div className="page-head error-box">
        <h1>The lists cannot be shown right now</h1>
        <p className="lede">
          The app does not reach its data. Nothing you recorded is lost. Try again in a minute;
          if it lasts, ask the person who installed the app to check that the API is running.
        </p>
        <button type="button" className="button-primary" onClick={() => retry()}>
          Try again
        </button>
      </div>
    </main>
  );
}
