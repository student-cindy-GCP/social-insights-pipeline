from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.manager import Manager

import structlog
logger = structlog.get_logger(__name__)

from datetime import datetime, timezone
from typing import List, Generator

from devsignals.core.worker import Worker
from devsignals.database.schemas import RedditSchemas
from devsignals.database.database import Database


class StreamProcessor():


    def __init__(self):
        self.db = Database()

    def process_comment_stream(self, manager, job, stream, stream_source: str, last_watermark: datetime, parameters: dict):
        # check rate limit before initial read
        manager.check_rate_limit()

        # init vars buffer and watermark
        response_ordinal = 0
        comment_rows = []
        watermark = None

        for comment in stream:
            # resolve the creation time for the commment
            comment_created = datetime.fromtimestamp(comment.created_utc, timezone.utc)

            # skip deleted comments
            if comment.author is None or comment.body in ["[deleted]", "[removed]"]:
                continue

            # set the watermark for this ordered stream
            if(watermark is None):
                watermark = comment_created

            # stop procesing if the comment create time is older than last watermark
            if comment_created <= last_watermark:
                logger.info(
                    "reached_previous_watermark",
                    comment_created_at=comment_created.isoformat(),
                    comment_id=comment.id,
                    manager_id=manager.id
                )
                break

            # increment repsonse count as we are going to process this item
            response_ordinal += 1

            comment_rows.append({
                'job_id': job.id,
                'job_start_time': job.start_time.isoformat(),
                'row_created_at': datetime.now(timezone.utc).isoformat(),
                'comment_id': comment.id,
                'parent_id': comment.parent_id,
                'permalink': comment.permalink,
                'comment_created_utc': datetime.fromtimestamp(comment.created_utc).isoformat(),
                'comment_source': stream_source,
                'submission_id' : comment.submission.id,
                'subreddit_name': comment.subreddit.display_name,
                'author': str(comment.author),
                'body': comment.body,
                'score': comment.score,
                'ups': comment.ups,
                'downs': comment.downs,
            })

            logger.info(
                "processed_comment",
                ordinal=response_ordinal,
                comment_id=comment.id,
                submission_id=comment.submission.id,
                permalink=comment.permalink,
                subreddit=comment.subreddit.display_name,
                job_start=job.start_time.isoformat()
            )
            
            # check rate limit before next iteration of 25 
            if (response_ordinal + 1) % 25 == 0:
                manager.check_rate_limit()

        # if there were no records, set watermark to prior job watermark
        if watermark is None:
            watermark = last_watermark
        parameters['watermark'] = watermark.isoformat()

        if len(comment_rows):
            # filter out comments associated with deleted submissions
            filtered_comment_rows = self.filter_comments_by_submission_status(manager, comment_rows=comment_rows)

            # yield unique submission ids for the thinned comments
            unique_submission_ids = list({row['submission_id'] for row in filtered_comment_rows})

            # resolve any missing submissions for these comments
            if len(unique_submission_ids):
                missing_submission_ids = self.db.get_missing_ids(submission_ids=unique_submission_ids)
                self.ingest_missing_submissions(
                    manager=manager, 
                    job=job,
                    submission_ids=missing_submission_ids
                )

            # ingest filtered comments
            if len(filtered_comment_rows):
                self.ingest_rows(
                    rows=filtered_comment_rows, 
                    max_size=None, 
                    table_name=RedditSchemas.COMMMENTS['table_name']
                )

        return Worker.JobExecutionResult(
            success=True, 
            parameters=parameters, 
            row_count=response_ordinal, 
            error=None
        )

    def ingest_missing_submissions(self, manager, job, submission_ids: list[str]):
        fullnames = [f"t3_{s_id}" if not s_id.startswith("t3_") else s_id 
                 for s_id in submission_ids]
        
        resolved_objects = []

        for chunk in self.chunk_list(fullnames, 100):
            try:
                stream = manager.client.info(fullnames=chunk)
                self.process_stream(
                    manager=manager, 
                    job=job, 
                    stream=stream,
                    stream_source="COMMENTS",
                    ignore_watermark=True,
                    last_watermark=None,
                    parameters={}
                )
              

            except Exception as e:
                # Use the structured logging style we discussed!
                print(f"Error resolving chunk: {e}") 
                
        return resolved_objects
    
    def chunk_list(self, data: List, size: int) -> Generator:
        for i in range(0, len(data), size):
            yield data[i:i + size]

    def filter_comments_by_submission_status(self, manager, comment_rows):
        # Reddit .info() requires the 't3_' prefix for submissions
        unique_sub_fullnames = list({f"t3_{row['submission_id']}" for row in comment_rows})
        
        live_submission_ids = set()

        # batch fetch submission data (100 at a time)
        for i in range(0, len(unique_sub_fullnames), 100):
            batch = unique_sub_fullnames[i:i+100]
            
            for submission in manager.client.info(fullnames=batch):
                if submission.removed_by_category is None:
                    live_submission_ids.add(submission.id)
                else:
                    # Log why it was thinned out
                    logger.info("thinning_comment", 
                         submission_id=submission.id, 
                         reason=submission.removed_by_category)
        # only keep rows where the submission_id is in our live_submission_ids set
        thinned_rows = [
            row for row in comment_rows 
            if row['submission_id'] in live_submission_ids
        ]
        
        return thinned_rows
            


    def process_stream(self, manager, job, stream, stream_source: str, ignore_watermark: bool, last_watermark: datetime, parameters: dict):
        '''      
        :type stream_source: str representing either "SUBREDDIT" or "QUERY"
        '''

        # init lists to buffer rows for ingestion
        comment_rows = []
        submission_rows = []
      
        # init vars for interation
        response_ordinal = 0
        watermark = None
        submission_ids = []

        # iterate stream
        for submission in stream:
            # resolve the creation time for the submission
            submssion_created = datetime.fromtimestamp(submission.created_utc, timezone.utc)

            # thin out deleted submissions
            if submission.removed_by_category is not None:   
                logger.info("thinning_submission", 
                    submission_id=submission.id, 
                    reason=submission.removed_by_category)
                continue

            # set the watermark for this stream - note: the stream is sorted in desc time order    
            if(watermark is None):
                watermark = submssion_created

            # stop procesing if the submission create time is older than or equal to the last watermark
            if ignore_watermark is False:
                if submssion_created <= last_watermark:
                    logger.info(f"Reached previous watermark at {submssion_created.isoformat()}")
                    break

            # skip the submission if deleted
            if hasattr(submission, 'crosspost_parent_list'):
                if(len(submission.crosspost_parent_list)):
                    if(submission.crosspost_parent_list[0]["removed_by_category"] == "deleted"):
                        logger.info(f"Skipping deleted post")
                        continue

            submissions, comments = self.map_submission(
                job = job,
                repsonse_ordinal=response_ordinal, 
                submission_source=stream_source,
                submission=submission, 
                comment=None
            )
                
            comment_rows.extend(comments)
            submission_rows.extend(submissions)
            submission_ids.append(submission.id)

            # attempt to ingest rows and clear temp arrays
            if(self.ingest_rows(submission_rows, 20, RedditSchemas.SUBMISSIONS['table_name'])):
                submission_rows = []
            if(self.ingest_rows(comment_rows, 100, RedditSchemas.COMMMENTS['table_name'])):
                comment_rows = []

            logger.info("processed_submission",
                    job_id=job.id, 
                    submission_id=submission.id, 
                    created=datetime.fromtimestamp(submission.created_utc).isoformat(),
                    ordinal=response_ordinal)
        
            response_ordinal += 1

            # check rate limit before next iteration of 25 
            if (response_ordinal + 1) % 25 == 0:
                manager.check_rate_limit()

        # ingest remaining rows
        self.ingest_rows(submission_rows, None, RedditSchemas.SUBMISSIONS['table_name'])           
        self.ingest_rows(comment_rows, None, RedditSchemas.COMMMENTS['table_name'])

        # persist 
        if len(submission_ids):
            self.db.insert_subbmission_ids(submission_ids=submission_ids)

        # append watermark to params
        parameters['watermark'] = watermark.isoformat()
        return Worker.JobExecutionResult(success=True, parameters=parameters, row_count=response_ordinal, error=None)

    def ingest_rows(self, rows, max_size, table_name):    
        ingested = False
        if(len(rows)):
            if(max_size is None or len(rows) >= max_size):               
                self.db.ingest_rows(rows, table_name)
                ingested = True
        return ingested

    def map_submission(self, job, repsonse_ordinal, submission_source, submission, comment):
        comments = []
        submissions = []

        # init cross_post properties and inspect if cross post  
        # Note: we in the self_text as this can be overidden if submission is a cross-post  
        self_text =  submission.selftext
        is_cross_post = False
        cross_post_parent_id = None
        cross_post_subreddit = None
        if hasattr(submission, 'crosspost_parent') and submission.crosspost_parent:
                is_cross_post = True
                if len(submission.crosspost_parent_list):
                    original = submission.crosspost_parent_list[0]
                    cross_post_parent_id = original['id']
                    cross_post_subreddit = original['subreddit']
                    self_text = original['selftext']

        submissions.append({
            'job_id': job.id,
            'job_start_time': job.start_time.isoformat(),
            'row_created_at': datetime.now(timezone.utc).isoformat(),
            'response_ordinal': repsonse_ordinal,
            'submission_id' : submission.id,
            'submission_created_utc': datetime.fromtimestamp(submission.created_utc).isoformat(),
            'submission_source': submission_source,
            'subreddit_name': submission.subreddit.display_name,
            'is_cross_post': is_cross_post,
            'cross_post_subreddit': cross_post_subreddit,
            'cross_post_parent_id': cross_post_parent_id,
            'shortlink': submission.shortlink,
            'title': submission.title,
            'url': submission.url,
            'author': str(submission.author),
            'selftext': self_text,
            'score': submission.score,
            'num_comments': submission.num_comments,
            'ups': submission.ups,
            'downs': submission.downs,
        })

        submission.comments.replace_more(limit=0)         
        for comment in submission.comments.list():
            comments.append({
                'job_id': job.id,
                'job_start_time': job.start_time.isoformat(),
                'row_created_at': datetime.now(timezone.utc).isoformat(),
                'comment_id': comment.id,
                'parent_id': comment.parent_id,
                'comment_created_utc': datetime.fromtimestamp(comment.created_utc).isoformat(),
                'comment_source': submission_source,
                'submission_id' : submission.id,
                'subreddit_name': submission.subreddit.display_name,
                'author': str(comment.author),
                'body': comment.body,
                'score': comment.score,
                'ups': comment.ups,
                'downs': comment.downs,
            })

            # Limit to first 100 comments per submission
            if len(comments) >= 100:
                logger.warning("limiting_100_comments", 
                                    sumbission_id = submission.id)
                break 
        

        return submissions, comments