import { useState } from "react";
import { CityArchitectView } from "./views/CityArchitectView";
import { CityCopilotView } from "./views/CityCopilotView";

type SurfaceMode = "architect" | "copilot" | "combined";

function resolveSurfaceMode(): SurfaceMode {
  const param = new URLSearchParams(window.location.search).get("surface");
  if (param === "copilot") return "copilot";
  if (param === "combined") return "combined";
  return "architect";
}

export function App() {
  const mode = resolveSurfaceMode();
  const [tab, setTab] = useState<"architect" | "copilot">("architect");

  if (mode === "copilot") {
    return <CityCopilotView />;
  }
  if (mode === "architect") {
    return <CityArchitectView />;
  }

  return (
    <div style={{ height: "100%", display: "grid", gridTemplateRows: "auto 1fr" }}>
      <div
        style={{
          display: "flex",
          gap: 6,
          padding: "6px 10px",
          background: "#101217",
          borderBottom: "1px solid rgba(255,255,255,0.08)",
        }}
      >
        <button
          type="button"
          className={tab === "architect" ? "active" : undefined}
          onClick={() => setTab("architect")}
        >
          @xyflow/react City Architect
        </button>
        <button
          type="button"
          className={tab === "copilot" ? "active" : undefined}
          onClick={() => setTab("copilot")}
        >
          @auroraview/agent-ui Copilot
        </button>
      </div>
      <div style={{ minHeight: 0 }}>
        {tab === "architect" ? <CityArchitectView /> : <CityCopilotView />}
      </div>
    </div>
  );
}

export default App;
