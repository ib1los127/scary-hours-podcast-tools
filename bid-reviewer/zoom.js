// Finds the mechanical sheets in a bid set and renders them as sharp, zoomed-in image tiles.
// Why: the API shrinks each PDF page to one small image, so duct sizes and counts on big
// drawing sheets get misread. Tiles let Claude read each part of the sheet at full detail.

import * as mupdf from "mupdf";

// Largest tile the newest models read without shrinking it: up to 2576 px on the long edge
// and 4784 image tokens, where tokens = ceil(width/28) * ceil(height/28). 2240 x 1568 = 4,480 tokens.
export const TILE_LONG = 2240;
export const TILE_SHORT = 1568;
const OVERLAP = 120; // pixels shared by neighbouring tiles, so nothing is cut in half at an edge

// Detail levels: how many tiles across and down a sheet is split into. More tiles = sharper and dearer
// (each tile is about 4,480 input tokens; nearly blank tiles are left out).
export const DETAIL = {
  off: { grid: 0, label: "Off (PDF page only)" },
  light: { grid: 2, label: "Light: 2 x 2 tiles, about 100 DPI" },
  normal: { grid: 3, label: "Normal: 3 x 3 tiles, about 150 DPI" },
  high: { grid: 4, label: "High: 4 x 4 tiles, about 195 DPI" },
  fine: { grid: 5, label: "Fine: 5 x 5 tiles, about 245 DPI" },
  finest: { grid: 6, label: "Finest: 6 x 6 tiles, about 295 DPI" },
};
export const DEFAULT_DETAIL = "normal"; // schedules, notes and specs: text reads fine here
export const PLAN_DETAIL = "finest"; // floor plans: duct runs are measured by scale, so twice the pixels per foot
const BLANK_INK = 0.0025; // a tile with less than 0.25% dark pixels has nothing on it worth sending

export function tileTokens(w, h) {
  return Math.ceil(w / 28) * Math.ceil(h / 28);
}

const SHEET_ID = /\b([A-Z]{1,3})[- ]?(\d{1,3}\.\d{1,2})\b/g;
const MECH_PREFIXES = new Set(["M", "ME", "MD", "MH", "MP", "MS", "H", "HV", "HVAC"]);

// Reads each page's text and guesses its sheet number from the title block.
// A page that names many sheet numbers is a drawing index (cover sheet), not a sheet of its own.
export function findSheets(pdfBytes) {
  const doc = mupdf.Document.openDocument(pdfBytes, "application/pdf");
  const pages = [];
  try {
    const n = doc.countPages();
    for (let i = 0; i < n; i++) {
      const page = doc.loadPage(i);
      const text = page.toStructuredText("preserve-whitespace").asText();
      const ids = [...new Set([...text.matchAll(SHEET_ID)].map((m) => `${m[1]}${m[2]}`))];
      const isIndex = ids.length >= 4;
      const sheet = !isIndex && ids.length >= 1 ? ids[0] : null;
      const prefix = sheet ? sheet.match(/^[A-Z]+/)[0] : "";
      const mechanical = !isIndex && MECH_PREFIXES.has(prefix);
      // A mechanical floor plan (not the schedule or spec sheet) gets the sharpest tiles by default.
      const floorPlan = mechanical && prefix === "M" && /\bPLAN\b/.test(text) && !/SCHEDULE|SPECIFICATION/.test(text);
      pages.push({
        page: i + 1,
        sheet,
        isIndex,
        mechanical,
        suggested: floorPlan ? PLAN_DETAIL : mechanical ? DEFAULT_DETAIL : "off",
      });
    }
  } finally {
    doc.destroy?.();
  }
  return pages;
}

function inkShare(pix) {
  const px = pix.getPixels();
  const n = pix.getNumberOfComponents();
  let dark = 0;
  let total = 0;
  for (let i = 0; i < px.length; i += n * 4) {
    // every 4th pixel is plenty to tell a blank tile from a drawn one
    total++;
    if (px[i] < 160) dark++;
  }
  return total ? dark / total : 0;
}

// Renders the planned pages into tiles. plan: [{ page (1-based), detail }]. Returns
// [{ page, sheet, detail, row, col, rows, cols, width, height, dpi, tokens, png: Buffer }]
export function renderTiles(pdfBytes, plan, sheetsByPage) {
  const doc = mupdf.Document.openDocument(pdfBytes, "application/pdf");
  const tiles = [];
  try {
    for (const { page: pageNo, detail } of plan) {
      const grid = (DETAIL[detail] || DETAIL[DEFAULT_DETAIL]).grid;
      if (!grid) continue;
      const page = doc.loadPage(pageNo - 1);
      const [bx0, by0, bx1, by1] = page.getBounds(); // after the page's own rotation
      const pw = bx1 - bx0;
      const ph = by1 - by0;
      const landscape = pw >= ph;
      const tileW = landscape ? TILE_LONG : TILE_SHORT;
      const tileH = landscape ? TILE_SHORT : TILE_LONG;
      // Scale so the whole sheet fits a grid x grid set of tiles (with overlaps).
      const maxW = grid * tileW - (grid - 1) * OVERLAP;
      const maxH = grid * tileH - (grid - 1) * OVERLAP;
      const scale = Math.min(maxW / pw, maxH / ph);
      const fullW = Math.ceil(pw * scale);
      const fullH = Math.ceil(ph * scale);
      const cols = Math.max(1, Math.ceil((fullW - OVERLAP) / (tileW - OVERLAP)));
      const rows = Math.max(1, Math.ceil((fullH - OVERLAP) / (tileH - OVERLAP)));
      const stepX = cols > 1 ? (fullW - tileW) / (cols - 1) : 0;
      const stepY = rows > 1 ? (fullH - tileH) / (rows - 1) : 0;
      const matrix = mupdf.Matrix.concat(mupdf.Matrix.translate(-bx0, -by0), mupdf.Matrix.scale(scale, scale));
      const list = page.toDisplayList(true);
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const x0 = Math.round(c * stepX);
          const y0 = Math.round(r * stepY);
          const x1 = Math.min(fullW, x0 + tileW);
          const y1 = Math.min(fullH, y0 + tileH);
          const pix = new mupdf.Pixmap(mupdf.ColorSpace.DeviceRGB, [x0, y0, x1, y1], false);
          pix.clear(255);
          const dev = new mupdf.DrawDevice(matrix, pix);
          list.run(dev, mupdf.Matrix.identity);
          dev.close();
          if (inkShare(pix) < BLANK_INK) {
            pix.destroy?.();
            dev.destroy?.();
            continue;
          }
          const png = Buffer.from(pix.asPNG());
          tiles.push({
            page: pageNo,
            sheet: sheetsByPage[pageNo] || null,
            detail,
            row: r + 1,
            col: c + 1,
            rows,
            cols,
            width: x1 - x0,
            height: y1 - y0,
            dpi: Math.round(scale * 72),
            tokens: tileTokens(x1 - x0, y1 - y0),
            png,
          });
          pix.destroy?.();
          dev.destroy?.();
        }
      }
      list.destroy?.();
      page.destroy?.();
    }
  } finally {
    doc.destroy?.();
  }
  return tiles;
}
