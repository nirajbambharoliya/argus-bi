from app.agents.helpers import (
    calc_confidence,
    dedupe_sources,
    format_sources,
    needs_revision,
)
from app.agents.llm import run_prompt
from app.agents.prompts import (
    ANALYST_SYSTEM,
    CRITIC_SYSTEM,
    RESEARCHER_SYSTEM,
    WRITER_SYSTEM,
)
from app.agents.state import ReportState
from app.storage.database import get_sync_db
from app.storage.vector_store import index_sources, search_docs
from app.tools.sec_edgar import fetch_edgar_filings
from app.tools.tavily_search import search_web


def researcher_node(state: ReportState) -> dict:
    company = state["company"]
    query = state["query"]

    with get_sync_db() as db:
        cached = search_docs(db, company, query, limit=3)

    edgar = fetch_edgar_filings(company)
    web = search_web(f"{company} {query}", max_results=5)
    sources = dedupe_sources(cached + edgar + web)

    with get_sync_db() as db:
        index_sources(db, company, edgar + web)

    llm_text = run_prompt(
        system=RESEARCHER_SYSTEM,
        user=(
            f"Company: {company}\nQuestion: {query}\n\n"
            f"Sources:\n{format_sources(sources)}"
        ),
    )

    if llm_text:
        summary = llm_text
    else:
        summary = (
            f"Collected {len(edgar)} SEC filings and {len(web)} web results "
            f"for {company} regarding: {query}."
        )

    return {"sources": sources, "research_summary": summary}


def analyst_node(state: ReportState) -> dict:
    company = state["company"]
    query = state["query"]
    sources = state.get("sources", [])
    research = state.get("research_summary", "")

    llm_text = run_prompt(
        system=ANALYST_SYSTEM,
        user=(
            f"Company: {company}\nQuestion: {query}\n\n"
            f"Research:\n{research}\n\nSources:\n{format_sources(sources)}"
        ),
    )

    if llm_text:
        analysis = llm_text
    else:
        analysis = (
            f"## Analysis: {company}\n\n"
            f"**Question:** {query}\n\n"
            f"**Research notes:**\n{research}\n\n"
            f"**Source count:** {len(sources)}\n"
            "(Set OPENAI_API_KEY for deeper synthesis.)"
        )

    return {"analysis": analysis}


def critic_node(state: ReportState) -> dict:
    sources = state.get("sources", [])
    analysis = state.get("analysis", "")
    revisions = state.get("revision_count", 0)
    send_back = needs_revision(sources, analysis, revisions)

    if send_back:
        critique = (
            "Coverage is thin — need more sources or a fuller analysis before publishing."
        )
    else:
        critique = "Analysis looks usable. Proceed to final report."

    llm_text = run_prompt(
        system=CRITIC_SYSTEM,
        user=f"Sources: {len(sources)}\n\nAnalysis:\n{analysis}",
    )
    if llm_text:
        critique = llm_text

    return {
        "critique": critique,
        "needs_revision": send_back,
        "revision_count": revisions + (1 if send_back else 0),
    }


def writer_node(state: ReportState) -> dict:
    company = state["company"]
    query = state["query"]
    analysis = state.get("analysis", "")
    critique = state.get("critique", "")
    sources = state.get("sources", [])

    llm_text = run_prompt(
        system=WRITER_SYSTEM,
        user=(
            f"Company: {company}\nQuestion: {query}\n\n"
            f"Analysis:\n{analysis}\n\nEditor notes:\n{critique}\n\n"
            f"Sources:\n{format_sources(sources)}"
        ),
    )

    if llm_text:
        report = llm_text
    else:
        report = (
            f"# Report: {company}\n\n"
            f"**Query:** {query}\n\n"
            f"## Executive Summary\n"
            f"Automated draft based on {len(sources)} source(s). "
            f"Add OPENAI_API_KEY for richer output.\n\n"
            f"## Findings\n{analysis}\n\n"
            f"## Editor Review\n{critique}\n\n"
            f"## Sources\n{format_sources(sources)}\n"
        )

    confidence = calc_confidence(
        source_count=len(sources),
        had_revision=bool(state.get("needs_revision")),
    )

    return {"final_report": report, "confidence_score": confidence}


def route_after_critic(state: ReportState) -> str:
    if state.get("needs_revision"):
        return "analyst"
    return "writer"
