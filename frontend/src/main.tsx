import React from "react";
import ReactDOM from "react-dom/client";
import "@fontsource/anek-latin/latin-400.css";
import "@fontsource/anek-latin/latin-600.css";
import "@fontsource/anek-latin/latin-700.css";
import "@fontsource/anek-latin/latin-800.css";
import App from "./App";
import "./index.css";

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    void navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  });
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
