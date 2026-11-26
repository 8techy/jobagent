from __future__ import annotations

import pytest

from app.config import DEFAULT_JOBRIGHT_REPOS, DEFAULT_SIMPLIFY_FEEDS, Settings


def test_feed_lists_parse_from_csv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SIMPLIFY_FEEDS", " a/b@dev , c/d@main,")
    monkeypatch.setenv("JOBRIGHT_REPOS", "")
    s = Settings()
    assert s.simplify_feeds == ["a/b@dev", "c/d@main"]
    assert s.jobright_repos == list(DEFAULT_JOBRIGHT_REPOS)


def test_feed_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SIMPLIFY_FEEDS", raising=False)
    assert Settings().simplify_feeds == list(DEFAULT_SIMPLIFY_FEEDS)


def test_short_jwt_secret_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_JWT_SECRET", "short")
    with pytest.raises(ValueError):
        Settings()
