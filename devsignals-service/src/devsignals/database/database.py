from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.worker import Job

import structlog
logger = structlog.get_logger(__name__)




from datetime import datetime, timezone
import time
import random
import json
import textwrap


from google.cloud import bigquery
from google.cloud.exceptions import NotFound
import google.auth
from google.oauth2 import service_account

from google.cloud import spanner


from devsignals.database.schemas import WarehouseSchema, CoreSchemas, RedditSchemas
from devsignals.config.config import Config

from devsignals.core.job import Job


class Database():
    _bq_client = None
    _spanner_db = None

    def __init__(self):
        pass

    @property
    def client(self):
        scopes = [
            "https://www.googleapis.com/auth/cloud-platform",
            "https://www.googleapis.com/auth/drive",
        ]

        credentials, project = google.auth.default(scopes=scopes)
        if Database._bq_client is None:
            Database._bq_client = bigquery.Client(project=Config().project_id, credentials=credentials)
        return Database._bq_client
    
    @property
    def spanner_database(self):
        if Database._spanner_db is None:
            client = spanner.Client(project=Config().project_id, disable_builtin_metrics=True)
            Database._spanner_db = client.instance(Config().spanner_instance_id).database(Config().spanner_database_id)
        return Database._spanner_db
    
    def create_jobs_table(self):
        operation = self.spanner_database.update_ddl([
            "DROP INDEX IF EXISTS idx_job_hierarchy",
            "DROP TABLE IF EXISTS job_executions",
            """CREATE TABLE job_executions  (
                job_id          STRING(64) NOT NULL,
                supervisor_id   STRING(64) NOT NULL,
                manager_id      STRING(64) NOT NULL,
                worker_id       STRING(64) NOT NULL,
                scheduled_at    TIMESTAMP NOT NULL,
                due_at          TIMESTAMP NOT NULL,
                start_time      TIMESTAMP NOT NULL,
                end_time        TIMESTAMP NOT NULL,
                status          STRING(50) NOT NULL,
                parameters      JSON,
                rows_generated  INT64,
                error           STRING(MAX),
                -- Spanner uses TrueTime for row_created_at
                row_created_at  TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp = true)
            ) PRIMARY KEY (job_id)""",
            """CREATE INDEX idx_job_hierarchy 
            ON job_executions(supervisor_id, manager_id, worker_id) 
            """]
        )

        logger.info(
            "creating_spanner_table",
            table_id="job_executions"
        )

        operation.result() 
        
        logger.info(
            "spanner_table_created",
            table_id="job_executions"
        )

    def create_reddit_submission_ids_table(self):
        operation = self.spanner_database.update_ddl([
            "DROP TABLE IF EXISTS reddit_submission_ids",
            """CREATE TABLE reddit_submission_ids  (
                submission_id   STRING(64) NOT NULL,   
                row_created_at  TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp = true)
            ) PRIMARY KEY (submission_id)"""]
        )

        logger.info(
            "creating_spanner_table",
            table_id="reddit_submssion_ids"
        )

        operation.result() 
        
        logger.info(
            "spanner_table_created",
            table_id="reddit_submssion_ids"
        )

    def create_reddit_watermarks_table(self):
        operation = self.spanner_database.update_ddl([
            "DROP TABLE IF EXISTS reddit_watermarks",
            """CREATE TABLE reddit_watermarks  (
                submission_id   STRING(64) NOT NULL,     
                row_created_at  TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp = true)
            ) PRIMARY KEY (submission_id)"""]
        )

        logger.info(
            "creating_spanner_table",
            table_id="reddit_watermarks"
        )

        operation.result() 
        
        logger.info(
            "spanner_table_created",
            table_id="reddit_watermarks"
        )

    def insert_subbmission_ids(self, submission_ids: list[str]):

        # Mutations are bundled and sent in a single RPC
        def insert_ids(transaction):
            # Prepare the row data
            rows = [[id_str, spanner.COMMIT_TIMESTAMP] for id_str in submission_ids]
            
            transaction.insert_or_update(
                "reddit_submission_ids",
                columns=("submission_id", "row_created_at"),
                values=rows,
            )

        self.spanner_database.run_in_transaction(insert_ids)

        logger.info(
            "inserted_submission_ids",
            id_count=len(submission_ids)
        )


    def insert_job_execution(self, 
                            *,
                            supervisor_id: str, 
                            manager_id: str, 
                            worker_id: str, 
                            job: Job):
        try:
            with self.spanner_database.batch() as batch:
                batch.insert(
                    table='job_executions',
                    columns=(
                        'job_id', 
                        'supervisor_id', 
                        'manager_id', 
                        'worker_id',
                        'scheduled_at', 
                        'due_at', 
                        'start_time', 
                        'end_time',
                        'status', 
                        'parameters', 
                        'rows_generated', 
                        'error',
                        'row_created_at'
                    ),
                    values=[(
                        job.id, 
                        supervisor_id, 
                        manager_id, 
                        worker_id,
                        job.scheduled_at, 
                        job.due_at,
                        job.start_time, 
                        job.end_time,
                        job.status.value,
                        json.dumps(job.parameters), 
                        job.rows_generated,
                        job.error,
                        spanner.COMMIT_TIMESTAMP 
                    )]
                )
            logger.info(
                "job_execution_row_created",
                supervisor_id=supervisor_id,
                manager_id=manager_id,
                worker_id=worker_id,
                job_id=job.id
            )
        except Exception as e:
            logger.error(
                "job_execution_row_created_error",
                supervisor_id=supervisor_id,
                manager_id=manager_id,
                worker_id=worker_id,
                job_id=job.id,
                error=e
            )

    def get_last_job_execution(self, 
                               *,
                               supervisor_id: str, 
                               manager_id: str, 
                               worker_id: str) -> Job | None:    
        try:
            query = textwrap.dedent("""
                    SELECT 
                    job_id, 
                    supervisor_id, 
                    manager_id, 
                    worker_id,
                    scheduled_at, 
                    due_at, 
                    start_time, 
                    end_time,
                    status, 
                    parameters, 
                    rows_generated, 
                    error,
                    row_created_at
                FROM job_executions
                WHERE supervisor_id = @s_id 
                    AND manager_id = @m_id 
                    AND worker_id = @w_id
                    AND status = 'COMPLETED'
                ORDER BY end_time DESC
                LIMIT 1
            """).strip()

            params = {
                "s_id": supervisor_id,
                "m_id": manager_id,
                "w_id": worker_id
            }

            with self.spanner_database.snapshot() as snapshot:
                results = snapshot.execute_sql(query, params=params)
                for row in results:
                    column_names = [field.name for field in results.metadata.row_type.fields]
                    job_dict = dict(zip(column_names, row))
                    job = Job(
                        supervisor_id=job_dict["supervisor_id"], 
                        manager_id=job_dict["manager_id"], 
                        worker_id=job_dict["worker_id"]
                    )
                    job.id = job_dict["job_id"]
                    job.status = Job.Status[job_dict["status"]]
                    job.scheduled_at = job_dict["scheduled_at"]
                    job.due_at = job_dict["due_at"]
                    job.start_time = job_dict["start_time"]
                    job.end_time = job_dict["end_time"]
                    job.parameters = job_dict["parameters"]
                    job.error = job_dict["error"]
                    job.rows_generated = job_dict["rows_generated"]
                    logger.info(
                        "resolved_prior_job", 
                        supervisor_id=supervisor_id,
                        manager_id=manager_id,
                        worker_id=worker_id,
                        job_id=job.id
                    )
                    return job
                return None
        except Exception as e:
            logger.error(f"Critical error resolving prior job for {supervisor_id}:{manager_id}:{worker_id} --> {e}")


    def get_missing_ids(self, submission_ids: list[str]):
        query = """
            SELECT id FROM UNNEST(@id_list) AS id
            EXCEPT DISTINCT
            SELECT submission_id FROM reddit_submission_ids
        """
        
        with self.spanner_database.snapshot() as snapshot:
            results = snapshot.execute_sql(
                query,
                params={'id_list': submission_ids},
                param_types={'id_list': spanner.param_types.Array(spanner.param_types.STRING)}
            )
            
            # results is an iterator of rows
            missing_ids = [row[0] for row in results]
            return missing_ids

    def get_raw_signals(self):

        sql = r'''
            SELECT
            submission_id as id,
            submission_created_utc,
            subreddit_name,
            title as post_title,
            selftext as post_text,
            STRING_AGG(comment_body, '\n---\n') AS comments,
            FROM
            `google.com:socialmediumgcpdocanalysis.devsignals.reddit_wide` 
            WHERE
            subreddit_name = 'ClaudeAI'
            GROUP BY
            1,2,3,4,5
            ORDER BY submission_created_utc DESC
        '''
        
        return self.execute_sql(sql, target="posts") 


    def create_core_tables(self):
        self.create_table(CoreSchemas.JOB_EXECUTIONS_SCHEMA, drop_if_exists=True)

    def create_reddit_tables(self):
        self.create_reddit_submission_ids_table()
        self.create_table(RedditSchemas.COMMMENTS, True)
        self.create_table(RedditSchemas.SUBMISSIONS, True)
        self.create_table(RedditSchemas.SUBREDDITS, True)

    def create_table_from_schema(self, schema:WarehouseSchema, drop_if_exists):

        table_id = f"{Config().project_id}.{Config().bigquery_dataset_id}.{schema.TABLE_NAME}"

        if drop_if_exists:
            try:
                self.client.delete_table(table_id)
                logger.info(
                    "deleted_dw_table",
                    table_id=table_id
                )
            except NotFound:
                logger.info(
                    "table_does_not_exist_on_drop",
                    table_id=table_id
                )
        
        if table_id is not None:
                table = bigquery.Table(table_id, schema=schema.SCHEMA)
                table = self.client.create_table(table)
                logger.info(
                    "created_dw_table",
                    table_id=table_id
                )

    def create_table(self, schema_def, drop_if_exists): 
        if isinstance(schema_def, dict):
            table_name = schema_def["table_name"]
            schema = schema_def["schema"]
        else:
            table_name = schema_def.TABLE_NAME
            schema = schema_def.SCHEMA
     
        table_id = f"{Config().project_id}.{Config().bigquery_dataset_id}.{table_name}"

        if drop_if_exists:
            try:
                self.client.delete_table(table_id)
                logger.info(
                    "deleted_dw_table",
                    table_id=table_id
                )
            except NotFound:
                logger.info(
                    "table_does_not_exist_on_drop",
                    table_id=table_id
                )
        
        if table_id is not None:
            table = bigquery.Table(table_id, schema=schema)
            table = self.client.create_table(table)
            logger.info(
                "created_dw_table",
                table_id=table_id
            )

    def ingest_rows(self, rows, table_name):
        if not rows:
            logger.info("no_rows_to_ingest", table_name=table_name)
            return True
        table_id = f"{Config().project_id}.{Config().bigquery_dataset_id}.{table_name}"
    
        max_retries = 10
        base_delay = 1
        max_sleep = 60 
        
        for attempt in range(max_retries):
            try:
                # The API call itself might raise an Exception (Network, Auth, etc.)
                errors = self.client.insert_rows_json(table_id, rows)

                # Case 1: API worked, check for row-level errors
                if not errors:
                    logger.info(
                        "inserted warehouse rows",
                        rows=len(rows),
                        table_id=table_id,
                    )
                    return True
                else:
                    logger.warning(f"Attempt {attempt + 1} had row errors: {errors}")
                    # We usually retry row errors too, as they can be transient (e.g. rate limits)

            except Exception as e:
                # API call failed entirely (Network/Timeout)
                logger.warning(
                    "reattempting_ingest_warehouse_rows",
                    attempt= attempt + 1,
                    table_name=table_name,
                    error=str(e),
                    exc_info=True
                )

            # If we reach here, either 'errors' was populated or an exception was caught
            if attempt < max_retries - 1:
                exponential_wait = base_delay * (2 ** attempt)
                wait_time = min(exponential_wait, max_sleep) + random.uniform(0, 1)
                
                logger.info(f"Retrying in {wait_time:.2f} seconds...")
                time.sleep(wait_time)
            else:
                logger.error(f"Max retries reached for {table_id}. Ingestion failed.")
                
        return False
    

    def execute_sql(self, sql, target):
        max_retries = 10
        base_delay = 1
        max_sleep = 60
        df = None

        for attempt in range(max_retries):
            try:
                logger.info(f"Executing SQL for {target} (Attempt {attempt + 1})")
                
                # Since the error happens here, this must be inside the try block
                query_job = self.client.query(sql)
                
                # If the query starts, we then try to fetch the data
                df = query_job.to_dataframe()
                
                logger.info(f"Results for {target} returned {len(df)} row(s)")
                return df

            except Exception as e:
                logger.warning(f"SQL execution failed for {target}: {e}")
                
                if attempt < max_retries - 1:
                    wait_time = min(base_delay * (2 ** attempt), max_sleep) + random.uniform(0, 1)
                    logger.info(f"Retrying in {wait_time:.2f} seconds...")
                    time.sleep(wait_time)
                else:
                    logger.error(f"Max retries reached for {target}. Last error: {e}")

        return df