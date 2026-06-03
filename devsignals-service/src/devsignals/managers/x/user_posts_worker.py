from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.manager import Manager

import structlog
logger = structlog.get_logger(__name__)

import json
from datetime import datetime, timezone

import devsignals.managers.x.helper as x_helper
from devsignals.database.database import Database
from devsignals.database.schemas import XSchemas
from devsignals.core.worker import Worker


class UserPostsWorker(Worker):
    def __init__(self, manager: Manager, user_id:str):
        self.user_id = user_id
        super().__init__(id=user_id, manager=manager)
    
    @property
    def id(self):
        return (f"{self.__class__.__name__}:{self._id}")
    
    @property
    def frequency(self):
        return Worker.Frequency.MINUTELY
    
    def execute_job(self):
        try:
            base_url, headers = x_helper.get_base_url_and_headers()
            url = f"/users/{self.user_id}/tweets"
            params = {
                "max_results": 100,
                "tweet.fields": "public_metrics,created_at,author_id,note_tweet,in_reply_to_user_id,conversation_id,source,attachments,entities",
                "expansions": "author_id,referenced_tweets.id,referenced_tweets.id.author_id,attachments.media_keys",
                "user.fields": "public_metrics,created_at,username",
                "media.fields": "url,preview_image_url,type",
                "exclude": "retweets",
            }

            if self.last_job and "since_id" in self.last_job.parameters:
                params["since_id"] = self.last_job.parameters["since_id"]
                logger.info("Executing job with since_id", since_id=params["since_id"])
            else:
                logger.info("Executing job without since_id")

            pages = x_helper.call_x_api(
                base_url=base_url, 
                url=url, 
                headers=headers, 
                params=params
            )

            rows_to_load = []
            for page in pages:
                rows = x_helper.map_page_to_rows(page, post_source="user_timeline")
                rows_to_load.extend(rows)
            if rows_to_load:
                print(f"Final Count: {len(rows_to_load)} posts collected. Last: {rows_to_load[-1].get('created_at')}")
                db = Database()
                db.ingest_rows(rows_to_load, XSchemas.Posts.TABLE_NAME)    

            if len(rows_to_load) > 0:
                job_parameters = {
                    "user_id": self.user_id,
                    "since_id": rows_to_load[0]["post_id"]
                }
            else:
                if self.last_job and "since_id" in self.last_job.parameters:
                    job_parameters = self.last_job.parameters
                else:
                    job_parameters = {
                        "user_id": self.user_id,
                    }
            return Worker.JobExecutionResult(success=True, parameters=job_parameters, row_count=len(rows_to_load), error=None)
        except Exception as e:
            return Worker.JobExecutionResult(success=False, parameters=job_parameters, row_count=0, error=f"{type(e).__name__}: {e}")


   
