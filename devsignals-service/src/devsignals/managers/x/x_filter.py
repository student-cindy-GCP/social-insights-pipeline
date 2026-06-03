
import os
import json
from xdk import Client
from xdk.stream.models import UpdateRulesRequest
import queue

import time

bearer_token = "AAAAAAAAAAAAAAAAAAAAAPtc7wEAAAAAdkbH4wJ5tUn5HGxirWxkhVCZhLI%3DrThKtHxh01iDUXE6frC3ZUi0OltcnLzjRqptJwCf8K2jwrhKyD"
client = Client(bearer_token=bearer_token)

from devsignals.config import Config
from devsignals.database import Database
from devsignals.database.schemas import XSchemas

from pathlib import Path

def get_rules():

   # r = client.stream.get_rule_counts()

    for page in client.stream.get_rules():
        if page.data:
            for rule in page.data:
                print(rule["id"], rule["value"])
        else:
            print("No rules found")

    response = client.stream.get_rules()
    # Access data attribute safely
    rules_data = getattr(response, 'data', None)
    if rules_data:
        print(json.dumps(rules_data, indent=4, sort_keys=True))
    return rules_data


def delete_dead_rules():

    delete_rules = {
        "delete": {
            "ids": ["2032592777780092928"]
        }
    }
    request_body = UpdateRulesRequest(**delete_rules)
    response = client.stream.update_rules(body=request_body)
    print(response)


def delete_all_rules(rules):

    response = client.stream.update_rules(delete_all=True)
    # Access data attribute safely
    response_data = getattr(response, 'data', None)
    if response_data:
        print(json.dumps(response_data, indent=4, sort_keys=True))


def set_rules():
    
    # gemini
    # agents
    # generative media

    rules = [
        {
        "value": "Gemini (Enterprise OR Cloud OR Vertex OR \"AI Studio\" OR Antigravity OR \"Gemini CLI\" OR Gemma "\
        "OR \"1.5\" OR \"2.0\" OR \"2.5\" OR \"3.0\" OR \"3.1\" OR Pro OR Flash OR \"Flash-Lite\" OR Ultra OR Nano OR Banana OR \"Deep Think\" OR Veo OR Lyria "\
        "OR API OR SDK OR LLM OR GenAI OR RAG OR \"context window\" OR tokens OR multimodal OR prompt "\
        "OR benchmark OR benchmarks OR evals OR evaluation OR leaderboard OR outperforms) "\
        "-horoscope -zodiac -astrology -tarot -signs -crypto -exchange -bitcoin -eth -winklevoss -twins -moon -psychic -numerology -geminids lang:en -is:retweet",
        "tag": "gemini_llm_broad"
        }
    ]
    payload = {"add": rules}
    response = client.stream.update_rules(body=payload)
    # Access data attribute safely
    print(response)
    response_data = getattr(response, 'data', None)
    if response_data:
        print(json.dumps(response_data, indent=4, sort_keys=True))

stream_queue = queue.Queue()

def get_stream():
   
    while True:
        try:
            db = Database()
            rows = []
            for post_response in client.stream.posts(
                    tweet_fields=["public_metrics", 
                                "created_at", 
                                "author_id",
                                "note_tweet",
                                "referenced_tweets"],
                                expansions=["author_id", "referenced_tweets.id", "referenced_tweets.id.author_id"], 
                                user_fields=["public_metrics", "created_at"]):
                
                post = post_response.model_dump()
                if not post.get("data"):
                    continue

                row = {
                    "post_id": post["data"].get("id"),
                    "created_at": post["data"].get("created_at"),
                    "tweet_data": json.dumps(post["data"]),
                    "includes": json.dumps(post.get("includes", {})),
                    "matching_rules": json.dumps(post.get("matching_rules", []))
                }
                rows.append(row)
                db.ingest_rows(rows=rows,table_name=XSchemas.Posts.TABLE_NAME)
                rows.clear()  # Clear the list after ingesting to avoid duplicates
                print(row)
                print("--------------------------------")

        except Exception as e:
            print(f"⚠️ Stream crashed (Likely a split emoji): {e}")
            print("🔄 Reconnecting in 3 seconds...")
            
            # 4. Wait a few seconds to avoid X API rate limits, then the While loop restarts!
            time.sleep(3)


def get_stream2():
    try:
        for post_response in client.stream.posts(
                tweet_fields=["public_metrics", 
                            "created_at", 
                            "author_id",
                            "note_tweet",
                            "referenced_tweets"],
                            expansions=["author_id", "referenced_tweets.id", "referenced_tweets.id.author_id"], 
                            user_fields=["public_metrics", "created_at"]):

            data = post_response.model_dump()
            if not data.get("data"):
                continue

            # grab the post data    
            post = data["data"]
            post_id = post['id']
            post_created_at = post['created_at']
            print(f"Response Index: {index}")
            print(f"Post URL:       https://x.com/i/web/status/{post_id}")
            print(f"Created At:     {post_created_at}")

            # process post type
            referenced_tweets = post.get("referenced_tweets", [])
            post_type = "original" 
            ref_post_id = None

            if referenced_tweets:
                # Most posts only have one primary reference
                ref_post = referenced_tweets[0]
                post_type = ref_post.get("type")
                ref_post_id = ref_post.get("id")

            print(f"Post Type:      {post_type.upper()}")
            print(f"Ref Post Id:    {ref_post_id}")

            # process author info from users includes collection
            includes = data.get("includes", {})
            users = {u["id"]: u for u in includes.get("users", [])}
            #users = {u["id"]: u for u in (data.get("includes") or {}).get("users") or []}
            author = users.get(post.get("author_id"))
            if author:
                author_created_at = author["created_at"]
                author_id = author["id"]
                author_name = author["name"]
                author_username = author["username"]
                author_followers_count = author['public_metrics']['followers_count']
                author_following_count = author['public_metrics']['following_count']
                author_tweet_count = author['public_metrics']['tweet_count']
                author_like_count = author['public_metrics']['like_count']
                author_listed_count = author['public_metrics']['listed_count']
                author_media_count = author['public_metrics']['media_count']

                print(f"Created At: {author_created_at}")
                print(f"Id:         {author_id}")
                print(f"Name:       {author_name}")
                print(f"Username:   {author_username}")
                print(f"Followers Count: {author_followers_count}")
                print(f"Following Count: {author_following_count}")
                print(f"Tweet Count:     {author_tweet_count}")
                print(f"Like Count:      {author_like_count}")
                print(f"Listed Count:    {author_listed_count}")
                print(f"Media Count:     {author_media_count}")
                      

            # process text for post
            note_data = post.get("note_tweet")
            if note_data and "text" in note_data:
                full_text = note_data["text"]
            else:
                full_text = post.get("text")          
            print(f"Post: {full_text}")

            # process post metrics
            metrics = post.get("public_metrics", {})
            if metrics:
                post_likes = metrics.get('like_count')
                post_reposts = metrics.get('retweet_count')
                post_replies = metrics.get('reply_count')
                post_quotes = metrics.get('quote_count')
                post_bookmarks = metrics.get('bookmark_count')
                post_impressions = metrics.get('impression_count')
                                           
                print(f"Likes:    {post_likes}")
                print(f"Reposts:  {post_reposts}")
                print(f"Replies:  {post_replies}")
                print(f"Quotes:   {post_quotes}")
                print(f"Bookmarks:{post_bookmarks}")
                print(f"Impressions: {post_impressions}")
            
            # process referenced tweet
            referenced_tweets_data = {t["id"]: t for t in includes.get("tweets", [])}
            if ref_post_id and ref_post_id in referenced_tweets_data:
                ref_data = referenced_tweets_data[ref_post_id]

                # Get Original Author (using the nested expansion)
                orig_author = users.get(ref_data.get("author_id"))
                
                
                # Get text of the original post (handling long note_tweets if present)
                ref_note = ref_data.get("note_tweet")
                if ref_note and "text" in ref_note:
                    ref_text = ref_note["text"]
                else:
                    # Fallback to standard text or a default string if both are missing
                    ref_text = ref_data.get("text", "[Content Unavailable]")
                
                # Get Original Metrics
                ref_metrics = ref_data.get("public_metrics", {})

                print(f"--- Referenced Content ({post_type}) ---")
                print(f"Original ID:    {ref_post_id}")
                if orig_author:
                    print(f"Original By: {orig_author['username']}")
                print(f"Original Text:  {ref_text}")
                print(f"Original Stats: Likes: {ref_metrics.get('like_count')} | Reposts: {ref_metrics.get('retweet_count')}")

            print("--------------------------------")

    except Exception as e:
        print(f"Error streaming posts: {e}")
        print("Note: This could be a temporary API issue (503 Service Unavailable)")
        print("or the stream endpoint may be experiencing issues.")
        raise


def main():
    rules = get_rules()
    #delete_dead_rules()
    # delete_all_rules(rules)
    set_rules()

    config = Config(config_path="config_prod.yaml")
    #db= Database()
    #db.create_table(XSchemas.Posts, drop_if_exists=True)

    get_stream()


if __name__ == "__main__":
    main()