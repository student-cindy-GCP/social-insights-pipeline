from __future__ import annotations  

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.database import Database
    from devsignals.config import Config


import structlog
logger = structlog.get_logger(__name__)

import threading

from devsignals.core.manager import Manager
from devsignals.managers.github.quota_checker import QuotaChecker
from devsignals.managers.github.issues_worker import IssuesWorker

class GitHubManager(Manager):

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
            stop_event=stop_event
        )

        self.quota_checker: QuotaChecker = QuotaChecker(self.config.github_client_secret["token"])
        self._lock = threading.Lock()

        

        for item in self.repos():
            self.add_worker(
                worker=IssuesWorker(
                    id=item["id"], 
                    repo_name=item["repo_name"], 
                    manager=self,
                    look_back=item["look_back"]
                )
            )

    def repos(self):
        active_repos = [item for item in self.params["repos"] if item.get("is_active") == True]
        return active_repos
    
    '''
        def ingest_issues_for_repo(target_name, start_date, end_date):
        target = config.get_repo_target(target_name)
        if end_date is None:
            end_date = datetime.now(timezone.utc).strftime('%m-%d-%Y')
        dates = pd.date_range(start_date, end=end_date, freq='D')

        for date in dates:
            date_str = date.strftime('%Y-%m-%d')  
            rows = issues.get_issues_for_day(target["repo_owner"], target["repo_name"], date_str)
            if len(rows)>0:
                database.ingest_rows(rows, database.GH_ISSUES_SCHEMA)

    #database.create_table(database.GH_ISSUES_SCHEMA, True)

    ingest_issues_for_repo("google-python-adk", "2025-10-01", None)
    '''