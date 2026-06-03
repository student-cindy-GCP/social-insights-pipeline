from __future__ import annotations


from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from devsignals.core.manager import Manager

from devsignals.managers.reddit.load_utils import StreamProcessor


from devsignals.database.database import Database


from devsignals.core.worker import Worker

class LoadSubmissionsWorker(Worker):
        '''
            Worker implementation for ingesting new submissions and their comments for a specific subreddit.

            Default behavior is to query for all new submissions and then process them
            up to the previous (most recent) timestamp aka the watermark. 
         
            If there is no known watermark the job will load up to 1000 submissions
            which is the maximum result size for the Reddit API.
        '''

        def __init__(self, id: str, subreddit_name: str, manager: Manager):
            self.subreddit_name = subreddit_name
            self.db = Database()
            super().__init__(id=id, manager=manager)
           
        
        @property
        def id(self):
            return (f"{self.__class__.__name__}:{self._id}")
        
        @property
        def frequency(self):
            return Worker.Frequency.FIVE_MINUTES

        def execute_job(self):
            EPOCH_START = datetime(1970, 1, 1, tzinfo=timezone.utc)

            # attempt to resolve the last watermark based on the previous job
            last_watermark = EPOCH_START
            if self.last_job is not None:
                if "watermark" in self.last_job.parameters:
                    last_watermark = datetime.fromisoformat(self.last_job.parameters["watermark"]) 
          
            # check rate limit before execution
            self.manager.check_rate_limit()

            # call client to get submission stream for subreddit
            stream = self.manager.client.subreddit(self.subreddit_name).new(limit=1000)
            processor = StreamProcessor()
            job_execution_result = processor.process_stream(
                 manager=self.manager,
                 job=self.job, stream=stream,
                 stream_source="SUBREDDIT", 
                 last_watermark=last_watermark,
                 ignore_watermark=False,
                 parameters={'subreddit_name': self.subreddit_name}
            )

            return job_execution_result

       