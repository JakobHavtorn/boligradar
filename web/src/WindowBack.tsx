/** Whether the page runs as an installed app, in a window without the buttons of a browser. */
export function isAppWindow(): boolean {
  const safari = navigator as Navigator & { standalone?: boolean };
  return window.matchMedia("(display-mode: standalone)").matches || safari.standalone === true;
}

/** The back button of a browser, for the window of the installed app only. */
export function WindowBack() {
  if (!isAppWindow()) return null;
  return (
    <button
      className="link"
      title="Back to the page before"
      onClick={() => {
        window.history.back();
      }}
    >
      ← Back
    </button>
  );
}
