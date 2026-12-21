"""Preparacao de audio dos clipes com ffmpeg (mp3 16k mono e silenceremove)."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

MAX_AUDIO_BYTES = 25 * 1024 * 1024

SILENCE_FILTER = (
    "silenceremove=start_periods=1:start_duration=0.2:start_threshold=-35dB:"
    "stop_periods=-1:stop_duration=0.5:stop_threshold=-35dB"
)

FFMPEG_TIMEOUT_SECONDS = 180


class AudioPrepError(Exception):
    """Nao foi possivel preparar o audio dentro do limite de 25MB."""


def build_ffmpeg_command(
    ffmpeg_bin: str,
    clip_path: Path,
    out_path: Path,
    trim_silence: bool,
) -> list[str]:
    command = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(clip_path),
        "-vn",
    ]
    if trim_silence:
        command += ["-af", SILENCE_FILTER]
    command += ["-ac", "1", "-ar", "16000", "-b:a", "32k", str(out_path)]
    return command


def prepare_audio(
    clip_path: Path,
    ffmpeg_bin: str,
    trim_silence: bool,
    logger: logging.Logger,
    max_bytes: int = MAX_AUDIO_BYTES,
) -> Path:
    """Gera mp3 16k mono (com ou sem silenceremove); cai para o mp4 original.

    Retorno pode ser o mp3 preparado ou o proprio clip_path (fallback).
    """
    out_path = clip_path.with_suffix(".mp3")
    command = build_ffmpeg_command(ffmpeg_bin, clip_path, out_path, trim_silence)
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=FFMPEG_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning("ffmpeg indisponivel/falhou (%s); usando o clipe original", exc)
        result = None
    if result is not None:
        if result.returncode == 0 and out_path.exists() and out_path.stat().st_size > 0:
            if out_path.stat().st_size < max_bytes:
                logger.info(
                    "audio preparado: %s (%d bytes, trim_silence=%s)",
                    out_path.name,
                    out_path.stat().st_size,
                    trim_silence,
                )
                return out_path
            logger.warning(
                "mp3 gerado com %d bytes (>= %d); usando o clipe original",
                out_path.stat().st_size,
                max_bytes,
            )
            out_path.unlink(missing_ok=True)
        else:
            stderr = (result.stderr or "").strip().replace("\n", " ")[:300]
            logger.warning(
                "ffmpeg retornou %s%s; usando o clipe original",
                result.returncode,
                f" ({stderr})" if stderr else "",
            )
            out_path.unlink(missing_ok=True)

    try:
        clip_size = clip_path.stat().st_size
    except OSError as exc:
        raise AudioPrepError(f"clipe original inacessivel: {exc}") from exc
    if clip_size < max_bytes:
        return clip_path
    raise AudioPrepError(
        f"clipe original com {clip_size} bytes nao cabe no limite de {max_bytes}"
    )
