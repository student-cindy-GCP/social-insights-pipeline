from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.manager import Manager


from datetime import datetime, timezone

from devsignals.managers.reddit.load_utils import StreamProcessor
from devsignals.core.worker import Worker


class SearchWorker(Worker):
    def __init__(self, id: str, query: str, manager: Manager):
        self.query = query
        super().__init__(id=id, manager=manager)
        
    @property
    def id(self):
        return (f"{self.__class__.__name__}:{self._id}")
        
    @property
    def frequency(self):
        return Worker.Frequency.MINUTELY

    def execute_job(self):
        EPOCH_START = datetime(1970, 1, 1, tzinfo=timezone.utc)

        # attempt to resolve the last watermark based on the previous job
        last_watermark = EPOCH_START
        if self.last_job is not None:
            if "watermark" in self.last_job.parameters:
                last_watermark = datetime.fromisoformat(self.last_job.parameters["watermark"]) 
        
        # query reddit client
        stream = self.manager.client.subreddit("all").search(
            self.query,
            time_filter="week", #day
            sort="relevance", #new
            limit=1000
        )

        # process stream
        processor = StreamProcessor()
        job_execution_result = processor.process_stream(
                manager=self.manager,
                job=self.job, stream=stream,
                stream_source="QUERY", 
                ignore_watermark=False,
                last_watermark=last_watermark,
                parameters={'query': self.query}
        )
    
        return job_execution_result

       

        
       

       