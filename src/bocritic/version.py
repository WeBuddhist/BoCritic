"""The version stamp: what produced a result, so a caller can offer a re-run when it changes."""

from __future__ import annotations

import json
from importlib import metadata

# Bumped whenever the difference classes, their ranking or what they are given to change (taxonomy.py).
# 5: scripts, compounds across locations, letter classes on readings over 8 syllables;
# 4: sanskrit, from botok's Sanskrit marking; 3: BoOrtho's abbreviation, variant_spelling and
# archaic; 2: pydurma-ui's core-13 classes, ranked (taxonomy.py); 1: its surface classes
TAXONOMY_VERSION = "5"


def package_version(name: str) -> str:
    """The installed version of ``name``, with its Git commit when installed from Git."""
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return "not installed"
    raw = dist.read_text("direct_url.json")
    commit = json.loads(raw).get("vcs_info", {}).get("commit_id") if raw else None
    return f"{dist.version}+{commit}" if commit else dist.version
