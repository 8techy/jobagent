"""ATS detection from a posting URL's hostname."""

from __future__ import annotations

from urllib.parse import urlsplit

# (hostname suffix, ats). A host matches if it equals the suffix or ends with "." + suffix.
_RULES: tuple[tuple[str, str], ...] = (
    ("myworkdayjobs.com", "workday"),
    ("myworkdaysite.com", "workday"),
    ("greenhouse.io", "greenhouse"),
    ("lever.co", "lever"),
    ("ashbyhq.com", "ashby"),
    ("oraclecloud.com", "oracle"),
    ("icims.com", "icims"),
    ("smartrecruiters.com", "smartrecruiters"),
    ("workable.com", "workable"),
    ("eightfold.ai", "eightfold"),
    ("successfactors.com", "successfactors"),
    ("successfactors.eu", "successfactors"),
    ("sapsf.com", "successfactors"),
    ("jobvite.com", "jobvite"),
    ("taleo.net", "taleo"),
    ("ultipro.com", "ultipro"),
    ("bamboohr.com", "bamboohr"),
    ("rippling.com", "rippling"),
    ("jobright.ai", "jobright_redirect"),
)

KNOWN_ATS: frozenset[str] = frozenset({ats for _, ats in _RULES} | {"custom"})


def hostname(url: str) -> str:
    try:
        return (urlsplit(url.strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def detect_ats(url: str) -> str:
    host = hostname(url)
    for suffix, ats in _RULES:
        if host == suffix or host.endswith("." + suffix):
            return ats
    return "custom"
