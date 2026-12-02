# Changelog

## 0.1.0b1 — preview release candidate

- Mount interactive HTML editors inside native Blender `IMAGE_EDITOR` regions via
  `open_editor` and `auroraview-offscreen` (#5).
- Support public borrowed `BackendSession` and `auroraview-dcc-mcp` `ToolSet`
  contracts without private DCC-MCP imports (#6).
- Verify Blender scene rotation (all Euler orders, quaternion, axis-angle) and
  selection readback/atomicity in `BlenderSceneAdapter` (#8).
- Add modal-to-renderer input contract tests (`Ctrl+A`, committed Unicode, focus
  isolation, delivery error surfacing) and `docs/input-acceptance.md` (#7).
- Align `pyproject.toml`, `blender_manifest.toml`, and `bl_info` metadata,
  update Core compatibility (`auroraview>=0.5.13`) and standalone
  `auroraview-offscreen` documentation, and add automated extension release
  packaging (`.github/workflows/release.yml`).

## Native tool development

- Add Blender-native selection/transform panels and public consumer panel registration.
- Build and verify a reproducible Blender 4.2+ extension ZIP without Core dependencies.
- Expire old dispatchers across file loads and discard callbacks even if timer removal fails.
- Retain registration resources when unregister fails so cleanup can retry.
- Require Core host event dispatch and route notifications through the same
  generation-bound main-thread queue as RPC; refuse synchronous closing vetoes.

## 0.1.0.dev0 — experimental source candidate

- Blender main-thread timer queue and bounded host dispatch
- Sidebar launcher, add-on registration, file-load/reload cleanup and session ownership
- Explicit Core contract checks and fail-closed unsupported platform paths
- Source/package CI and a real Blender addon-host probe
