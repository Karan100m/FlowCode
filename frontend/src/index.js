import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "@/index.css";
import App from "@/App";

// Suppress the benign "ResizeObserver loop completed with undelivered notifications"
// error that CRA's dev overlay surfaces as a fatal error.  Two-part defense:
//   1. Wrap window.ResizeObserver so callbacks run inside requestAnimationFrame,
//      breaking the synchronous notification loop that triggers the warning.
//   2. Suppress any remaining 'error' / 'unhandledrejection' events whose message
//      matches the pattern, before react-error-overlay can intercept them.
const RESIZE_OBSERVER_RE = /ResizeObserver loop (completed with undelivered notifications|limit exceeded)/;
if (typeof window !== "undefined" && window.ResizeObserver) {
  const NativeRO = window.ResizeObserver;
  class SafeResizeObserver extends NativeRO {
    constructor(cb) {
      super((entries, observer) => {
        // Defer to the next frame so React's render commit + the observer
        // callback don't both run inside the same synchronous loop.
        window.requestAnimationFrame(() => {
          try { cb(entries, observer); } catch (_) { /* swallow */ }
        });
      });
    }
  }
  window.ResizeObserver = SafeResizeObserver;
}
const _suppress = (e) => {
  const msg = e && (e.message || (e.reason && (e.reason.message || String(e.reason))));
  if (msg && RESIZE_OBSERVER_RE.test(msg)) {
    e.stopImmediatePropagation();
    e.preventDefault();
    return true;
  }
  return false;
};
window.addEventListener("error", _suppress, true);
window.addEventListener("unhandledrejection", _suppress, true);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      refetchOnWindowFocus: false,
    },
  },
});

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </React.StrictMode>,
);
