

import json
import time
import httpx

from pathlib import Path

from datetime import datetime, timezone, timedelta

from xdk import Client
from xdk.stream.models import UpdateRulesRequest

from devsignals.config import Config
config = Config(config_path="config_prod.yaml")

from devsignals.database import Database
from devsignals.database.schemas import XSchemas

import structlog
logger = structlog.get_logger(__name__)

HTTPX_TIMEOUT = httpx.Timeout(30.0, connect=5.0)


client = Client(bearer_token=config.x_client_secret["bearer_token"])




def ingest_user_posts(user_id: str, lookback_start_time: str):
   
    headers
   
    params = {
        "max_results": 100,
        "tweet.fields": "public_metrics,created_at,author_id,note_tweet,in_reply_to_user_id,conversation_id,source,attachments,entities",
        "expansions": "author_id,referenced_tweets.id,referenced_tweets.id.author_id,attachments.media_keys",
        "user.fields": "public_metrics,created_at,username",
        "media.fields": "url,preview_image_url,type",
        "exclude": "retweets",
    }

    if lookback_start_time:
        params["start_time"] = lookback_start_time

    url = url=f"/users/{user_id}/tweets"

    pages = call_x_api(base_url=base_url, url=url, headers=headers, params=params)
    rows_to_load = []
    for page in pages:
        rows = map_page_to_rows(page, post_source="user_timeline")
        rows_to_load.extend(rows)
    if rows_to_load:
        print(f"Final Count: {len(rows_to_load)} posts collected. Last: {rows_to_load[-1].get('created_at')}")
        db = Database()
        db.ingest_rows(rows_to_load, XSchemas.Posts.TABLE_NAME)     





    

def ingest_search_posts(query:str, lookback_start_time: datetime):
    base_url = "https://api.twitter.com/2"
    headers = {
        "Authorization": f"Bearer {config.x_client_secret['bearer_token']}",
        "User-Agent": f"v2UserTweetsPython/1.0"
    }

   
    params = {
        "query": query,
        "max_results": 100,
        "tweet.fields": "public_metrics,created_at,author_id,note_tweet,in_reply_to_user_id,conversation_id,source,attachments,entities",
        "expansions": "author_id,referenced_tweets.id,referenced_tweets.id.author_id,attachments.media_keys",
        "user.fields": "public_metrics,created_at,username",
        "media.fields": "url,preview_image_url,type",
    }

    if lookback_start_time:
        params["start_time"] = lookback_start_time

    url = "tweets/search/all"


    pages = call_x_api(base_url=base_url, url=url, headers=headers, params=params)
    rows_to_load = []
    for page in pages:
        rows = map_page_to_rows(page, post_source="search")
        rows_to_load.extend(rows)
    if rows_to_load:
        print(f"Final Count: {len(rows_to_load)} posts collected. Last: {rows_to_load[-1].get('created_at')}")
        db = Database()
        db.ingest_rows(rows_to_load, XSchemas.Posts.TABLE_NAME)    



def get_active_ids() -> list[str]:
    db = Database()
    sql = """
        SELECT id, handle 
        FROM `devsignals-prod.devsignals.x_handles`
        WHERE is_active = True
    """
    df = db.execute_sql(sql=sql, target="x_handles")
    return  df['id'].tolist()

def ingest_posts_for_active_ids():
    active_ids = get_active_ids()
    for id in active_ids:
        logger.info("ingesting_posts_for_id", id=id)
        #ingest_user_posts(user_id=id, lookback_start_time=None)
        #time.sleep(5)  # Sleep for 5 seconds between handles to be polite to the API

def main():
    config = Config(config_path="config_prod.yaml")
    #ingest_posts_for_active_ids()
    #db = Database()
    #db.create_table(XSchemas.Posts, drop_if_exists=True)
    # start_time = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%dT%H:%M:%SZ')
    query_adk_raw = '(ADK OR "Google ADK" OR "Agent Development Kit" OR "Google Agent Development Kit") -is:retweet'

    query_adk = "(ADK OR \"Google ADK\" OR \"Agent Development Kit\" OR \"Google Agent Development Kit\") (tools OR patterns OR AI OR Cloud OR GCP OR Agent OR Agents) lang:en -is:retweet"

    ingest_search_posts(query=query_adk_raw, lookback_start_time=None)


if __name__ == "__main__":
    main()

query_litellm = "LiteLLM lang:en -is:retweet"

query_gtech = '(from:GoogleCloudTech -is:retweet)'

query_adk_raw = '(ADK OR "Google ADK" OR "Agent Development Kit" OR "Google Agent Development Kit") -is:retweet'


query_adk = "(ADK OR \"Google ADK\" OR \"Agent Development Kit\" OR \"Google Agent Development Kit\") (tools OR patterns OR AI OR Cloud OR GCP OR Agent OR Agents) lang:en -is:retweet"

query = "Gemini (Enterprise OR Cloud OR Vertex OR \"AI Studio\" OR Antigravity OR \"Gemini CLI\" OR Gemma "\
    "OR \"1.5\" OR \"2.0\" OR \"2.5\" OR \"3.0\" OR \"3.1\" OR Pro OR Flash OR \"Flash-Lite\" OR Ultra OR Nano OR Banana OR \"Deep Think\" OR Veo OR Lyria "\
    "OR API OR SDK OR LLM OR GenAI OR RAG OR \"context window\" OR tokens OR multimodal OR prompt "\
    "OR benchmark OR benchmarks OR evals OR evaluation OR leaderboard OR outperforms) "\
    "-horoscope -zodiac -astrology -tarot -signs -crypto -exchange -bitcoin -eth -winklevoss -twins -moon -psychic -numerology -geminids lang:en -is:retweet"