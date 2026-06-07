from typing import Any, Optional, TypedDict


class ReportState(TypedDict, total=False):
    company: str
    query: str
    sources: list[dict[str, Any]]
    research_summary: str
    analysis: str
    critique: str
    needs_revision: bool
    revision_count: int
    final_report: str
    confidence_score: float
