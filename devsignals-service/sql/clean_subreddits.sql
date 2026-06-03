
INSERT INTO `cloude-sandbox.devsignals.reddit_subreddits`(
job_id,
job_start_time,
row_created_at,
subreddit_name,
title,
description,
subreddit_created_utc,
subscribers
)

WITH t1 as(
SELECT 
GENERATE_UUID() as job_id,
task_execution_time as job_start_time,
task_execution_time as row_created_at,
subreddit_name,
title,
description,
created_utc as subreddit_created_utc,
subscribers
FROM `cloude-sandbox.devsignals.subbreddit_back_up2` 
# need to remap the names and give it a job_guid
), t2 as(
SELECT 
GENERATE_UUID() as job_id,
scan_time as job_start_time,
scan_time as row_created_at,
subreddit_name,
title,
description,
created_utc as subreddit_created_utc,
subscribers
FROM `cloude-sandbox.devsignals.subbreddit_backup` 
# does not have a job_guid, job_start_time, map scan_time to row_created_at
)
SELECT * FROM t1
UNION ALL
SELECT * FROM t2;
