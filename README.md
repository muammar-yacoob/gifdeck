# gifdeck

Makes demo GIFs without a screen recorder, so it runs headless and never pops a
window on the desktop.

Two halves, used separately:

| Script | What it does |
| --- | --- |
| `gifdeck tape.json out.gif` | Runs real commands, records what they printed, draws the session frame by frame: typed input, output arriving, blinking caret |
| `compose.py states/ frames/` | Takes captured UI states plus a pointer target per state and tweens a mouse cursor between them, with click ripples |

A tape:

```json
{
  "cols": 86, "rows": 19, "font_size": 19,
  "prompt": "~/project $ ",
  "cwd": "/path/to/repo",
  "steps": [{"cmd": "npm test", "pause": 2.0}]
}
```

Per step: `cmd` (run for real), `text` (printed, never run), `wait`, plus
`pause`, `chunk` (output lines revealed per frame) and `grep` (keep matching
lines only).

Encoding is ffmpeg with a full-image palette. Do not use
`palettegen=stats_mode=diff` on a terminal recording: the only thing moving
between frames is the caret, so the palette collapses to two colours and every
colour in the output is lost.

For GTK apps there is a third piece, `shoot.py`, which maps the window on a
headless broadway display (`gtk4-broadwayd :5`), lays out the widgets by hand
and snapshots them through the GSK renderer. See the scraps repo for a worked
example.

Needs `python3-pil` and `ffmpeg`.
