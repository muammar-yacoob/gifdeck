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

Plus `pause` (seconds to hold after), `chunk` (output lines revealed per frame)
and `grep` (keep only matching lines).

## 🖱️ GUI demos

Two more pieces, for when the thing being demoed is not a terminal:

| Script | Role |
| --- | --- |
| `shoot-gtk.py` | Maps a GTK4 window on a headless broadway display, lays the widgets out by hand and snapshots them through the GSK renderer |
| `shoot-ext.mjs` | Drives a Chrome extension popup with Playwright, capturing a state and a pointer target per step |
| `compose.py` | Takes those states and tweens a mouse cursor between them, with click ripples, then encodes |

Both capture scripts write the same `manifest.json`, so `compose.py` does not
care where the frames came from.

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
