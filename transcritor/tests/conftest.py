import json
from dataclasses import replace

import pytest

from transcritor.config import load_config


@pytest.fixture
def make_config(tmp_path):
    def _make(**overrides):
        options = {"litellm_key": "test-key", **overrides}
        path = tmp_path / "options.json"
        path.write_text(json.dumps(options), encoding="utf-8")
        config = load_config(path)
        return replace(
            config,
            db_path=str(tmp_path / "transcritor.db"),
            ffmpeg_bin="ffmpeg-nao-existe",
        )

    return _make
