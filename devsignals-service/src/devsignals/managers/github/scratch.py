# https://www.structlog.org/en/stable/getting-started.html

import sys
from pathlib import Path

# Add parent directory to Python path
parent = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(parent))


    date_obj = datetime.strptime(query_date, '%Y-%m-%d').date()
    
    target_date = datetime(2025, 11, 3)  
    start_timestamp = int(target_date.timestamp())
    end_timestamp = int((target_date + timedelta(days=1)).timestamp())

def check_rate_limit():
  
    url = "https://api.github.com/rate_limit"
    headers = {"Authorization": f"token {config.GITHUB_TOKEN}"}
    
    response = requests.get(url, headers=headers)
    data = response.json()
    
    # Core API (most endpoints)
    core = data['resources']['core']
    print(f"Core API: {core['remaining']}/{core['limit']} remaining")
    
    # Search API
    search = data['resources']['search']
    print(f"Search API: {search['remaining']}/{search['limit']} remaining")
    
    return data

def check_quota(response):
        remaining = response.headers["X-RateLimit-Remaining"]
        reset = response.headers["X-RateLimit-Reset"]
        remaining_secs =datetime.now(timezone.utc).timestamp() -  float(reset)
        print(f"{remaining} {remaining_secs}")    

        if int(remaining) <3:
            return abs(remaining_secs)
        else:
            return 0