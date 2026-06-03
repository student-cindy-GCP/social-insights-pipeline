import structlog
logger = structlog.get_logger(__name__)

import httpx
import json
import time
from datetime import datetime, timezone

from devsignals.config import Config

HTTPX_TIMEOUT = httpx.Timeout(30.0, connect=5.0)

def get_base_url_and_headers():
    base_url = "https://api.twitter.com/2"
    headers = {
        "Authorization": f"Bearer {Config().x_client_secret['bearer_token']}",
        "User-Agent": f"v2UserTweetsPython/1.0"
    }

    return base_url, headers

def map_post_type(post, conversation_id):
    replied_to_id = None
    is_quote = False
    
    referenced_tweets = post.get('referenced_tweets') or []
    
    # Check all references to catch both replies and quotes
    for ref in referenced_tweets:
        ref_type = ref.get('type') if isinstance(ref, dict) else getattr(ref, 'type', None)
        if ref_type == 'replied_to':
            replied_to_id = ref.get('id') if isinstance(ref, dict) else getattr(ref, 'id', None)
        elif ref_type == 'quoted':
            is_quote = True

    # 1. Determine the base thread position (no prefix)
    if not replied_to_id:
        base_type = "root"                
    elif str(replied_to_id) == str(conversation_id):
        base_type = "reply_root"
    else:
        base_type = "reply_nested"

    # 2. Apply the quote modifier if applicable
    if is_quote:
        if base_type == "root":
            return "quote"
        else:
            # Prepends "quote_" to "reply_root" or "reply_nested"
            return f"quote_{base_type}"

    return base_type

def get_safe_urls(entities_dict):
    # Check both 'urls' (Tweet) and 'url' -> 'urls' (User)
    found_links = entities_dict.get('urls', []) or entities_dict.get('url', {}).get('urls', [])
    
    # Return expanded_url if possible, otherwise the t.co link
    return [l.get('expanded_url', l.get('url')) for l in found_links]

def map_page_to_rows(page, post_source:str):
    rows = []

    # resovle includes
    includes = page.get('includes', {})
    if isinstance(includes, list):
        includes = includes[0] if includes else {}

    # build the User Lookup 
    included_users = includes.get('users', []) if isinstance(includes, dict) else getattr(includes, 'users', [])
    user_lookup = {user['id']: user for user in included_users}

    # build Media Lookup
    included_media = includes.get('media', []) if isinstance(includes, dict) else getattr(includes, 'media', [])
    media_lookup = {media['media_key']: media for media in included_media}

    # build Tweet Lookup
    included_tweets = includes.get('tweets', []) if isinstance(includes, dict) else getattr(includes, 'tweets', [])
    tweet_lookup = {tweet['id']: tweet for tweet in included_tweets}

    for post in page["data"]:
        post_id = post["id"]
        created_at = post['created_at']
        conversation_id = post.get('conversation_id')
        post_type = map_post_type(post=post, conversation_id=conversation_id)


        media_urls = []
        attachments = post.get('attachments') or {}
        if 'media_keys' in attachments:
            for media_key in attachments['media_keys']:
                media_item = media_lookup.get(media_key, {})

                # Photos use 'url', while Videos/GIFs use 'preview_image_url'
                url = media_item.get('url') or media_item.get('preview_image_url')
                if url:
                    media_urls.append(url)
        
        # 1. Safe ID and Author Lookups
        author_id = str(post.get('author_id')) if post.get('author_id') else None
        author_data = user_lookup.get(author_id, {})

        reply_to_user_id = str(post.get('in_reply_to_user_id')) if post.get('in_reply_to_user_id') else None
        reply_to_data = user_lookup.get(reply_to_user_id, {})

        # 2. Extract Entities
        entities = post.get('entities', {})
        hashtags = [tag['tag'] for tag in entities.get('hashtags', [])]
        mentions = [mention['username'] for mention in entities.get('mentions', [])]
        #urls = [link['expanded_url'] for link in entities.get('urls', [])]

        urls = get_safe_urls(entities)

        # 3. NEW: Extract Metrics (Don't leave these behind!)
        metrics = post.get('public_metrics', {})
        like_count = metrics.get('like_count', 0)
        repost_count = metrics.get('retweet_count', 0)
        reply_count = metrics.get('reply_count', 0)
        impression_count = metrics.get('impression_count', 0)

        # 4. Process replies and quotes
        reply_to_tweet_data = {}
        quoted_tweet_data = {}
        referenced_tweets = post.get('referenced_tweets') or []
        
        for ref in referenced_tweets:
            ref_type = ref.get('type')
            ref_id = str(ref.get('id')) # Ensure string!
            
            if ref_type == 'replied_to':
                reply_to_tweet_data = tweet_lookup.get(ref_id, {})
            elif ref_type == 'quoted':
                quoted_tweet_data = tweet_lookup.get(ref_id, {})

        # 5. Extract Full Text Safely
        note_tweet = post.get('note_tweet', {})
        full_text = note_tweet.get('text') if note_tweet else post.get('text', '')

        reply_note = reply_to_tweet_data.get('note_tweet', {})
        reply_full_text = reply_note.get('text') if reply_note else reply_to_tweet_data.get('text', '')

        quote_note = quoted_tweet_data.get('note_tweet', {})
        quote_full_text = quote_note.get('text') if quote_note else quoted_tweet_data.get('text', '')

        # 6. Build the Final Row
        row = {
            "row_created_at": datetime.now(timezone.utc).isoformat(),
            "post_id": str(post_id),
            "created_at": created_at,
            "post_source": post_source,
            "conversation_id": str(conversation_id) if conversation_id else None,
            "post_type": post_type,
            "author_id": author_id,
            "hashtags": hashtags,                  
            "mentions": mentions,
            "urls": urls,
            "media_urls": media_urls,
            "like_count": like_count,              
            "repost_count": repost_count,          
            "reply_count": reply_count,            
            "impression_count": impression_count,  
            "post_full_text": full_text,
            "reply_to_full_text": reply_full_text,
            "quoted_full_text": quote_full_text,
            "post_data": json.dumps(post),
            "post_author": json.dumps(author_data) if author_data else None,
            "reply_to_author": json.dumps(reply_to_data) if reply_to_data else None,
            "reply_to_post": json.dumps(reply_to_tweet_data) if reply_to_tweet_data else None,
            "quoted_post": json.dumps(quoted_tweet_data) if quoted_tweet_data else None,
        }
        rows.append(row)
    
    return rows

    
def call_x_api(base_url:str, url:str, headers:dict, params:dict) -> list[dict]:       

    pages = []
    next_token = None
    max_retries = 3
    retry_count = 0

    with httpx.Client(base_url=base_url, headers=headers, timeout=30.0) as client:
        while True:
            if next_token:
                params["pagination_token"] = next_token

            logger.info("fetching_posts", url=url, token=next_token, total_collected=len(pages))
            response = client.get(url= url, params=params)
        
            # BUG: The X API will return a 200 status with an empty data array 
            # and no next_token when it fails to retrieve a page of results. 
            # To work around this, we implement a retry mechanism that will attempt 
            # to fetch the same page up to max_retries times before accepting that it's the end of the results. 
            # This prevents us from prematurely ending the data collection due 
            # to transient API issues while still allowing us to exit gracefully 
            # when we've truly reached the end of the user's tweet history.
            if response.status_code == 200:
                # extract the data from the response
                page = response.json()
                
                # attempt to extract the data 
                data = page.get("data", None)
                
                # attempt to extract the next_token
                next_token_candidate = page.get("meta", {}).get("next_token")
                logger.info("response_received", has_data=bool(data), has_next_token=bool(next_token_candidate), status_code=response.status_code)

                # we have a valid page
                if data and next_token_candidate:
                    pages.append(page)
                    next_token = next_token_candidate
                    retry_count = 0  
                    logger.info("page_fetched", page_count=len(pages), next_token=next_token_candidate)
                    time.sleep(1)  # Sleep to be polite to the API
                elif retry_count < max_retries:
                    # BUG WORKAROUND: No next_token found, but we don't trust it yet.
                    # We do NOT extend posts here to avoid double-adding the last page's data
                    # if the API eventually gives us a token on the next try.
                    retry_count += 1
                    logger.warning("no_next_token_retrying", retry_count=retry_count, max_retries=max_retries)
                    time.sleep(2) 
                    continue         
                else:
                    if data:
                        pages.append(page)
                        logger.info("final_page_fetched", page_count=len(pages), next_token=next_token_candidate)
                        break
                    else:
                        logger.info("no_more_pages", page_count=len(pages))
                        break                       
            elif response.status_code == 429:
                reset_header = response.headers.get("x-rate-limit-reset")
                if reset_header:
                    wait_time = max(int(reset_header) - datetime.now(timezone.utc).timestamp(), 0) + 5
                    logger.warning("rate_limit_hit", sleep_duration=round(wait_time, 2))
                    time.sleep(wait_time)
                else:
                    time.sleep(900)
                continue
            elif response.status_code == 402:
                logger.error("out_of_credit", message=response.text)
                break
            else:
                logger.error("unexpected_error", status_code=response.status_code, text=response.text)
                break
    return pages
