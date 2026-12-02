# AuroraView × Blender × DCC-MCP NeoGrid City Showcase

This showcase mounts a **real `@auroraview/sdk` + `@xyflow/react` + `@auroraview/agent-ui` + React 19 + TypeScript + Vite Web Build (`web/`)** directly inside **two docked Blender `IMAGE_EDITOR` panels** alongside an AgX EEVEE **NeoGrid Sector-09 procedural cyberpunk city**, sharing the exact same 13-tool main-thread contract (`av_showcase__*`) with `dcc-mcp-blender`.

## What Makes AuroraView Different

1. **Procedural Blueprint Graph + 6×6 Parcel Matrix (`?surface=architect`, Top-Left Dock)**
   - Built with **`@xyflow/react`** (draggable custom nodes, animated data edges, live sliders inside nodes) + interactive **6×6 District Parcel Painter** + **EEVEE AgX Aerial Render Lightbox** (`render.preview_still`).
   - Rebuilds multi-tiered cyberpunk towers, neon window bands, elevated skybridges, mirror-wet streets, rotating crown rings, and transit light streaks in a single main-thread `bmesh` pass.
2. **Embedded `@auroraview/agent-ui` Director Copilot (`?surface=copilot`, Bottom-Left Dock)**
   - Built with AuroraView's first-party **`@auroraview/agent-ui`** (`AgentWorkspace preset="dcc"`, `AgentThread`, `AgentAvatar`, `@` Blender scene target chips, live `AgentToolCard`, and unified YAML `AgentDiffPreview`).
3. **Ecosystem Dependencies & Zero-Lock MCP Tooling**
   - Uses `@auroraview/sdk` & `@auroraview/sdk/react`, declares `auroraview>=0.5.13,<0.6` in `pyproject.toml`, and supports `--dev-url` Vite HMR or `--also-open-floating-core` (`https://auroraview.localhost/index.html?surface=combined`).

## Build & Run Locally (Windows Blender 5.1+, Python 3.12+)

```powershell
# Build web/ into an out-of-repo scratch directory:
npm --prefix examples/showcase/web install --no-audit --no-fund
npm --prefix examples/showcase/web run build -- --outDir "$env:TEMP\av-neogrid-dist"

.\examples\showcase\launch_showcase.ps1 `
  -RendererBundle "<path-to-extracted-bundle>" `
  -OffscreenClient "<path-to-auroraview_offscreen-wheel-or-python-dir>" `
  -McpClient "<path-to-auroraview-mcp-python-dir>" `
  -ExtraSitePackages "<path-to-jsonschema-site-packages>" `
  -WebDist "$env:TEMP\av-neogrid-dist" `
  -OutputDir "$env:TEMP\av-neogrid-out"
```

Create `<evidence>.stop` (default: `$env:TEMP\av-neogrid-out\evidence.stop`) to trigger bounded main-thread teardown and clean exit.
