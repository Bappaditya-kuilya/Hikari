"""STT engine tests with faked models — no weights, no network, no MLX.

WhisperSTT and HimaSTT resample incoming audio to STT_RATE (16 kHz) and split long
utterances into windows before calling the model. These tests never load a real model:
WhisperSTT._model/_decode and HimaSTT._load/_piece are monkeypatched per test, while
resample/split_windows/hima_language run for real (pure numpy). Fake model objects
record what the engine fed them so we can assert the resampled rate/windowing.
"""

from __future__ import annotations

import sys
from unittest import mock

import numpy as np
import pytest  # noqa: F401

# Stub heavy optional deps so `stt_whisper` / `stt_hima` import without mlx installed.
# CI runs `uv sync --frozen` without --extra speech, so huggingface_hub (a transitive
# dep of mlx-lm) is not installed, yet stt_hima.py imports it at module level.
for _mod in (
    "huggingface_hub",
    "mlx",
    "mlx.core",
    "mlx.nn",
    "mlx_lm",
    "mlx_lm.models",
    "mlx_whisper.audio",
    "mlx_whisper.decoding",
    "mlx_whisper.transcribe",
):
    sys.modules.setdefault(_mod, mock.MagicMock())

from hikari_core.audio import STT_RATE, resample, split_windows  # noqa: E402
from hikari_core.engines import Transcript  # noqa: E402
from hikari_core.engines.stt_hima import HimaSTT  # noqa: E402
from hikari_core.engines.stt_whisper import WhisperSTT  # noqa: E402
from hikari_core.text.language import strip_foreign_words  # noqa: E402


class _Seg:
    """Fake decode result mirroring mlx-whisper's segment object."""

    def __init__(self, text, language, no_speech_prob=0.1, avg_logprob=-0.3):
        self.text = text
        self.language = language
        self.no_speech_prob = no_speech_prob
        self.avg_logprob = avg_logprob


def _stt(monkeypatch):
    stt = WhisperSTT("repo")
    monkeypatch.setattr(WhisperSTT, "_model", lambda self: object())
    return stt


def test_whisper_empty_audio_returns_unknown(monkeypatch):
    stt = _stt(monkeypatch)
    calls = []

    def decode(self, model, audio):
        calls.append(audio)
        return _Seg("", "en", no_speech_prob=1.0, avg_logprob=-2.0)

    monkeypatch.setattr(WhisperSTT, "_decode", decode)

    audio = np.zeros(STT_RATE, dtype=np.float32)  # 1 s of silence
    out = stt.transcribe(audio, STT_RATE)

    assert isinstance(out, Transcript)
    assert out.text == ""
    assert out.language == "unknown"
    assert out.confidence is None
    assert len(calls) == 1  # one window decoded, then rejected as no-speech


def test_whisper_70s_split_into_3_windows_joined_in_order(monkeypatch):
    stt = _stt(monkeypatch)
    order = []
    texts = ["alpha", "beta", "gamma"]

    def decode(self, model, audio):
        order.append(len(audio))
        return _Seg(texts[len(order) - 1], "en", no_speech_prob=0.1, avg_logprob=-0.3)

    monkeypatch.setattr(WhisperSTT, "_decode", decode)

    audio = np.zeros(STT_RATE * 70, dtype=np.float32)  # 70 s -> 3 windows
    out = stt.transcribe(audio, STT_RATE)

    assert out.text == "alpha beta gamma"
    assert len(order) == 3  # split_windows produced 3 pieces
    assert sum(order) == len(audio)  # windows cover the audio, in order


def test_whisper_mixed_windows_language_rule_not_first_only(monkeypatch):
    stt = _stt(monkeypatch)
    segs = [
        _Seg("hello there", "en"),
        _Seg("नमस्ते आप कैसे हैं", "hi"),
        _Seg("how are you", "en"),
    ]
    index = [0]

    def decode(self, model, audio):
        seg = segs[index[0]]
        index[0] += 1
        return seg

    monkeypatch.setattr(WhisperSTT, "_decode", decode)

    audio = np.zeros(STT_RATE * 70, dtype=np.float32)
    out = stt.transcribe(audio, STT_RATE)

    # hima_language sees all three window tags; any Hindi + Latin => hinglish,
    # not "en" from the first window alone.
    assert out.language == "hinglish", out.language
    assert "hello" in out.text and "नमस्ते" in out.text and "how" in out.text


class FakeHimaMLX:
    """Stand-in for HimaMLX: no weights, no network, no model folder."""

    def __init__(self, texts=None, tags=None):
        self.texts = texts or [""]
        self.tags = tags or ["<english native>"]
        self.calls = 0

    def listen(self, audio):
        self.calls += 1
        return object()

    def _write(self, frames, language=None, style="native"):
        i = min(self.calls - 1, len(self.texts) - 1)
        return self.texts[i], self.tags[i]


def _make_stt(monkeypatch, fake):
    stt = HimaSTT()
    monkeypatch.setattr(HimaSTT, "_load", lambda self: fake)
    return stt


def test_hima_empty_audio_returns_unknown(monkeypatch):
    fake = FakeHimaMLX(texts=[""], tags=["<english native>"])
    stt = _make_stt(monkeypatch, fake)
    audio = np.zeros(STT_RATE, dtype=np.float32)  # 1 s of silence
    out = stt.transcribe(audio, STT_RATE)
    assert out == Transcript(text="", language="unknown")


def test_hima_english_tag_with_devanagari_strips_foreign_words(monkeypatch):
    fake = FakeHimaMLX(texts=["नमस्ते hello दुनिया world"], tags=["<english native>"])
    stt = _make_stt(monkeypatch, fake)
    audio = np.zeros(STT_RATE, dtype=np.float32)
    out = stt.transcribe(audio, STT_RATE)
    assert out.text == strip_foreign_words("नमस्ते hello दुनिया world")
    assert "नमस्ते" not in out.text
    assert "दुनिया" not in out.text


def test_hima_70s_split_into_3_windows_joined_in_order(monkeypatch):
    texts = ["part zero", "part one", "part two"]
    fake = FakeHimaMLX(texts=texts, tags=["<english native>"] * 3)
    stt = _make_stt(monkeypatch, fake)

    calls = []
    original = stt._piece

    def spy(m, audio):
        calls.append(audio)
        return original(m, audio)

    monkeypatch.setattr(stt, "_piece", lambda m, a: spy(m, a))

    rate = STT_RATE
    samples = np.zeros(70 * rate, dtype=np.float32)
    out = stt.transcribe(samples, rate)

    assert len(calls) == 3
    assert sum(len(c) for c in calls) == len(samples)
    assert out.text == "part zero part one part two"


def test_resample_441khz_to_stt_rate_before_model(monkeypatch):
    """44.1 kHz input is resampled to STT_RATE before reaching either STT model."""
    # --- WhisperSTT: spy on _decode to see the sample count it receives ---
    stt_w = _stt(monkeypatch)
    decoded: list[np.ndarray] = []

    def decode(self, model, audio):
        decoded.append(audio)
        return _Seg("hello", "en", no_speech_prob=0.1, avg_logprob=-0.3)

    monkeypatch.setattr(WhisperSTT, "_decode", decode)

    audio_44k = np.zeros(44100, dtype=np.float32)  # 1 s of silence at 44.1 kHz
    out_w = stt_w.transcribe(audio_44k, 44100)

    expected = resample(audio_44k, 44100, STT_RATE)
    assert len(decoded) == len(split_windows(expected, STT_RATE))  # one window
    assert len(decoded[0]) == len(expected) == STT_RATE  # resampled 44100 -> 16000
    assert len(decoded[0]) != len(audio_44k)  # not passed through at 44.1 kHz
    assert out_w.text == "hello"

    # --- HimaSTT: spy on _piece to see the sample count it receives ---
    fake = FakeHimaMLX(texts=["hello"], tags=["<english native>"])
    stt_h = _make_stt(monkeypatch, fake)
    pieced: list[np.ndarray] = []
    original_piece = stt_h._piece

    def spy(m, audio):
        pieced.append(audio)
        return original_piece(m, audio)

    monkeypatch.setattr(stt_h, "_piece", lambda m, a: spy(m, a))

    out_h = stt_h.transcribe(audio_44k, 44100)

    assert len(pieced) == len(split_windows(expected, STT_RATE))  # one window
    assert len(pieced[0]) == len(expected) == STT_RATE  # resampled 44100 -> 16000
    assert len(pieced[0]) != len(audio_44k)
    assert out_h.text == "hello"
