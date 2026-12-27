"""The preserved CI entry point requires actual Hermes validation, never a silent skip."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def validator():
    path = Path(__file__).resolve().parents[1] / "scripts/validate_plugin.py"
    spec = importlib.util.spec_from_file_location("validation_gate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_missing_real_hermes_fails(validator, monkeypatch):
    monkeypatch.setattr(validator.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="unavailable"):
        validator.require_hermes()


def test_real_validator_failure_propagates(validator, monkeypatch):
    calls = []

    def failed(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(validator.subprocess, "run", failed)
    with pytest.raises(RuntimeError, match="validation failed"):
        validator.require_hermes(executable="hermes")
    assert calls[0][1:3] == ["plugins", "validate"]


def test_standalone_manifest_registration(validator):
    tools = validator.standalone()["tools"]
    assert len(tools) == 12
    assert "sentinel_proposal" in tools
