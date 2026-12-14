# Bid Cost Test

A private test tool. It sends one bid drawing set (a PDF) to the Claude API in a single request and shows what that one run cost: tokens by type, dollars, run time, and the raw list and hits Claude returned. Each run spends API credits.

## Secrets (Replit > Tools > Secrets)
- `ANTHROPIC_API_KEY` - your Anthropic API key. Never put it in a file.
- `APP_PASSWORD` - a password you make up. Every button on the page needs it, so nobody who finds the preview link can spend your credits.

## Use
1. Press Run in Replit, open the preview, enter the app password.
2. Upload the bid PDF (it goes to Anthropic's Files API and is deleted there after a day).
3. The mechanical sheets (sheet numbers starting with M, ME, MD, MH, MP) are found from the title blocks and also sent as sharp zoomed-in image tiles, because the API reads PDF pages at low resolution. Each page has its own detail level (Off, Light 2x2, Normal 3x3, High 4x4, Fine 5x5, Finest 6x6 tiles). The mechanical floor plan (an M sheet with PLAN and no schedules in its text) starts at Finest, because duct runs are measured by scale; schedules and specs start at Normal. Nearly blank tiles are skipped. Each tile is about 4,480 input tokens (about 3.6 cents on Fable). Change a page's level and press "Remake zoom images".
4. Pick the model (Fable 5.2 by default, or Opus 5.5) and effort (high by default).
5. "Count input tokens (free)" shows the input cost before you spend anything.
6. "Run this bid" asks you to confirm, then runs. The cost table appears when it finishes. Every run is also kept in `data/runs.jsonl`.

## Edit
- Prices: the `PRICES` block at the top of `server.js`.
- What Claude is asked to do: `prompts.js`.
- How sheets are found and split into tiles: `zoom.js`.

Don't publish this app: running it in the Replit workspace is enough.
