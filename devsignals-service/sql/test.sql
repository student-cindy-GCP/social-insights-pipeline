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