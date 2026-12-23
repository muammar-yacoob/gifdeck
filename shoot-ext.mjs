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
import { mkdirSync, writeFileSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";
import { createHash } from "node:crypto";

const plan = JSON.parse(await Bun.file(process.argv[2]).text());
const out = resolve(process.argv[3]);
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });

const ext = resolve(plan.extension);
const profile = join("/tmp", `gifdeck-profile-${Date.now()}`);
const context = await chromium.launchPersistentContext(profile, {
  channel: "chrome",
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

const page = await context.newPage();
await page.goto(`chrome-extension://${id}/${plan.page ?? "popup.html"}`,
                { waitUntil: "domcontentloaded" });
await page.waitForTimeout(plan.settle ?? 1200);

const manifest = [];
let index = 0;
for (const step of plan.steps) {
  if (step.click) await page.click(step.click, { timeout: 5000 }).catch(
    (e) => console.log(`  skip click ${step.click}: ${e.message.split("\n")[0]}`));
  if (step.fill) await page.fill(step.fill[0], step.fill[1]).catch(() => {});
  if (step.eval) await page.evaluate(step.eval).catch(() => {});
  await page.waitForTimeout(step.wait ?? 700);

  const png = `${String(index).padStart(2, "0")}-${step.name}.png`;
  await page.screenshot({ path: join(out, png) });

  let cursor = null;
  if (step.target) {
    const box = await page.locator(step.target).first().boundingBox().catch(() => null);
    if (box) cursor = [Math.round(box.x + box.width / 2),
                       Math.round(box.y + box.height / 2)];
  }
  manifest.push({ name: step.name, png, cursor,
                  click: Boolean(step.click || step.fill), hold: step.hold ?? 10 });
  console.log(`  ${png}${cursor ? ` @ ${cursor}` : ""}`);
  index++;
}

writeFileSync(join(out, "manifest.json"), JSON.stringify(manifest, null, 1));
await context.close();
rmSync(profile, { recursive: true, force: true });
console.log(`${manifest.length} states -> ${out}`);
