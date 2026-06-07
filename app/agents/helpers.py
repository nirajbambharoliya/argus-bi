from typing import Any, Optional

from app.config import get_settings

MIN_SOURCES_FOR_REVISION = 2
MIN_ANALYSIS_LENGTH = 120


def format_sources(sources: list[dict[str, Any]]) -> str:
    if not sources:
        return "No external sources found."

    lines = []
    for i, source in enumerate(sources, 1):
        title = source.get("title") or source.get("form") or "untitled"
        url = source.get("url", "")
        extra = source.get("snippet") or source.get("form") or ""
        label = source.get("source", "?")
        lines.append(f"{i}. [{label}] {title}\n   {url}\n   {extra}")
    return "\n".join(lines)


def dedupe_sources(sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []

    for source in sources:
        url = source.get("url", "")
        if url and url in seen:
            continue
        if url:
            seen.add(url)
        unique.append(source)

    return unique


def needs_revision(sources: list, analysis: str, revision_count: int) -> bool:
    thin = len(sources) < MIN_SOURCES_FOR_REVISION
    short = len(analysis) < MIN_ANALYSIS_LENGTH
    return (thin or short) and revision_count == 0


def calc_confidence(
    source_count: int,
    had_revision: bool,
    has_llm: Optional[bool] = None,
) -> float:
    if has_llm is None:
        has_llm = get_settings().has_llm

    score = min(0.4 + source_count * 0.1, 0.85)
    if has_llm:
        score = min(score + 0.1, 0.95)
    if had_revision:
        score *= 0.8
    return round(score, 2)
