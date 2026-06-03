import structlog

from google.cloud import bigquery
from google.cloud.exceptions import NotFound


YOUTUBE_VIDEOS_SCHEMA = {
        "table_name" : "youtube_videos",
        "schema": [
                bigquery.SchemaField('scan_time', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('query_published_after', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('query_pubished_before', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('query_string', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('response_ordinal', 'INTEGER', mode='REQUIRED'),
                bigquery.SchemaField('video_id', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('video_title', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('video_description', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('video_url', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('channel_id', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('channel_title', 'STRING', mode='NULLABLE'),
                bigquery.SchemaField('published_at', 'STRING', mode='NULLABLE'),
        ]
}

YOUTUBE_VIDEO_STATS_SCHEMA = {
        "table_name" : "youtube_videos_stats",
        "schema": [
                bigquery.SchemaField('scan_time', 'TIMESTAMP', mode='REQUIRED'),
                bigquery.SchemaField('video_id', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('description', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('tags', 'STRING', mode='REQUIRED'),
                bigquery.SchemaField('view_count', 'INTEGER', mode='REQUIRED'),
                bigquery.SchemaField('like_count', 'INTEGER', mode='REQUIRED'),
                bigquery.SchemaField('favorite_count', 'INTEGER', mode='REQUIRED'),
                bigquery.SchemaField('comment_count', 'INTEGER', mode='REQUIRED'),
                bigquery.SchemaField('duration', 'STRING', mode='REQUIRED'),
        ]
}

YOUTUBE_CHANNEL_STATS_SCHEMA = {
        "table_name" : "youtube_channel_stats",
        "schema": [
             bigquery.SchemaField('scan_time', 'TIMESTAMP', mode='REQUIRED'),
             bigquery.SchemaField('channel_id', 'STRING', mode='REQUIRED'),
             bigquery.SchemaField('channel_published_at', 'TIMESTAMP', mode='REQUIRED'),
             bigquery.SchemaField('channel_custom_url', 'STRING', mode='REQUIRED'),
             bigquery.SchemaField('channel_title', 'STRING', mode='REQUIRED'),
             bigquery.SchemaField('channel_country', 'STRING', mode='REQUIRED'),
             bigquery.SchemaField('channel_description', 'STRING', mode='REQUIRED'),
             bigquery.SchemaField('subscriber_count', 'INTEGER', mode='REQUIRED'),
             bigquery.SchemaField('video_count', 'INTEGER', mode='REQUIRED'),
             bigquery.SchemaField('view_count', 'INTEGER', mode='REQUIRED'),
        ]
}

def init_tables(project_id, dataset_id):
    create_table(YOUTUBE_VIDEOS_SCHEMA, True, project_id, dataset_id)
    create_table(YOUTUBE_VIDEO_STATS_SCHEMA, True, project_id, dataset_id)
    create_table(YOUTUBE_CHANNEL_STATS_SCHEMA, True, project_id, dataset_id)


def get_video_ids(project_id, dataset_id):
    client = bigquery.Client(project_id)

    query = \
    f"""
        SELECT DISTINCT(video_id)
        FROM `{project_id}.{dataset_id}.{YOUTUBE_VIDEOS_SCHEMA['table_name']}`
    """

    results = client.query(query).result()
    video_ids = [row.video_id for row in results]

    return video_ids

def get_channel_ids(project_id, dataset_id, table_id):
    client = bigquery.Client(project_id)

    query = \
    f"""
        SELECT DISTINCT(channel_id)
        FROM `{project_id}.{dataset_id}.{table_id}`
    """

    results = client.query(query).result()
    channel_ids = [row.channel_id for row in results]

    return channel_ids

def create_table(schema_def, drop_if_exists, project_id, dataset_id): 
    log = structlog.get_logger()
    client = bigquery.Client(project_id)
    table_id = f"{project_id}.{dataset_id}.{schema_def['table_name']}"

    if drop_if_exists:
        try:
            client.delete_table(table_id)
            log.info(f"Deleted table {table_id}")
        except NotFound:
              log.info(f"Table {table_id} does not exist")
    
    if table_id is not None:
        table = bigquery.Table(table_id, schema=schema_def['schema'])
        table = client.create_table(table)
        log.info(f"Created table {table_id}")

def ingest_rows(rows, project_id, dataset_id, table_name):
    log = structlog.get_logger()

    client = bigquery.Client(project_id)
    table_id = f"{project_id}.{dataset_id}.{table_name}"

    errors = client.insert_rows_json(table_id, rows)

    if errors == []:
        log.info(f"{len(rows)} rows inserted into {table_id}")
    else:
        log.error(f"Encountered errors while inserting rows into {table_id} -> {errors}")