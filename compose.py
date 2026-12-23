"""Turn captured states into smooth frames with a pointer that moves."""
import json, math, pathlib, shutil, sys
from PIL import Image, ImageDraw, ImageFilter

SRC = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)

states = json.loads((SRC / "manifest.json").read_text())
bases = {s["name"]: Image.open(SRC / s["png"]).convert("RGBA") for s in states}
W, H = next(iter(bases.values())).size

# a plain arrow pointer, drawn once at 3x and scaled down for clean edges
SCALE, PW, PH = 3, 17, 26
_p = Image.new("RGBA", (PW * SCALE, PH * SCALE), (0, 0, 0, 0))
_d = ImageDraw.Draw(_p)
ARROW = [(0, 0), (0, 19), (4.6, 14.6), (7.6, 21.8), (10.6, 20.4),
         (7.7, 13.6), (13.6, 13.2)]
_d.polygon([(x * SCALE, y * SCALE) for x, y in ARROW],
           fill=(255, 255, 255, 255), outline=(10, 10, 12, 255), width=SCALE)
POINTER = _p.resize((PW, PH), Image.LANCZOS)
SHADOW = Image.new("RGBA", POINTER.size, (0, 0, 0, 0))
SHADOW.paste((0, 0, 0, 150), (0, 0), POINTER)
SHADOW = SHADOW.filter(ImageFilter.GaussianBlur(1.6))

frames = []


def ease(t):
    return 3 * t * t - 2 * t * t * t


def draw(base, pos, press=0.0, ripple=None):
    img = bases[base].copy()
    if ripple is not None:
        r, alpha = ripple
        over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(over).ellipse(
            [pos[0] - r, pos[1] - r, pos[0] + r, pos[1] + r],
            outline=(255, 255, 255, alpha), width=2)
        img = Image.alpha_composite(img, over)
    x, y = int(pos[0]), int(pos[1])
    off = int(press)
    img.alpha_composite(SHADOW, (x + 1 + off, y + 2 + off))
    img.alpha_composite(POINTER, (x + off, y + off))
    frames.append(img.convert("RGB"))


def glide(base, start, end):
    dist = math.hypot(end[0] - start[0], end[1] - start[1])
    steps = max(5, min(16, int(dist / 20)))
    for i in range(1, steps + 1):
        t = ease(i / steps)
        draw(base, (start[0] + (end[0] - start[0]) * t,
                    start[1] + (end[1] - start[1]) * t))
    return end


pos = (W - 40, H - 30)          # pointer waits off to one side
prev = states[0]["name"]
for i, s in enumerate(states):
    name, target, click, hold = (
        s["name"], s["cursor"], s["click"], s["hold"])
    dragging = click and target
    if target:
        pos = glide(name if dragging else prev, pos, tuple(target))
    if click:
        for r, a, p in ((4, 220, 1), (9, 170, 1)):
            draw(prev if not dragging else name, pos, press=p, ripple=(r, a))
        for r, a in ((15, 110), (21, 60)):
            draw(name, pos, press=0, ripple=(r, a))
    for _ in range(hold):
        draw(name, pos)
    prev = name

for i, img in enumerate(frames):
    img.save(OUT / f"{i:04d}.png")
print(f"{len(frames)} frames {W}x{H}")
