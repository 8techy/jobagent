"""Normalization for cross-source de-duplication: `company|title|first-location-city`."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

_NON_ALNUM = re.compile(r"[^a-z0-9]+")

# Legal/corporate suffixes stripped from the END of a company name only.
_COMPANY_SUFFIXES = frozenset(
    {
        "inc", "incorporated", "llc", "ltd", "limited", "corp", "corporation", "co", "company",
        "technologies", "technology", "holdings", "plc", "gmbh", "lp", "llp", "ag", "sa", "bv",
    }
)  # fmt: skip


def norm_text(value: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return _NON_ALNUM.sub(" ", ascii_.lower().replace("&", " and ")).strip()


def norm_company(value: str) -> str:
    # "S.A." / "L.L.C." -> "SA" / "LLC" so dotted suffixes strip like plain ones.
    tokens = norm_text(value.replace(".", "")).split()
    while len(tokens) > 1 and tokens[-1] in _COMPANY_SUFFIXES:
        tokens.pop()
    return " ".join(tokens)


def first_city(locations: Sequence[str]) -> str:
    if not locations:
        return ""
    city = norm_text(locations[0].split(",")[0])
    return "remote" if city.startswith("remote") else city


def dedupe_key(company: str, title: str, locations: Sequence[str]) -> str:
    return f"{norm_company(company)}|{norm_text(title)}|{first_city(locations)}"
