from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.manager import Manager

import structlog
logger = structlog.get_logger(__name__)

from abc import ABC, abstractmethod 
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional, NamedTuple
import traceback

from devsignals.core.job import Job


class Worker(ABC):
    class Frequency(Enum):
        WEEKLY = "WEEKLY"
        DAILY = "DAILY"
        FIVE_MINUTES = "FIVE_MINUTES"
        HOURLY = "HOURLY"
        MINUTELY = "MINUTELY"
        ONE_TIME = "ONE_TIME"

    class JobExecutionResult(NamedTuple):
        success: bool
        row_count: int
        parameters: dict
        error: Optional[str] = None
    
    def __init__(self, id:str, manager:Manager):
        self._id = id
        self.manager = manager
        self.stop_event = manager.stop_event
        self.job = None
        self.last_job = None
        self.schedule_job()

    @property
    def id(self)->str:
        return (f"{self.__class__.__name__}:{self._id}")

    @property
    @abstractmethod
    def frequency(self)->Worker.Frequency:
        """This property must be implemented by subclasses."""
        pass

    def schedule_job(self):
        '''
        Called by the constructor and then by start_job.
        '''
    
        # On first call there will be no current job; query the database to get prior execution context.
        # OR the previous job failed and we should use that to hydrate to respect watermark.
        if self.job is None:
            self.job = self.manager.database.get_last_job_execution(
                supervisor_id=self.manager.supervisor_id,
                manager_id=self.manager.id,
                worker_id=self.id
            )
       
        # Create a new job instance
        next_job = Job(supervisor_id=self.manager.supervisor_id, manager_id=self.manager.id, worker_id=self.id)
        due_at = None
        now = datetime.now(timezone.utc)

        # calculatre due_at_time based on the current job
        if(self.job and self.job.status is Job.Status.COMPLETED):
            last_start_time = self.job.start_time
            match self.frequency:
                case Worker.Frequency.WEEKLY:
                    due_at = last_start_time + timedelta(days=7)
                case Worker.Frequency.DAILY:
                    due_at = last_start_time + timedelta(days=1)
                case Worker.Frequency.FIVE_MINUTES:
                    due_at = last_start_time + timedelta(minutes=5)
                case Worker.Frequency.HOURLY:
                    due_at = last_start_time + timedelta(hours=1)
                case Worker.Frequency.MINUTELY:
                    due_at = last_start_time + timedelta(minutes=1)
        else:
            if self.job:
                if self.job.status is not Job.Status.COMPLETED:
                    logger.warn(
                        "scheduling_immediately_prior_job_failure",
                        prior_job_status=self.job.status,
                        supervisor_id=self.manager.supervisor_id,
                        manager_id=self.manager.id,
                        worker_id=self.id
                    )
                    # attempt to hydrate with previous successful job
                    self.job = self.manager.database.get_last_job_execution(
                        supervisor_id=self.manager.supervisor_id,
                        manager_id=self.manager.id,
                        worker_id=self.id
                    )
            else:
                logger.warn(
                    "scheduling_immediately_no_prior_job",
                    supervisor_id=self.manager.supervisor_id,
                    manager_id=self.manager.id,
                    worker_id=self.id
                )
            due_at = now
        
        # Check for lag
        if due_at<now:
            lag_delta = now - due_at
            lag_minutes = lag_delta.total_seconds() / 60
            logger.warn(
                "job_lagging",
                job_id=next_job.id,
                lag_time_minutes=f"{lag_minutes:.2f}"
            )
            due_at = now
            

        next_job.schedule(due_at=due_at)

        # rotate out the current job
        self.last_job = self.job
        self.job = next_job

        # schedule job with the manager
        self.manager.queue_job(worker_id=self.id, job=self.job)
                              
    def start_job(self):
        """
        Called by the Manager thread that works the queue.
        """

        # check if we should not event start
        if self.stop_event.is_set():
            logger.warn(
                "shutting_down_worker",
                worker_id=self.id
            )
            return

        # execute the job implemented by the worker
        try:
            self.job.start()
            result = self.execute_job()

            #map result to job
            self.job.parameters = result.parameters
            self.job.rows_generated = result.row_count
            self.job.error = result.error

            if(result.success):
                self.job.complete()
            else:
                self.job.fail(result.error) 
        except Exception as e:
            self.job.fail(str(e) + traceback.format_exc())
            logger.error(f"Fatal error in job execution {self.job.error}")

        # add job entry to the database
        self.manager.database.insert_job_execution(
            supervisor_id=self.manager.supervisor_id,
            manager_id=self.manager.id,
            worker_id=self.id,
            job=self.job
        )

        # re-schedule the worker
        if(self.frequency is not Worker.Frequency.ONE_TIME):
            self.schedule_job()
            
        return
    
    @abstractmethod
    def execute_job(self) -> Worker.JobExecutionResult:
        """
        Execute the job.
        
        Returns:
            Returns:
                Worker.ExecutionResult: containing succes flag, row_count, paramters and error trace
        """
        pass