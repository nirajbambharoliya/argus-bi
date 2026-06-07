from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest

from app.agents.graph import run_report_graph


@contextmanager
def _noop_db():
    yield MagicMock()


@pytest.fixture
def mock_pipeline():
    fake_edgar = [
        {
            "source": "sec_edgar",
            "form": "10-K",
            "date": "2024-01-01",
            "url": "https://sec.gov/filing/1",
            "title": "Apple Inc 10-K (2024-01-01)",
        },
        {
            "source": "sec_edgar",
            "form": "10-Q",
            "date": "2024-04-01",
            "url": "https://sec.gov/filing/2",
            "title": "Apple Inc 10-Q (2024-04-01)",
        },
    ]
    with (
        patch("app.agents.nodes.fetch_edgar_filings", return_value=fake_edgar),
        patch("app.agents.nodes.search_web", return_value=[]),
        patch("app.agents.nodes.search_docs", return_value=[]),
        patch("app.agents.nodes.index_sources", return_value=0),
        patch("app.agents.nodes.get_sync_db", _noop_db),
        patch("app.agents.nodes.run_prompt", return_value=None),
    ):
        yield


def test_report_graph_completes(mock_pipeline):
    result = run_report_graph("AAPL", "Q4 revenue trends")

    assert result.get("final_report")
    assert len(result.get("sources", [])) >= 2
    assert result.get("confidence_score") is not None
