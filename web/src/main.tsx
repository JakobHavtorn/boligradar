import "@fontsource-variable/inter";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { LanguageRoot } from "./LanguageRoot";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("The page has no root element");

// The API is on this computer: a failed request will not succeed by itself a second later.
const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });

// It only shows a page of its own when the server does not run. The development server needs none.
if (import.meta.env.PROD && "serviceWorker" in navigator) void navigator.serviceWorker.register("/worker.js");

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <LanguageRoot>{() => <App />}</LanguageRoot>
    </QueryClientProvider>
  </StrictMode>,
);
