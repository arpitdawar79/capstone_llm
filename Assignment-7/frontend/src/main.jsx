import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./App.css";
import ErrorBoundary from "./components/ErrorBoundary";

function handleReset() {
  window.location.reload();
}

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <ErrorBoundary onReset={handleReset}>
      <App />
    </ErrorBoundary>
  </React.StrictMode>,
);
