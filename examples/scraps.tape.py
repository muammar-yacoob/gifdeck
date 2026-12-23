"""Scraps, a GNOME clipboard history panel: github.com/muammar-yacoob/scraps

A worked tape. Read it alongside shoot-gtk.py's docstring.
"""
import json, time

APP = "/home/spark/projects/scraps/scraps"
ENV = {"SCRAPS_NO_PASTE": "1"}   # never touch the real clipboard
SIZE = (370, 520)

PIN = "dev.spark.scraps-pin-symbolic"
CROSS = "window-close-symbolic"


def prepare(sc, home):
    """Point the app at a home of its own and fill it with plausible history.

    Written so the gif tells a story: something worth pinning, something
    long enough to wrap, and something the search step can narrow down to.
    """
    sc.DATA = home / "share"
    sc.IMG = sc.DATA / "img"
    sc.HIST = sc.DATA / "history.json"
    sc.LOCK = sc.DATA / "lock"
    sc.CONFIG_DIR = home / "config"
    sc.CONFIG = sc.CONFIG_DIR / "config.json"
    sc._cfg_cache = sc._cfg_sig = None
    sc.IMG.mkdir(parents=True, exist_ok=True)
    sc.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    sc.CONFIG.write_text(json.dumps(sc.DEFAULTS), encoding="utf-8")

    now = time.time()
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


def build(sc):
    sc.APP_ID = "dev.spark.scraps.shoot"
    app = sc.build_app(daemon=False)
    return app, lambda: app.panel


def steps(stage):
    win, sc = stage.win, stage.mod
    from gi.repository import Adw, Gtk

    win.stack.set_transition_duration(0)
    win.confirm.set_transition_duration(0)
    # The shoot runs against a scratch directory; show the real path.
    for row in stage.walk():
        if isinstance(row, Adw.ActionRow) and row.get_title() == "History file":
            row.set_subtitle("~/.local/share/scraps")

    def row_button(index, icon):
        row = win.listbox.get_row_at_index(index)
        return next(b for b in stage.walk(row) if stage.icon_of(b) == icon)

    def pin(index=1):
        return lambda: row_button(index, PIN)

    def cross(index):
        return lambda: row_button(index, CROSS)

    def arriving(t):
        """Put every arriving row part way through its move.

        Set directly rather than posed through the animation: settle_row
        connects a handler that puts the row back to whole when the
        animation ends, and skipping to a pose counts as ending, so posing
        it would be undone at once. Mirrors settle_row's own draw().
        """
        def do():
            for row in win.all_rows():
                if getattr(row, "arrival", None) is None:
                    continue
                row.set_opacity(t)
                row.set_margin_start(round(sc.SC_MOVE_PX * (1 - t)))
        return do

    def scroll_settings_down():
        """The last settings group is below the fold on a panel this size, so
        drive the scrolled window rather than pointing at something nobody
        can see."""
        page = win.stack.get_child_by_name("settings")
        sw = stage.find(lambda w: isinstance(w, Gtk.ScrolledWindow), under=page)
        if sw is None:
            return
        adj = sw.get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())

    at_pin = lambda: stage.centre(pin()())
    at_cross = lambda i: (lambda: stage.centre(cross(i)()))

    # (name, action, pointer target, frames to hold)
    return [
        ("open", None, None, 10),
        # Search narrows to one row, then clears.
        ("search", None, lambda: stage.centre(win.search), 2),
        ("type-w", lambda: win.search.set_text("w"), None, 2),
        ("type-wl", lambda: win.search.set_text("wl"), None, 2),
        ("type-wlr", lambda: win.search.set_text("wlr"), None, 14),
        ("unsearch", lambda: win.search.set_text(""), None, 4),
        # The pin swells under the pointer before it is pressed.
        ("fx-to-pin", stage.hover(pin(), 0.0), at_pin, 3),
        ("fx-pin-lit", stage.hover(pin(), 0.45), at_pin, 1),
        ("fx-pin-big", stage.hover(pin(), 1.0), at_pin, 5),
        # Pressed: the row moves to Pinned and fades up into its new place.
        ("pinned", lambda: win.toggle_pin(
            [win.listbox.get_row_at_index(1).entry]), None, 1),
        ("fx-land-1", arriving(0.3), None, 1),
        ("fx-land-2", arriving(0.6), None, 1),
        ("fx-land-3", arriving(0.85), None, 1),
        ("fx-landed", arriving(1.0), None, 12),
        # The cross turns a quarter and goes red, then the pointer leaves.
        ("fx-to-x", stage.hover(cross(3), 0.0), at_cross(3), 3),
        ("fx-x-turn", stage.hover(cross(3), 0.5), at_cross(3), 1),
        ("fx-x-red", stage.hover(cross(3), 1.0), at_cross(3), 6),
        ("fx-x-off", stage.hover(cross(3), 0.0, lit=False), None, 2),
        # Clear all asks first, and takes no for an answer.
        ("to-clear", None, lambda: stage.centre(win.clear_btn), 2),
        ("asked", lambda: win.ask("clear"), None, 16),
        ("to-cancel", None, lambda: stage.centre(stage.labelled("Cancel")), 2),
        ("cancelled", lambda: win.ask(None), None, 6),
        # Settings open in the same window, and put themselves back.
        ("to-gear", None, lambda: stage.centre(win.settings_btn), 2),
        ("settings", lambda: win.show_settings(True), None, 14),
        ("to-keep", None, lambda: stage.centre(win.size_row, 0.88), 2),
        ("keep-30", lambda: win.size_row.set_selected(3),
         lambda: stage.centre(win.size_row, 0.88), 4),
        ("keep-50", lambda: win.size_row.set_selected(4),
         lambda: stage.centre(win.size_row, 0.88), 14),
        ("scrolled", scroll_settings_down, None, 4),
        ("to-reset", None,
         lambda: stage.centre(stage.labelled("Restore defaults")), 2),
        ("restored", lambda: win.restore_defaults(), None, 12),
        ("to-back", None, lambda: stage.centre(win.settings_btn), 2),
        ("back", lambda: win.show_settings(False), None, 16),
    ]
