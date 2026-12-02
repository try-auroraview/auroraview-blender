# Register a third-party tool before show

`BlenderSession.open(..., configure=configure)` is the public pre-show hook for
consumer commands and events. It receives the public Core WebView, on Blender's
main thread, after the adapter installs its call/event dispatchers and `blender.context`
binding, and before `show(wait=False)` transfers native ownership. Register new
methods and events here rather than after `open` returns.

## Prerequisites and limits

Install this adapter and `auroraview>=0.5.13` (which includes the merged
[Core host contract](core-compatibility.md)) into the Python environment used by
Blender, then install your own add-on separately. Do not substitute `0.5.11` or
`0.5.12`. Note that while the Core contract is released in `auroraview>=0.5.13`,
the Windows floating-window route (`BlenderSession`) still lacks live Windows GUI
acceptance in Blender (Core GH-530).

Only the existing experimental Windows floating-window route is available for
`BlenderSession`. Linux/macOS remain rejected. For HTML inside a Blender editor
area (`IMAGE_EDITOR`), use `open_editor(...)` in the [native Web editor route](native-web.md)
instead. This hook does not enable the separate GTK experiment, and there is no
product demo dependency in this consumer recipe.

## Minimal independent add-on

The example owns one session and view, uses only exported adapter/Core APIs,
and reads real Blender selection when its command runs. Keep the following in
your own add-on module; use your organization's reverse-DNS identifiers.

```python
import bpy
from auroraview_blender import BlenderSession

VIEW_ID = "org.example.selection_tool"
METHOD = "org.example.selection_tool.read"
EVENT = "org.example.selection_tool.read_completed"
session = None

HTML = """<!doctype html><html><meta charset="utf-8">
<title>Selection tool</title><button id="read">Read selection</button>
<pre id="result">Select an object in Blender, then click Read selection.</pre>
<script>
document.getElementById('read').onclick = async () => {
  try {
    const names = await window.auroraview.call('org.example.selection_tool.read');
    document.getElementById('result').textContent = JSON.stringify(names);
  } catch (error) {
    document.getElementById('result').textContent = String(error);
  }
};
</script></html>"""


def configure(view):
    def read_selection():
        # bind_call uses the adapter's Blender main-thread dispatcher.
        names = [obj.name for obj in bpy.context.selected_objects]
        view.emit(EVENT, {"names": names})
        return names

    view.bind_call(METHOD, read_selection, allow_rebind=False)


def register():
    global session
    if session is not None:
        return  # This add-on already owns a session.
    session = BlenderSession(bpy)
    try:
        session.start()
        session.open(VIEW_ID, title="Selection tool", html=HTML, configure=configure)
    except BaseException:
        unregister()
        raise


def unregister():
    global session
    if session is not None:
        session.stop()  # Requests Core close, stops timer, drops queued work.
        session = None  # Retain ownership for retry if stop raises.
```

For a JavaScript-to-Python event, register `view.on(event_name, handler)` inside
`configure`, retaining its returned connection ID if needed. Selective removal
uses `view.disconnect(event_name, connection_id)`. The adapter installs Core's
call and event dispatchers on the same bounded Blender main-thread queue before
configuration. Event notifications return immediately to the renderer; their
handler return values are ignored. A rejected/stale queue refuses delivery.
Synchronous `closing` veto callbacks are explicitly unsupported with this async
dispatcher and registration raises, rather than silently ignoring a veto.
Queued notifications, including `closed`, may be discarded during teardown.
Own cleanup through the session and add-on lifecycle rather than relying on a
final event. Long-running handlers must not block Blender's main thread.
Use `on`/`register_callback` for this route; raw `signals.connect` callbacks
execute directly and do not gain host dispatch guarantees.

## Ownership and repeated calls

- `configure` must be `None` or a synchronous callable accepting the view. A
  non-callable is rejected before construction, including on live-view reuse
- The hook runs once per newly constructed view. It should only register APIs;
  do not show/close the view or change session lifecycle from inside it
- Opening an already-live ID returns the same view without rerunning the hook
  or applying new options. This is reuse, not reconfiguration
- `session.close(VIEW_ID)` requests close. A later `open` creates a fresh view;
  pass `configure=configure` again. The session does not remember that callback
- If configuration or show fails, the adapter requests close and re-raises.
  Other owned views and the already-started session stay available. If close
  itself fails, the new view remains in `session.views` so `close`/`stop` can
  retry; the cleanup error is raised with the original error as its context
- Closing is a request, not proof of native termination. A retained Core view's
  `wait(0)` can check completion without blocking Blender. Do not block the host
  main thread waiting for work that needs it
- One consumer should own each session/view. Namespaces avoid accidental naming
  collisions; they are not leases or a security boundary. `allow_rebind=False`
  skips existing bindings; it is not collision detection
- Call `stop()` on add-on unregister and before replacing the session on file
  load/module reload. Independent consumers own those hooks; the adapter's
  built-in launcher does not manage third-party sessions

## Required native acceptance

Source tests use explicit host/Core doubles and bounded subprocesses. They prove
configuration ordering and scheduler behavior, not rendering. Before a native
support claim, install the exact adapter/Core builds in real Windows Blender,
register the independent add-on, read actual selection through the page,
close/reopen, repeat with a second namespaced consumer, then unregister and
verify view termination and timer/handler cleanup. No native pass is claimed
for this example.
