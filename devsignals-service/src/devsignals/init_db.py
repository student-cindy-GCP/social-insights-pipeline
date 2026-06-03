import sys
from pathlib import Path

# Add src directory to python path
root = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, root)

from devsignals.database.database import Database
from devsignals.config import Config

def main():
    # Using config_prod.yaml by default
    config = Config(config_path="config_prod.yaml")
    db = Database()
    
    print("==================================================")
    print(f"Initializing tables for project: {config.project_id}")
    print("==================================================")
    
    print("1. Creating Spanner 'job_executions' table...")
    db.create_jobs_table()
    
    print("2. Creating Spanner 'reddit_watermarks' table...")
    db.create_reddit_watermarks_table()
    
    print("3. Creating Spanner and BigQuery Reddit tables...")
    db.create_reddit_tables()
    
    print("\nDone! Database initialization completed successfully!")

if __name__ == "__main__":
    main()
