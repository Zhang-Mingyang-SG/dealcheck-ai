"""Tests for the settings part of ai.py. No network access."""

import pytest

from ai import load_settings


@pytest.fixture(autouse=True)
def no_dotenv(monkeypatch):
    """Stop load_dotenv from reading a real .env file during tests."""
    monkeypatch.setattr("ai.load_dotenv", lambda *args, **kwargs: None)


def test_load_settings_reads_env(monkeypatch):
    """Settings come from the GEMINI_API_KEY and GEMINI_MODEL environment variables."""
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GEMINI_MODEL", "m")
    s = load_settings()
    assert s.api_key == "k" and s.model == "m"


def test_load_settings_defaults_model(monkeypatch):
    """Without environment variables the key is None and the model uses the default."""
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    s = load_settings()
    assert s.api_key is None and s.model == "gemini-3.8-flash"
