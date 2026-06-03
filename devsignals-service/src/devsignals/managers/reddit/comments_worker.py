from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.manager import Manager


from datetime import datetime, timezone

from devsignals.managers.reddit.load_utils import StreamProcessor
from devsignals.core.worker import Worker


class CommentsWorker(Worker):
    '''
    Loads all new comments for a subreddit up to the previous watermark.
    If there is no watermark all comments are loaded up to max response length of 1000.
    We discard the comment if:
        - the comment has been marked as deleted
        - the related submssions is deleted
    For each comment a check is made to see if the related submission has been loaded.
    If the sumbission is not in the warehouse we load the submssion and the full comment stream
    including the single comment. Note: This can create duplicates, but also account for "tail"
    comments that live outside of the first 100 in a submission.
    '''

    def __init__(self, id: str, subreddit_name: str, manager: Manager):
        self.subreddit_name=subreddit_name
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
        
        # query reddit client for comments for this subreddit
        stream = self.manager.client.subreddit(self.subreddit_name).comments(limit=1000)
      
         # process stream
        processor = StreamProcessor()
        job_execution_result = processor.process_comment_stream(
                manager=self.manager,
                job=self.job, 
                stream=stream,
                stream_source="COMMENTS", 
                last_watermark=last_watermark,
                parameters={'subreddit': self.subreddit_name}
        )
       
        return job_execution_result