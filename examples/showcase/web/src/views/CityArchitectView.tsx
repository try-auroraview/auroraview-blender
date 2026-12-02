import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  Handle,
  Position,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/style.css";
import gsap from "gsap";
import { Building2, Camera, Layers, Sparkles, X } from "lucide-react";
import {
  BLUEPRINT_OPTIONS,
  CAMERA_OPTIONS,
  WEATHER_OPTIONS,
  installTauriCompat,
  useAuroraEvents,
  useAuroraView,
  type BlueprintKey,
  type CameraShotKey,
  type ChoreoStepPayload,
  type CityState,
  type RenderPreviewPayload,
  type WeatherKey,
} from "../bridge/aurora";
import { ReticleOverlay, useReticleOverlay } from "../components/ReticleOverlay";

interface FlowActions {
  state: CityState;
  onBlueprint: (bp: BlueprintKey, el: HTMLElement | null) => void;
  onWeather: (w: WeatherKey, el: HTMLElement | null) => void;
  onGraphParam: (patch: Record<string, number>) => void;
  onRenderPreview: (el: HTMLElement | null) => void;
  registerBtn: (key: string, el: HTMLButtonElement | null) => void;
}

type CityFlowNode = Node<Record<string, never>, "seed" | "extrude" | "atmosphere" | "render">;

const FlowActionsContext = createContext<FlowActions | null>(null);

function useFlowActions(): FlowActions {
  const ctx = useContext(FlowActionsContext);
  if (!ctx) throw new Error("FlowActionsContext missing");
  return ctx;
}

function BlueprintSeedNode() {
  const { state, onBlueprint, registerBtn } = useFlowActions();
  return (
    <div className="rf-node">
      <div className="rf-head">
        <span>01 · District Seed</span>
        <span className="mono" style={{ color: "var(--cyan)" }}>
          6×6 GRID
        </span>
      </div>
      <div className="rf-grid-2 nodrag">
        {BLUEPRINT_OPTIONS.map((bp) => (
          <button
            key={bp.id}
            ref={(el) => registerBtn(`bp-${bp.id}`, el)}
            type="button"
            className={state.blueprint === bp.id ? "active" : undefined}
            onClick={(e) => onBlueprint(bp.id, e.currentTarget)}
          >
            {bp.label}
          </button>
        ))}
      </div>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}

function ExtrudeMassingNode() {
  const { state, onGraphParam } = useFlowActions();
  return (
    <div className="rf-node">
      <Handle type="target" position={Position.Left} />
      <div className="rf-head">
        <span>02 · bmesh Extrude</span>
        <span className="mono" style={{ color: "var(--amber-hi)" }}>
          {state.metrics.buildings} TOWERS
        </span>
      </div>
      <div className="rf-slider-row nodrag">
        <span>Height</span>
        <input
          type="range"
          min={0.6}
          max={2.0}
          step={0.05}
          value={state.height_scale}
          onChange={(e) => onGraphParam({ height_scale: Number(e.target.value) })}
        />
        <span className="mono">{state.height_scale.toFixed(1)}×</span>
      </div>
      <div className="rf-slider-row nodrag">
        <span>Bridges</span>
        <input
          type="range"
          min={0}
          max={8}
          step={1}
          value={state.skybridge_count}
          onChange={(e) => onGraphParam({ skybridge_count: Number(e.target.value) })}
        />
        <span className="mono">{state.skybridge_count}</span>
      </div>
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}

function AtmosphereRigNode() {
  const { state, onWeather, registerBtn } = useFlowActions();
  return (
    <div className="rf-node amber">
      <Handle type="target" position={Position.Top} />
      <div className="rf-head">
        <span>03 · Neon &amp; Weather</span>
        <span className="mono" style={{ color: "var(--amber-hi)" }}>
          WET {Math.round(state.street_wetness * 100)}%
        </span>
      </div>
      <div className="rf-grid-2 nodrag">
        {WEATHER_OPTIONS.map((w) => (
          <button
            key={w.id}
            ref={(el) => registerBtn(`w-${w.id}`, el)}
            type="button"
            className={state.weather === w.id ? "active" : undefined}
            onClick={(e) => onWeather(w.id, e.currentTarget)}
          >
            <span
              style={{
                width: 7,
                height: 7,
                borderRadius: "50%",
                background: w.color,
                display: "inline-block",
              }}
            />
            {w.label}
          </button>
        ))}
      </div>
      <Handle type="source" position={Position.Left} />
    </div>
  );
}

function BlenderCityOutNode() {
  const { state, onRenderPreview, registerBtn } = useFlowActions();
  return (
    <div className="rf-node emerald">
      <Handle type="target" position={Position.Right} />
      <div className="rf-head">
        <span>04 · Blender AgX Host</span>
        <span className="mono" style={{ color: "var(--emerald)" }}>
          {state.metrics.mesh_polys} POLYS
        </span>
      </div>
      <button
        ref={(el) => registerBtn("btn-render-agx", el)}
        type="button"
        className="amber-btn nodrag"
        onClick={(e) => onRenderPreview(e.currentTarget)}
      >
        <Camera size={12} />
        Render Aerial AgX
      </button>
    </div>
  );
}

const NODE_TYPES = {
  seed: BlueprintSeedNode,
  extrude: ExtrudeMassingNode,
  atmosphere: AtmosphereRigNode,
  render: BlenderCityOutNode,
};

const STATIC_EDGES: Edge[] = [
  {
    id: "e-seed-extrude",
    source: "seed",
    target: "extrude",
    animated: true,
    style: { stroke: "#38BDF8", strokeWidth: 2 },
  },
  {
    id: "e-extrude-atmo",
    source: "extrude",
    target: "atmosphere",
    animated: true,
    style: { stroke: "#F59E0B", strokeWidth: 2 },
  },
  {
    id: "e-atmo-render",
    source: "atmosphere",
    target: "render",
    animated: true,
    style: { stroke: "#10B981", strokeWidth: 2 },
  },
];

const DEFAULT_CITY: CityState = {
  scene: "Scene",
  blender: "5.1.1",
  engine: "BLENDER_EEVEE",
  frame: 1,
  playing: false,
  revision: 0,
  blueprint: "neo_tokyo",
  blueprint_name: "Neo-Tokyo Core",
  weather: "cyber_rain",
  weather_name: "Cyber Rain",
  camera_shot: "wide_skyline",
  camera_shot_name: "Wide Orbit",
  height_scale: 1.0,
  density: 1.0,
  skybridge_count: 4,
  neon_boost: 11.0,
  street_wetness: 0.93,
  neon_primary: [0, 0.92, 1],
  neon_secondary: [1, 0.16, 0.56],
  grid: Array.from({ length: 6 }, (_, r) =>
    Array.from({ length: 6 }, (__, c) => ({
      row: r,
      col: c,
      zone: c === 2 || r === 3 ? "avenue" : "midrise",
      floors: c === 2 || r === 3 ? 0 : 28,
      accent: 0,
    })),
  ),
  metrics: { buildings: 25, skybridges: 4, peak_floors: 78, mesh_polys: 1200 },
  render_previews: 0,
  graph_edits: 0,
  agent_turns: 0,
  floating_core_verified: false,
  activity: [],
};

const INITIAL_NODES: CityFlowNode[] = [
  { id: "seed", type: "seed", position: { x: 14, y: 16 }, data: {} },
  { id: "extrude", type: "extrude", position: { x: 266, y: 16 }, data: {} },
  { id: "atmosphere", type: "atmosphere", position: { x: 266, y: 150 }, data: {} },
  { id: "render", type: "render", position: { x: 14, y: 166 }, data: {} },
];

export function CityArchitectView() {
  const { client, isReady } = useAuroraView();
  const tauri = useMemo(() => installTauriCompat(client), [client]);
  const { controller: reticle, overlayProps } = useReticleOverlay("amber");

  const [city, setCity] = useState<CityState>(DEFAULT_CITY);
  const [lightbox, setLightbox] = useState<RenderPreviewPayload | null>(null);
  const lightboxRef = useRef<HTMLDivElement | null>(null);
  const btnMapRef = useRef<Record<string, HTMLButtonElement | null>>({});

  const registerBtn = useCallback((key: string, el: HTMLButtonElement | null) => {
    btnMapRef.current[key] = el;
  }, []);

  const hydrate = useCallback((next: CityState | null | undefined) => {
    if (next && typeof next === "object") setCity(next);
  }, []);

  const openLightbox = useCallback((payload: RenderPreviewPayload | null | undefined) => {
    if (!payload?.data_url) return;
    setLightbox(payload);
    window.requestAnimationFrame(() => {
      if (lightboxRef.current) {
        gsap.fromTo(
          lightboxRef.current,
          { opacity: 0, scale: 0.94 },
          { opacity: 1, scale: 1, duration: 0.34, ease: "power2.out" },
        );
      }
    });
  }, []);

  const onBlueprint = useCallback(
    async (bp: BlueprintKey, el: HTMLElement | null) => {
      reticle.pulseElement(el, `@xyflow/react · Build ${bp}`);
      const next = await client.call<CityState>("city.apply_blueprint", {
        blueprint: bp,
        source: "web_graph",
      });
      hydrate(next);
    },
    [client, hydrate, reticle],
  );

  const onWeather = useCallback(
    async (w: WeatherKey, el: HTMLElement | null) => {
      reticle.pulseElement(el, `@xyflow/react · Weather ${w}`);
      const next = await client.call<CityState>("city.set_weather", {
        weather: w,
        source: "web_graph",
      });
      hydrate(next);
    },
    [client, hydrate, reticle],
  );

  const onGraphParam = useCallback(
    async (patch: Record<string, number>) => {
      const next = await client.call<CityState>("city.update_graph", {
        ...patch,
        source: "web_graph",
      });
      hydrate(next);
    },
    [client, hydrate],
  );

  const onRenderPreview = useCallback(
    async (el: HTMLElement | null) => {
      reticle.pulseElement(el, "EEVEE AgX Aerial Render -> Web Lightbox");
      const res = await tauri.core.invoke<RenderPreviewPayload>("render.preview_still", {
        width: 800,
        height: 450,
        source: "web_ui",
      });
      openLightbox(res);
    },
    [openLightbox, reticle, tauri],
  );

  useAuroraEvents({
    "showcase.scene_changed": (p) => hydrate(p as CityState),
    "showcase.render_ready": (p) => openLightbox(p as RenderPreviewPayload),
    "showcase.demo_action": async (payload) => {
      const step = ((payload || {}) as ChoreoStepPayload).step || "";
      if (step === "act1_twin_arcology") {
        reticle.pulseElement(
          btnMapRef.current["bp-twin_arcology"] || null,
          "@xyflow/react -> Twin Arcology + 92F Spire Sculpt",
        );
        const s1 = await client.call<CityState>("city.apply_blueprint", {
          blueprint: "twin_arcology",
          height_scale: 1.25,
          source: "web_graph",
        });
        hydrate(s1);
        const s2 = await client.call<CityState>("city.sculpt_cell", {
          row: 1,
          col: 2,
          zone: "spire",
          floors: 92,
          source: "web_painter",
        });
        hydrate(s2);
      } else if (step === "act3_citadel_emerald") {
        reticle.pulseElement(
          btnMapRef.current["w-emerald_matrix"] || null,
          "@xyflow/react -> Bio-Emerald Citadel + 1.45× Surge",
        );
        const s1 = await client.call<CityState>("city.apply_blueprint", {
          blueprint: "citadel_ring",
          height_scale: 1.45,
          source: "web_graph",
        });
        hydrate(s1);
        const s2 = await client.call<CityState>("city.set_weather", {
          weather: "emerald_matrix",
          source: "web_graph",
        });
        hydrate(s2);
        const s3 = await client.call<CityState>("city.camera_shot", {
          shot: "wide_skyline",
          source: "web_ui",
        });
        hydrate(s3);
      } else if (step === "act4_render_reveal") {
        await onRenderPreview(btnMapRef.current["btn-render-agx"] || null);
      } else if (step === "render_close") {
        setLightbox(null);
      }
    },
  });

  useEffect(() => {
    if (!isReady) return;
    let cancelled = false;
    client.call<CityState>("scene.state", {}).then((s) => {
      if (!cancelled) hydrate(s);
    });
    return () => {
      cancelled = true;
    };
  }, [client, hydrate, isReady]);

  const actions = useMemo<FlowActions>(
    () => ({ state: city, onBlueprint, onWeather, onGraphParam, onRenderPreview, registerBtn }),
    [city, onBlueprint, onGraphParam, onRenderPreview, onWeather, registerBtn],
  );

  const presetShort =
    city.blueprint === "neo_tokyo"
      ? "NeoTokyo"
      : city.blueprint === "twin_arcology"
        ? "TwinArc"
        : city.blueprint === "citadel_ring"
          ? "Citadel"
          : "Harbor";

  return (
    <div className="app-shell">
      <header className="studio-header">
        <div className="title-group">
          <span className="badge">
            <Building2 size={11} />
            @xyflow/react · @auroraview/sdk
          </span>
          <span>NeoGrid City Architect</span>
        </div>
        <div className="telemetry mono">
          <span>
            TOWERS <b>{city.metrics.buildings}</b>
          </span>
          <span>
            PEAK <b>{city.metrics.peak_floors}F</b>
          </span>
          <span>
            BRIDGES <b>{city.metrics.skybridges}</b>
          </span>
          <span>
            REV <b>{city.revision}</b>
          </span>
          <span className="badge live">{isReady ? "LIVE" : "SYNC"}</span>
        </div>
      </header>

      <div className="architect-split">
        <section className="card">
          <div className="card-head">
            <span>Procedural Node Pipeline</span>
            <span className="mono" style={{ color: "var(--cyan)" }}>
              DRAG &amp; SCULPT LIVE
            </span>
          </div>
          <div className="flow-stage">
            <FlowActionsContext.Provider value={actions}>
              <ReactFlow
                defaultNodes={INITIAL_NODES}
                defaultEdges={STATIC_EDGES}
                nodeTypes={NODE_TYPES}
                fitView
                fitViewOptions={{ padding: 0.14 }}
                proOptions={{ hideAttribution: true }}
                nodesConnectable={false}
              >
                <Background gap={18} size={1} color="rgba(56, 189, 248, 0.14)" />
              </ReactFlow>
            </FlowActionsContext.Provider>
          </div>
        </section>

        <section className="card">
          <div className="card-head">
            <span>
              <Layers size={10} style={{ verticalAlign: "middle", marginRight: 4 }} />
              6×6 District Parcel Matrix
            </span>
            <span className="mono" style={{ color: "var(--amber-hi)" }}>
              CLICK TO SCULPT
            </span>
          </div>
          <div className="matrix-grid">
            {city.grid.flat().map((cell) => (
              <button
                key={`${cell.row}-${cell.col}`}
                type="button"
                className={`parcel-btn mono zone-${cell.zone}`}
                onClick={async (e) => {
                  reticle.pulseElement(
                    e.currentTarget,
                    `Sculpt Parcel [${cell.row},${cell.col}]`,
                  );
                  const next = await client.call<CityState>("city.sculpt_cell", {
                    row: cell.row,
                    col: cell.col,
                    source: "web_painter",
                  });
                  hydrate(next);
                }}
              >
                <strong>{cell.floors > 0 ? `${cell.floors}F` : "AVE"}</strong>
                <span className="parcel-sub">{cell.zone.slice(0, 4)}</span>
              </button>
            ))}
          </div>

          <div className="cam-row">
            {CAMERA_OPTIONS.map((cam) => (
              <button
                key={cam.id}
                type="button"
                className={city.camera_shot === cam.id ? "active" : undefined}
                onClick={async (e) => {
                  reticle.pulseElement(e.currentTarget, `Camera -> ${cam.label}`);
                  const next = await client.call<CityState>("city.camera_shot", {
                    shot: cam.id,
                    source: "web_ui",
                  });
                  hydrate(next);
                }}
              >
                {cam.label}
              </button>
            ))}
          </div>

          <div className="metrics-strip mono">
            <div>
              PRESET<strong>{presetShort}</strong>
            </div>
            <div>
              WEATHER<strong>{city.weather_name.split(" ")[0]}</strong>
            </div>
            <div>
              EDITS<strong>{city.graph_edits}</strong>
            </div>
            <div>
              AGENT<strong>{city.agent_turns}</strong>
            </div>
          </div>
        </section>
      </div>

      {lightbox && (
        <div ref={lightboxRef} className="render-lightbox">
          <div className="card-head">
            <span style={{ color: "var(--cyan)" }}>
              <Sparkles size={11} style={{ verticalAlign: "middle", marginRight: 5 }} />
              EEVEE AGX AERIAL CITY CAPTURE · {lightbox.blueprint}
            </span>
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <span className="mono" style={{ color: "var(--amber-hi)" }}>
                {lightbox.width}×{lightbox.height} · f{lightbox.frame} · {lightbox.weather}
              </span>
              <button
                type="button"
                style={{ padding: "2px 8px" }}
                onClick={() => setLightbox(null)}
              >
                <X size={12} />
                Close
              </button>
            </div>
          </div>
          <div className="render-img-wrap">
            <img src={lightbox.data_url} alt="NeoGrid EEVEE Render" />
          </div>
          <div className="mono" style={{ fontSize: 10, color: "var(--secondary)" }}>
            Streamed directly from Blender main-thread EEVEE AgX via @auroraview/sdk Tauri invoke()
            shim.
          </div>
        </div>
      )}

      <ReticleOverlay {...overlayProps} />
    </div>
  );
}
