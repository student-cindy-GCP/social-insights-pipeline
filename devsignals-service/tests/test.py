import sys
import pytest

from pathlib import Path
root = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, root)

#from devsignals.common.logging_config import setup_logging
#setup_logging()

from devsignals.config import Config
from devsignals.database.database import Database
from devsignals.database.schemas import GitHubSchemas
from devsignals.database.schemas import RedditSchemas
from devsignals.database.schemas import XSchemas


config = Config(config_path="config_prod.yaml")

def create_dw_tables():
    db = Database()
    db.create_table(GitHubSchemas.ISSUES, drop_if_exists=True)
    db.create_table(RedditSchemas.COMMMENTS, drop_if_exists=True)
    db.create_table(RedditSchemas.SUBMISSIONS, drop_if_exists=True)
    db.create_table(RedditSchemas.SUBREDDITS, drop_if_exists=True)

def create_jobs_tables():
    db = Database()
    db.create_jobs_table()
    db.create_reddit_submission_ids_table()
    db.create_reddit_watermarks_table()

def create_x_tables():
    db = Database()
    db.create_table_from_schema(schema=XSchemas.Posts, drop_if_exists=True)

create_x_tables()








