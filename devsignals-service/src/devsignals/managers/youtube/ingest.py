import structlog

from googleapiclient.discovery import build
from datetime import datetime, timezone, timedelta, time

log = structlog.get_logger()

YOUTUBE_API_SERVICE_NAME = 'youtube'
YOUTUBE_API_VERSION = 'v3'


def get_channel_info(channel_ids, API_KEY):
    # init
    info = []
    scan_time = datetime.now(timezone.utc).isoformat()
    batch_size = 50
    batch_count = 0
    youtube = build(
        YOUTUBE_API_SERVICE_NAME, 
        YOUTUBE_API_VERSION,
        developerKey=API_KEY
    )
    
    for i in range(0, len(channel_ids), batch_size):
        # create batch
        batch = channel_ids[i:i+batch_size]
        batch_count += 1
        print(f"Executing batch: {batch_count}")
        # call serivce
        response = youtube.channels().list(
            id = ','.join(batch),
            part = 'statistics, snippet'
        ).execute()

        # enumerate reponse
        for channel in response.get('items', []):
            # map values
            channel_id = channel['id']
            snippet = channel['snippet']
            channel_title = snippet.get('title', 'N/A')
            channel_custom_url = snippet.get('customUrl', 'N/A')
            channel_country = snippet.get('country', 'N/A')
            channel_description = snippet.get('description', 'N/A')
            channel_published_at = channel['snippet']['publishedAt']
            stats = channel['statistics']
            subscriber_count = stats.get('subscriberCount', 0)
            video_count = stats.get('videoCount', 0)
            view_count = stats.get('viewCount', 0)
            
            # create row 
            info.append({
                'scan_time': scan_time,
                'channel_id': channel_id,
                'channel_published_at': channel_published_at,
                'channel_title': channel_title,
                'channel_custom_url': channel_custom_url,
                'channel_country': channel_country,
                'channel_description': channel_description,
                'subscriber_count': subscriber_count,
                'video_count': video_count,
                'view_count': view_count,
            })

    return info
              
def get_video_info(video_ids, API_KEY):
    batch_count = 0
    youtube = build(YOUTUBE_API_SERVICE_NAME, 
                    YOUTUBE_API_VERSION,
                    developerKey=API_KEY)

    scan_time = datetime.now(timezone.utc).isoformat()

    info = []
  
    batch_size = 50

    for i in range(0, len(video_ids), batch_size):
        batch = video_ids[i:i+batch_size]
        batch_count += 1
        print(f"Executing batch: {batch_count}")

        response = youtube.videos().list(
            id = ','.join(batch),
            part = 'statistics,snippet,contentDetails'
        ).execute()

        for video in response.get('items', []):
            video_id = video['id']
            snippet = video['snippet']
            description = snippet.get('description', 'N/A')
            tags = snippet.get('tags', [])
            stats = video['statistics']
            view_count = stats.get('viewCount', 0)
            like_count = stats.get('likeCount', 0)
            comment_count = stats.get('commentCount', 0)
            favorite_count = stats.get('favoriteCount', 0)
            content = video['contentDetails']
            duration = content.get('duration', 'N/A')

            info.append({
                'scan_time': scan_time,
                'video_id': video_id,
                'description': description,
                'tags': ','.join(tags),
                'view_count': view_count,
                'like_count': like_count,
                'comment_count': comment_count,
                'favorite_count': favorite_count,
                'duration': duration
            })
  
    return info

def search_list(query_string, query_date, API_KEY):
    scan_time = datetime.now(timezone.utc).isoformat()
    
    date_obj = datetime.strptime(query_date, '%Y-%m-%d').date()

    # Start of day
    start = datetime.combine(date_obj, time.min, tzinfo=timezone.utc)
    published_after = start.strftime('%Y-%m-%dT%H:%M:%SZ')

    # End of day
    end = datetime.combine(date_obj, time.max, tzinfo=timezone.utc)
    published_before = end.strftime('%Y-%m-%dT%H:%M:%SZ')

    videos = []
    try:
        youtube = build(YOUTUBE_API_SERVICE_NAME, 
                        YOUTUBE_API_VERSION,
                        developerKey=API_KEY)

        next_page_token = None
        page_count = 0
        result_count = 0
        response_ordinal = 0

        while True:
            log.info(f"Fetching page {page_count} for date {query_date} for query {query_string} at scan time {scan_time}")
            search_response = youtube.search().list(
                q=query_string,
                part='snippet',
                maxResults=50,
                order='relevance',
                publishedAfter = published_after,
                publishedBefore = published_before,
                type='video',
                pageToken=next_page_token
            ).execute()
      
            for search_result in search_response.get('items', []):
                video_title = search_result['snippet']['title']
                video_id = search_result['id']['videoId']
                published_at = search_result['snippet']['publishedAt']
                channel_id = search_result['snippet']['channelId']
                channel_title = search_result['snippet']['channelTitle']
                description = search_result['snippet']['description']
                video_url = f"https://www.youtube.com/watch?v={video_id}"

                videos.append({
                    'scan_time': scan_time,
                    'query_published_after': start.isoformat(),
                    'query_pubished_before': end.isoformat(),
                    'query_string': query_string,
                    'response_ordinal': response_ordinal,
                    'video_id': video_id, 
                    'video_title': video_title,
                    'video_title': video_title, 
                    'video_id': video_id, 
                    'published_at': published_at, 
                    'channel_id': channel_id, 
                    'channel_title': channel_title, 
                    'video_description': description, 
                    'video_url': video_url
                })
                result_count += 1
                response_ordinal += 1
            
            next_page_token = search_response.get('nextPageToken')
            
            if not next_page_token:
                page_count += 1
                break
            else:
                page_count += 1

        log.info(f"Search complete for date {query_date} for query {query_string} with results {result_count} in {page_count} pages")   
        return videos

    except Exception as e:
        log.error(f"An error occurred: {e}")
        return None










