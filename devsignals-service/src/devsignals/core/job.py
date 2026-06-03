import structlog
logger = structlog.get_logger(__name__)

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

import uuid

class Job():
    class Status(Enum):
        COMPLETED = "COMPLETED"
        FAILED = "FAILED"
        RUNNING = "RUNNING"
        SCHEDULED = "SCHEDULED"
        PENDNING = "PENDING"

    def __init__(self, *, supervisor_id: str, manager_id: str, worker_id: str):
        # identity
        self.id = str(uuid.uuid4())
        self.supervisor_id = supervisor_id
        self.manager_id = manager_id
        self.worker_id = worker_id

        # scheduling
        self.status =  Job.Status.PENDNING
        self.scheduled_at = None
        self.due_at = None
        self.start_time = None
        self.end_time = None

        # state
        self.error = None
        self.parameters = {}
        self.rows_generated = None
    
    @property
    def duration(self) -> Optional[float]:
        if not self.start_time:
            return None

        end = self.end_time or datetime.now(timezone.utc)

        return round((end - self.start_time).total_seconds(), 2)
        
    def schedule(self, due_at:datetime):
        self.scheduled_at = datetime.now(timezone.utc)
        self.due_at = due_at
        self.status = Job.Status.SCHEDULED
        logger.info(
            "job_scheduled",
            id=self.id,
            name=self.full_name,
            due_at=self.due_at.isoformat()
        )

    def start(self):
        self.start_time = datetime.now(timezone.utc)
        self.status = Job.Status.RUNNING
        logger.info(
            "job_starting",
            id=self.id,
            name=self.full_name
        )

    def complete(self):
        self.end_time = datetime.now(timezone.utc)
        self.status = Job.Status.COMPLETED
        logger.info(
            "job_completed",
            id=self.id,
            name=self.full_name
        )
       
    def fail(self, error: str):
        self.end_time = datetime.now(timezone.utc)
        self.status = Job.Status.FAILED
        self.error = error
        logger.warn(
            "job_failed",
            id=self.id,
            name=self.full_name,
            error=self.error
        )

    def report_progress(self, params:dict):
        logger.info(
            "job_progress",
            job_id=self.full_name,
            duration_secs=self.duration,
            **params
        )

    @property
    def full_name(self):
        return (
            f"{self.supervisor_id}:"
            f"{self.manager_id}:"
            f"{self.worker_id}:"
            f"{self.id}"
        )
  