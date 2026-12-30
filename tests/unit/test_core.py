"""The private core replaces the demo modules only when it is installed."""

import sys
from types import ModuleType

import pytest

from qavyn.config.core import private_core


def test_demo_version_is_kept_without_the_package(monkeypatch):
    def missing(name):
        raise ModuleNotFoundError(name="qavyn_core")

    monkeypatch.delenv("QAVYN_CORE", raising=False)
    monkeypatch.setattr("qavyn.config.core.import_module", missing)
    assert private_core("ranking") == {}


def test_installed_package_is_used_unless_demo_is_asked(monkeypatch):
    core, ranking = ModuleType("qavyn_core"), ModuleType("qavyn_core.ranking")
    core.__path__, ranking.DEFAULT_WEIGHTS = [], {"price": 1.0}
    monkeypatch.setitem(sys.modules, "qavyn_core", core)
    monkeypatch.setitem(sys.modules, "qavyn_core.ranking", ranking)
    monkeypatch.delenv("QAVYN_CORE", raising=False)
    assert private_core("ranking") == {"DEFAULT_WEIGHTS": {"price": 1.0}}
    monkeypatch.setenv("QAVYN_CORE", "demo")
    assert private_core("ranking") == {}


def test_incomplete_package_is_reported(monkeypatch):
    core = ModuleType("qavyn_core")
    core.__path__ = []
    monkeypatch.setitem(sys.modules, "qavyn_core", core)
    monkeypatch.delenv("QAVYN_CORE", raising=False)
    with pytest.raises(ModuleNotFoundError):
        private_core("absent")
