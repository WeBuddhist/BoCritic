"""The version stamp: what produced a result, so a caller can offer a re-run when it changes."""

from __future__ import annotations

import json
from importlib import metadata

# Bumped whenever the difference classes or their ranking change (the classifier's ticket
# carries pydurma-ui's core-13 taxonomy over).
TAXONOMY_VERSION = "1"  # 1: the surface classes behind punctuation and formatting differences


def package_version(name: str) -> str:
    """The installed version of ``name``, with its Git commit when installed from Git."""
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return "not installed"
    raw = dist.read_text("direct_url.json")
    commit = json.loads(raw).get("vcs_info", {}).get("commit_id") if raw else None
    return f"{dist.version}+{commit}" if commit else dist.version
