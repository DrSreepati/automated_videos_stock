"""Narration TTS. Two engines, chosen in config.yaml (tts.engine):
- kokoro: open-source, runs on CPU, ~3x faster than real time, English voices.
- edge:   Microsoft Edge TTS (free, no API key, cloud). Bengali voices
          (bn-BD-PradeepNeural, bn-BD-NabanitaNeural) and any other language.
          Needs ffmpeg (already installed in the workflow) to decode mp3.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

from . import ROOT

log = logging.getLogger(__name__)
logging.getLogger("phonemizer").setLevel(logging.ERROR)  # harmless "words count mismatch" noise
MODEL_DIR = Path(os.environ.get("KOKORO_DIR", ROOT / "models"))
FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}


def ensure_model():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        p = MODEL_DIR / name
        if not p.exists():
            log.info("downloading %s", name)
            urllib.request.urlretrieve(url, p)
    return MODEL_DIR / "kokoro-v1.0.onnx", MODEL_DIR / "voices-v1.0.bin"


def _pronounce(text: str) -> str:
    path = ROOT / "pronunciations.yaml"
    if path.exists():
        table = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for word, say in table.items():
            text = re.sub(rf"\b{re.escape(word)}\b", say, text)
    return text


PAUSE = re.compile(r"\s*\[pause\]\s*", re.I)


def _sentences(text: str) -> list[tuple[str, bool]]:
    """Split into sentences. Very short ones are merged into the next.
    Returns (sentence, pause_after) pairs; the writer marks dramatic pauses with [pause].
    Splits on Latin punctuation and on the Bangla danda (।) and double danda (॥)."""
    out, cur = [], ""
    for part in re.split(r"(?<=[.!?।॥])\s+", text.strip()):
        pause = bool(PAUSE.search(part))
        part = PAUSE.sub(" ", part).strip()
        if not part:
            if out:
                out[-1] = (out[-1][0], True)
            continue
        cur = (cur + " " + part).strip()
        if len(cur) >= 25 or pause:
            out.append((cur, pause))
            cur = ""
    if cur:
        out.append((cur, False))
    return out


def synthesize(segments: list[dict], corpus, cfg: dict, out_dir: Path):
    """Writes narration.wav. Returns per-segment (start, duration), per-segment
    sentence timings [(start, duration, text), ...] and the total length."""
    engine = (cfg.get("tts") or {}).get("engine", "kokoro")
    if engine == "edge":
        return _synthesize_edge(segments, corpus, cfg, out_dir)

    from kokoro_onnx import Kokoro

    t = cfg["tts"]
    tr = cfg["writing"]["quote_translation"]
    model, voices = ensure_model()
    k = Kokoro(str(model), str(voices))
    voice = t["voice"]
    if "+" in voice:  # blend, e.g. "am_michael+am_onyx" or "am_michael*0.6+am_onyx*0.4"
        style = 0
        for part in voice.split("+"):
            name, _, w = part.partition("*")
            style = style + k.get_voice_style(name.strip()) * float(w or 1 / len(voice.split("+")))
        voice = style
    sr = 24000
    gap, dramatic = t.get("pause_between_sentences", 0.3), t.get("dramatic_pause", 1.0)
    lead = t.get("lead_in", 0.8)
    chunks, timings, sentences, pos = [], [], [], lead
    for i, seg in enumerate(segments):
        if seg["type"] == "quote":
            text, speed, pause = corpus.get(seg["verse"]).text(tr), t["speed"] * 0.93, t["pause_after_quote"]
        else:
            text, speed, pause = seg["text"], t["speed"], t["pause_between_paragraphs"]
        audio, sents, seg_start = [], [], pos
        for sent, pause_after in _sentences(text):
            a, sr = k.create(_pronounce(sent), voice=voice, speed=speed, lang="en-us")
            sents.append((pos, len(a) / sr, sent))
            audio.append(a)
            g = gap + (dramatic if pause_after else 0)
            audio.append(np.zeros(int(sr * g), dtype=np.float32))
            pos += len(a) / sr + g
        audio.append(np.zeros(int(sr * pause), dtype=np.float32))
        pos += pause
        seg_audio = np.concatenate(audio)
        pos = seg_start + len(seg_audio) / sr  # exact, no rounding drift
        timings.append((seg_start, len(seg_audio) / sr))
        sentences.append(sents)
        chunks.append(seg_audio)
        log.info("tts %d/%d (%.1fs)", i + 1, len(segments), len(seg_audio) / sr)
    full = np.concatenate([np.zeros(int(sr * lead), dtype=np.float32)] + chunks)
    sf.write(out_dir / "narration.wav", full, sr)
    return timings, sentences, len(full) / sr


# ---------------------------------------------------------------- edge-tts
def _edge_sentence(sent: str, voice: str, speed: float, sr: int) -> np.ndarray:
    """One sentence through Edge TTS. Returns float32 mono at sr Hz.
    Retries once: the service occasionally drops a connection."""
    import asyncio

    import edge_tts

    async def _run() -> bytes:
        rate = f"{int(round((speed - 1) * 100)):+d}%"
        com = edge_tts.Communicate(sent, voice, rate=rate)
        buf = b""
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                buf += chunk["data"]
        return buf

    mp3 = b""
    for attempt in (1, 2):
        try:
            mp3 = asyncio.run(_run())
            if mp3:
                break
        except Exception as e:  # next attempt, or fail for real below
            log.warning("edge-tts attempt %d failed: %s", attempt, str(e)[:200])
    if not mp3:
        raise RuntimeError(f"edge-tts returned no audio for: {sent[:60]!r}")
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(mp3)
        src = f.name
    wav = src + ".wav"
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src,
                        "-ar", str(sr), "-ac", "1", wav], check=True)
        data, _ = sf.read(wav, dtype="float32")
        return data
    finally:
        for p in (src, wav):
            try:
                os.remove(p)
            except OSError:
                pass


def _synthesize_edge(segments: list[dict], corpus, cfg: dict, out_dir: Path):
    """Edge TTS narration (bn-BD voices etc.). Same contract as the Kokoro path:
    narration.wav + per-segment timings + per-sentence timings.
    Quote segments are the code-inserted English verse translations, so they are
    read with tts.quote_voice (an English voice); everything else uses tts.voice."""
    t = cfg["tts"]
    tr = cfg["writing"]["quote_translation"]
    voice = t.get("voice", "bn-BD-PradeepNeural")
    quote_voice = t.get("quote_voice") or "en-US-GuyNeural"
    sr = 24000
    gap, dramatic = t.get("pause_between_sentences", 0.3), t.get("dramatic_pause", 1.0)
    lead = t.get("lead_in", 0.8)
    chunks, timings, sentences, pos = [], [], [], lead
    for i, seg in enumerate(segments):
        if seg["type"] == "quote":
            text, speed, pause, v = (corpus.get(seg["verse"]).text(tr),
                                     t.get("speed", 1.0) * 0.93, t["pause_after_quote"], quote_voice)
        else:
            text, speed, pause, v = (seg["text"], t.get("speed", 1.0),
                                     t.get("pause_between_paragraphs", 1.0), voice)
        audio, sents, seg_start = [], [], pos
        for sent, pause_after in _sentences(text):
            a = _edge_sentence(_pronounce(sent), v, speed, sr)
            sents.append((pos, len(a) / sr, sent))
            audio.append(a)
            g = gap + (dramatic if pause_after else 0)
            audio.append(np.zeros(int(sr * g), dtype=np.float32))
            pos += len(a) / sr + g
        audio.append(np.zeros(int(sr * pause), dtype=np.float32))
        pos += pause
        seg_audio = np.concatenate(audio)
        pos = seg_start + len(seg_audio) / sr  # exact, no rounding drift
        timings.append((seg_start, len(seg_audio) / sr))
        sentences.append(sents)
        chunks.append(seg_audio)
        log.info("tts %d/%d (%.1fs)", i + 1, len(segments), len(seg_audio) / sr)
    full = np.concatenate([np.zeros(int(sr * lead), dtype=np.float32)] + chunks)
    sf.write(out_dir / "narration.wav", full, sr)
    return timings, sentences, len(full) / sr
