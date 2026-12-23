#!/usr/bin/env bun
// Capture a Chrome extension popup state by state, with a pointer target for
// each one, ready for compose.py to tween a cursor between them.
//
//   bun shoot-ext.mjs plan.json out-dir
//
// A plan:
//   {"extension": "/path/to/unpacked", "page": "popup.html",
//    "width": 400, "height": 600,
//    "steps": [{"name": "open", "hold": 10},
//              {"name": "scan", "click": "#scan", "hold": 14},
//              {"name": "typed", "fill": ["#q", "stripe"], "hold": 10}]}
import { chromium } from "playwright-core";
import { mkdirSync, writeFileSync, rmSync, cpSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { createHash } from "node:crypto";

const plan = JSON.parse(await Bun.file(process.argv[2]).text());
const out = resolve(process.argv[3]);
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });

let ext = resolve(plan.extension);
if (plan.grantAll) {
  // Clicking the toolbar icon is what normally grants a popup access to the
  // page under it, and automation cannot click it. Demo from a copy that
  // holds the permission outright: everything the extension then computes is
  // its real work on a real page.
  const copy = join("/tmp", `gifdeck-ext-${Date.now()}`);
  cpSync(ext, copy, { recursive: true });
  const file = join(copy, "manifest.json");
  const m = JSON.parse(readFileSync(file, "utf8"));
  m.host_permissions = [...new Set([...(m.host_permissions ?? []), "<all_urls>"])];
  m.permissions = [...new Set([...(m.permissions ?? []), "tabs"])];
  writeFileSync(file, JSON.stringify(m, null, 2));
  ext = copy;
}
const profile = join("/tmp", `gifdeck-profile-${Date.now()}`);
const context = await chromium.launchPersistentContext(profile, {
  // Branded Chrome dropped --load-extension; Playwright's own Chromium build
  // still honours it.
  executablePath: process.env.GIFDECK_CHROME || undefined,
  // Playwright's own headless flag disables extensions; ask Chrome for its
  // new headless mode directly instead.
  headless: false,
  viewport: { width: plan.width ?? 400, height: plan.height ?? 600 },
  deviceScaleFactor: plan.scale ?? 2,
  // Playwright disables extensions by default; keep those flags out.
  ignoreDefaultArgs: ["--disable-extensions",
                      "--disable-component-extensions-with-background-pages"],
  args: ["--headless=new", `--disable-extensions-except=${ext}`,
         `--load-extension=${ext}`],
});

// Chrome derives an unpacked extension's id from the absolute path it was
// loaded from: sha256 of the path, first 16 bytes, each nibble mapped onto
// a-p. The service worker may not have started yet, so compute it instead of
// waiting for one.
const digest = createHash("sha256").update(ext).digest("hex").slice(0, 32);
const fallback = [...digest].map((c) => "abcdefghijklmnop"[parseInt(c, 16)]).join("");
const worker = context.serviceWorkers()[0];
let id = worker ? new URL(worker.url()).host : fallback;
{
  // chrome://extensions-internals is a JSON dump of what Chrome actually
  // loaded, which beats guessing at the id.
  const probe = await context.newPage();
  try {
    await probe.goto("chrome://extensions-internals", { waitUntil: "domcontentloaded" });
    const text = await probe.locator("body").innerText();
    const loaded = JSON.parse(text);
    const mine = loaded.find((e) => (e.path || "").replace(/\/$/, "") === ext);
    if (mine?.id) id = mine.id;
    console.log("loaded extensions:", loaded.map((e) => `${e.id} ${e.path}`).join(" | "));
  } catch (e) {
    console.log("extensions-internals unreadable:", e.message.split("\n")[0]);
  }
  await probe.close();
}
console.log("extension id", id);

// A popup asks for the active tab of its own window, which in a plain tab is
// itself. Open the real page first, focus it, then reload the popup: the
// query then finds the page, and the screenshot still comes from the popup.
let site = null;
if (plan.site) {
  site = await context.newPage();
  await site.goto(plan.site, { waitUntil: "domcontentloaded" }).catch(
    (e) => console.log(`  site load: ${e.message.split("\n")[0]}`));
}

// page: null in the plan means the extension has no popup to open and the
// demo is the page itself.
const page = plan.page === null ? site : await context.newPage();
if (site && page !== site) {
  // A real toolbar popup runs over the page you were looking at. Opened as a
  // tab it is its own active tab, so point the lookup at the real page; every
  // scan after that runs against that page for real.
  await page.addInitScript(() => {
    const real = chrome.tabs.query.bind(chrome.tabs);
    chrome.tabs.query = async (info) => {
      const all = await real({});
      const self = await chrome.tabs.getCurrent();
      const web = all.find((t) => /^https?:/.test(t.url || ""))
        ?? all.find((t) => t.id !== self?.id);
      return web ? [web] : real(info);
    };
  });
}
if (page !== site) {
  await page.goto(`chrome-extension://${id}/${plan.page ?? "popup.html"}`,
                  { waitUntil: "domcontentloaded" });
}
if (plan.storage) {
  // Seed the extension's own storage so the popup has something to render.
  // What it then draws is its real UI over that data.
  await page.evaluate((data) => chrome.storage.local.set(data), plan.storage);
}
if (plan.syncStorage) {
  // Same, for extensions that keep their settings in sync storage. Seeding the
  // starting state matters when the thing being demonstrated is a change: an
  // extension that is on by default has nothing to show you turning on.
  await page.evaluate((data) => chrome.storage.sync.set(data), plan.syncStorage);
}
// Some popups refresh from a backend on open and fall back to a signed-out
// view. With offline set, the cached state they were seeded with is what
// stays on screen.
if (plan.offline) await context.setOffline(true);
if ((site || plan.storage || plan.syncStorage) && page !== site) {
  if (site) await site.bringToFront();
  await page.reload({ waitUntil: "domcontentloaded" });
}
await page.waitForTimeout(plan.settle ?? 1200);

const manifest = [];
let index = 0;
// Which page the GIF is of. "site": the page, for an extension whose work
// shows up there. "both": the page with the popup laid over it, which is what
// the user is actually looking at when they click something in a toolbar
// popup, and the only honest framing for an extension that changes the page it
// is opened over. Default: the popup alone.
const both = plan.capture === "both" && site && page !== site;
const shot = (plan.capture === "site" || both) && site ? site : page;

// Where the popup sits on the page, top-right with a margin, as Chrome hangs
// it under the toolbar. Fixed for the whole run so the overlay does not move
// between frames.
// Screenshots come out at deviceScaleFactor, but boundingBox() answers in CSS
// pixels. compose.py works on the image, so every coordinate handed to it is
// multiplied up here rather than left for it to guess at.
const scale = plan.scale ?? 2;
const margin = plan.overlayMargin ?? 16;
const overlayAt = both
  ? [((plan.width ?? 1280) - (plan.popupWidth ?? 400) - margin) * scale, margin * scale]
  : null;
if (both) {
  await page.setViewportSize({
    width: plan.popupWidth ?? 400,
    height: plan.popupHeight ?? 600,
  });
}

for (const step of plan.steps) {
  if (shot.isClosed()) { console.log("  page closed, stopping"); break; }
  const act = step.on === "site" && site ? site : page;
  if (step.click) await act.click(step.click, { timeout: 5000 }).catch(
    (e) => console.log(`  skip click ${step.click}: ${e.message.split("\n")[0]}`));
  if (step.fill) await act.fill(step.fill[0], step.fill[1]).catch(() => {});
  if (step.eval) await act.evaluate(step.eval).catch(() => {});
  await shot.waitForTimeout(step.wait ?? 700);

  const png = `${String(index).padStart(2, "0")}-${step.name}.png`;
  await shot.screenshot({ path: join(out, png) });

  // The popup is shot separately and pasted on by compose.py, because the two
  // live in different tabs and no single screenshot can hold both.
  let overlay = null;
  if (both) {
    overlay = `${String(index).padStart(2, "0")}-${step.name}.popup.png`;
    await page.screenshot({ path: join(out, overlay) });
  }

  let cursor = null;
  if (step.target) {
    // On the page itself the box is already in the frame being shot. In the
    // popup it has to be shifted by wherever the overlay is pasted.
    const onSite = step.targetOn === "site";
    const where = onSite && site ? site : (both ? page : shot);
    const box = await where.locator(step.target).first().boundingBox().catch(() => null);
    if (box) {
      const [dx, dy] = both && !onSite ? overlayAt : [0, 0];
      cursor = [Math.round((box.x + box.width / 2) * scale) + dx,
                Math.round((box.y + box.height / 2) * scale) + dy];
    }
  }
  manifest.push({ name: step.name, png, overlay, overlayAt, cursor, scale,
                  click: Boolean(step.click || step.fill), hold: step.hold ?? 10 });
  console.log(`  ${png}${overlay ? " + popup" : ""}${cursor ? ` @ ${cursor}` : ""}`);
  index++;
}

writeFileSync(join(out, "manifest.json"), JSON.stringify(manifest, null, 1));
await context.close();
rmSync(profile, { recursive: true, force: true });
console.log(`${manifest.length} states -> ${out}`);
