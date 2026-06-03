from google.cloud import bigquery
from abc import ABC, abstractmethod

# --------------------------------
# CORE SCHEMAS SHOULD BE ADDED HERE 
# KEEP SCHEMA NAMES IN ALPHA ORDER 
# --------------------------------

from datetime import datetime, timezone

class WarehouseSchema(ABC):
    """The interface that every nested schema must follow."""
    
    @property
    @abstractmethod
    def TABLE_NAME(self) -> str:
        pass

    @property
    @abstractmethod
    def SCHEMA(self) -> list:
        pass

class CoreSchemas():
    JOB_EXECUTIONS_SCHEMA = {
        "table_name" : "job_executions",
        "schema":[
                bigquery.SchemaField('job_id', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('supervisor_id', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('manager_id', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('worker_id', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('scheduled_at', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('due_at', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('start_time', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('end_time', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('status', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('parameters', 'JSON', mode='NULLABLE'),
                bigquery.SchemaField('rows_generated', 'INTEGER', mode='NULLABLE'),
                bigquery.SchemaField('error', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('row_created_at', 'TIMESTAMP', mode='REQUIRED')
        ]
    }

# ------------------------------------
# MANAGER SCHEMA SHOULD BE ADDED HERE
# KEEP SCHEMA NAMES IN ALPHA ORDER
# SCHEMAS MUST INCLUDE:
# - job_id
# - job_start_time
# - row_created_at
# ------------------------------------

class GitHubSchemas():
    
    ISSUES = {
        "table_name" : "github_issues",
        "schema": [
            bigquery.SchemaField('job_id', 'STRING', mode='REQUIRED'),  
            bigquery.SchemaField('job_start_time', 'TIMESTAMP', mode='REQUIRED'), 
            bigquery.SchemaField('row_created_at', 'TIMESTAMP', mode='REQUIRED'), 
            bigquery.SchemaField('repo_owner', 'STRING', mode='REQUIRED'),
            bigquery.SchemaField('repo_name', 'STRING', mode='REQUIRED'),
            bigquery.SchemaField('id', 'INT64', mode='REQUIRED'),
            bigquery.SchemaField('number', 'INT64', mode='REQUIRED'),
            bigquery.SchemaField('created_at', 'TIMESTAMP', mode='REQUIRED'),
            bigquery.SchemaField('updated_at', 'TIMESTAMP', mode='NULLABLE'),
            bigquery.SchemaField('closed_at', 'TIMESTAMP', mode='NULLABLE'),
            bigquery.SchemaField('state', 'STRING', mode='REQUIRED'),
            bigquery.SchemaField('title', 'STRING', mode='REQUIRED'),
            bigquery.SchemaField('body', 'STRING', mode='NULLABLE'),
            bigquery.SchemaField('user_id', 'INT64', mode='REQUIRED'),
            bigquery.SchemaField('user_login', 'STRING', mode='REQUIRED'),
            bigquery.SchemaField('user_type', 'STRING', mode='REQUIRED'),
            bigquery.SchemaField('assignees', 'STRING', mode='REPEATED'),
            bigquery.SchemaField('labels', 'STRING', mode='REPEATED'),
            bigquery.SchemaField('reaction_count', 'INTEGER', mode='NULLABLE'),
        ]
    }

class RedditSchemas():

    COMMMENTS = {
        "table_name" : "reddit_comments",
        "schema": [
                bigquery.SchemaField('job_id', 'STRING', mode='REQUIRED'),  
                bigquery.SchemaField('job_start_time', 'TIMESTAMP', mode='REQUIRED'),  
                bigquery.SchemaField('row_created_at', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('comment_id', 'STRING', mode='NULLABLE'),   
                bigquery.SchemaField('parent_id', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('permalink', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('comment_source', 'STRING', mode='NULLABLE'),  
                bigquery.SchemaField('submission_id', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('subreddit_name', 'STRING', mode='NULLABLE'),     
                bigquery.SchemaField('comment_created_utc', 'TIMESTAMP', mode='NULLABLE'),
                bigquery.SchemaField('author', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('body', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('score', 'INTEGER', mode='NULLABLE'),
                bigquery.SchemaField('ups', 'INTEGER', mode='NULLABLE'),
                bigquery.SchemaField('downs', 'INTEGER', mode='NULLABLE'),

        ]
    }   

    SUBMISSIONS = {
        "table_name" : "reddit_submissions",
        "schema": [
                bigquery.SchemaField('job_id', 'STRING', mode='REQUIRED'),  
                bigquery.SchemaField('job_start_time', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('row_created_at', 'TIMESTAMP', mode='REQUIRED'),  
                bigquery.SchemaField('response_ordinal', 'INTEGER', mode='NULLABLE'),
                bigquery.SchemaField('submission_id', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('submission_source', 'STRING', mode='NULLABLE'),  
                bigquery.SchemaField('subreddit_name', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('submission_created_utc', 'TIMESTAMP', mode='NULLABLE'),
                bigquery.SchemaField('shortlink', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('title', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('url', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('author', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('selftext', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('score', 'INTEGER', mode='NULLABLE'),
                bigquery.SchemaField('num_comments', 'INTEGER', mode='NULLABLE'),
                bigquery.SchemaField('ups', 'INTEGER', mode='NULLABLE'),
                bigquery.SchemaField('downs', 'INTEGER', mode='NULLABLE'),
                bigquery.SchemaField('is_cross_post', 'BOOLEAN', mode='NULLABLE'),
                bigquery.SchemaField('cross_post_subreddit', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('cross_post_parent_id', 'STRING', mode='NULLABLE')        
        ]
    }

    SUBREDDITS = {
        "table_name" : "reddit_subreddits",
        "schema": [
                bigquery.SchemaField('job_id', 'STRING', mode='REQUIRED'),  
                bigquery.SchemaField('job_start_time', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('row_created_at', 'TIMESTAMP', mode='REQUIRED'),  
                bigquery.SchemaField('subreddit_name', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('title', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('description', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('subreddit_created_utc', 'TIMESTAMP', mode='NULLABLE'),
                bigquery.SchemaField('subscribers', 'INTEGER', mode='NULLABLE'),
        ]
    }

    VISITORS = {
        "table_name" : "reddit_visitors",
        "schema": [
                bigquery.SchemaField('job_id', 'STRING', mode='REQUIRED'),  
                bigquery.SchemaField('job_start_time', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('row_created_at', 'TIMESTAMP', mode='REQUIRED'),  
                bigquery.SchemaField('subreddit_name', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('visitors', 'INTEGER', mode='NULLABLE'),
        ]
    }

class XSchemas():
    class Posts(WarehouseSchema):
        TABLE_NAME =  "x_posts"
        SCHEMA = [
            bigquery.SchemaField("row_created_at", "TIMESTAMP"),
            bigquery.SchemaField("post_id", "STRING"),
            bigquery.SchemaField("created_at", "TIMESTAMP"),
            bigquery.SchemaField('post_source', 'STRING', mode='NULLABLE'),  
            bigquery.SchemaField("conversation_id", "STRING"),
            bigquery.SchemaField("post_type", "STRING"),
            bigquery.SchemaField("author_id", "STRING"),
            # REPEATED fields for your lists
            bigquery.SchemaField("hashtags", "STRING", mode="REPEATED"),
            bigquery.SchemaField("mentions", "STRING", mode="REPEATED"),
            bigquery.SchemaField("urls", "STRING", mode="REPEATED"),
            bigquery.SchemaField("media_urls", "STRING", mode="REPEATED"),
            # Numeric Metrics
            bigquery.SchemaField("like_count", "INTEGER"),
            bigquery.SchemaField("repost_count", "INTEGER"),
            bigquery.SchemaField("reply_count", "INTEGER"),
            bigquery.SchemaField("impression_count", "INTEGER"),
            # Full Text Strings
            bigquery.SchemaField("post_full_text", "STRING"),
            bigquery.SchemaField("reply_to_full_text", "STRING"),
            bigquery.SchemaField("quoted_full_text", "STRING"),
            # JSON Blobs
            bigquery.SchemaField("post_data", "JSON"),
            bigquery.SchemaField("post_author", "JSON"),
            bigquery.SchemaField("reply_to_author", "JSON"),
            bigquery.SchemaField("reply_to_post", "JSON"),
            bigquery.SchemaField("quoted_post", "JSON"),
        ]     
    
class SignalsSchemas():

    class TopicEmbeddings(WarehouseSchema):
        TABLE_NAME = "signals_topic_embeddings"
        SCHEMA = [
            bigquery.SchemaField("topic_name", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("embedding", "FLOAT64", mode="REPEATED"),  # Storing the 768-dimensional vector as repeated FLOAT64 fields
            bigquery.SchemaField("model", "STRING", mode="REQUIRED"),
            bigquery.SchemaField('row_created_at', 'TIMESTAMP', mode='REQUIRED'), 
        ]

    class Analysis(WarehouseSchema):
        TABLE_NAME = "signals_analysis"
        SCHEMA = [
            # Top-level Fields (PostAnalysis)
            bigquery.SchemaField('row_created_at', 'TIMESTAMP', mode='REQUIRED'), 
            bigquery.SchemaField("post_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("summary", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("overall_sentiment", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("sentiment_justification", "STRING", mode="NULLABLE"),

            # Entities: List[EntityAnalysis]
            bigquery.SchemaField(
                "entities", 
                "RECORD", 
                mode="REPEATED", 
                description="Nested list of concrete entities",
                fields=[
                    bigquery.SchemaField("name", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("sentiment", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("confidence_score", "FLOAT64", mode="NULLABLE"),
                    bigquery.SchemaField("relevance_score", "FLOAT64", mode="NULLABLE"),
                    bigquery.SchemaField("sources", "STRING", mode="NULLABLE"),
                ]
            ),

            # Topics: List[TopicAnalysis]
            bigquery.SchemaField(
                "topics", 
                "RECORD", 
                mode="REPEATED", 
                description="Nested list of technical topics",
                fields=[
                    bigquery.SchemaField("name", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("sentiment", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("confidence_score", "FLOAT64", mode="NULLABLE"),
                    bigquery.SchemaField("relevance_score", "FLOAT64", mode="NULLABLE"),
                    bigquery.SchemaField("sources", "STRING", mode="NULLABLE"),
                ]
            ),

            # Frictions: List[FrictionAnalysis]
            bigquery.SchemaField(
                "frictions", 
                "RECORD", 
                mode="REPEATED", 
                description="Nested list of developer friction points",
                fields=[
                    bigquery.SchemaField("name", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("magnitude", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("confidence_score", "FLOAT64", mode="NULLABLE"),
                    bigquery.SchemaField("evidence_substantiation", "STRING", mode="NULLABLE"),
                ]
            ),

            # Positives: List[PositiveAnalysis]
            bigquery.SchemaField(
                "positives", 
                "RECORD", 
                mode="REPEATED", 
                description="Nested list of developer positive sentiments",
                fields=[
                    bigquery.SchemaField("name", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("magnitude", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("confidence_score", "FLOAT64", mode="NULLABLE"),
                    bigquery.SchemaField("evidence_substantiation", "STRING", mode="NULLABLE"),
                ]
            ),

            # Product Mentions: List[ProductMentionAnalysis]
            bigquery.SchemaField(
                "product_mentions", 
                "RECORD", 
                mode="REPEATED", 
                description="Nested list of developer positive sentiments",
                fields=[
                    bigquery.SchemaField("name", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("exact_match", "BOOLEAN", mode="NULLABLE"),
                    bigquery.SchemaField("mention_count", "INT64", mode="NULLABLE"),
                    bigquery.SchemaField("sources", "STRING", mode="NULLABLE"),
                ]
            ),

            bigquery.SchemaField(
                "nexus_categories", 
                "RECORD", 
                mode="REPEATED", 
                description="Nested list of nexus_categories identified in the post",
                fields=[
                    bigquery.SchemaField("name", "STRING", mode="NULLABLE"),
                    bigquery.SchemaField("evidence_substantiation", "STRING", mode="NULLABLE"),
                ]
            ),
        ]