import sys
import json
import structlog
from pathlib import Path
from datetime import datetime, timezone, timedelta, time

project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

import  devsignals.config.config as Config
from . import database as db
from . import ingest

log = structlog.get_logger()



#yt.search(query_string=f"{querys[0]}", start_date="2025-11-05", look_back_days=0)

#yt.update_video_info()

class Worker:
    def __init__(self, worker_id: int, config: Config):
        self.worker_id = worker_id
        self.config = config
    

    def update_video_info(self):
        video_ids = db.get_video_ids(self.config.project_id, self.config.dataset_id)
        info_rows = ingest.get_video_info(video_ids, self.get_next_api_key())
        db.ingest_rows(info_rows, self.config.project_id, self.config.dataset_id, db.YOUTUBE_VIDEO_STATS_SCHEMA['table_name'])


    def update_channel_info(self):
        channel_ids = db.get_channel_ids()
        info_rows = ingest.get_channel_info(channel_ids)
        #ingest_rows(info_rows, DW_TABLE_YT_CHANNEL_STATS)


    def search(self, query_string, start_date, look_back_days):
        look_back_days += 1  # Include the start date
        start = datetime.strptime(start_date, '%Y-%m-%d')
        dates = [(start - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(look_back_days)]
        for index, date in enumerate(dates):
            log.info(f"Processing date: {date} - {index + 1} of total dates: {len(dates)}")
            videos = ingest.search_list(query_string, date, self.get_next_api_key())
            db.ingest_rows(videos, self.config.project_id, self.config.dataset_id, db.YOUTUBE_VIDEOS_SCHEMA['table_name'])


    def get_next_api_key(self):
        data = json.loads(self.config.youtube_api_keys)
        return data["key1"]