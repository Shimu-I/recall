from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Job
from app.schemas.jobs import JobOut
from app.services import jobs as jobstore

router = APIRouter(prefix="/jobs", tags=["jobs"])
Db = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[JobOut])
def list_jobs(db: Db, video_id: int | None = None) -> list[JobOut]:
    query = select(Job).order_by(Job.id.desc()).limit(100)
    if video_id is not None:
        query = query.where(Job.video_id == video_id)
    return [jobstore.job_out(j) for j in db.scalars(query)]


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Db) -> JobOut:
    return jobstore.job_out(jobstore.get_job(db, job_id))


@router.post("/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: int, db: Db) -> JobOut:
    return jobstore.job_out(jobstore.cancel_job(db, jobstore.get_job(db, job_id)))


@router.post("/{job_id}/retry", response_model=JobOut)
def retry_job(job_id: int, request: Request, db: Db) -> JobOut:
    job = jobstore.retry_job(db, jobstore.get_job(db, job_id))
    request.app.state.worker.wake()
    return jobstore.job_out(job)
