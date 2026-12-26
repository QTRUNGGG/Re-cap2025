#!/usr/bin/env node
/**
 * Render bright 2026 Intro, all 11 active Month Chapter Cards (with hero photo thumbnails),
 * and Outro via the explainer-video deterministic renderer (1080x1920 @ 30fps, H.264 yuv420p, -an).
 */
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { pathToFileURL } from "node:url";

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const EXPLAINER_ROOT = path.join(os.homedir(), ".cache", "doorlessai", "explainer-video");
const TIMELINE_PATH = path.join(ROOT, "work", "timeline.json");
const SEG_DIR = path.join(ROOT, "work", "segments");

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

async function main() {
  fs.mkdirSync(SEG_DIR, { recursive: true });
  const tl = JSON.parse(fs.readFileSync(TIMELINE_PATH, "utf-8"));
  const cardSegs = tl.segments.filter((s) => s.type.startsWith("card_"));
  console.log(`Rendering ${cardSegs.length} bright 2026 graphic cards (9:16 @ 30fps)...`);

  const projDir = path.join(EXPLAINER_ROOT, "projects", "recap-2026");
  fs.mkdirSync(projDir, { recursive: true });
  fs.copyFileSync(path.join(ROOT, "recap-scene", "index.html"), path.join(projDir, "index.html"));
  copyDir(path.join(ROOT, "assets", "fonts"), path.join(projDir, "fonts"));
  copyDir(path.join(ROOT, "assets", "thumbs"), path.join(projDir, "thumbs"));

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
  console.log("ALL BRIGHT GRAPHIC CARDS RENDERED SUCCESSFULLY!");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
