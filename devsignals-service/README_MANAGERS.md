
### References:
* https://www.structlog.org/en/stable/getting-started.html
* https://praw.readthedocs.io/en/stable/index.html
* https://github.com/HackerNews/API?tab=readme-ov-file



### Data Sources

### Reddit 
The Reddit data source provides near real time (60-minute window) view of submissions and comments for targeted subreddits, e.g., r/agentdevelopmentkit and targeted queries across all subreddits, e.g., "Google Agent Development Kit Gemini". This provides comprehensive signal for communities we need to nurture and or be mindful of.

#### Tasks
* `Subreddit Stats`: Runs every 24 hours and updates the subscriber count for the subreddit.

* `Subreddit Submssions`: Runs every hour and downloads all new submissions and contained comments for the subreddit. Note: Comments per submission are capped at 100.

* `Subreddit Comments`: Runs every hour and downloads all new comments for the subreddit. This also downloads the related submission, which can resolve submissions outside the full historical window.

* `Topic Search`: Runs every hour and downloads all new submissions that match the search criteria across all subreddits. 

#### Data Quality

* Due to API constraints, Devsignals will initially load the most recent 1000 submissions for each targeted subreddit.

* Comments per subreddit are capped at 100, primarily to avoid burning out the Reddit API quota.


## Reddit Manager

Manages the following workers that which provide ingestion for submissions and comments for targeted subreddits, e.g., r/agentdevelopmentkit and for targeted queries, e.g., "Agent Development Kit" OR ADK. 

The workers rely on a watermark to control processing of API results. The Reddit APIs, via the PRAW SDK, yields results in descending time order. If there is no valid watermark the maximum stream results of 1000 items will be loaded. 

Note: The Reddit API does not allow you to look back more than 1000 results. Thus, subreddits with high submission and or comment volume will have a narrower initial backfill window. 

#### Watermark Behavior
1. **Initialization**: When a worker first initializes it has no known watermark and will fetch the maximum allowed results. The watermark is then set to the timestamp of the newest (first) item in the result set. Note that the true watermark can behind the current time of "Now" as new posts might continue to arrive during the request. These are processed on the next run of the job.

Logic: submissions.new(limit=1000)

Timeline: [PAST] <xxxxxxxxxxxx [---------- 1,000 items ---------- #] ... [NOW]

This watermark is set to (#) - the timestamp of the first item in the response.

2. **Backfill**: As the worker waits for its next cycle, the previous watermark moves further away from now as more content is posted. When the worker runs again it will read up to the previous watermark of # and sets a new watermark of #+

Logic: sub.new(limit=1000)

Timeline: [PAST] <xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx # ------------------#+ [NOW]

**NOTE:** If a worker is offline for an extended period a gap could be created in the historical stream. Specifically, if there are more than 1000 submissions OR comments created in the downtime cycle the data will be incomplete. Gaps could also be created if during a normal cycle, e.g. 5 minutes, there were more than 1000 items created. This would be highly unusual. The worker tracks any lag time and total item response count. Both be used to infer potential gaps in the stream.

### Submissions Worker

The Submissions Worker loads new submissions for a specific subreddit, e.g., r/agentdevelopmentkit, up to the last know valid watermark for the worker. 

The worker also loads the current comment corpus for each new submission; however, the comment stream is intentionally capped to the first 100 comments to manage API quota limits. 

Note: While note material, comment capping could create blind spots related sentiment analysis. For example, the first 100 comments were positive and then next 50 were negative.

The worker also persists the IDs for submissions into a lookup table in Spanner to support resolution of ingested IDs. 

Once ingested submissions are not refreshed. New comments for a submission are loaded via the Comments worker.

Frequency: Every 5 minutes for each targeted subreddit.

### Comments Worker

The Comments Worker loads new comments for a specific subreddit, e.g., r/agentdevelopmentkit, up to the last know valid watermark for the worker. Note: This watermark is specific to comments not submissions.

The worker also checks to see if the submission related to each comment has been loaded. Unloaded submissions are then ingested using the Submissions Worker logic. 

Note: Unloaded submissions primarily occur due to [1] new comments being posted to older submissions that were not included in the initial submission load [2] from submissions that were dropped due to worker outages [3] submissions that have been created within the submission worker window and have received new comment(s). 

Frequency: Every 5 minutes for each targeted subreddit.

### Search Worker

Search worker loads new submissions for specific query, e.g., "Agent Development Kit" OR ADK. These queries span all subreddits. 

The query filter can run in 2 look back modes:

[1] Look back of 1 day with a sort of new. This mode relies on the watermark and produces more noise as the Reddit pattern matching is weak when just looking at new items.

[2] Look back of 1 week with a sort of relevance. This mode ignores the watermark and produces a more relevant stream; however, it also omits items that match the query.

The worker also loads the current comment corpus for each submission; however, the comment stream.

The worker persists the IDs for submissions into a lookup table in Spanner to support resolution of ingested IDs. 

Note: By design the Search worker does not hydrate the full subreddit associated with a submission. This creates sparse subreddit entries. 

Note: To understand the category of a submission or comment use the search scope associated with the job. For example, a submission with the title of "Agent Development Kit Rocks" from the subreddit r/agentsrule was resolved via a job from the search scope of '"Agent Development Kit" OR ADK'. 

Frequency: Every 5 minutes for each targeted query.

### Subreddit Worker

Subreddit worker loads the membership stats for each targeted subreddit.

This worker does not rely on a watermark.

Gaps in worker execution can create gaps in time series data. This job runs every 4 hours primarily to guarantee that there is at least 1 valid entry per logical day.

Frequency: Every 4 hours.

* Features
- Retry for API calls
- Retry for Database calls
- Look_Back hint for initial load

* Use previous due time as a hint
* Add comments
* Add search
* Add GitHub
* Add YouTube
* Add HackerNews
* Reddit archive https://pullpush.io/tos.html


### Look Back Behavior

In general a task to resolve historical content, e.g., submissions, comments, issues, etc. will have a physical look back threshold. For example, Reddit has a maximum look back of 1000 submissions when querying from NOW. The public Reddit API does not provide a mechanism to query at specific starting time. Therefore, Subreddits that have high per day submissions rates will have smaller initial look back context.

INITIAL LOAD: &nbsp;&nbsp;<xxxxxxxxxxxx#--------!..NOW><br>
HOURLY LOAD: <xxxxxxxxxxxx---------#------!.NOW><br>

Referencing the diagram above:

The initial load will look back from NOW, up to the max look back threshold denoted by the (#) symbol. Any items prior to the look back cut off cannot or will not be loaded. 

For subsequent loads the task will first query that database to find the most recent item aka the watermark denoted by the (!) symbol. 