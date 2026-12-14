// Bid Cost Test: sends one bid set (PDF) to the Claude API and shows what that run cost.
// The mechanical sheets also go as sharp, zoomed-in image tiles (see zoom.js), because the API
// shrinks each PDF page to one small image and small print on big drawing sheets gets misread.
// Secrets (Replit > Tools > Secrets): ANTHROPIC_API_KEY and APP_PASSWORD. Never put them in this file.

import express from "express";
import multer from "multer";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import Anthropic, { toFile } from "@anthropic-ai/sdk";
import { SYSTEM_PROMPT, USER_PROMPT, ZOOM_INTRO } from "./prompts.js";
import { findSheets, renderTiles, DETAIL, DEFAULT_DETAIL } from "./zoom.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// ---- Prices, dollars per million tokens (edit here if Anthropic changes them) ----
const PRICES = {
  "claude-fable-5-2": { label: "Fable 5.2", input: 8.0, output: 40.0, cacheWrite: 10.0, cacheRead: 0.2 },
  "claude-opus-5-5": { label: "Opus 5.5", input: 4.0, output: 20.0, cacheWrite: 5.0, cacheRead: 0.2 },
};
const DEFAULT_MODEL = "claude-fable-5-2";
const EFFORTS = ["low", "medium", "high", "xhigh", "max"];
const DEFAULT_EFFORT = "high";
const MAX_TOKENS = 64000;
const FILE_EXPIRY_SECONDS = 86400; // Anthropic deletes its copies of the PDF and the tiles after a day
const COUNT_BATCH_BYTES = 24 * 1024 * 1024; // each free-count request must stay under the API's 32 MB limit

const PORT = Number(process.env.PORT) || 3000;
const DATA_DIR = path.join(__dirname, "data");
const RUNS_LOG = path.join(DATA_DIR, "runs.jsonl");
fs.mkdirSync(DATA_DIR, { recursive: true });

// The client is made only when needed, so the page still loads without a key.
let client = null;
function getClient() {
  if (!process.env.ANTHROPIC_API_KEY) {
    const err = new Error("Add ANTHROPIC_API_KEY in Secrets first.");
    err.status = 503;
    throw err;
  }
  if (!client) client = new Anthropic({ timeout: 30 * 60 * 1000 }); // reads ANTHROPIC_API_KEY itself
  return client;
}

// ---- State held in memory for this session ----
// current: { fileId, name, sizeBytes, pages, sheets: [{page, sheet, mechanical}] }
let current = null;
let pdfBytes = null; // the PDF itself, kept to make zoom tiles and for the free count
// zoom: { state: "idle"|"working"|"ready"|"error", plan: [{ page, detail }], done, total, tiles: [...], error }
// Each zoomed page has its own detail level, so the duct plan can be sharper than the schedules.
let zoom = { state: "idle", plan: [], done: 0, total: 0, tiles: [] };
let zoomGeneration = 0; // a newer zoom request makes an older one stop
let job = null; // the one run allowed at a time
const runs = loadRuns();

function loadRuns() {
  try {
    return fs
      .readFileSync(RUNS_LOG, "utf8")
      .split("\n")
      .filter(Boolean)
      .map((l) => JSON.parse(l));
  } catch {
    return [];
  }
}

// ---- Password check on every /api route ----
function passwordsMatch(given, expected) {
  const a = crypto.createHash("sha256").update(String(given)).digest();
  const b = crypto.createHash("sha256").update(String(expected)).digest();
  return crypto.timingSafeEqual(a, b);
}

function requirePassword(req, res, next) {
  const expected = process.env.APP_PASSWORD;
  if (!expected) return res.status(503).json({ error: "Add APP_PASSWORD in Secrets first." });
  const given = req.get("x-app-password") || "";
  if (!passwordsMatch(given, expected)) return res.status(401).json({ error: "Wrong password." });
  next();
}

// ---- Helpers ----
function pickModel(m) {
  return PRICES[m] ? m : DEFAULT_MODEL;
}
function pickEffort(e) {
  return EFFORTS.includes(e) ? e : DEFAULT_EFFORT;
}
function pickDetail(d) {
  return DETAIL[d] ? d : DEFAULT_DETAIL;
}
function planText(plan) {
  return plan.map((p) => `p${p.page} ${p.detail}`).join(", ");
}

function tileLabel(t) {
  const sheet = t.sheet ? `Sheet ${t.sheet} (PDF page ${t.page})` : `PDF page ${t.page}`;
  return `${sheet}, zoomed tile row ${t.row} of ${t.rows}, column ${t.col} of ${t.cols} (row 1 is the top, column 1 is the left), drawn at about ${t.dpi} pixels per inch of the printed sheet.`;
}

function zoomPublic() {
  const { state, plan, done, total, error, rendered } = zoom;
  const tokens = zoom.tiles.reduce((s, t) => s + t.tokens, 0);
  const perPage = plan.map(({ page, detail }) => {
    const mine = zoom.tiles.filter((t) => t.page === page);
    return { page, detail, tiles: mine.length, tokens: mine.reduce((s, t) => s + t.tokens, 0) };
  });
  return {
    state,
    plan,
    pages: plan.map((p) => p.page),
    perPage,
    done,
    total,
    rendered: rendered || 0,
    error,
    tiles: zoom.tiles.length,
    tileTokens: tokens,
  };
}

// The content of the one user message. Images can be uploaded files (run) or base64 (count).
// imageMode: "file" | "none"   pdfMode: "file" | "base64"
function buildContent({ pdfMode, imageMode }) {
  const pdfSource =
    pdfMode === "base64"
      ? { type: "base64", media_type: "application/pdf", data: pdfBytes.toString("base64") }
      : { type: "file", file_id: current.fileId };
  const content = [{ type: "document", source: pdfSource, title: current.name }];
  if (zoom.state === "ready" && zoom.tiles.length) {
    content.push({ type: "text", text: ZOOM_INTRO });
    for (const t of zoom.tiles) {
      content.push({ type: "text", text: tileLabel(t) });
      if (imageMode === "file") content.push({ type: "image", source: { type: "file", file_id: t.fileId } });
    }
  }
  content.push({ type: "text", text: USER_PROMPT });
  return content;
}

function costOf(model, usage) {
  const p = PRICES[model] || PRICES[DEFAULT_MODEL];
  const rows = [
    { kind: "Input", tokens: usage.input_tokens || 0, rate: p.input },
    { kind: "Cache write", tokens: usage.cache_creation_input_tokens || 0, rate: p.cacheWrite },
    { kind: "Cache read", tokens: usage.cache_read_input_tokens || 0, rate: p.cacheRead },
    { kind: "Output (includes thinking)", tokens: usage.output_tokens || 0, rate: p.output },
  ].map((r) => ({ ...r, dollars: (r.tokens * r.rate) / 1e6 }));
  const total = rows.reduce((s, r) => s + r.dollars, 0);
  return { rows, total };
}

function friendlyError(err) {
  if (err instanceof Anthropic.AuthenticationError) return "The API key was refused. Check ANTHROPIC_API_KEY in Secrets.";
  if (err instanceof Anthropic.PermissionDeniedError) return "This API key isn't allowed to do that (permission denied).";
  if (err instanceof Anthropic.RateLimitError) return "Rate limit reached. Wait a minute and try again.";
  if (err instanceof Anthropic.BadRequestError) return `The API refused the request: ${err.message}`;
  if (err instanceof Anthropic.APIConnectionError) return "Couldn't reach the Anthropic API. Try again.";
  if (err instanceof Anthropic.APIError) return `API error ${err.status ?? ""}: ${err.message}`;
  return err?.message || "Something went wrong.";
}

// Makes the zoom tiles for the planned pages and uploads them to the Files API, in the background.
// plan: [{ page, detail }]
async function prepareZoom(plan) {
  const gen = ++zoomGeneration;
  plan = plan.filter((p) => DETAIL[p.detail] && DETAIL[p.detail].grid > 0);
  zoom = { state: "working", plan, done: 0, total: 0, tiles: [] };
  try {
    if (!plan.length) {
      zoom.state = "ready";
      return;
    }
    const byPage = Object.fromEntries(current.sheets.map((s) => [s.page, s.sheet]));
    await new Promise((r) => setImmediate(r)); // let the upload request answer first
    const tiles = [];
    for (const item of plan) {
      // one page at a time, so the page can still check on progress while images are drawn
      tiles.push(...renderTiles(pdfBytes, [item], byPage));
      zoom.rendered = (zoom.rendered || 0) + 1;
      await new Promise((r) => setImmediate(r));
      if (gen !== zoomGeneration) return;
    }
    zoom.total = tiles.length;
    const c = getClient();
    let next = 0;
    async function worker() {
      while (next < tiles.length) {
        const t = tiles[next++];
        const name = `p${t.page}-r${t.row}c${t.col}.png`;
        const up = await c.files.upload({
          file: await toFile(t.png, name, { type: "image/png" }),
          expires_in_seconds: FILE_EXPIRY_SECONDS,
        });
        if (gen !== zoomGeneration) return;
        t.fileId = up.id;
        zoom.done++;
      }
    }
    await Promise.all([worker(), worker(), worker(), worker()]);
    if (gen !== zoomGeneration) return;
    zoom.tiles = tiles;
    zoom.state = "ready";
  } catch (err) {
    if (gen !== zoomGeneration) return;
    zoom.state = "error";
    zoom.error = friendlyError(err);
  }
}

function zoomBusy(res) {
  if (zoom.state === "working") {
    res.status(409).json({ error: "Zoom images are still being made. Wait a moment." });
    return true;
  }
  if (zoom.state === "error") {
    res.status(409).json({ error: `Zoom images failed: ${zoom.error} Press "Remake zoom images" to try again.` });
    return true;
  }
  return false;
}

// ---- App ----
const app = express();
app.use(express.json());
app.use(express.static(path.join(__dirname, "public")));

const upload = multer({
  dest: path.join(os.tmpdir(), "bid-cost-test"),
  limits: { fileSize: 100 * 1024 * 1024 },
});

app.use("/api", requirePassword);

app.get("/api/config", (req, res) => {
  res.json({
    models: Object.entries(PRICES).map(([id, p]) => ({ id, label: p.label })),
    defaultModel: DEFAULT_MODEL,
    efforts: EFFORTS,
    defaultEffort: DEFAULT_EFFORT,
    details: Object.entries(DETAIL).map(([id, d]) => ({ id, label: d.label, grid: d.grid })),
    defaultDetail: DEFAULT_DETAIL,
    keySet: Boolean(process.env.ANTHROPIC_API_KEY),
    current,
    zoom: zoomPublic(),
    runs,
  });
});

app.post("/api/upload", upload.single("pdf"), async (req, res) => {
  const tmp = req.file?.path;
  try {
    if (!req.file) return res.status(400).json({ error: "Choose a PDF first." });
    if (job?.state === "running") return res.status(409).json({ error: "Wait for the current run to finish." });
    const bytes = fs.readFileSync(tmp);
    let sheets;
    try {
      sheets = findSheets(bytes);
    } catch {
      return res.status(400).json({ error: "That file doesn't open as a PDF." });
    }
    const uploaded = await getClient().files.upload({
      file: await toFile(fs.createReadStream(tmp), req.file.originalname, { type: "application/pdf" }),
      expires_in_seconds: FILE_EXPIRY_SECONDS,
    });
    pdfBytes = bytes;
    current = {
      fileId: uploaded.id,
      name: req.file.originalname,
      sizeBytes: req.file.size,
      pages: sheets.length,
      sheets: sheets.map(({ page, sheet, mechanical, suggested }) => ({ page, sheet, mechanical, suggested })),
    };
    // Mechanical sheets are zoomed by default: the duct floor plan at the sharpest level, the rest at normal.
    prepareZoom(sheets.filter((s) => s.suggested !== "off").map((s) => ({ page: s.page, detail: s.suggested })));
    res.json({ current, zoom: zoomPublic() });
  } catch (err) {
    res.status(err.status === 503 ? 503 : 500).json({ error: friendlyError(err) });
  } finally {
    if (tmp) fs.rm(tmp, { force: true }, () => {});
  }
});

// Changes which pages are zoomed and each page's detail level.
// Body: { plan: [{ page, detail }] }  (also takes the older { pages: [..], detail } form)
app.post("/api/zoom", (req, res) => {
  if (!current) return res.status(400).json({ error: "Upload a PDF first." });
  if (job?.state === "running") return res.status(409).json({ error: "Wait for the current run to finish." });
  let raw = Array.isArray(req.body?.plan) ? req.body.plan : null;
  if (!raw) {
    const pages = Array.isArray(req.body?.pages) ? req.body.pages : [];
    raw = pages.map((page) => ({ page, detail: req.body?.detail }));
  }
  const byPage = new Map();
  for (const item of raw) {
    const page = Number(item?.page);
    if (!Number.isInteger(page) || page < 1 || page > current.pages) continue;
    const detail = item?.detail === "off" ? "off" : pickDetail(item?.detail);
    byPage.set(page, detail);
  }
  const plan = [...byPage.entries()]
    .filter(([, d]) => d !== "off")
    .sort((a, b) => a[0] - b[0])
    .map(([page, detail]) => ({ page, detail }));
  if (plan.length > 12) return res.status(400).json({ error: "Pick 12 pages or fewer to zoom." });
  try {
    getClient();
  } catch (err) {
    return res.status(503).json({ error: err.message });
  }
  prepareZoom(plan);
  res.json({ zoom: zoomPublic() });
});

// Free: counts the input tokens the run would send. The counting endpoint can't read uploaded
// files, so it gets the PDF and the tiles themselves, split over a few requests to stay under
// the size limit, and the parts are added up.
app.post("/api/count", async (req, res) => {
  try {
    if (!current) return res.status(400).json({ error: "Upload a PDF first." });
    if (zoomBusy(res)) return;
    const c = getClient();
    const model = pickModel(req.body?.model);
    if (pdfBytes.length * 1.34 > COUNT_BATCH_BYTES) {
      return res.status(400).json({ error: "This PDF is too big for the free count (over about 18 MB). The run itself can still handle it." });
    }
    // 1) everything except the tile images
    const main = await c.messages.countTokens({
      model,
      system: SYSTEM_PROMPT,
      messages: [{ role: "user", content: buildContent({ pdfMode: "base64", imageMode: "none" }) }],
    });
    let total = main.input_tokens;
    let imageTokens = 0;
    // 2) the tile images, in batches, minus the cost of an empty message each time
    if (zoom.tiles.length) {
      const base = await c.messages.countTokens({ model, messages: [{ role: "user", content: [{ type: "text", text: "." }] }] });
      let batch = [];
      let size = 0;
      const flush = async () => {
        if (!batch.length) return;
        const r = await c.messages.countTokens({
          model,
          messages: [{ role: "user", content: [...batch, { type: "text", text: "." }] }],
        });
        imageTokens += r.input_tokens - base.input_tokens;
        batch = [];
        size = 0;
      };
      for (const t of zoom.tiles) {
        const b64 = t.png.toString("base64");
        if (size + b64.length > COUNT_BATCH_BYTES) await flush();
        batch.push({ type: "image", source: { type: "base64", media_type: "image/png", data: b64 } });
        size += b64.length;
      }
      await flush();
      total += imageTokens;
    }
    const p = PRICES[model];
    res.json({
      model,
      inputTokens: total,
      imageTokens,
      tiles: zoom.tiles.length,
      inputDollars: (total * p.input) / 1e6,
    });
  } catch (err) {
    res.status(err.status === 503 ? 503 : 500).json({ error: friendlyError(err) });
  }
});

// Spends credits: starts one run in the background; the page polls /api/status.
app.post("/api/run", (req, res) => {
  if (!current) return res.status(400).json({ error: "Upload a PDF first." });
  if (job?.state === "running") return res.status(409).json({ error: "A run is already going." });
  if (zoomBusy(res)) return;
  let c;
  try {
    c = getClient();
  } catch (err) {
    return res.status(503).json({ error: err.message });
  }
  const model = pickModel(req.body?.model);
  const effort = pickEffort(req.body?.effort);
  job = {
    state: "running",
    phase: "sending",
    model,
    effort,
    file: { name: current.name, pages: current.pages },
    zoomPages: zoom.plan.map((p) => p.page),
    zoomDetail: planText(zoom.plan),
    zoomTiles: zoom.tiles.length,
    startedAt: Date.now(),
    textChars: 0,
  };
  res.json({ started: true });
  runJob(c, job).catch(() => {});
});

async function runJob(c, j) {
  try {
    const stream = c.messages.stream({
      model: j.model,
      max_tokens: MAX_TOKENS,
      output_config: { effort: j.effort },
      system: SYSTEM_PROMPT,
      messages: [{ role: "user", content: buildContent({ pdfMode: "file", imageMode: "file" }) }],
    });
    // Live progress: the token total only arrives at the end, so show the phase and an estimate.
    stream.on("streamEvent", (ev) => {
      if (ev.type === "message_start") j.phase = "reading";
      if (ev.type === "content_block_start") {
        if (ev.content_block?.type === "thinking") j.phase = "thinking";
        if (ev.content_block?.type === "text") j.phase = "writing";
      }
      if (ev.type === "content_block_delta" && ev.delta?.type === "text_delta") j.textChars += ev.delta.text.length;
    });
    const msg = await stream.finalMessage();
    const seconds = (Date.now() - j.startedAt) / 1000;
    const text = msg.content
      .filter((b) => b.type === "text")
      .map((b) => b.text)
      .join("\n\n");
    const cost = costOf(j.model, msg.usage || {});
    const notes = [];
    if (msg.stop_reason === "refusal") {
      notes.push(`Claude declined this request${msg.stop_details?.category ? ` (${msg.stop_details.category})` : ""}.`);
    }
    if (msg.stop_reason === "max_tokens") notes.push("The answer was cut off at the output limit.");
    Object.assign(j, {
      state: "done",
      phase: "done",
      seconds,
      modelUsed: msg.model,
      stopReason: msg.stop_reason,
      usage: msg.usage,
      cost,
      text,
      notes,
    });
    const record = {
      at: new Date().toISOString(),
      file: j.file.name,
      pages: j.file.pages,
      model: msg.model,
      effort: j.effort,
      zoomPages: j.zoomPages,
      zoomDetail: j.zoomDetail,
      zoomTiles: j.zoomTiles,
      inputTokens: msg.usage?.input_tokens || 0,
      outputTokens: msg.usage?.output_tokens || 0,
      cacheWriteTokens: msg.usage?.cache_creation_input_tokens || 0,
      cacheReadTokens: msg.usage?.cache_read_input_tokens || 0,
      dollars: Number(cost.total.toFixed(4)),
      seconds: Number(seconds.toFixed(1)),
      stopReason: msg.stop_reason,
    };
    runs.push(record);
    fs.appendFileSync(RUNS_LOG, JSON.stringify(record) + "\n");
  } catch (err) {
    Object.assign(j, { state: "error", error: friendlyError(err), seconds: (Date.now() - j.startedAt) / 1000 });
  }
}

app.get("/api/status", (req, res) => {
  const z = zoomPublic();
  if (!job) return res.json({ state: "idle", zoom: z });
  const { state, phase, model, effort, file, zoomTiles, startedAt, textChars, seconds, modelUsed, stopReason, usage, cost, text, notes, error } =
    job;
  res.json({
    state,
    phase,
    model,
    effort,
    file,
    zoomTiles,
    elapsed: state === "running" ? (Date.now() - startedAt) / 1000 : seconds,
    answerTokensEstimate: Math.round(textChars / 4),
    modelUsed,
    stopReason,
    usage,
    cost,
    text,
    notes,
    error,
    runs,
    zoom: z,
  });
});

app.listen(PORT, "0.0.0.0", () => {
  console.log(`Bid Cost Test listening on port ${PORT}`);
  if (!process.env.APP_PASSWORD) console.log("APP_PASSWORD is not set: every /api route will refuse requests.");
  if (!process.env.ANTHROPIC_API_KEY) console.log("ANTHROPIC_API_KEY is not set: uploads and runs will be refused.");
});
