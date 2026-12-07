#!/usr/bin/env python3
"""Write the canned troll-synth WAV files (seed=11) into sfx/troll-synth/."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.sfx import reset_rng, vine, alert, slam, boom, pop, bell, chime_cadence, whoosh, bleep
from lib.audio import write_wav
from lib.paths import SFX

def main(out_dir=None):
    out = Path(out_dir or (SFX / "troll-synth"))
    out.mkdir(parents=True, exist_ok=True)
    reset_rng(11)
    files = {
        "vine-boom.wav": vine(),
        "alert.wav": alert(),
        "slam.wav": slam(),
        "boom.wav": boom(),
        "pop.wav": pop(),
        "chime.wav": bell(523.25),
        "chime-cadence.wav": chime_cadence(),
        "whoosh.wav": whoosh(),
        "bleep.wav": bleep(),
    }
    for name, x in files.items():
        write_wav(out / name, x)
        print("wrote", out / name, "samples", len(x))
    # Top-level aliases for the five sounds the host named
    write_wav(SFX / "vine-boom.wav", files["vine-boom.wav"])
    write_wav(SFX / "alert.wav", files["alert.wav"])
    write_wav(SFX / "slam.wav", files["slam.wav"])
    write_wav(SFX / "chime.wav", files["chime-cadence.wav"])
    write_wav(SFX / "bleep.wav", files["bleep.wav"])
    print("aliases at", SFX)

if __name__ == "__main__":
    main()
