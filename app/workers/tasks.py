import logging
import uuid

from app.agents.graph import run_report_graph
from app.storage.database import get_sync_db
from app.storage.models import Report, ReportStatus
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="reports.run_pipeline")
def run_report_pipeline(report_id: str) -> None:
    rid = uuid.UUID(report_id)

    with get_sync_db() as db:
        report = db.get(Report, rid)
        if not report:
            logger.warning("report %s not found, skipping", report_id)
            return

        report.status = ReportStatus.processing.value
        db.flush()

        try:
            result = run_report_graph(
                company=report.company,
                query=report.query,
            )
            report.content = result.get("final_report", "")
            report.confidence_score = result.get("confidence_score")
            report.status = ReportStatus.completed.value
        except Exception as exc:
            logger.exception("report %s failed", report_id)
            report.status = ReportStatus.failed.value
            report.error_message = str(exc)[:500]
