# Making gates.py faster without changing what it checks

gates.py runs every check one after another and opens the finished file many times: two full
grey decodes (lower panel, camera band), one audio decode, 17 separate single-frame grabs, one
loudness pass, one black-frame pass, a PSNR pass against the master, then sync/measure.py and the
lip check. These edits keep every check and every threshold as they are.

Timings below are from a 15 s stand-in clip on this machine (measured), not from a real recording.

1. Start the two slowest outside checks first, in the background (gate 29 sync/measure.py and the
   gate 31 PSNR compare), and read their results where the gates use them today.
   ```python
   # right after the ffprobe at the top
   sm_proc = subprocess.Popen([PY, f'{PIPE}/sync/measure.py', K, V], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
   psnr_proc = subprocess.Popen(['ffmpeg','-i',V,'-i',f'{WD}/video_ll.mkv','-lavfi', PSNR_GRAPH,'-f','null','-'],
                                stderr=subprocess.PIPE, text=True)
   ...
   # at gate 29:  sm_proc.wait();  S = json.load(open(f'{WD}/sync_measure.json'))
   # at gate 31:  pr_err = psnr_proc.communicate()[1]   # parse the PSNR average from it as today
   ```
   The lip check (gate 34) then runs while those two finish. Expected: the gates take about as long
   as the lip check alone instead of the sum of all three (estimate: 45-80 s down to 30-50 s).

2. One decode for the lower panel and the camera band (measured: 3.0 s -> 1.8 s).
   ```python
   cmd = ['ffmpeg','-v','error','-i',V,'-filter_complex',
          f'[0:v]split[a][b];[a]crop=960:500:60:1352,scale=240:125[lo];[b]crop={CWW}:{CHH}:{CX}:{CY},scale={CWW//4}:{CHH//4}[ba]',
          '-map','[lo]','-f','rawvideo','-pix_fmt','gray',f'{WD}/.lo.raw',
          '-map','[ba]','-f','rawvideo','-pix_fmt','gray',f'{WD}/.ba.raw','-y']
   ```
3. One decode for every still frame the gates look at (gates 9, 10, 18) instead of 17 ffmpeg starts
   (measured: 3.8 s -> 1.6 s). Use `select='eq(n\,i1)+eq(n\,i2)+...'` with `-vsync 0` and split the bytes.
4. Loudness (23) and black frames (26) in one pass:
   `ffmpeg -i V -af ebur128=peak=true -vf blackdetect=d=0.05:pix_th=0.06 -f null -` (measured: 3.1 s -> 1.5 s).
5. Paths and names come from the stream file (ve_config) instead of being typed in: the
   /workspace/... paths, the yunet model path and the names in gates 03 and 27. gates_extra.py already reads them that way.

## One rule to settle before switching to one-pass encoding

Gate 31 passes only if the new file's bitrate is higher than v1's. One-pass encoding gives the same
or better picture (camera PSNR 40.8 dB vs 40.5 dB on the stand-in) at a slightly lower average
bitrate (12.7 vs 14.1 Mb/s), so a clip re-rendered with one pass can fail gate 31 against a
two-pass v1 although it looks the same or better. The gate already checks the picture itself
(camera PSNR >= 33 dB against the master). Suggested change: drop "bitrate above v1" and keep
"High profile, camera PSNR >= 33 dB, bitrate between 5.6 and 20 Mb/s". That is a rule change, so it
waits for the host's yes.
