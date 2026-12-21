import logging
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import transcritor.audio as audio_module
from transcritor.audio import (
    AudioPrepError,
    SILENCE_FILTER,
    build_ffmpeg_command,
    prepare_audio,
)


def test_comando_ffmpeg_com_e_sem_silenceremove(tmp_path):
    clip = tmp_path / "clip.mp4"
    out = tmp_path / "clip.mp3"
    command = build_ffmpeg_command("ffmpeg-bin", clip, out, True)
    assert command[0] == "ffmpeg-bin"
    assert "-vn" in command
    assert "-af" in command
    assert command[command.index("-af") + 1] == SILENCE_FILTER
    assert command[command.index("-ac") + 1] == "1"
    assert command[command.index("-ar") + 1] == "16000"
    assert command[-1] == str(out)

    command_no_trim = build_ffmpeg_command("ffmpeg-bin", clip, out, False)
    assert "-af" not in command_no_trim
    assert "-vn" in command_no_trim


def test_prepare_audio_fallback_quando_ffmpeg_nao_existe(tmp_path, caplog):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"mp4")
    result = prepare_audio(
        clip, "ffmpeg-que-nao-existe", True, logging.getLogger("test-audio")
    )
    assert result == clip
    assert "clipe original" in caplog.text


def test_prepare_audio_sucesso_cria_mp3(tmp_path, monkeypatch):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"mp4")
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"mp3")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(audio_module.subprocess, "run", fake_run)
    result = prepare_audio(
        clip, "ffmpeg-fake", True, logging.getLogger("test-audio")
    )
    assert result == tmp_path / "clip.mp3"
    assert result.read_bytes() == b"mp3"
    assert len(commands) == 1
    assert SILENCE_FILTER in commands[0]


def test_prepare_audio_falha_do_ffmpeg_usa_clip_original(tmp_path, monkeypatch):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"mp4")

    def fake_run(command, **kwargs):
        Path(command[-1]).write_bytes(b"parcial")
        return SimpleNamespace(returncode=1, stderr="filtro nao suportado")

    monkeypatch.setattr(audio_module.subprocess, "run", fake_run)
    result = prepare_audio(
        clip, "ffmpeg-fake", True, logging.getLogger("test-audio")
    )
    assert result == clip
    assert not (tmp_path / "clip.mp3").exists()


def test_prepare_audio_limite_25mb(tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"12345678")
    with pytest.raises(AudioPrepError):
        prepare_audio(
            clip,
            "ffmpeg-que-nao-existe",
            False,
            logging.getLogger("test-audio"),
            max_bytes=4,
        )


def test_prepare_audio_timeout_usa_clip_original(tmp_path, monkeypatch):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"mp4")

    def fake_run(command, **kwargs):
        raise subprocess.TimeoutExpired(command, 180)

    monkeypatch.setattr(audio_module.subprocess, "run", fake_run)
    result = prepare_audio(
        clip, "ffmpeg-fake", False, logging.getLogger("test-audio")
    )
    assert result == clip
