from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.report import ReportCreate, ReportListOut, ReportOut
from app.storage.models import Report, ReportStatus
from app.workers.tasks import run_report_pipeline

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("", response_model=ReportOut, status_code=201)
async def create_report(body: ReportCreate, db: AsyncSession = Depends(get_db)):
    report = Report(
        company=body.company.strip(),
        query=body.query.strip(),
        status=ReportStatus.pending.value,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)

    run_report_pipeline.delay(str(report.id))
    return report


@router.get("", response_model=ReportListOut)
async def list_reports(
    company: Optional[str] = None,
    status: Optional[ReportStatus] = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if company:
        filters.append(Report.company.ilike(f"%{company.strip()}%"))
    if status:
        filters.append(Report.status == status.value)

    count_q = select(func.count()).select_from(Report)
    list_q = (
        select(Report)
        .order_by(Report.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    for clause in filters:
        count_q = count_q.where(clause)
        list_q = list_q.where(clause)

    total = (await db.execute(count_q)).scalar_one()
    items = (await db.execute(list_q)).scalars().all()
    return ReportListOut(items=items, total=total)


@router.get("/{report_id}", response_model=ReportOut)
async def get_report(report_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="report not found")
    return report
