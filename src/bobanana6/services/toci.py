"""TOCI: proposition-level compression for text sources (mechanical half).

The model writes propositions; the shell owns everything that can be computed --
anchors, digests, identities, quotas, mandatory-token checks. That split is the
same one aoci uses: a model that computes its own anchors cannot be reproduced,
and a changed byte must invalidate the old identity instead of silently pointing
at the wrong span.

A proposition row is ``claim | locator | condition | quote``. ``quote`` is the
compression key (a verbatim slice of the source), so identity is content
addressed: ``prop:<doc>/<sha8(quote)>`` (I6).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

__all__ = [
    "MANDATORY_PATTERNS",
    "Proposition",
    "Rejected",
    "build_propositions",
    "find_span",
    "locator",
    "mandatory_missing",
    "mandatory_tokens",
    "prop_id",
    "rehydrate",
    "render_volume",
    "span_sha",
    "stale",
    "sufficiency_rate",
]

#: The token classes the spec requires to survive compression verbatim (I2).
MANDATORY_PATTERNS: tuple[str, ...] = (
    r"\d+(?:\.\d+)?%",  # percentages
    r"\d+(?:\.\d+)?",  # numbers
    r"\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?",  # dates
    r"\d+(?:\.\d+)?\s*(?:元|万元|亿元|千元|美元|USD|CNY|kWh|MWh|kg|吨|GB|MB)",
    r"不|未|无|非|禁|除|仅",  # negation / exclusion
    r"若|当|除非|只有|一旦|直到",  # conditions
    r"至少|至多|不超过|不少于",  # quantity bounds
)

#: Words I3 forbids in a claim (a pronoun that needs the context it was cut from).
_PRONOUNS = ("它", "该", "上述", "此")


def find_span(text: str, quote: str, *, start: int = 0) -> tuple[int, int]:  # blame: whitelist — 搜索起点，不影响判定
    """Exact ``(char_start, char_end)``; never a near match."""
    if not quote:
        raise ValueError("empty quote")
    index = text.find(quote, start)
    if index < 0:
        raise LookupError("quote not found: " + quote[:40])
    return index, index + len(quote)


def locator(text: str, start: int, end: int) -> str:
    """``p<page>:<line_start>[-<line_end>]``; without pagination the page is 1."""
    line_start = text.count("\n", 0, start) + 1
    line_end = text.count("\n", 0, end) + 1
    return f"p1:{line_start}" + (f"-{line_end}" if line_end != line_start else "")


def span_sha(text: str, start: int, end: int) -> str:
    return hashlib.sha256(text[start:end].encode("utf-8")).hexdigest()


def prop_id(doc: str, text: str, start: int, end: int) -> str:
    """Content-addressed identity: one changed character changes the id (I6)."""
    return f"prop:{doc}/{span_sha(text, start, end)[:8]}"


def rehydrate(text: str, start: int, end: int) -> str:
    """L1 expansion: a mechanical slice; out of range raises."""
    if not (0 <= start < end <= len(text)):
        raise ValueError(f"span out of range: {start}-{end} / {len(text)}")
    return text[start:end]


def stale(recorded_sha: str, text: str, start: int, end: int) -> bool:
    """``recorded_sha`` may be the full digest or the 8-char identity prefix."""
    return not span_sha(text, start, end).startswith(recorded_sha)


@dataclass(frozen=True)
class Rejected:
    """A row that may not enter the volume, with the invariant it broke."""

    invariant: str
    detail: str
    claim: str = ""  # blame: whitelist — 只用于报错定位


@dataclass(frozen=True)
class Proposition:
    doc: str
    claim: str
    locator: str
    condition: str
    quote: str
    id: str
    sha: str


def _claim_problem(claim: str) -> str:
    if not claim.strip():
        return "empty claim"
    for word in _PRONOUNS:
        if word in claim:
            return f"claim still uses a pronoun {word!r} (I3)"
    return ""


def build_propositions(
    doc: str,
    source_text: str,
    rows: Iterable[Sequence[str]],
    *,
    quote_max: int = 40,  # blame: whitelist — 输入格式上限，不是判定阈值
) -> tuple[tuple[Proposition, ...], tuple[Rejected, ...]]:
    """Turn model-supplied rows into propositions, enforcing I1/I3/I4.

    A row is ``(claim, condition, quote)``. The shell finds the anchor itself; a
    quote that is not in the source, an empty locator, or a claim that still says
    "it" is rejected rather than repaired.
    """
    accepted: list[Proposition] = []
    rejected: list[Rejected] = []
    seen: set[str] = set()
    for row in rows:
        claim = str(row[0]).strip() if len(row) > 0 else ""
        condition = str(row[1]).strip() if len(row) > 1 else ""
        quote = str(row[2]) if len(row) > 2 else ""
        problem = _claim_problem(claim)
        if problem:
            rejected.append(Rejected("I3", problem, claim))
            continue
        if not quote.strip():
            rejected.append(Rejected("I1", "missing quote (no anchor can be computed)", claim))
            continue
        if len(quote) > quote_max:
            rejected.append(Rejected("quote_length", f"quote is {len(quote)} > {quote_max} characters", claim))
            continue
        try:
            start, end = find_span(source_text, quote)
        except (LookupError, ValueError) as exc:
            rejected.append(Rejected("I1", str(exc), claim))
            continue
        identity = prop_id(doc, source_text, start, end)
        if identity in seen:
            rejected.append(Rejected("I4", f"duplicate proposition {identity}", claim))
            continue
        seen.add(identity)
        accepted.append(
            Proposition(
                doc=doc,
                claim=claim,
                locator=locator(source_text, start, end),
                condition=condition,
                quote=quote,
                id=identity,
                sha=span_sha(source_text, start, end),
            )
        )
    return tuple(accepted), tuple(rejected)


def render_volume(doc: str, propositions: Sequence[Proposition]) -> str:
    """One line per proposition, no folding (I5)."""
    lines = ["#TOCI-PROP-VOLUME: 1", f"#Doc: {doc}"]
    for prop in propositions:
        lines.append(f"{prop.claim} | {prop.locator} | {prop.condition} | {prop.quote} | R:{prop.id}")
    return "\n".join(lines) + "\n"


def mandatory_tokens(text: str) -> tuple[str, ...]:
    """The tokens that must survive compression verbatim (I2)."""
    found: list[str] = []
    for pattern in MANDATORY_PATTERNS:
        found.extend(match.group(0) for match in re.finditer(pattern, text))
    return tuple(dict.fromkeys(found))


def mandatory_missing(source_text: str, compressed_text: str) -> tuple[str, ...]:
    """Tokens present in the source but missing (as substrings) from the product."""
    return tuple(token for token in mandatory_tokens(source_text) if token not in compressed_text)


def sufficiency_rate(correct: int, total: int) -> float:
    """The spec's "is it compressed enough" reading; ``>= 0.90`` passes."""
    return 0.0 if total <= 0 else correct / total
