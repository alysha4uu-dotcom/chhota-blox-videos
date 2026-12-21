#!/usr/bin/env node
// Save stills of an episode page: node shot.mjs <episode.html> <out-prefix> <t1,t2,...|thumb>
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startStaticServer } from "../core/render/server.mjs";
import { launchHeadlessBrowser, resolveTargetUrl } from "../core/render/browser.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const [html, prefix, spec] = process.argv.slice(2);
const thumb = spec === "thumb";
const times = thumb ? [0] : spec.split(",").map(Number);
const resolved = resolveTargetUrl(html, "", ROOT);
const srv = await startStaticServer({ rootDir: ROOT, extraMount: resolved.extraMount });
const browser = await launchHeadlessBrowser();
try {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const page = await ctx.newPage();
  page.on("pageerror", (e) => console.error("PAGE ERROR:", e.message));
  page.on("console", (m) => { if (m.type() === "error") console.error("CONSOLE:", m.text()); });
  await page.goto(`${srv.baseUrl}${resolved.urlPath}?aspect=16:9&capture=1${thumb ? "&thumb=1" : ""}`, { waitUntil: "networkidle" });
  await page.waitForFunction(() => window.READY === true, null, { timeout: 20000 });
  for (const t of times) {
    await page.evaluate((s) => window.seekTo(s), t);
    const buf = await page.screenshot({ type: "jpeg", quality: 90 });
    const out = thumb ? `${prefix}.jpg` : `${prefix}_${String(t).replace(".", "_")}.jpg`;
    fs.writeFileSync(out, buf); console.log(out);
  }
} finally { await browser.close(); await srv.close(); }
