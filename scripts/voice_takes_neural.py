"""Synthesize the films' voice takes with Qwen3-TTS, one WHOLE paragraph per take (never caption by caption).
  node scripts/build-films.mjs --jobs --all            # writes build/voice-jobs.json (every paragraph)
  python scripts/voice_takes_neural.py [build/voice-jobs.json] [--keys k1,k2] [--seed-offset N]
Engine: Qwen3-TTS 1.7B CustomVoice (Apache-2.0, Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice from Hugging Face), built-in
speaker "serena" with a lecturer style instruction; no real person's voice is cloned. Chosen by the owner from a
side-by-side audition (2026-12-01) against Kokoro, other Qwen3-TTS speakers and VoxCPM2 voices.
Each take is written as media/voice/takes/<key>.m4a plus <key>.json (measured duration and the silences inside it),
in the same format scripts/voice_takes.py wrote, so scripts/build-films.mjs places caption boundaries the same way.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from voice_takes import silences  # noqa: E402

MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
SPEAKER = "serena"
INSTRUCT = "像一位温和、清晰的大学老师在讲课，语速适中，自然地停顿。"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs", nargs="?", default=str(ROOT / "build/voice-jobs.json"))
    ap.add_argument("--keys", default=None)
    ap.add_argument("--seed-offset", type=int, default=0)
    a = ap.parse_args()
    import torch
    from qwen_tts import Qwen3TTSModel
    jobs = json.loads(Path(a.jobs).read_text())
    if a.keys:
        keep = set(a.keys.split(","))
        jobs = [j for j in jobs if j["key"] in keep]
    if not jobs:
        print("no voice takes to synthesize")
        return
    model = Qwen3TTSModel.from_pretrained(MODEL, device_map="cpu", dtype=torch.float32)
    out_dir = ROOT / "media/voice/takes"
    out_dir.mkdir(parents=True, exist_ok=True)
    for j in jobs:
        seed = (int(hashlib.sha256(j["key"].encode()).hexdigest()[:8], 16) + 1000 * a.seed_offset) % (2**31)
        torch.manual_seed(seed)
        w, sr = model.generate_custom_voice(text=j["text"], speaker=SPEAKER, language="Chinese", instruct=INSTRUCT)
        x = np.asarray(w[0], dtype=np.float32)
        nz = np.nonzero(np.abs(x) > 0.01 * np.max(np.abs(x)))[0]
        x = x[max(0, nz[0] - int(0.03 * sr)): nz[-1] + int(0.12 * sr)]
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "t.wav"
            sf.write(wav, x, sr, subtype="PCM_16")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-c:a", "aac", "-b:a", "128k", "-ar", "24000", "-ac", "1",
                            str(out_dir / f"{j['key']}.m4a")], check=True)
        meta = {"key": j["key"], "text": j["text"], "engine": "qwen3-tts-12hz-1.7b-customvoice", "speaker": SPEAKER,
                "instruct": INSTRUCT, "seed": seed, "duration": round(len(x) / sr, 3), "gaps": silences(x, sr)}
        (out_dir / f"{j['key']}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
        print(j["key"], meta["duration"], "s", len(meta["gaps"]), "pauses", flush=True)


if __name__ == "__main__":
    main()
