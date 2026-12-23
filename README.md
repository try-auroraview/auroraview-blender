# AuroraView Blender

[try-auroraview](https://github.com/try-auroraview) · [Website](https://try-auroraview.github.io/) · [Host Matrix](https://try-auroraview.github.io/ecosystem/#host-blender) · [Core Repo](https://github.com/try-auroraview/auroraview) · [Offscreen Renderer](https://github.com/try-auroraview/auroraview-offscreen) · [llms.txt](https://try-auroraview.github.io/llms.txt)

Blender host adapter for [AuroraView](https://github.com/try-auroraview/auroraview).
It provides Blender-native sidebar panels (`Blender 4.2+`, zero external
dependencies) and an optional interactive HTML editor (`open_editor`) docked
inside an actual Blender `IMAGE_EDITOR` area.

Blender owns areas, GPU textures, input, registration and one main-thread timer.
The standalone pure-Python [`auroraview-offscreen`](https://github.com/try-auroraview/auroraview-offscreen)
package owns process transport and the hidden Chromium renderer, reusing
AuroraView's existing SDK bridge without a second backend server, event loop or
implicit dependency download.

## Add-on owned editors

Use `DockSession` from `auroraview_blender.docking` with your existing
`BlenderSession.scheduler` to own a packaged editor. Register the class
returned by `editor_input_class("my_tool", lambda: dock, bpy=bpy)` once.
Pass `bpy.ops.my_tool.surface_input` as the session's `input_operator`.
This keeps modal input bound to your manager even when other add-ons use
AuroraView. Stop the session before unregistering the class.

Call `packaged_renderer(context)` to check the selected portable runtime
before requesting a split, then pass its result as `renderer_factory` when
constructing `DockSession`. Packaged editors require
`auroraview-offscreen` with the verified package contract
(`RendererProcess.create(..., package=...)` and `helper/package.cjs`);
`v0.1.0` from the release lock predates it, so a newer runtime is needed.
Then use `dock.open(context, package=descriptor, backend=backend)` with
an explicit public backend (the caller retains ownership of it).
Each packaged editor needs its own session and cannot share the backend
with URL or HTML surfaces. Stale surface generations are discarded
before any backend method is invoked.

## Showcase

Real-machine recording in **Blender 5.1.1** (Windows x64) running
[`examples/showcase`](examples/showcase/README.md): a docked React 19 + TypeScript
+ Vite Web build (`@auroraview/sdk`, `@auroraview/agent-ui`, `@xyflow/react`,
`gsap`) driving procedural **NeoGrid City** presets, interactive WebView clicks,
and live Cycles/EEVEE viewport/render updates via `auroraview-blender` and
`auroraview-mcp`.

[![AuroraView Blender NeoGrid City Showcase](https://img.youtube.com/vi/xDfcqLv7XyI/maxresdefault.jpg)](https://www.youtube.com/watch?v=xDfcqLv7XyI)

- **Watch on YouTube**: <https://youtu.be/xDfcqLv7XyI>

## Support matrix

| Route | OS | Blender | Python | External requirement | Status |
| --- | --- | --- | --- | --- | --- |
| **Native Sidebar (`register_panel`)** | Win / macOS / Linux | 4.2+ | 3.11+ | None | Host-verified (4.2.3 / 4.3.2) |
| **Native Web Editor (`open_editor`)** | Windows x64 | 5.1+ (Py 3.12+) | 3.12+ | `auroraview-offscreen` wheel + Portable Bundle | Experimental preview (click/readback verified; keyboard/IME/clipboard/DnD pending) |
| **Floating WebView (`BlenderSession`)** | Windows x64 | 4.2+ | 3.11+ | `auroraview>=0.5.13` | Experimental (headless/unit verified; live GUI unverified) |

## For Blender users (Extension install)

1. Download an extension ZIP from
   [`auroraview-blender` Releases](https://github.com/try-auroraview/auroraview-blender/releases):
   - `auroraview_blender-0.1.0.zip`: pure native sidebar panels only (all platforms, Blender 4.2+).
   - `auroraview_blender-0.1.0-with-offscreen.zip`: includes the pure-Python `auroraview-offscreen` client wheel for Native Web Editor (Windows Python 3.12+).
2. For Native Web Editor, also download and extract the verified portable renderer bundle from
   [`auroraview-offscreen` Releases](https://github.com/try-auroraview/auroraview-offscreen/releases).
3. In Blender: **Preferences > Get Extensions > Install from Disk**, enable **AuroraView Blender**, and select the extracted **Renderer bundle** folder in add-on preferences.
4. Open **View3D > Sidebar > AuroraView** and press **Open Web Editor** (or **Close Web Editors** to release the owned surfaces and renderer).

For local development builds from source:

```powershell
python tools/build_extension.py --offscreen-wheel <auroraview_offscreen-wheel>
python tools/verify_extension.py --offscreen-wheel <auroraview_offscreen-wheel>
.\tools\launch_demo.ps1 -RendererBundle <extracted-bundle> -Client <client-wheel-or-python-directory>
```

See [native Web editor setup](docs/native-web.md),
[ownership decision](docs/adr/0001-native-web-surfaces.md), and
[validation boundaries](docs/validation.md).

## For tool & add-on developers

- **Native Blender controls (zero Core dependency)**: use `register_panel` /
  `unregister_panel` on Blender's main thread. See [panel API](docs/native-panels.md).
- **Docked HTML tools with your own backend**: call
  `open_editor(html=..., backend=session, events=(...))` with any public
  `BackendSession` or [`auroraview-mcp`](https://github.com/try-auroraview/auroraview-mcp)
  `ToolSet` lease. View cleanup releases its own subscriptions and requests
  without closing the borrowed backend.
- **Standalone floating WebView (experimental)**: `BlenderSession` requires
  `auroraview>=0.5.13`; see [Core compatibility](docs/core-compatibility.md) and
  [consumer tools](docs/consumer-tools.md).
- **AuroraView ecosystem dependencies**: Python packaging (`pyproject.toml`)
  declares `auroraview>=0.5.13,<0.6` directly while keeping package imports lazy
  until a Core `BlenderSession` window is opened; install `[offscreen]`, `[mcp]`,
  or `[all]` extras for full docked + DCC-MCP development (`pip install auroraview-blender[all]`).
  Blender Extension `.zip` builds continue to keep `blender_manifest.toml` free of
  implicit runtime downloads.
- **Vite + `@auroraview/sdk` Web Build showcase**: see
  [examples/showcase](examples/showcase/README.md) for a React 19 + TypeScript +
  Vite Web build consuming `@auroraview/sdk`, `@auroraview/agent-ui`,
  `@xyflow/react`, `gsap`, and `dcc-mcp-blender` inside live Blender.

## Host sync and scene signals

The timer/queue lives in `scheduler.py`; `runtime.py` owns host sessions and
Core view references. `scene_events.py` owns only Blender's native hooks.
Core continues to own the signal transport, RPC, renderer and view lifecycle.

```python
import auroraview_blender as addon

addon.register()
disconnect = addon.watch_scene("frame_change_post", lambda payload: print(payload))
# Also supported: depsgraph_update_post. Forward payloads with view.emit(...).
disconnect()
```

Subscriptions run synchronously on Blender's owner thread. Disconnect removes
only its receiver, and unregister/file reload disposes owned hooks. Other
add-ons' callbacks remain intact; stale callbacks cannot deliver after close.

CI verifies official SHA256-pinned Blender 4.5.13 and 5.2.1 distributions.
Background checks use the candidate wheel and pinned source Core to exercise
real scene reads, native frame events, Core Signal once/disconnect, and cleanup.
A separate software-display run verifies worker-to-owner timer delivery,
queue cancellation and rejection of dispatchers from a previous session.
These checks create no WebView and do not certify rendered browser support.

Run the background gate with an existing Blender executable:

```sh
vx just@1.59.0 native-check /path/to/blender --wheel dist/auroraview_blender-0.1.0b1-py3-none-any.whl --core /path/to/core --version 5.2 --report native-background.json
```

## For DCC-MCP / Agent integrators

`auroraview_mcp.ToolSet.borrow()` (and the `auroraview_dcc_mcp` compatibility
shim) supplies a synchronous `ToolSession` without creating a second server or
event loop, while `toolset.attach(server)` mounts the exact same schema-validated
tools onto a running `dcc-mcp-blender` server. Private server fields remain
unsupported.

## Retained window hooks

Core builds exposing the retained-host API can use Blender-owned timers and
exit callbacks without registering another renderer or event loop:

```python
from auroraview import RetainedWindow
from auroraview_blender.retained import get_retained_host

window = RetainedWindow(view, host=get_retained_host())
window.show()
```

The provider is shared by retained views. Core can also discover it lazily when
this package is installed. Importing the provider does not import `bpy` or
AuroraView; host calls stay on Blender's main thread. Older Core builds retain
their existing behavior.

## Source checks

```powershell
vx just@1.59.0 source-check
```

The recipe runs the source tests, lint and package checks using VX-managed
Python and uv. CI also checks Python 3.10.22, 3.11.15 and 3.13.15; pass one of
those versions after `source-check` to run the corresponding local lane.

CI checks Python 3.10–3.13 and source/package equality. It does not certify live
Blender rendering. Native input, lifecycle, performance and supported hosts need
separate application evidence. Version `0.1.0b1` is a preview release, not GA.

MIT; see [LICENSE](LICENSE).
