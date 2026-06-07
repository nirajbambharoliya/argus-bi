import logging
from typing import Any, Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"


def _headers() -> dict[str, str]:
    return {"User-Agent": get_settings().sec_user_agent, "Accept-Encoding": "gzip, deflate"}


def _find_cik(company: str, client: httpx.Client) -> Optional[str]:
    company = company.strip().upper()
    resp = client.get(_TICKERS_URL, headers=_headers(), timeout=30)
    resp.raise_for_status()
    data = resp.json()

    for entry in data.values():
        ticker = str(entry.get("ticker", "")).upper()
        title = str(entry.get("title", "")).upper()
        if company == ticker or company in title:
            return str(entry["cik_str"]).zfill(10)
    return None


def fetch_edgar_filings(company: str, limit: int = 5) -> list[dict[str, Any]]:
    """Pull recent 10-K / 10-Q filings for a ticker or company name."""
    sources: list[dict[str, Any]] = []

    try:
        with httpx.Client() as client:
            cik = _find_cik(company, client)
            if not cik:
                logger.info("no SEC match for %s", company)
                return sources

            url = _SUBMISSIONS_URL.format(cik=cik)
            resp = client.get(url, headers=_headers(), timeout=30)
            resp.raise_for_status()
            payload = resp.json()

            recent = payload.get("filings", {}).get("recent", {})
            forms = recent.get("form", [])
            dates = recent.get("filingDate", [])
            accessions = recent.get("accessionNumber", [])
            primary_docs = recent.get("primaryDocument", [])

            for i, form in enumerate(forms):
                if form not in ("10-K", "10-Q", "8-K"):
                    continue
                accession = accessions[i].replace("-", "")
                doc = primary_docs[i]
                sources.append(
                    {
                        "source": "sec_edgar",
                        "form": form,
                        "date": dates[i],
                        "url": (
                            f"https://www.sec.gov/Archives/edgar/data/"
                            f"{int(cik)}/{accession}/{doc}"
                        ),
                        "title": f"{payload.get('name', company)} {form} ({dates[i]})",
                    }
                )
                if len(sources) >= limit:
                    break
    except Exception:
        logger.exception("edgar fetch failed for %s", company)

    return sources
