"""The archive verification tools must reject unsafe paths before creating an ODB."""
from __future__ import annotations

import importlib
import os
from pathlib import Path

import pytest


@pytest.fixture
def verifier(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "packaging"))
    return importlib.import_module("verify_archive_recovery")


def test_archive_acceptance_resolves_the_actual_workspace(verifier, tmp_path):
    parent = tmp_path / "GPTWork"
    parent.mkdir()
    assert verifier.fixture_root(parent) == parent.resolve()
    with pytest.raises(ValueError, match="GPTWork|C:"):
        verifier.fixture_root(Path(__file__).resolve().parents[2])


@pytest.mark.skipif(os.name != "nt", reason="Windows drive guard")
def test_archive_acceptance_refuses_c_before_making_any_files(verifier, monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("Verification started writing before path validation")

    monkeypatch.setattr(Path, "mkdir", forbidden)
    with pytest.raises(ValueError, match="C:"):
        verifier.verify("--source", None, destination_root=Path("C:/GPTWork"))
    with pytest.raises(ValueError, match="C:"):
        verifier.producer(Path("C:/GPTWork"), 0)
