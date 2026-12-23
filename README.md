[//]: # (Constants)
[issues-link]: ../../issues
[fork-link]: ../../fork
[stars-link]: ../../stargazers
[license-link]: ./LICENSE
[coffee-link]: https://buymeacoffee.com/spark88

<div align="center">
  <img src="./res/logo.png" width="140" alt="gifdeck logo">

  <h3>Demo GIFs without a screen recorder</h3>
  <p>Runs your commands for real, records what they print, draws the session frame by frame.</p>

  [![GitHub Sponsors](https://img.shields.io/github/sponsors/muammar-yacoob?label=Sponsor&logo=github-sponsors&logoColor=white&color=pink)](https://github.com/sponsors/muammar-yacoob)
  [![Buy Me Coffee](https://img.shields.io/badge/Buy%20Me-Coffee-green?logo=buy-me-a-coffee&logoColor=white)][coffee-link]
  [![Report Bug](https://img.shields.io/badge/Report-Bug-red?logo=github&logoColor=white)][issues-link]
  [![License](https://img.shields.io/badge/License-MIT-blue)][license-link]
  [![GitHub Stars](https://img.shields.io/github/stars/muammar-yacoob/gifdeck?style=social)][stars-link]
</div>

<div align="center">
  <img src="./res/demo.gif" width="700" alt="gifdeck recording a tape and writing a gif">
</div>

## 📥 Installation

```bash
git clone https://github.com/muammar-yacoob/gifdeck.git
cd gifdeck
sudo apt install python3-pil ffmpeg fonts-firacode
```

No daemon, no login, nothing to configure. The scripts run where they sit.

## 🚀 Quick Start

Write a tape, point gifdeck at it:

```bash
./gifdeck examples/hello.tape.json hello.gif
```

```json
{
  "cols": 74, "rows": 14, "font_size": 18,
  "prompt": "~/project $ ",
  "cwd": "/path/to/repo",
  "steps": [
    {"cmd": "npm test", "pause": 2.0},
    {"cmd": "git log --oneline -5", "pause": 1.5, "chunk": 1}
  ]
}
```

Every `cmd` is executed. What lands in the GIF is what your machine actually
printed, colours included.

## ✨ Why not a screen recorder

- **Headless.** No window opens, nothing flashes on your desktop, works over SSH
- **Reproducible.** Re-run the tape after a change and get the same GIF, updated
- **Small.** A terminal GIF lands around 30 KB, not 3 MB
- **Honest.** The output is real, so the demo cannot drift from the tool

## 📼 Tape reference

| Key | Default | Meaning |
| --- | --- | --- |
| `cols` / `rows` | 88 / 22 | Terminal size, in characters |
| `font_size` | 20 | Pixels; the GIF is sized from this |
| `prompt` | `$ ` | What sits before each typed command |
| `cwd` | current dir | Where commands run |
| `tail` | 1.4 | Seconds of caret left at the end |

Steps take one of three forms:

| Step | Does |
| --- | --- |
| `{"cmd": "..."}` | Types it, runs it, reveals the output |
| `{"text": "..."}` | Prints a line without running anything |
| `{"wait": 1.5}` | Sits there with the caret blinking |
| `{"setup": "..."}` | Runs it and shows nothing |

Plus `pause` (seconds to hold after), `chunk` (output lines revealed per frame)
and `grep` (keep only matching lines).

`setup` is for putting the machine in the state the demo needs, a file to
read or something on the clipboard, without the plumbing turning up in the
recording. Its output is thrown away rather than captured, so a command that
leaves a daemon behind does not hang the run.

A tape can also carry `env`, merged over the environment for every command.
`$VAR` in a value expands, so a tape can put its own build on `PATH` without
anything being installed on the machine doing the recording:

```json
"env": {"PATH": "$HOME/.local/share/gifdeck-bin:$PATH", "FORCE_COLOR": "1"}
```

[`examples/cli.tape.json`](examples/cli.tape.json) puts both to work on a
real CLI.

## 🖱️ GUI demos

For when the thing being demoed is not a terminal. One command, start to
finish:

```bash
./render.py gtk examples/scraps.tape.py demo.gif
./render.py ext myplan.json             demo.gif
```

`render.py` starts its own headless display, shoots, composes and encodes,
then stops everything it started. Nothing appears on your screen.

| Script | Role |
| --- | --- |
| `render.py` | The whole pipeline in one command |
| `shoot-gtk.py` | Runs a GTK4 app in process on a headless broadway display, lays the widgets out by hand and snapshots them through the GSK renderer |
| `shoot-ext.mjs` | Drives a Chrome extension popup with Playwright, capturing a state and a pointer target per step |
| `compose.py` | Takes those states and tweens a mouse cursor between them, with click ripples |

Both capture scripts write the same `manifest.json`, so `compose.py` does not
care where the frames came from.

### Writing a GTK tape

A tape is a Python module describing one app. Copy
[`examples/scraps.tape.py`](examples/scraps.tape.py) and change it.

```python
APP  = "/path/to/your/app"        # the file defining the app
ENV  = {"MYAPP_NO_PASTE": "1"}    # set before the app loads
SIZE = (370, 520)                 # only if the window has no size of its own

def prepare(mod, home):           # point the app at `home`, seed it
    mod.CONFIG = home / "config.json"

def build(mod):                   # return the app and how to reach its window
    app = mod.build_app(daemon=False)
    return app, lambda: app.panel

def steps(stage):                 # (name, action, pointer target, hold)
    return [("open", None, None, 10),
            ("typed", lambda: stage.win.search.set_text("wlr"),
             lambda: stage.centre(stage.win.search), 14)]
```

The app runs in a home of its own, wiped each run, so a shoot never reads or
writes your real config and every GIF starts from the same state.

`stage` carries the window and the tools to point at it: `walk`, `find`,
`labelled`, `icon_of`, `centre`, `pose` and `hover`.

### Capturing animations

Nothing drives an animation here. There is no frame clock, so a transition
would never advance and every state would come out at rest.

Instead, pose the animation at each value the real one eases over, and shoot
it there. `stage.hover(get_widget, t)` does this for a widget that hangs an
`AdwTimedAnimation` off itself, and also lights the widget so its `:hover`
styling applies:

```python
("fx-to-pin",  stage.hover(pin, 0.0),  at_pin, 3),
("fx-pin-lit", stage.hover(pin, 0.45), at_pin, 1),
("fx-pin-big", stage.hover(pin, 1.0),  at_pin, 5),
```

Name those steps `fx-`. A step with an action normally draws a click ripple,
and posing is not pressing, so hovering would otherwise look like three
rapid presses.

Two things to watch:

- **Pass a getter, not a widget.** A step that rebuilds the UI leaves
  anything looked up while the step list was being built pointing at a dead
  widget.
- **Posing ends the animation.** If its `done` handler resets something, the
  pose is undone the instant it is made. Set that widget's properties
  directly instead.

## 🔧 One trap worth knowing

Do not build the palette with `palettegen=stats_mode=diff` on a terminal
recording. The only thing moving between frames is the caret, so the palette
collapses to two colours and every colour in your output disappears. gifdeck
uses a full-image palette for this reason.

## 🌱 Support & Contributions

Star the repo ⭐ & I power up like Mario 🍄<br>
Devs run on [coffee][coffee-link] ☕<br>
[Contributions][fork-link] are welcome.

---
<div align="center">
<sub>Released under the <a href="./LICENSE">MIT License</a> · <a href="https://spark-games.co.uk">spark-games.co.uk</a></sub>
</div>
