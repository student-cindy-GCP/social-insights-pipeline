from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.supervisor import Supervisor

import structlog
logger = structlog.get_logger(__name__)

from datetime import datetime, timezone
import threading
import time

import praw

from devsignals.config.config import Config
from devsignals.database.database import Database
from devsignals.core.manager import Manager
from devsignals.managers.reddit.comments_worker import CommentsWorker
from devsignals.managers.reddit.load_subreddit_worker import LoadSubredditWorker
from devsignals.managers.reddit.load_submissions_worker import LoadSubmissionsWorker
from devsignals.managers.reddit.search_worker import SearchWorker



_reddit_secret = Config().reddit_client_secret
reddit_instance = praw.Reddit(
    client_id=_reddit_secret["client_id"],
    client_secret=_reddit_secret["client_secret"],
    user_agent=_reddit_secret["user_agent"]
)


class RedditManager(Manager):
    '''
    Docstring for RedditManager
    
    https://praw.readthedocs.io/en/stable/index.html
    '''
    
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
        self.client = reddit_instance
        

        # create worker instances for each targetted subreddit
        self.add_worker(LoadSubredditWorker(id="agentic", subreddits=self.subreddits(), manager=self))
        
        for item in self.subreddits():
            self.add_worker(LoadSubmissionsWorker(id=item['id'], subreddit_name=item["name"], manager=self))
            self.add_worker(CommentsWorker(id=item['id'], subreddit_name=item["name"], manager=self))
        for item in self.queries():
            self.add_worker(SearchWorker(id=item['id'], query=item['term'], manager=self))
            
    def check_rate_limit(self):
        with self._lock:
            limits = self.client.auth.limits
            if limits["reset_timestamp"] is not None:
                remaining = limits.get('remaining', 'Unknown')
                used = limits.get('used', 'Unknown')
                reset = limits.get('reset_timestamp', 'Unknown')
           
                logger.info(
                    "reddit_rate_Limits",
                    remaining=remaining,
                    used=used,
                    resets=datetime.fromtimestamp(reset).isoformat()
                )

                if remaining < 50:
                    logger.warning("Low on Reddit API requests!")
                    reset_time = datetime.fromtimestamp(reset, tz=timezone.utc)

                    # Get current time
                    now = datetime.now(timezone.utc)

                    # Calculate seconds until reset
                    seconds_until_reset = (reset_time - now).total_seconds()
                    logger.warn(f"Pausing for {seconds_until_reset + 10} seconds")
                    
                    logger.warn(
                        "reddit_client_pause",
                        pause_seconds=seconds_until_reset + 10,
                    )

                    time.sleep(seconds_until_reset + 10)
            else:
                logger.info("No rate limit info.")
    
    def subreddits(self):
       return self.params["subreddits"]
    
    def queries(self):
        raw_queries = self.params.get("queries") or []
        
        active_queries = [
            item for item in raw_queries 
            if isinstance(item, dict) and item.get("is_active") is True
        ]
        return active_queries
    
    def get_max_scan_time_for_subreddit(self, subreddit_name):
        # query to get max scan time for subreddit
        sql = f'''
                SELECT
                MAX(scan_time) as latest_scan_time
                FROM `{self.supervisor.config.project_id}.{self.supervisor.config.dataset_id}.reddit_subreddits`
                WHERE subreddit_name = "{subreddit_name}"
                '''
        df = self.execute_sql(sql, f"check_load_subbreddit for {subreddit_name}")

        row = df.iloc[0]
        latest_scan_time = row["latest_scan_time"]
        return latest_scan_time

    def get_max_scan_time_for_submissions(self, subreddit_name):
        # query to get max scan time for submissions in a subreddit
        sql = f'''
                SELECT
                MAX(scan_time) as latest_scan_time
                FROM `{self.supervisor.config.project_id}.{self.supervisor.config.dataset_id}.reddit_submissions`
                WHERE subreddit = "{subreddit_name}"
                '''
        df = self.execute_sql(sql, f"check_load_subbreddit for {subreddit_name}")

        row = df.iloc[0]
        latest_scan_time = row["latest_scan_time"]
        return latest_scan_time