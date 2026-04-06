"""Text-to-Speech usando edge-tts (gratis, vozes Microsoft)."""

import asyncio
import io
import tempfile
import wave
import subprocess
import sys
from pathlib import Path

import edge_tts
import numpy as np
import sounddevice as sd

from syl.config import TTS_VOICE, TTS_RATE


async def _synthesize(text: str) -> str:
    """Gera arquivo de audio temporario com a fala."""
    tmp = Path(tempfile.gettempdir()) / "syl_tts.mp3"
    communicate = edge_tts.Communicate(text, TTS_VOICE, rate=TTS_RATE)
    await communicate.save(str(tmp))
    return str(tmp)


def _play_audio(filepath: str) -> None:
    """Reproduz audio sem abrir janelas externas."""
    # Tenta ffplay primeiro (silencioso, sem janela)
    try:
        subprocess.run(
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", filepath],
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        return
    except FileNotFoundError:
        pass

    # Fallback: converte mp3 -> wav com ffmpeg ou av, toca com sounddevice
    try:
        import av
        container = av.open(filepath)
        audio_stream = container.streams.audio[0]
        frames = []
        for frame in container.decode(audio_stream):
            arr = frame.to_ndarray()
            # av retorna float planar, precisamos converter
            if arr.ndim > 1:
                arr = arr[0]  # pega primeiro canal (mono)
            frames.append(arr)
        container.close()

        if not frames:
            return
        audio = np.concatenate(frames)
        # Normaliza para float32 entre -1 e 1
        if audio.dtype != np.float32:
            audio = audio.astype(np.float32)
        if audio.max() > 1.0:
            audio = audio / 32768.0

        sd.play(audio, samplerate=audio_stream.rate)
        sd.wait()
    except Exception:
        # Ultimo fallback: player do Windows (abre janela)
        if sys.platform == "win32":
            import os
            os.startfile(filepath)


def speak(text: str) -> None:
    """Fala o texto em voz alta."""
    if not text:
        return
    print(f"[Syl] Falando: {text[:80]}...")
    filepath = asyncio.run(_synthesize(text))
    _play_audio(filepath)
