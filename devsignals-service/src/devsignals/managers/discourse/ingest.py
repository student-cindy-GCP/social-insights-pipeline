import requests
import time

BASE_URL = "https://discuss.google.dev"
HEADERS = {
    "Api-Key": "YOUR_API_KEY",
    "Api-Username": "YOUR_USERNAME",
    "Accept": "application/json"
}

def get_all_posts():
    all_posts = []
    before_id = None

    while True:
        # Construct the URL
        url = f"{BASE_URL}/posts.json"
        if before_id:
            url += f"?before={before_id}"
            
        print(f"Fetching posts before ID: {before_id if before_id else 'Latest'}")
        
        # Make the request
        response = requests.get(url)
        response.raise_for_status() # Check for HTTP errors
        
        data = response.json()
        posts = data.get('latest_posts', [])
        
        # If no posts are returned, we've reached the beginning of the forum
        if not posts:
            break
            
        all_posts.extend(posts)
        
        # Find the lowest ID in this batch to use for the next request
        before_id = min(post['id'] for post in posts)
        
        # Sleep slightly to respect rate limits!
        time.sleep(1)

    return all_posts

get_all_posts()