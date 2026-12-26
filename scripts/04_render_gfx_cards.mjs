#!/usr/bin/env node
/**
 * Render bright 2026 Intro, all 11 active Month Chapter Cards (with hero photo thumbnails),
 * and Outro from recap-scene/index.html (1080x1920 @ 30fps, H.264 yuv420p, -an).
 *
 * Uses `seek2mp4` (--daemon, async HTTP server) automatically when installed for ~3-7x faster
 * card rendering (and optional --subframes N motion blur). Falls back cleanly to the
 * explainer-video Playwright renderer if seek2mp4 is not available.
 */
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { spawn, spawnSync } from "node:child_process";
import { pathToFileURL } from "node:url";

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const EXPLAINER_ROOT = path.join(os.homedir(), ".cache", "doorlessai", "explainer-video");
const TIMELINE_PATH = path.join(ROOT, "work", "timeline.json");
const SEG_DIR = path.join(ROOT, "work", "segments");

const { startStaticServer } = await import(pathToFileURL(path.join(EXPLAINER_ROOT, "core", "render", "server.mjs")).href);
const { renderExplainer } = await import(pathToFileURL(path.join(EXPLAINER_ROOT, "core", "render", "render-video.mjs")).href);
const { launchHeadlessBrowser } = await import(pathToFileURL(path.join(EXPLAINER_ROOT, "core", "render", "browser.mjs")).href);

function copyDir(src, dst) {
  fs.mkdirSync(dst, { recursive: true });
  for (const name of fs.readdirSync(src)) {
    fs.copyFileSync(path.join(src, name), path.join(dst, name));
  }
}

function titleCase(s) {
  return String(s || "").trim().toLowerCase().replace(/^./, (c) => c.toUpperCase());
}

function findSeek2Mp4() {
  if (process.env.FORCE_PLAYWRIGHT === "1") return null;
  const candidates = [
    process.env.SEEK2MP4_BIN,
    "seek2mp4",
    "/tmp/seek2mp4-bench/node_modules/.bin/seek2mp4",
    path.join(os.homedir(), ".cache", "seek2mp4", "node_modules", ".bin", "seek2mp4"),
  ].filter(Boolean);

  for (const bin of candidates) {
    try {
      const r = spawnSync(bin, ["--version"], { stdio: "pipe", encoding: "utf-8" });
      if (r.status === 0) return bin;
    } catch {
      // ignore missing binary
    }
  }
  return null;
}

function runAsync(cmd, args) {
  return new Promise((resolve, reject) => {
    const p = spawn(cmd, args, { stdio: "inherit" });
    p.on("error", reject);
    p.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`${cmd} exited with code ${code}`))));
  });
}

function parseSubframes() {
  const idx = process.argv.indexOf("--subframes");
  if (idx !== -1 && process.argv[idx + 1]) {
    const n = Number(process.argv[idx + 1]);
    if (Number.isFinite(n) && n >= 1 && n <= 16) return Math.round(n);
  }
  return 1;
}

async function main() {
  fs.mkdirSync(SEG_DIR, { recursive: true });
  const tl = JSON.parse(fs.readFileSync(TIMELINE_PATH, "utf-8"));
  const cardSegs = tl.segments.filter((s) => s.type.startsWith("card_"));
  const subframes = parseSubframes();

  const projDir = path.join(EXPLAINER_ROOT, "projects", "recap-2026");
  fs.mkdirSync(projDir, { recursive: true });
  fs.copyFileSync(path.join(ROOT, "recap-scene", "index.html"), path.join(projDir, "index.html"));
  copyDir(path.join(ROOT, "assets", "fonts"), path.join(projDir, "fonts"));
  copyDir(path.join(ROOT, "assets", "thumbs"), path.join(projDir, "thumbs"));

  const s2mBin = findSeek2Mp4();
  const tStart = performance.now();

  if (s2mBin) {
    console.log(`Rendering ${cardSegs.length} bright 2026 graphic cards via seek2mp4 --daemon (subframes=${subframes})...`);
    const srv = await startStaticServer({ rootDir: EXPLAINER_ROOT });
    try {
      for (const seg of cardSegs) {
        const outMp4 = path.join(SEG_DIR, `${seg.id}.mp4`);
        const cp = seg.card_params || {};
        let q = "";
        if (seg.type === "card_intro") {
          q = `card=intro&dur=${seg.duration}`;
        } else if (seg.type === "card_outro") {
          q = `card=outro&dur=${seg.duration}`;
        } else if (seg.type === "card_month") {
          q = `card=month&mf=${encodeURIComponent(titleCase(cp.month_full))}&mn=${cp.month_num}&act=${cp.act}&dur=${seg.duration}`;
        }
        const url = `${srv.baseUrl}/projects/recap-2026/index.html?${q}&aspect=9:16&capture=1`;
        console.log(`  -> ${seg.id} (${seg.duration}s)`);
        const args = [
          "render", url,
          "--daemon",
          "-o", outMp4,
          "--width", "1080", "--height", "1920",
          "--fps", "30", "--duration", String(seg.duration),
          "--crf", "16", "--preset", "fast",
          "--seek", "custom",
        ];
        if (subframes > 1) {
          args.push("--subframes", String(subframes));
        }
        await runAsync(s2mBin, args);
      }
    } finally {
      try {
        await runAsync(s2mBin, ["daemon", "stop"]);
      } catch {
        // daemon may already have exited
      }
      srv.close();
    }
    console.log(`ALL GRAPHIC CARDS RENDERED via seek2mp4 in ${((performance.now() - tStart) / 1000).toFixed(1)}s!`);
    return;
  }

  console.log(`Rendering ${cardSegs.length} bright 2026 graphic cards via explainer-video Playwright (fallback)...`);
  const browser = await launchHeadlessBrowser();
  try {
    for (const seg of cardSegs) {
      const outMp4 = path.join(SEG_DIR, `${seg.id}.mp4`);
      const cp = seg.card_params || {};
      let q = "";
      if (seg.type === "card_intro") {
        q = `card=intro&dur=${seg.duration}`;
      } else if (seg.type === "card_outro") {
        q = `card=outro&dur=${seg.duration}`;
      } else if (seg.type === "card_month") {
        q = `card=month&mf=${encodeURIComponent(titleCase(cp.month_full))}&mn=${cp.month_num}&act=${cp.act}&dur=${seg.duration}`;
      }
      const target = `${path.join(projDir, "index.html")}?${q}`;
      console.log(`  -> ${seg.id} (${seg.duration}s) [${q}]`);
      await renderExplainer({
        target,
        aspect: "9:16",
        fps: 30,
        duration: seg.duration,
        outMp4,
        browserInstance: browser,
      });
    }
  } finally {
    await browser.close();
  }
  console.log(`ALL GRAPHIC CARDS RENDERED via Playwright in ${((performance.now() - tStart) / 1000).toFixed(1)}s!`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
