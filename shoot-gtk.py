"""Capture Scraps panel states plus the pointer target for each one."""
import importlib.util, json, os, pathlib, shutil, sys, time
from importlib.machinery import SourceFileLoader

OUT = pathlib.Path(sys.argv[1])
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
SCRATCH = OUT.parent / "home2"
if SCRATCH.exists():
    shutil.rmtree(SCRATCH)
os.environ["GDK_BACKEND"] = "broadway"
os.environ["BROADWAY_DISPLAY"] = ":5"
os.environ["SCRAPS_NO_PASTE"] = "1"

spec = importlib.util.spec_from_loader(
    "sc", SourceFileLoader("sc", "/home/spark/projects/scraps/scraps"))
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

sc.DATA = SCRATCH / "share"
sc.IMG = sc.DATA / "img"
sc.HIST = sc.DATA / "history.json"
sc.LOCK = sc.DATA / "lock"
sc.CONFIG_DIR = SCRATCH / "config"
sc.CONFIG = sc.CONFIG_DIR / "config.json"
sc._cfg_cache = sc._cfg_sig = None
sc.IMG.mkdir(parents=True, exist_ok=True)
sc.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
sc.CONFIG.write_text(json.dumps(sc.DEFAULTS), encoding="utf-8")

now = time.time()
sc.DATA.mkdir(parents=True, exist_ok=True)
sc.HIST.write_text(json.dumps([
    {"id": "a1", "kind": "text", "pinned": True, "ts": now - 40,
     "text": "git rebase -i --autosquash origin/main"},
    {"id": "b1", "kind": "text", "pinned": False, "ts": now - 120,
     "text": "Watch mode requires a compositor that supports the wlroots "
             "data-control protocol"},
    {"id": "b2", "kind": "text", "pinned": False, "ts": now - 420,
     "text": "ssh deploy@10.0.0.42 -p 2222"},
    {"id": "b3", "kind": "text", "pinned": False, "ts": now - 900,
     "text": "export GDK_BACKEND=x11"},
    {"id": "b4", "kind": "text", "pinned": False, "ts": now - 3100,
     "text": "https://github.com/muammar-yacoob/scraps"},
    {"id": "b5", "kind": "text", "pinned": False, "ts": now - 7200,
     "text": "sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 "
             "wl-clipboard"},
]), encoding="utf-8")

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gtk

sc.APP_ID = "dev.spark.scraps.shoot"
app = sc.build_app(daemon=False)
app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
manifest = []


def layout(win):
    w, h = win.get_width(), win.get_height()
    content = win.get_first_child()
    content.measure(Gtk.Orientation.HORIZONTAL, -1)
    content.measure(Gtk.Orientation.VERTICAL, w)
    content.allocate(w, h, -1, None)
    return w, h


def shot(win, name):
    w, h = layout(win)
    snap = Gtk.Snapshot.new()
    # The window's own background, as libadwaita resolves it. snapshot_child
    # skips the window's background node, and hard-coding a colour here would
    # silently go wrong the moment the app stops forcing its own palette.
    ok, bg = win.get_style_context().lookup_color("window_bg_color")
    if not ok:
        bg = Gdk.RGBA()
        bg.parse("#1d1d20")
    snap.append_color(bg, Graphene.Rect().init(0, 0, w, h))
    win.snapshot_child(win.get_first_child(), snap)
    node = snap.to_node()
    if node is None:
        print(f"!! {name}: empty")
        return None
    tex = win.get_native().get_renderer().render_texture(node, None)
    path = OUT / f"{name}.png"
    tex.save_to_png(str(path))
    return path.name


def centre(win, widget, fx=0.5, fy=0.5):
    ok, rect = widget.compute_bounds(win)
    if not ok:
        return None
    return [round(rect.origin.x + rect.size.width * fx),
            round(rect.origin.y + rect.size.height * fy)]


def walk(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from walk(child)
        child = child.get_next_sibling()


def find(win, test):
    return next((w for w in walk(win) if test(w)), None)


def icon_of(btn):
    """The icon a button shows, however deeply it is wrapped.

    A row button holds its icon inside a GtkFixed so it can be transformed,
    so looking only at the button's own child finds nothing.
    """
    if not isinstance(btn, Gtk.Button):
        return None
    for child in walk(btn):
        if isinstance(child, Gtk.Image):
            return child.get_icon_name()
    return None


def ready(_a):
    win = app.panel
    win.stack.set_transition_duration(0)
    win.confirm.set_transition_duration(0)
    # The history path is the demo's scratch directory; show the real one.
    for row in walk(win):
        if isinstance(row, Adw.ActionRow) and row.get_title() == "History file":
            row.set_subtitle("~/.local/share/scraps")
    layout(win)

    def row_button(index, icon):
        row = win.listbox.get_row_at_index(index)
        return next(b for b in walk(row) if icon_of(b) == icon)

    def pin_button(index=1):
        return row_button(index, "dev.spark.scraps-pin-symbolic")

    def cross_button(index=1):
        return row_button(index, "window-close-symbolic")

    # The panel's animations are AdwTimedAnimations, and nothing drives one
    # without a frame clock. Each is posed at the value wanted and shot, so
    # the gif walks through the same positions the real thing eases over.
    def pose(anim, value):
        anim.set_value_from(value)
        anim.set_value_to(value)
        anim.play()
        anim.skip()

    def hover(get_button, t, lit=True):
        """Put a row button's hover effect at t, with :hover styling to match.

        Takes a getter rather than a button: the pin move rebuilds every row,
        so a button looked up while the step list is being built would be a
        dead one by the time the later steps run.
        """
        def do():
            button = get_button()
            pose(button.hover, t)
            # The row's buttons only exist visually while the row is under the
            # pointer, so the row is lit too, exactly as a real one would be.
            row = button.get_ancestor(Gtk.ListBoxRow)
            for widget in (button, row):
                if widget is None:
                    continue
                if lit:
                    widget.set_state_flags(Gtk.StateFlags.PRELIGHT, False)
                else:
                    widget.unset_state_flags(Gtk.StateFlags.PRELIGHT)
        return do

    def arriving(t):
        """Put every arriving row part way through its move, for the pin step.

        Set directly rather than through the animation. settle_row connects a
        handler that puts the row back to whole when its animation ends, and
        skipping to a pose counts as ending, so posing through the animation
        is immediately undone. This mirrors what settle_row's own draw() does.
        """
        def do():
            for row in win.all_rows():
                if getattr(row, "arrival", None) is None:
                    continue
                row.set_opacity(t)
                row.set_margin_start(round(sc.SC_MOVE_PX * (1 - t)))
        return do

    def reset_button():
        return find(win, lambda w: isinstance(w, Gtk.Button)
                    and w.get_label() == "Restore defaults")

    def scroll_settings_down():
        """AdwPreferencesPage scrolls; the last group is below the fold on a
        panel this size, so drive its adjustment rather than pointing the
        cursor at something nobody can see."""
        page = win.stack.get_child_by_name("settings")
        sw = next((w for w in walk(page) if isinstance(w, Gtk.ScrolledWindow)), None)
        if sw is None:
            return
        adj = sw.get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())

    # (label, action, pointer target, frames to hold)
    steps = [
        ("open", None, None, 10),
        ("search", None, lambda: centre(win, win.search), 2),
        ("type-w", lambda: win.search.set_text("w"), None, 2),
        ("type-wl", lambda: win.search.set_text("wl"), None, 2),
        ("type-wlr", lambda: win.search.set_text("wlr"), None, 14),
        ("unsearch", lambda: win.search.set_text(""), None, 4),
        # The pin swells under the pointer before it is pressed.
        ("fx-to-pin", hover(pin_button, 0.0), lambda: centre(win, pin_button()), 3),
        ("fx-pin-lit", hover(pin_button, 0.45), lambda: centre(win, pin_button()), 1),
        ("fx-pin-big", hover(pin_button, 1.0), lambda: centre(win, pin_button()), 5),
        # Pressed: the row moves to Pinned and fades up into its new place.
        ("pinned", lambda: win.toggle_pin(
            [win.listbox.get_row_at_index(1).entry]), None, 1),
        ("fx-land-1", arriving(0.3), None, 1),
        ("fx-land-2", arriving(0.6), None, 1),
        ("fx-land-3", arriving(0.85), None, 1),
        ("fx-landed", arriving(1.0), None, 12),
        # The cross turns a quarter and goes red, then the pointer leaves it.
        ("fx-to-x", hover(lambda: cross_button(3), 0.0),
         lambda: centre(win, cross_button(3)), 3),
        ("fx-x-turn", hover(lambda: cross_button(3), 0.5),
         lambda: centre(win, cross_button(3)), 1),
        ("fx-x-red", hover(lambda: cross_button(3), 1.0),
         lambda: centre(win, cross_button(3)), 6),
        ("fx-x-off", hover(lambda: cross_button(3), 0.0, lit=False), None, 2),
        ("to-clear", None, lambda: centre(win, win.clear_btn), 2),
        ("asked", lambda: win.ask("clear"), None, 16),
        ("to-cancel", None,
         lambda: centre(win, find(win, lambda w: isinstance(w, Gtk.Button)
                                  and w.get_label() == "Cancel")), 2),
        ("cancelled", lambda: win.ask(None), None, 6),
        ("to-gear", None, lambda: centre(win, win.settings_btn), 2),
        ("settings", lambda: win.show_settings(True), None, 14),
        ("to-keep", None, lambda: centre(win, win.size_row, 0.88), 2),
        ("keep-30", lambda: win.size_row.set_selected(3),
         lambda: centre(win, win.size_row, 0.88), 4),
        ("keep-50", lambda: win.size_row.set_selected(4),
         lambda: centre(win, win.size_row, 0.88), 14),
        ("scrolled", scroll_settings_down, None, 4),
        ("to-reset", None, lambda: centre(win, reset_button()), 2),
        ("restored", lambda: win.restore_defaults(), None, 12),
        ("to-back", None, lambda: centre(win, win.settings_btn), 2),
        ("back", lambda: win.show_settings(False), None, 16),
    ]

    def step(i=0):
        if i >= len(steps):
            (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
            app.quit()
            return False
        name, fn, target, hold = steps[i]
        if fn:
            fn()
        layout(win)
        entry = {"name": name, "hold": hold,
                 "click": fn is not None
                 and not name.startswith(("type", "fx-"))}
        entry["cursor"] = target() if target else None
        GLib.timeout_add(150, grab, i, entry)
        return False

    def grab(i, entry):
        entry["png"] = shot(win, f"{i:02d}-{entry['name']}")
        manifest.append(entry)
        GLib.timeout_add(20, step, i + 1)
        return False

    GLib.timeout_add(400, step)


app.connect_after("activate", ready)
app.run([])
print(f"{len(manifest)} states")
