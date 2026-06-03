from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.manager import Manager

import structlog
logger = structlog.get_logger(__name__)


#import quota

import time
import pandas as pd
import requests
import structlog
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone


from devsignals.config.config import Config
from devsignals.core.worker import Worker
from devsignals.database.schemas import GitHubSchemas


class IssuesWorker(Worker):
    def __init__(
            self, 
            *,
            id:str, 
            repo_name: str, 
            look_back: date,
            manager: Manager
        ):
        self.repo_name = repo_name
        self.look_back = look_back
        super().__init__(id=id, manager=manager)

    
    @property
    def frequency(self):
        return Worker.Frequency.FIVE_MINUTES
    

    def execute_job(self):
        try:
            # set params
            params = {}
            params["repo_name"] = self.repo_name
            params["look_back"] = self.look_back.isoformat()
       
            client_secret = self.manager.config.github_client_secret["token"]
            current_end_date = datetime.now(timezone.utc).date()

            while current_end_date >= self.look_back:

                # Calculate the start of this 7-day chunk
                # We use max() to ensure we don't go past our absolute look_back date
                chunk_start_date = max(self.look_back, current_end_date - timedelta(days=6))

                self.manager.quota_checker.wait_if_needed(api="search")  

                rows = self.get_issues_for_day(
                    github_token=client_secret, 
                    repo_name=self.repo_name, 
                    start_date=chunk_start_date,
                    end_date=current_end_date
                )
                if len(rows):
                    self.manager.database.ingest_rows(
                        rows=rows, 
                        table_name=GitHubSchemas.ISSUES["table_name"]
                    )
                current_end_date = chunk_start_date - timedelta(days=1)

            return Worker.JobExecutionResult(
                success=True, 
                parameters=params, 
                row_count=len(rows), 
                error=None)
        except Exception as e:
            return Worker.JobExecutionResult(
                success=False, 
                parameters=params, 
                row_count=0, 
                error=f"{type(e).__name__}: {e}")    



    def get_issues_for_day(self, *, github_token: str, repo_name: str, start_date: date, end_date: date) -> list:
        '''
        repo_name should be formatted as {owner}/{name} e.g. google/adk-go

        This query captures both created and update issues for the target date
        '''

        rows = []
        page_size = 100

        headers = {"Authorization": f"token {github_token}",
                   "User-Agent": "DevSignals/1.0"}
        query = f"repo:{repo_name} is:issue updated:{start_date.isoformat()}..{end_date.isoformat()}"
        page = 1
        
        while True:

            # check if we should shutdown the work
            if self.stop_event.is_set():
                logger.warn(
                    "shutting_down_worker",
                    worker_id=self.id
                )
                raise Exception("sigterm_shutdown")

            # call search API
            url = "https://api.github.com/search/issues"
            params = {
                'q': query,
                'per_page': page_size,
                'page': page
            }
           
            self.job.report_progress({"q": params['q']})

            response = requests.get(url,headers=headers, params=params)
            
            self.wait_if_necessary(headers=response.headers)

            if response.status_code != 200:
                logger.error(f"Fetching page {params} with {response.status_code}")
                break

            data = response.json()    

            if not data['items']:
                self.job.report_progress(
                    {"q": params['q'],
                    "status": "no_data_found",}
                )
            break

            for issue in data['items']:
                row = self.map_issue_to_row(issue)
                rows.append(row)
            
            logger.info(f"Fetched {len(data['items'])} issues")

            if len(data['items']) < page_size:
                break
            else:
                page += 1
        
        return rows
    
    def map_issue_to_row(self, issue):

        # parse out the repo owner and name
        parts = issue["repository_url"].rstrip('/').split('/')
        repo_owner = parts[-2]
        repo_name = parts[-1]   

        # map issue values to row values
        row = {
            'job_id': self.job.id,
            'job_start_time': self.job.start_time.isoformat(),
            'repo_owner': repo_owner,
            'repo_name': repo_name,
            'id': issue.get('id'),
            'number': issue.get('number'),
            'created_at': issue.get('created_at'),
            'updated_at': issue.get('updated_at'),
            'closed_at': issue.get('closed_at'),
            'state': issue.get('state'),
            'title': issue.get('title'),
            'body': issue.get('body'), 
            'user_id': issue.get('user', {}).get('id'),   
            'user_login': issue.get('user', {}).get('login'),
            'user_type': issue.get('user', {}).get('type'),
            'assignees': [user['login'] for user in issue.get('assignees', [])],
            'labels': [label['name'] for label in issue.get('labels', [])],
            'reaction_count': issue.get('reactions').get('total_count'),
        }

        return row


    def wait_if_necessary(self, headers):
        remaining = int(headers.get("x-ratelimit-remaining", 0))
        reset_at = int(headers.get("x-ratelimit-reset", 0))
        
        if remaining < 5:
            now = datetime.now(timezone.utc).timestamp()
            # Add a small buffer to address any clock drift
            wait_seconds = reset_at - now + 3

            if wait_seconds > 0:
                logger.warning(
                    "quota_exhausted_sleeping", 
                    sleep_seconds=round(wait_seconds),
                    reset_at_utc=datetime.fromtimestamp(reset_at, tz=timezone.utc).isoformat()
                )
                
                interrupted = self.stop_event.wait(timeout=wait_seconds)
                if interrupted:
                    logger.info("rate_limit_sleep_interrupted_by_shutdown")
                
                logger.info("quota_reset_resuming_operations")
