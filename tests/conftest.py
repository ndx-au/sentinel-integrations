"""Every pytest scratch file belongs to this invocation's private temporary directory."""

import json
import os
import shutil
import tempfile
from pathlib import Path

import pytest

from ndx_sentinel.runtime import Runtime
from ndx_sentinel.targets import Target, TargetRegistry

_JOB = None


def pytest_configure(config):
    global _JOB
    base = os.environ.get("RUNNER_TEMP") or os.environ.get("TMPDIR") or tempfile.gettempdir()
    _JOB = Path(tempfile.mkdtemp(prefix="job.", dir=base))
    for key in ("TMPDIR", "TMP", "TEMP", "PYTEST_DEBUG_TEMPROOT", "UV_CACHE_DIR"):
        os.environ[key] = str(_JOB)
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    config.option.basetemp = str(_JOB / "pytest")


def pytest_unconfigure(config):
    if _JOB:
        shutil.rmtree(_JOB, ignore_errors=True)


@pytest.fixture
def runtime(tmp_path):
    root = tmp_path / "sre"
    root.mkdir()
    target = Target("personal", root=str(root), personal=True, isolation_verified=True)
    (root / ".sentinel").mkdir()
    (root / ".sentinel/personal.json").write_text(
        json.dumps({"profile": "personal-v2", "target": "personal", "root": str(root)})
    )
    return Runtime(
        TargetRegistry({"personal": target}),
        state_dir=tmp_path / "state",
        requester=lambda: "session-a",
    )
