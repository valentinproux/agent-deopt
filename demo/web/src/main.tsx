import "@fontsource-variable/archivo/wdth.css";
import { StrictMode, useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { Review } from "./review/Review";
import "./styles.css";

function onHashChange(update: () => void) {
  window.addEventListener("hashchange", update);
  return () => window.removeEventListener("hashchange", update);
}

function Page() {
  const hash = useSyncExternalStore(onHashChange, () => window.location.hash);
  return hash === "#review" ? <Review /> : <App />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Page />
  </StrictMode>,
);
