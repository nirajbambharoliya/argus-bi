from langgraph.graph import END, START, StateGraph

from app.agents.nodes import (
    analyst_node,
    critic_node,
    researcher_node,
    route_after_critic,
    writer_node,
)
from app.agents.state import ReportState


def build_graph():
    g = StateGraph(ReportState)

    g.add_node("researcher", researcher_node)
    g.add_node("analyst", analyst_node)
    g.add_node("critic", critic_node)
    g.add_node("writer", writer_node)

    g.add_edge(START, "researcher")
    g.add_edge("researcher", "analyst")
    g.add_edge("analyst", "critic")
    g.add_conditional_edges(
        "critic",
        route_after_critic,
        {"analyst": "analyst", "writer": "writer"},
    )
    g.add_edge("writer", END)

    return g.compile()


def run_report_graph(company: str, query: str) -> ReportState:
    graph = build_graph()
    return graph.invoke(
        {
            "company": company,
            "query": query,
            "sources": [],
            "revision_count": 0,
        }
    )
