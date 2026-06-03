from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.supervisor import Supervisor

import structlog
logger = structlog.get_logger(__name__)

from datetime import datetime, timezone
import threading
import time

from devsignals.config.config import Config
from devsignals.database.database import Database
from devsignals.core.manager import Manager
from devsignals.managers.x.user_posts_worker import UserPostsWorker


class XManager(Manager):
    def __init__(
            self, 
            *,
            id: str, 
            params: dict, 
            supervisor_id: str, 
            database: Database, 
            config: Config,
            stop_event: threading.Event
        ):
        super().__init__(
            id=id, 
            params=params, 
            supervisor_id=supervisor_id, 
            database=database,
            config=config,
            stop_event=stop_event)

        self._lock = threading.Lock()
       

        self.add_worker(UserPostsWorker(manager=self,user_id="773228855092011008"))
            
        
    def queries(self):
        raw_queries = self.params.get("queries") or []
        
        active_queries = [
            item for item in raw_queries 
            if isinstance(item, dict) and item.get("is_active") is True
        ]
        return active_queries
   
