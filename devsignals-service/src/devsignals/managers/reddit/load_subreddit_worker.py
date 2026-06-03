from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.manager import Manager

from devsignals.config.config import Config

import structlog
logger = structlog.get_logger(__name__)

from datetime import datetime, timezone

from devsignals.database.schemas import RedditSchemas
from devsignals.database.database import Database
from devsignals.core.worker import Worker

import vertexai
from vertexai.generative_models import GenerativeModel, Tool, GenerationConfig
from vertexai.preview.generative_models import grounding
import json

from google import genai
from google.genai import types

class LoadSubredditWorker(Worker):
    def __init__(self, id:str, subreddits: list[str], manager: Manager):
        self.subreddits = subreddits
        self.db = Database()
        super().__init__(id=id, manager=manager)
        

    @property
    def id(self):
        return (f"{self.__class__.__name__}:{self._id}")
    
    @property
    def frequency(self):
        return Worker.Frequency.HOURLY

    def execute_job(self):
        try:
            # set params
            params = {}
            params["subreddits"] = self.subreddits

            # check quota
            self.manager.check_rate_limit()

            # call reddit API
            logger.info(f"Calling reddit API for subreddit info")

            subreddit_names = [s["name"] for s in self.subreddits]
            rows = []
            for subreddit in self.manager.client.info(subreddits=subreddit_names):
                rows.append({
                    'job_id': self.job.id,
                    'job_start_time': self.job.start_time.isoformat(),
                    'subreddit_name': subreddit.display_name,
                    'title': subreddit.title,
                    'description': subreddit.description,
                    'subreddit_created_utc': datetime.fromtimestamp(subreddit.created_utc).isoformat(),
                    'subscribers': subreddit.subscribers,
                    "row_created_at": datetime.now(timezone.utc).isoformat()
                })
            self.db.ingest_rows(rows, RedditSchemas.SUBREDDITS['table_name'])
            
            self.load_visitors()

            return Worker.JobExecutionResult(success=True, parameters=params, row_count=len(rows), error=None)
        except Exception as e:
            return Worker.JobExecutionResult(success=False, parameters=params, row_count=0, error=f"{type(e).__name__}: {e}")

    def load_visitors(self):
        subreddit_names = ", ".join(s["name"] for s in self.subreddits)

        response_schema = {
            "type": "OBJECT",
            "properties": {
                "subreddits": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "subreddit_name": {"type": "STRING"},
                            "visitor_count": {"type": "INTEGER"},
                        },
                        "required": ["subreddit_name", "visitor_count"]
                    }
                }
            }
        }

        prompt = f"""
        Perform a Google Search to find the 'Weekly Visitors' metric for the following subreddits.

        This data is found only on the subreddit page, denoted with 'Weekly Visitors'.

        You will need to load the subreddit page for each subreddit in the list and extract the Weekly Visitors value.

        Format the subscriber data as whole numbers, e.g. 10000. Do not format at 10K.

        Subreddits: {subreddit_names}

        Output the results in the requested JSON format.
        """

        client = genai.Client(
            project=Config().project_id,
            location="global",
            vertexai=True
        )

        config = types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            thinking_config=types.ThinkingConfig(
                include_thoughts=True, 
                thinking_level="HIGH",
            ),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                maximum_remote_calls=25 
            ),
            temperature=1.0,
            response_mime_type="application/json",
            response_schema=response_schema
        )

        response = client.models.generate_content(
            model="gemini-3.1-pro-preview",
            contents=prompt,
            config=config
        )
    
        visitors = json.loads(response.text)
        
        rows = []
        for i, sub in enumerate(visitors['subreddits'], 1):
            rows.append({
                'job_id': self.job.id,
                'job_start_time': self.job.start_time.isoformat(),
                'subreddit_name': sub['subreddit_name'],
                'visitors': sub['visitor_count'],
                "row_created_at": datetime.now(timezone.utc).isoformat()
            })
        self.db.ingest_rows(rows, RedditSchemas.VISITORS['table_name'])

