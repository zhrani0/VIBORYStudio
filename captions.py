"""
VIBORY Studio - auto captions: speech -> words with timestamps (faster-whisper,
runs on your PC, Arabic + English) -> short caption lines. Drawing is done by the app (Qt).
"""
from __future__ import annotations

import glob
import os
import re
import site
import sys

import engine as E

MODELS = {"fast": "small", "accurate": "large-v3-turbo"}
_models: dict = {}


def _add_cuda_dlls():
    """Let CTranslate2 find cuBLAS/cuDNN installed with pip (nvidia-* wheels) on Windows."""
    if os.name != "nt":
        return
    roots = []
    try:
        roots += site.getsitepackages()
    except Exception:  # noqa
        pass
    roots.append(os.path.join(sys.prefix, "Lib", "site-packages"))
    for r in roots:
        for d in glob.glob(os.path.join(r, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(d)
            except (OSError, AttributeError):
                pass
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


def available() -> bool:
    try:
        import importlib.util
        return importlib.util.find_spec("faster_whisper") is not None
    except Exception:  # noqa
        return False


def load_model(quality: str, log=lambda m: None):
    size = MODELS.get(quality, "small")
    if size in _models:
        return _models[size]
    _add_cuda_dlls()
    from faster_whisper import WhisperModel
    log("⏳ أجهّز نموذج الكلام (أول مرة ينزّل من النت — مرة وحدة بس)…")
    model, dev = None, "cpu"
    try:
        model = WhisperModel(size, device="cuda", compute_type="float16")
        dev = "cuda"
    except Exception:  # noqa
        model = WhisperModel(size, device="cpu", compute_type="int8")
    _models[size] = (model, dev)
    return _models[size]


def extract_wav(path: str, info: E.MediaInfo, track: int, s: E.Settings, dst: str) -> bool:
    """Mono 16 kHz WAV of the chosen track (-1 = the user's mix of all tracks)."""
    if not info.audio_tracks:
        return False
    if track >= 0:
        graph = f"[0:a:{min(track, len(info.audio_tracks) - 1)}]aresample=16000,aformat=channel_layouts=mono[a]"
    else:
        graph = E.audio_graph(s, info, 0, "m") + ";[m]aresample=16000,aformat=channel_layouts=mono[a]"
    r = E.run_quiet([E.FFMPEG, "-y", "-v", "error", "-i", path, "-filter_complex", graph,
                     "-map", "[a]", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dst], timeout=600)
    return r.returncode == 0 and os.path.exists(dst)


def transcribe(path: str, info: E.MediaInfo, lang: str, quality: str, track: int,
               s: E.Settings, tmp: str, log=lambda m: None, progress=lambda f: None,
               cancelled=lambda: False) -> list[dict]:
    """-> [{"s": sec, "e": sec, "w": word}] in the clip's own time."""
    wav = os.path.join(tmp, f"cap_{abs(hash(path))}.wav")
    if not extract_wav(path, info, track, s, wav):
        raise RuntimeError("ما قدرت أطلع الصوت من المقطع")
    model, dev = load_model(quality, log)
    log(f"🎙️ أسمع الكلام… ({'كرت الشاشة' if dev == 'cuda' else 'المعالج'})")
    # read the WAV ourselves and hand Whisper the samples directly
    # (avoids faster-whisper's PyAV file decoder, which breaks with newer PyAV versions)
    import wave
    import numpy as np
    with wave.open(wav, "rb") as wf:
        audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if audio.size < 1600:
        raise RuntimeError("الصوت قصير مرة أو فاضي")
    segments, _info = model.transcribe(
        audio, language=(lang or None), word_timestamps=True, vad_filter=True, beam_size=5,
        initial_prompt=("كلام سعودي عن ألعاب فيديو، وورزون، قيمز." if lang == "ar" else None))
    words = []
    dur = max(0.1, info.duration)
    for seg in segments:
        if cancelled():
            break
        for w in (seg.words or []):
            txt = (w.word or "").strip()
            if txt:
                words.append({"s": round(float(w.start), 3), "e": round(float(w.end), 3), "w": txt})
        progress(min(1.0, float(seg.end) / dur))
    try:
        os.remove(wav)
    except OSError:
        pass
    return words


# ---------------------------------------------------------------------------
# words -> caption lines
# ---------------------------------------------------------------------------
END_PUNCT = re.compile(r"[.!?؟،,…]$")


def chunk(words: list[dict], max_words: int = 4, max_gap: float = 0.6, max_chars: int = 30) -> list[dict]:
    """Group words (already in OUTPUT time) into short caption lines."""
    lines, cur = [], []
    for w in words:
        if cur:
            gap = w["s"] - cur[-1]["e"]
            chars = sum(len(x["w"]) + 1 for x in cur) + len(w["w"])
            if len(cur) >= max_words or gap > max_gap or chars > max_chars or END_PUNCT.search(cur[-1]["w"]):
                lines.append(cur)
                cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    out = []
    for ln in lines:
        out.append({"s": ln[0]["s"], "e": max(ln[-1]["e"], ln[0]["s"] + 0.3), "words": ln})
    for i in range(len(out) - 1):  # no overlaps
        out[i]["e"] = min(out[i]["e"] + 0.15, out[i + 1]["s"])
    return out


