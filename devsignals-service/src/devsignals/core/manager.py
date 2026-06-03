from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.supervisor import Supervisor


import structlog
logger = structlog.get_logger(__name__)

from concurrent.futures import ThreadPoolExecutor
from queue import PriorityQueue, Empty
from datetime import datetime, timezone
import threading
import time

from enum import Enum

from devsignals.core.job import Job
from devsignals.core.worker import Worker
from devsignals.database.database import Database
from devsignals.config.config import Config

class ManagerStatus(Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    CRASHED = "CRASHED"
    STOPPED = "STOPPED"

class Manager():
    def __init__(
            self, 
            *,
            id: str, 
            params: dict, 
            supervisor_id: str, 
            database: Database,
            config: Config,
            stop_event:threading.Event
        ):
        self.id = id
        self.params = params
        self.supervisor_id = supervisor_id
        self.database = database
        self.config= config
        self.workers = {}
        self.job_queue = PriorityQueue()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.futures = set()
        self.running_count = 0
        self.pending_count = 0
        self.done_count = 0
        self._thread = None
        self._lock = threading.Lock()
        self.stop_event = stop_event
        self._status = ManagerStatus.IDLE
        self._last_heartbeat = None
        self._error_message = None

    def add_worker(self, worker:Worker):
        self.workers[worker.id] = worker
        logger.info(
            "added_worker",
            worker_id=worker.id,
            manager_id=worker.manager.id
        )

    def start(self):
        self._status = ManagerStatus.RUNNING
        self._last_heartbeat = datetime.now(timezone.utc)
        self._thread = threading.Thread(target=self._run, daemon=False)
        self._thread.start()


    def is_alive(self) -> bool:
        self.log_status()
        """Determines if the manager is healthy."""
        if self._status != ManagerStatus.RUNNING:
            return False
        
        # Optional: Check if the heartbeat is too old (e.g., > 5 mins)
        diff = datetime.now(timezone.utc) - self._last_heartbeat
        return diff.total_seconds() < 300

    def log_status(self):
        logger.info(
            "manager_status",
            id=self.id,
            status=self._status.name,
            last_heartbeat=self._last_heartbeat.isoformat(),
            workers=len(self.workers),
            running=self.running_count,
            pending=self.pending_count,
            done=self.done_count,
            err=self._error_message
        )

    def stop(self):
        """Orchestrates a graceful shutdown of the manager and its executor."""
        self._status = ManagerStatus.STOPPED
        # Note: self.stop_event is shared, so the Supervisor likely already set it,
        # but setting it here again is a safe 'double-check'.
        self.stop_event.set()

        logger.warn("manager_shutdown_initiated", id=self.id)

        # 1. Shut down the ThreadPoolExecutor
        # wait=True means it will finish currently running jobs but won't accept new ones
        self.executor.shutdown(wait=True)
        logger.info("manager_executor_drained", id=self.id)

        # 2. Join the main manager thread
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
            logger.info("manager_thread_joined", id=self.id)
    
    def queue_job(self, worker_id:str, job:Job):
        self.job_queue.put((job.due_at, job.id, worker_id ))
        logger.info(
            "enqued_job",
            manager_id=self.id,
            worker_id=worker_id,
            due_at=job.due_at.isoformat()
        )
    
    def _run(self):
        while not self.stop_event.is_set():
            try:
                self._last_heartbeat = datetime.now(timezone.utc)

                self.executor_stats()

                if self.job_queue.empty():
                    self.stop_event.wait(timeout=1.0)
                    continue

                try:
                    job = self.job_queue.get(timeout=1.0)
                    worker_id = job[2]
                    worker: Worker = self.workers[worker_id]    
                except Empty:
                    logger.warn(
                        "empty_workers",
                        worker_id=self.id)
                    continue   

                now = datetime.now(timezone.utc)
                if worker.job.due_at <= now:
                    self.futures.add(self.executor.submit(worker.start_job))
                    self.job_queue.task_done()
                else:
                    self.job_queue.put(job) 
                    self.job_queue.task_done() 
                    self.stop_event.wait(timeout=1.0) # limit CPU spin               
            except Empty:
                logger.info(f"Manager {self.id} queue is empty.")
                continue
            except Exception as e:
                logger.warning(f"Exception in {self.id} manager {e}")
                continue
        logger.info(f"Shutting down manager {self.id} ")

    def executor_stats(self):
        done_count = 0
        running_count = 0
        pending_count = 0
        
        # defend against other threads updating the set
        with self._lock:
            futures_snapshot = list(self.futures)
        
        # create stats
        for f in futures_snapshot:
            if f.done():
                done_count += 1
                self.futures.discard(f)
            if not f.running() and not f.done():
                pending_count += 1
            if f.running():
                running_count += 1
       
        # udpate stats
        with self._lock:
            self.running_count = running_count
            self.pending_count = pending_count
            self.done_count += done_count

    @property
    def status_report(self):
        """Returns a snapshot for the Supervisor to log, including backlog depth."""
        # Use the internal _work_queue to see what the executor is hiding
        executor_backlog = 0
        try:
            executor_backlog = self.executor._work_queue.qsize()
        except AttributeError:
            pass # Safety check in case of internal Python changes

        return {
            "id": f"{self.supervisor_id}:{self.id}",
            "status": self._status.name,
            "job_queue_depth": self.job_queue.qsize(), # Items not yet due
            "executor_backlog": executor_backlog,     # Items due but waiting for thread
            "last_heartbeat": self._last_heartbeat,
            "error": self._error_message
        }