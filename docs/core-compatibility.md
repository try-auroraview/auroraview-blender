# Core compatibility contract

The floating WebView route (`BlenderSession`) requires the owner-thread
dispatch and lifecycle contract merged in
[AuroraView Core PR #497](https://github.com/try-auroraview/auroraview/pull/497)
(public source commit `0381061602ff2a326e3f541da24ad7756dea50a4`, first included
in `auroraview` `v0.5.13` and retained through `v0.5.15`).

- Minimum compatible Core release: `auroraview>=0.5.13,<0.6` (declared in
  `pyproject.toml`; do not use `0.5.11` or `0.5.12`, which predate PR #497)
- Package imports (`import auroraview_blender`) remain lazy so pure-native panel
  or extension builds never import Core until `BlenderSession` opens a view, and
  `blender_manifest.toml` never downloads or installs binaries inside Blender
- Native tool panels (`register_panel`) do not import Core at runtime
- Native docked Web editors (`open_editor`) use the standalone pure-Python
  [`auroraview-offscreen`](https://github.com/try-auroraview/auroraview-offscreen)
  transport rather than the `auroraview` floating-window Core package

Core owns native WebView construction, JS assets, RPC envelopes, result/error
delivery, cross-thread command proxies and generic window lifecycle. Blender
only supplies scheduling, host handlers and view/session ownership.

Required behavior includes:

- set_call_dispatcher(schedule_callback) defers bound host callbacks to the
  Blender main-thread queue without changing Core's RPC envelope
- set_event_dispatcher(schedule_callback) schedules event notifications on that
  queue and rejects synchronous closing-veto registrations. Close, disconnect,
  dispatcher replacement and expired host sessions discard pending delivery
- Bindings and dispatcher options survive Core's asynchronous native construction
- request_close() requests closure and wait(0) reports completion without
  declaring success while native delivery or host cleanup remains pending
- Close invalidates stale queued callbacks; reopen creates a fresh WebView
- Owner-created command proxies and EventEmitter preserve safe cross-thread use

The adapter checks required public methods before constructing an incompatible
view. A method-presence check cannot replace actual native acceptance tests.
Long-running handlers must not block Blender's main thread. A JavaScript timeout
does not undo host work already running.

The Windows floating-window path remains unverified. Linux/macOS background
creation is explicitly rejected. The independent experimental Linux GTK runtime
candidate is not included, enabled, or treated as a released dependency here.
