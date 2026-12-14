"""macOS `say` TTS: zero downloads, so the core speaks before any model is fetched.

No phoneme timings; lips follow loudness (same approach as the dev fake core).
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path

from ..audio import TTS_RATE, loudness_phonemes, read_wav, resample
from ..text.language import has_devanagari
from . import Speech

log = logging.getLogger("hikari.tts")


class SayTTS:
    name = "say"

    def __init__(self, voice_en: str, voice_hi: str) -> None:
        self.voice_en = voice_en
        self.voice_hi = voice_hi

    def synthesize(self, text: str, language: str, voice: str | None = None) -> Speech:
        # A requested voice counts only when it is one of the two configured `say` voices (pack
        # voiceIds are Hima names); otherwise the per-language default, logged rather than silent (#132)
        default = self.voice_hi if has_devanagari(text) else self.voice_en
        chosen = voice if voice in (self.voice_en, self.voice_hi) else default
        if voice and chosen != voice:
            log.debug("say has no voice %r here; using %r", voice, chosen)
        with tempfile.TemporaryDirectory(prefix="hikari-say-") as tmp:
            out = Path(tmp) / "out.wav"
            subprocess.run(
                ["say", "-v", chosen, "-o", str(out), "--file-format=WAVE", f"--data-format=LEI16@{TTS_RATE}", text],
                check=True,
                capture_output=True,
                timeout=30,
            )
            samples, rate = read_wav(out.read_bytes())
        samples = resample(samples, rate, TTS_RATE)
        return Speech(
            samples=samples,
            rate=TTS_RATE,
            phonemes=loudness_phonemes(samples, TTS_RATE),
            phoneme_source="aligner",
            language=language,
        )
