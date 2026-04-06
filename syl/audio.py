"""Captura de audio do microfone + transcricao com Whisper local."""

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

from syl.config import SAMPLE_RATE, WHISPER_MODEL, WHISPER_LANGUAGE

_whisper: WhisperModel | None = None


def _get_whisper() -> WhisperModel:
    """Carrega o modelo Whisper (lazy load, so uma vez)."""
    global _whisper
    if _whisper is None:
        print("[Syl] Carregando modelo Whisper...")
        _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
        print("[Syl] Whisper pronto.")
    return _whisper


def _beep(freq: float = 800, duration: float = 0.2) -> None:
    """Toca beep pela saida padrao do sistema."""
    try:
        sr = 44100
        t = np.linspace(0, duration, int(sr * duration), dtype=np.float32)
        tone = 0.4 * np.sin(2 * np.pi * freq * t)
        sd.play(tone, samplerate=sr)  # saida padrao do Windows
        sd.wait()
    except Exception:
        pass  # se falhar o beep, segue sem


def _resample(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """Resamplea audio de orig_sr para target_sr."""
    if orig_sr == target_sr:
        return audio
    ratio = target_sr / orig_sr
    new_length = int(len(audio) * ratio)
    indices = np.linspace(0, len(audio) - 1, new_length)
    return np.interp(indices, np.arange(len(audio)), audio.astype(np.float64)).astype(audio.dtype)


def record_audio(duration: float = 5.0) -> np.ndarray:
    """Grava audio do microfone padrao do Windows por `duration` segundos."""
    _beep(800, 0.15)
    print(f"[Syl] Ouvindo por {duration}s...")

    # Usa sample rate do mic padrao do sistema
    dev_info = sd.query_devices(kind="input")
    native_sr = int(dev_info["default_samplerate"])

    audio = sd.rec(
        int(duration * native_sr),
        samplerate=native_sr,
        channels=1,
        dtype="int16",
    )
    sd.wait()
    _beep(600, 0.1)
    audio = audio.flatten()
    return _resample(audio, native_sr, SAMPLE_RATE)


def record_until_silence(
    max_duration: float = 30.0,
    silence_threshold: float = 300.0,
    silence_duration: float = 1.5,
    chunk_duration: float = 0.3,
) -> np.ndarray:
    """Grava ate detectar silencio ou atingir max_duration."""
    _beep(800, 0.15)
    print("[Syl] Ouvindo... (fale agora)")

    dev_info = sd.query_devices(kind="input")
    native_sr = int(dev_info["default_samplerate"])
    chunk_samples = int(chunk_duration * native_sr)

    chunks: list[np.ndarray] = []
    silent_time = 0.0
    total_time = 0.0

    while total_time < max_duration:
        chunk = sd.rec(chunk_samples, samplerate=native_sr, channels=1, dtype="int16")
        sd.wait()
        chunk = chunk.flatten()
        chunks.append(chunk)
        total_time += chunk_duration

        amplitude = np.abs(chunk).mean()
        if amplitude < silence_threshold:
            silent_time += chunk_duration
        else:
            silent_time = 0.0

        if silent_time >= silence_duration and total_time > 2.0:
            break

    _beep(600, 0.1)

    if not chunks:
        return np.array([], dtype="int16")

    audio = np.concatenate(chunks)
    return _resample(audio, native_sr, SAMPLE_RATE)


def transcribe(audio: np.ndarray) -> str:
    """Transcreve audio (int16 numpy array, 16kHz) para texto."""
    if len(audio) == 0:
        return ""

    model = _get_whisper()
    audio_float = audio.astype(np.float32) / 32768.0

    segments, _info = model.transcribe(
        audio_float,
        language=WHISPER_LANGUAGE,
        beam_size=3,
        vad_filter=True,
    )

    text = " ".join(seg.text.strip() for seg in segments)
    return text.strip()


def listen() -> str:
    """Grava audio ate silencio e retorna texto transcrito."""
    audio = record_until_silence()
    if len(audio) == 0:
        return ""
    text = transcribe(audio)
    print(f"[Syl] Voce disse: {text}")
    return text
