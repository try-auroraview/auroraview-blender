import { useCallback, useRef, useState } from "react";
import {
  AgentAvatar,
  AgentThread,
  AgentWorkspace,
  type AgentActivity,
  type AgentMessage,
  type AgentPendingTurn,
} from "@auroraview/agent-ui";
import "@auroraview/agent-ui/styles.css";
import { Bot } from "lucide-react";
import {
  useAuroraEvents,
  useAuroraView,
  type ChoreoStepPayload,
  type DirectorTurnResult,
} from "../bridge/aurora";
import { ReticleOverlay, useReticleOverlay } from "../components/ReticleOverlay";

const TARGETS = [
  {
    id: "SectorGrid",
    label: "Sector-09 Grid",
    badge: "Blender bmesh",
    detail: "6×6 Skyline & Skybridges",
    keywords: ["grid", "tower", "city"],
  },
  {
    id: "WeatherRig",
    label: "Weather & Neon",
    badge: "EEVEE AgX",
    detail: "Sun / Wetness / Emissive",
    keywords: ["weather", "amber", "rain", "neon"],
  },
  {
    id: "DirectorCam",
    label: "DirectorCam",
    badge: "Camera",
    detail: "Orbit & Street Canyon",
    keywords: ["cam", "canyon", "orbit"],
  },
];

const INITIAL_MESSAGES: AgentMessage[] = [
  {
    id: "boot-msg",
    role: "assistant",
    source: "auroraview-mcp",
    content: "NeoGrid Copilot bound via `@auroraview/agent-ui` + `auroraview-mcp` (`25` towers, `EEVEE AgX`).",
  },
];

interface DirectiveSpec {
  prompt: string;
  blueprint?: "neo_tokyo" | "twin_arcology" | "citadel_ring" | "harbor_megablock";
  weather?: "cyber_rain" | "blade_amber" | "emerald_matrix" | "crimson_alert";
  camera_shot?: "wide_skyline" | "canyon_street" | "spire_crown" | "top_blueprint";
  height_scale?: number;
  skybridge_count?: number;
  target?: string;
}

export function CityCopilotView() {
  const { client, isReady } = useAuroraView();
  const { controller: reticle, overlayProps } = useReticleOverlay("cyan");

  const [messages, setMessages] = useState<AgentMessage[]>(INITIAL_MESSAGES);
  const [selectedTarget, setSelectedTarget] = useState<string | undefined>("WeatherRig");
  const [pending, setPending] = useState<AgentPendingTurn | undefined>(undefined);
  const rootRef = useRef<HTMLDivElement | null>(null);
  const amberBtnRef = useRef<HTMLButtonElement | null>(null);
  const citadelBtnRef = useRef<HTMLButtonElement | null>(null);

  const runDirective = useCallback(
    async (spec: DirectiveSpec) => {
      const turnId = `turn-${Date.now()}`;
      const runningTool: AgentActivity = {
        id: `${turnId}-tool`,
        kind: "tool",
        name: "av_showcase__city_director_command",
        status: "running",
        input: JSON.stringify({
          target: spec.target || selectedTarget || "SectorGrid",
          blueprint: spec.blueprint,
          weather: spec.weather,
          camera_shot: spec.camera_shot,
        }),
      };
      setPending({
        key: turnId,
        input: spec.prompt,
        text: "Compiling bmesh geometry & EEVEE AgX atmosphere in Blender main thread…",
        activities: [runningTool],
      });

      try {
        const res = await client.call<DirectorTurnResult>("city.director_command", {
          ...spec,
          target: spec.target || selectedTarget || "SectorGrid",
          source: "agent_ui",
        });
        const doneActivities: AgentActivity[] = [
          {
            ...runningTool,
            status: "completed",
            output: res.summary.replace(/\*\*/g, ""),
          },
          {
            id: `${turnId}-diff`,
            kind: "diff",
            path: "neogrid_sector09.yaml",
            status: "completed",
            patch: res.diff_patch,
          },
        ];
        setMessages((prev) => [
          ...prev,
          { id: `${turnId}-u`, role: "user", content: spec.prompt },
          {
            id: `${turnId}-a`,
            role: "assistant",
            source: "auroraview-agent-ui",
            content: res.summary,
            activities: doneActivities,
          },
        ]);
        window.setTimeout(() => {
          const root = rootRef.current;
          if (!root) return;
          const diffButtons = root.querySelectorAll<HTMLButtonElement>(
            '.av-agent-diff button.av-agent-activity-summary[aria-expanded="false"]',
          );
          if (diffButtons.length > 0) {
            diffButtons[diffButtons.length - 1].click();
          }
        }, 60);
        window.setTimeout(() => {
          const root = rootRef.current;
          if (!root) return;
          for (const btn of root.querySelectorAll<HTMLButtonElement>("button")) {
            if (btn.textContent?.includes("Jump to latest")) {
              btn.click();
            }
          }
          for (const el of root.querySelectorAll<HTMLElement>(".copilot-body *")) {
            if (el.scrollHeight > el.clientHeight + 4) {
              el.scrollTop = el.scrollHeight;
            }
          }
        }, 160);
      } catch (err) {
        setMessages((prev) => [
          ...prev,
          {
            id: `${turnId}-err`,
            role: "assistant",
            content: `Directive failed: ${String(err)}`,
          },
        ]);
      } finally {
        setPending(undefined);
      }
    },
    [client, selectedTarget],
  );

  useAuroraEvents({
    "showcase.demo_action": async (payload) => {
      const step = ((payload || {}) as ChoreoStepPayload).step || "";
      if (step === "act2_agent_blade_amber") {
        reticle.pulseElement(
          amberBtnRef.current,
          "@auroraview/agent-ui -> @WeatherRig 2049 Blade Amber Canyon",
        );
        await runDirective({
          prompt: "@WeatherRig Shift to 2049 Blade Amber dusk & drop camera into Street Canyon.",
          weather: "blade_amber",
          camera_shot: "canyon_street",
          skybridge_count: 6,
          target: "WeatherRig",
        });
      }
    },
  });

  const handleUserSend = useCallback(
    async (text: string) => {
      const lower = text.toLowerCase();
      const spec: DirectiveSpec = {
        prompt: text,
        target: selectedTarget || "SectorGrid",
      };
      if (lower.includes("amber") || lower.includes("2049")) spec.weather = "blade_amber";
      else if (lower.includes("emerald") || lower.includes("green")) spec.weather = "emerald_matrix";
      else if (lower.includes("red") || lower.includes("alert")) spec.weather = "crimson_alert";
      else if (lower.includes("rain") || lower.includes("cyber")) spec.weather = "cyber_rain";

      if (lower.includes("canyon") || lower.includes("street")) spec.camera_shot = "canyon_street";
      else if (lower.includes("crown") || lower.includes("spire")) spec.camera_shot = "spire_crown";
      else if (lower.includes("top")) spec.camera_shot = "top_blueprint";

      if (lower.includes("citadel")) spec.blueprint = "citadel_ring";
      else if (lower.includes("twin")) spec.blueprint = "twin_arcology";

      await runDirective(spec);
    },
    [runDirective, selectedTarget],
  );

  const controls = (
    <div className="copilot-controls">
      <button
        ref={amberBtnRef}
        type="button"
        onClick={(e) => {
          reticle.pulseElement(e.currentTarget, "Copilot Playbook -> 2049 Amber Canyon");
          void runDirective({
            prompt: "@WeatherRig Switch to 2049 Blade Amber + Street Canyon dolly",
            weather: "blade_amber",
            camera_shot: "canyon_street",
            skybridge_count: 6,
            target: "WeatherRig",
          });
        }}
      >
        2049 Amber Canyon
      </button>
      <button
        ref={citadelBtnRef}
        type="button"
        onClick={(e) => {
          reticle.pulseElement(e.currentTarget, "Copilot Playbook -> Crimson Ring");
          void runDirective({
            prompt: "@SectorGrid Deploy Crimson Sector Alert + Spire Crown",
            blueprint: "citadel_ring",
            weather: "crimson_alert",
            camera_shot: "spire_crown",
            skybridge_count: 7,
            target: "SectorGrid",
          });
        }}
      >
        Crimson Citadel
      </button>
    </div>
  );

  return (
    <div ref={rootRef} className="app-shell">
      <header className="studio-header">
        <div className="title-group">
          <span className="badge">
            <Bot size={11} />
            @auroraview/agent-ui · DCC Preset
          </span>
          <span>NeoGrid AI Director Copilot</span>
        </div>
        <span className="badge live">{isReady ? "MCP BOUND" : "CONNECTING"}</span>
      </header>

      <div className="copilot-body">
        <AgentWorkspace preset="dcc" layoutKey="neogrid.copilot">
          <AgentThread
            messages={messages}
            pending={pending}
            enabled={isReady}
            onSend={handleUserSend}
            controls={controls}
            assistantIdentity={
              <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <AgentAvatar avatar="NG" /> NeoGrid Copilot
              </span>
            }
            targets={{
              items: TARGETS,
              selectedId: selectedTarget,
              onSelect: setSelectedTarget,
            }}
            labels={{
              placeholder: "Direct Sector-09 or use @target (e.g. 2049 amber street canyon)…",
            }}
          />
        </AgentWorkspace>
      </div>

      <ReticleOverlay {...overlayProps} />
    </div>
  );
}
