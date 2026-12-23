#!/usr/bin/env python3
"""Shoot a GTK4 app, state by state, without putting a window on screen.

    shoot-gtk.py tape.py out-dir/

The app is driven in process, laid out by hand and rendered straight to a
texture, so this works headless and never steals focus. What comes out is a
PNG per state plus a manifest of pointer positions, which compose.py turns
into frames and render.py into a GIF.

A tape is an ordinary Python module describing one app:

    APP     = "/path/to/the/app"      the file defining the app
    ENV     = {"MYAPP_NO_FOO": "1"}   set before the app is loaded (optional)
    SIZE    = (370, 520)              only used if the window has no size

    def prepare(mod, home): ...       point the app at `home` and seed it
    def build(mod): ...               return (app, get_window)
    def steps(stage): ...             return the list of states to shoot

A step is (name, action, pointer target, frames to hold). The action may be
None, and so may the target, which is a callable returning [x, y] in window
coordinates. A name beginning "fx-" marks a step that poses an animation
rather than pressing something, so no click ripple is drawn for it.

See examples/scraps.tape.py for a worked one.
"""
import importlib.util, json, os, pathlib, shutil, sys
from importlib.machinery import SourceFileLoader

FPS_HINT = 25   # only so tapes can reason about hold counts


def load(path, name):
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class Stage:
    """What a tape is handed: the window, and the tools to point at it."""

    def __init__(self, win, mod):
        self.win = win
        self.mod = mod

    def walk(self, widget=None):
        """Every descendant of a widget, depth first."""
        child = (widget or self.win).get_first_child()
        while child is not None:
            yield child
            yield from self.walk(child)
            child = child.get_next_sibling()

    def find(self, test, under=None):
        return next((w for w in self.walk(under) if test(w)), None)

    def labelled(self, text):
        """The first button carrying this label."""
        return self.find(lambda w: isinstance(w, Gtk.Button)
                         and w.get_label() == text)

    def icon_of(self, button):
        """The icon a button shows, however deeply it is wrapped.

        Not just the button's own child: a button that animates its icon
        usually holds it inside a GtkFixed so it can be transformed.
        """
        if not isinstance(button, Gtk.Button):
            return None
        for child in self.walk(button):
            if isinstance(child, Gtk.Image):
                return child.get_icon_name()
        return None

    def centre(self, widget, fx=0.5, fy=0.5):
        """Where to put the pointer for a widget, in window coordinates."""
        ok, rect = widget.compute_bounds(self.win)
        if not ok:
            return None
        return [round(rect.origin.x + rect.size.width * fx),
                round(rect.origin.y + rect.size.height * fy)]

    def pose(self, anim, value):
        """Hold an AdwAnimation still at one value.

        Nothing drives an animation here: there is no frame clock, so it
        would never advance. Posing it at each value the real one eases over
        is what lets a captured gif show motion at all.

        Careful with an animation whose "done" handler resets something.
        Skipping counts as ending, so the pose is undone the moment it is
        made. Set that widget's properties directly instead.
        """
        anim.set_value_from(value)
        anim.set_value_to(value)
        anim.play()
        anim.skip()

    def hover(self, get_widget, t, attr="hover", lit=True, row=True):
        """Pose a widget's hover animation and light it to match.

        Returns an action for a step. Takes a getter rather than a widget,
        because a step that rebuilds the UI leaves anything looked up while
        the step list was being built pointing at a dead widget.

        `attr` is where the app hangs the animation. `row` also lights the
        enclosing list row, for buttons that stay invisible until their row
        is under the pointer.
        """
        def do():
            widget = get_widget()
            anim = getattr(widget, attr, None)
            if anim is not None:
                self.pose(anim, t)
            targets = [widget]
            if row:
                targets.append(widget.get_ancestor(Gtk.ListBoxRow))
            for target in targets:
                if target is None:
                    continue
                if lit:
                    target.set_state_flags(Gtk.StateFlags.PRELIGHT, False)
                else:
                    target.unset_state_flags(Gtk.StateFlags.PRELIGHT)
        return do

    def still(self):
        """Stop transitions, so a state is shot settled rather than part way."""
        for widget in self.walk():
            for setter in ("set_transition_duration",):
                if hasattr(widget, setter):
                    getattr(widget, setter)(0)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__.strip().splitlines()[2].strip())
    tape_path, out = sys.argv[1], pathlib.Path(sys.argv[2])
    tape = load(os.path.abspath(tape_path), "tape")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    # The app is given a home of its own, so a shoot never reads or writes
    # the real one. Wiped each run, so every gif starts from the same state.
    home = out.parent / f"{out.name}-home"
    if home.exists():
        shutil.rmtree(home)
    home.mkdir(parents=True)

    os.environ.setdefault("GDK_BACKEND", "broadway")
    os.environ.setdefault("BROADWAY_DISPLAY", getattr(tape, "DISPLAY", ":5"))
    for key, value in getattr(tape, "ENV", {}).items():
        os.environ[key] = value

    mod = load(tape.APP, "app_under_test")
    if hasattr(tape, "prepare"):
        tape.prepare(mod, home)

    global Gtk
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Adw", "1")
    gi.require_version("Graphene", "1.0")
    from gi.repository import Gdk, Gio, GLib, Graphene, Gtk

    app, get_window = tape.build(mod)
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    manifest = []

    def layout(win):
        """Size and place the widgets by hand.

        Nothing else will: a window that is never presented is never laid
        out, so without this every widget measures zero and the shot is
        empty.
        """
        w = win.get_width() or getattr(tape, "SIZE", (400, 600))[0]
        h = win.get_height() or getattr(tape, "SIZE", (400, 600))[1]
        content = win.get_first_child()
        content.measure(Gtk.Orientation.HORIZONTAL, -1)
        content.measure(Gtk.Orientation.VERTICAL, w)
        content.allocate(w, h, -1, None)
        return w, h

    def shot(win, name):
        w, h = layout(win)
        snap = Gtk.Snapshot.new()
        # The window's own background, as the theme resolves it.
        # snapshot_child skips the window's background node, and a colour
        # hard-coded here would go quietly wrong the moment the app stopped
        # forcing its own palette.
        ok, bg = win.get_style_context().lookup_color("window_bg_color")
        if not ok:
            bg = Gdk.RGBA()
            bg.parse(getattr(tape, "BACKGROUND", "#1d1d20"))
        snap.append_color(bg, Graphene.Rect().init(0, 0, w, h))
        win.snapshot_child(win.get_first_child(), snap)
        node = snap.to_node()
        if node is None:
            print(f"!! {name}: nothing drawn")
            return None
        tex = win.get_native().get_renderer().render_texture(node, None)
        tex.save_to_png(str(out / f"{name}.png"))
        return f"{name}.png"

    def ready(_a):
        win = get_window()
        stage = Stage(win, mod)
        layout(win)
        steps = tape.steps(stage)

        def step(i=0):
            if i >= len(steps):
                (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
                app.quit()
                return False
            name, fn, target, hold = steps[i]
            if fn:
                fn()
            layout(win)
            entry = {"name": name, "hold": hold,
                     # fx- steps pose an animation, they do not press
                     # anything, so they must not draw a click.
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


if __name__ == "__main__":
    main()
