#!/usr/bin/env python3
"""One command from a tape or plan to a finished GIF.

    render.py gtk examples/scraps.tape.py demo.gif
    render.py ext  myplan.json            demo.gif

Runs the right shooter, composes the pointer and click frames over the
shots, and encodes. Starts and stops its own headless display for `gtk`,
so nothing appears on screen and nothing is left running afterwards.

Options:
    --fps N     frames per second (default 25)
    --keep DIR  keep the shots and frames in DIR instead of a temp dir
"""
import argparse, atexit, pathlib, shutil, signal, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
# A stripped ffmpeg (the one Playwright ships, for instance) has no image2
# demuxer and no gif muxer, and fails here in a way that reads like a bad
# path. Prefer the system one.
FFMPEGS = ("/usr/bin/ffmpeg", "ffmpeg")
DISPLAY = ":5"


def ffmpeg():
    for candidate in FFMPEGS:
        found = shutil.which(candidate) or (
            candidate if pathlib.Path(candidate).exists() else None)
        if found:
            return found
    sys.exit("no ffmpeg on this machine")


def run(args, **kw):
    done = subprocess.run(args, **kw)
    if done.returncode != 0:
        sys.exit(f"failed: {' '.join(str(a) for a in args)}")


def broadway():
    """A headless GTK display, started only if one is not already up.

    Returns a function that stops it again, so a run never leaves a server
    behind and never kills one somebody else started.
    """
    alive = subprocess.run(["pgrep", "-f", f"gtk4-broadwayd {DISPLAY}"],
                           capture_output=True).returncode == 0
    if alive:
        return lambda: None
    server = subprocess.Popen(["gtk4-broadwayd", DISPLAY],
                              stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
    time.sleep(1)

    def stop():
        if server.poll() is None:
            server.send_signal(signal.SIGTERM)
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
    atexit.register(stop)
    return stop


def encode(frames, out, fps):
    """Frames to GIF.

    stats_mode=full matters: with the default (diff) the palette is built
    from what changes between frames, and a gif that is mostly still
    collapses to a handful of colours.
    """
    run([ffmpeg(), "-y", "-loglevel", "error", "-framerate", str(fps),
         "-i", str(frames / "%04d.png"),
         "-vf", "split[a][b];[a]palettegen=max_colors=160:stats_mode=full[p];"
                "[b][p]paletteuse=dither=bayer:bayer_scale=3",
         "-loop", "0", str(out)])


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=("gtk", "ext"))
    ap.add_argument("recipe", help="a .py tape for gtk, a .json plan for ext")
    ap.add_argument("out", help="the gif to write")
    ap.add_argument("--fps", type=int, default=25)
    ap.add_argument("--keep", help="keep the shots and frames here")
    args = ap.parse_args()

    out = pathlib.Path(args.out).resolve()
    work = pathlib.Path(args.keep).resolve() if args.keep else \
        pathlib.Path(tempfile.mkdtemp(prefix="gifdeck-"))
    work.mkdir(parents=True, exist_ok=True)
    shots, frames = work / "shots", work / "frames"

    stop = lambda: None
    try:
        if args.kind == "gtk":
            stop = broadway()
            run([sys.executable, str(HERE / "shoot-gtk.py"),
                 args.recipe, str(shots)])
        else:
            # shoot-ext.mjs uses Bun's own file API, so node will not run it.
            bun = shutil.which("bun") or str(pathlib.Path.home() / ".bun/bin/bun")
            run([bun, str(HERE / "shoot-ext.mjs"), args.recipe, str(shots)])
        run([sys.executable, str(HERE / "compose.py"), str(shots), str(frames)])
        encode(frames, out, args.fps)
    finally:
        stop()
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)

    size = out.stat().st_size
    print(f"{out}  {size // 1024}K")


if __name__ == "__main__":
    main()
