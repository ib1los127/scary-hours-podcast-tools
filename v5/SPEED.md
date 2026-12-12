# Where clip time goes, and what v5 changes

Measured = from file times or chat times reported by the Video Editor and Chief of Staff for the
Dec 10 Petra clips, or timed here on stand-in clips. Estimate = my expectation, not yet run on a
real recording.

| Stage (Dec 10, clip c6) | Before | After | How |
|---|---|---|---|
| Download + Restream transcript | 40 min (measured) | ~0 min of waiting (estimate) | The 11 PM routine pulls the stream when it ends, so it is ready before anyone asks |
| Picking moments + word alignment | ~1 min per window (measured) | same | Already fast |
| Sync faults and re-renders | ~3 h (measured) | minutes (estimate) | sync_map.py runs once per stream first; clips are picked only from stretches it marks safe; gate 36 blocks the rest |
| One render: build, audio, encode, gates | 3-4 min (measured) | ~2 min (estimate) | One-pass encode, frames written to master and final at once, cheap checks first, slow checks in parallel |
| Encode alone | 18-20 s per 25 s clip (measured); ~8 min when clips encoded in parallel (measured) | 2.2-2.7x faster on stand-ins (measured); encodes queue instead of colliding | ve_encode.py, encode lock |
| Re-render after an audio-only or caption-only fix | full rebuild | only the changed steps (measured on stand-ins) | ve.py skips unchanged steps |
| By-eye mouth check | ~3 min (measured) | same, only when gate 34 asks | |
| Waiting for approval | ~2 h (measured) | depends on the host | 540x960 preview to approve the cut first; delivery straight to the host instead of through Chief of Staff (90 min relay lag on Dec 6, measured) |
| Rule changes mid-batch | Dec 2-3 batch took ~9 h (measured) | fewer rebuilds | Rules go in the stream file and rulebook before the build |

Stand-in encode results (15 s, 1080x1920, this machine, 4 cores):
- frames to master, then two-pass slow (make.sh today): 19.9 s + 63.7 s = 83.6 s
- frames to master, then one-pass medium: 19.9 s + 26.5 s = 46.4 s (1.8x faster)
- frames to master and final in one pass (tee): 31.2 s (2.7x faster)
- Masters identical bit for bit. Camera PSNR vs master: two-pass 40.5 dB, one-pass 40.8 dB, tee 40.7 dB. All High profile.

Untested here: NVENC on the host's RTX 3080 (no GPU in this sandbox); the lip check at a lower
resolution (would need checking on a real recording before trusting it).
