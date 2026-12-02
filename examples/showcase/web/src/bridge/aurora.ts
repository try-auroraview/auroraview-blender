import { getEnvironment, type AuroraViewClient } from "@auroraview/sdk";
export {
  useAuroraView,
  useAuroraEvent,
  useAuroraEvents,
  useAuroraCall,
} from "@auroraview/sdk/react";

export type ZoneKind = "avenue" | "midrise" | "megatower" | "spire" | "reactor";
export type BlueprintKey = "neo_tokyo" | "twin_arcology" | "citadel_ring" | "harbor_megablock";
export type WeatherKey = "cyber_rain" | "blade_amber" | "emerald_matrix" | "crimson_alert";
export type CameraShotKey = "wide_skyline" | "canyon_street" | "spire_crown" | "top_blueprint";

export interface CityCell {
  row: number;
  col: number;
  zone: ZoneKind;
  floors: number;
  accent: number;
}

export interface CityMetrics {
  buildings: number;
  skybridges: number;
  peak_floors: number;
  mesh_polys: number;
}

export interface ActivityEntry {
  rev: number;
  source: string;
  action: string;
  detail: string;
}

export interface CityState {
  scene: string;
  blender: string;
  engine: string;
  frame: number;
  playing: boolean;
  revision: number;
  blueprint: BlueprintKey;
  blueprint_name: string;
  weather: WeatherKey;
  weather_name: string;
  camera_shot: CameraShotKey;
  camera_shot_name: string;
  height_scale: number;
  density: number;
  skybridge_count: number;
  neon_boost: number;
  street_wetness: number;
  neon_primary: [number, number, number];
  neon_secondary: [number, number, number];
  grid: CityCell[][];
  metrics: CityMetrics;
  render_previews: number;
  graph_edits: number;
  agent_turns: number;
  floating_core_verified: boolean;
  activity: ActivityEntry[];
}

export interface DirectorTurnResult {
  summary: string;
  diff_patch: string;
  state: CityState;
}

export interface RenderPreviewPayload {
  data_url: string;
  width: number;
  height: number;
  frame: number;
  bytes: number;
  blueprint: string;
  weather: string;
}

export interface ChoreoStepPayload {
  step: string;
  source?: string;
}

export const BLUEPRINT_OPTIONS: { id: BlueprintKey; label: string }[] = [
  { id: "neo_tokyo", label: "Neo-Tokyo" },
  { id: "twin_arcology", label: "Twin Arcology" },
  { id: "citadel_ring", label: "Citadel Ring" },
  { id: "harbor_megablock", label: "Harbor Block" },
];

export const WEATHER_OPTIONS: { id: WeatherKey; label: string; color: string }[] = [
  { id: "cyber_rain", label: "Cyber Rain", color: "#38BDF8" },
  { id: "blade_amber", label: "2049 Amber", color: "#F59E0B" },
  { id: "emerald_matrix", label: "Bio Matrix", color: "#10B981" },
  { id: "crimson_alert", label: "Red Alert", color: "#F43F5E" },
];

export const CAMERA_OPTIONS: { id: CameraShotKey; label: string }[] = [
  { id: "wide_skyline", label: "Wide Orbit" },
  { id: "canyon_street", label: "Street Canyon" },
  { id: "spire_crown", label: "Spire Crown" },
  { id: "top_blueprint", label: "Top Grid" },
];

export function getAuroraRuntimeEnv() {
  return getEnvironment();
}

export function installTauriCompat(client: AuroraViewClient) {
  const invoke = <T = unknown>(cmd: string, args: Record<string, unknown> = {}) =>
    client.call<T>(cmd, args);
  const listen = <T = unknown>(
    event: string,
    handler: (ev: { event: string; payload: T }) => void,
  ) => client.on<T>(event, (payload) => handler({ event, payload }));

  (window as unknown as Record<string, unknown>).__TAURI_INTERNALS__ = { invoke };
  (window as unknown as Record<string, unknown>).__TAURI__ = { core: { invoke }, event: { listen } };
  return { core: { invoke }, event: { listen } };
}
