"""A fake remote for botok's dictionary: botok downloads it from GitHub on first use, and the tests
give it the copy in ``tests/data/botok`` instead, unpacked in a temporary directory."""

import types
from pathlib import Path

import botok.config
import pytest
import requests

DIALECT_PACK = Path(__file__).parent / "data" / "botok" / "general.zip"


def _get(url, **_):
    if url.endswith("/releases/latest"):
        return types.SimpleNamespace(json=lambda: {"tag_name": "fake"})
    if url.endswith("/fake/general.zip"):
        return types.SimpleNamespace(content=DIALECT_PACK.read_bytes())
    raise AssertionError(f"botok asked the fake remote for {url}")


@pytest.fixture(scope="session", autouse=True)
def botok_remote(tmp_path_factory):
    # for the whole session: BoCritic and BoOrtho each build their tokenizer once and keep it
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(botok.config, "DEFAULT_BASE_PATH", tmp_path_factory.mktemp("dialect_packs"))
        fake = types.SimpleNamespace(get=_get, RequestException=requests.RequestException)
        patch.setattr(botok.config, "requests", fake)
        yield
