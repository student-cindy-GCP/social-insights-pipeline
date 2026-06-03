# GCP Project Migration and Reddit Pipeline Review

This document provides a complete review of the codebase configurations and provides step-by-step instructions for running **only** the Reddit pipeline in your custom Google Cloud project: `google.com:socialmediumgcpdocanalysis`.

---

## 📋 Overview of Findings

1. **Project Configurations**: 
   Both `config_prod.yaml` and `config_test.yaml` are already fully configured to point to your GCP project `google.com:socialmediumgcpdocanalysis`.
   
2. **Manager Scope**: 
   Only the `reddit` manager is defined under the `managers` section in `config_prod.yaml`. Therefore, only the Reddit pipeline will be initialized and run.

3. **🐛 Bugs Fixed in `database.py`**: 
   * **Attribute Mismatch**: Corrected the table initialization helper `create_reddit_tables()` which referenced incorrect attribute names (e.g. `RedditSchemas.COMMMENTS_SCHEMA` instead of `RedditSchemas.COMMMENTS`).
   * **Schema Dictionary Support**: Updated the generic `create_table()` method to dynamically support both class-based schema definitions (like `XSchemas`) and dictionary-based schema definitions (like `RedditSchemas` and `CoreSchemas`).
   * **Dataset ID Reference**: Fixed a reference in `create_table_from_schema()` that attempted to use `Config().dataset_id` (which was undefined) instead of `Config().bigquery_dataset_id`.
   * **Empty Rows Guard**: Added an early exit check in `ingest_rows()` to handle cases where an empty list of rows is passed, preventing BigQuery from throwing a 400 BadRequest error (e.g. when there are no subreddits configured).

4. **🔧 Initialization Support**:
   We created a new script [init_db.py](file:///Users/cindysun/Documents/social-insights-pipeline/devsignals-service/src/devsignals/init_db.py) to make it extremely simple to create and setup all required Cloud Spanner and BigQuery tables in your project with one command.

---

## 🛠️ Step-by-Step Guide to Run the Pipeline

Follow these steps to configure, initialize, and run/deploy your Reddit pipeline:

### Step 1: Enable Required Google Cloud APIs
Ensure the following APIs are enabled in your GCP project `google.com:socialmediumgcpdocanalysis`:
- **Secret Manager API** (`secretmanager.googleapis.com`)
- **Cloud Spanner API** (`spanner.googleapis.com`)
- **BigQuery API** (`bigquery.googleapis.com`)
- **Vertex AI API** (`aiplatform.googleapis.com`)
- **Artifact Registry API** (`artifactregistry.googleapis.com`)
- **Cloud Run API** (`run.googleapis.com`)

You can enable these APIs using one of the following two options:

#### Option A: Using the `gcloud` CLI (Recommended)
If you have the Google Cloud SDK (`gcloud`) installed, run this single command in your terminal to enable all needed services:
```bash
gcloud services enable \
  secretmanager.googleapis.com \
  spanner.googleapis.com \
  bigquery.googleapis.com \
  aiplatform.googleapis.com \
  artifactregistry.googleapis.com \
  run.googleapis.com \
  --project="google.com:socialmediumgcpdocanalysis"
```

#### Option B: Using the Google Cloud Console
1. Go to the [Google Cloud Console API Library](https://console.cloud.google.com/apis/library).
2. Ensure your project **`google.com:socialmediumgcpdocanalysis`** is selected in the top-left project selector drop-down.
3. Search for each service (e.g., "Secret Manager API", "Cloud Spanner API", "BigQuery API", "Vertex AI API", "Artifact Registry API", "Cloud Run API").
4. Click on the API in the search results and click **Enable**.

### Step 2: Create the Spanner Instance and BigQuery Dataset
1. **Cloud Spanner**:
   Create an instance named `devsignals-prod` and a database named `devsignals-prod` in the `google.com:socialmediumgcpdocanalysis` project.
2. **BigQuery**:
   Create a dataset named `devsignals` in your project.

### Step 3: Setup Reddit Secrets in Secret Manager
Create a new secret in Google Cloud Secret Manager named `devsignals-reddit-client` inside the `google.com:socialmediumgcpdocanalysis` project. The secret value should be a JSON string in the following format:

```json
{
  "client_id": "YOUR_REDDIT_CLIENT_ID",
  "client_secret": "YOUR_REDDIT_CLIENT_SECRET",
  "user_agent": "YOUR_REDDIT_USER_AGENT"
}
```

### Step 4: Run the IAM & Impersonation Script
Authenticate your local gcloud environment and configure permissions by running:
```bash
bash ./deploy/generate-unified-key.sh -p "google.com:socialmediumgcpdocanalysis" -m "user:YOUR_EMAIL@google.com"
```
*(Replace `YOUR_EMAIL@google.com` with your actual Google email account).*
This script creates the service account `unified-devsignals-sa` and grants the necessary roles:
- `roles/bigquery.dataEditor`
- `roles/bigquery.user`
- `roles/spanner.databaseUser`
- `roles/secretmanager.secretAccessor`
- `roles/aiplatform.user`

It also grants you token creation permissions for impersonation.

### Step 5: Initialize Databases & Tables
Run our newly added database initialization script to create the Spanner and BigQuery schema tables automatically:
```bash
python3 src/devsignals/init_db.py
```

### Step 6: Run Locally or Deploy to Cloud Run

* **To Run Locally**:
  Ensure your virtual environment is active and dependencies are installed. By default, the pipeline runs the test configuration (`config_test.yaml`). To run the production configuration locally, set the `DEVSIGNALS_CONFIG` environment variable:
  ```bash
  source .venv/bin/activate
  pip install -e .
  
  # Run test configuration locally
  python3 src/devsignals/supervisor.py

  # Or run production configuration locally
  DEVSIGNALS_CONFIG=config_prod.yaml python3 src/devsignals/supervisor.py
  ```
  
* **To Deploy to Cloud Run**:
  1. Create the Artifact Registry repository:
     ```bash
     bash ./deploy/create_registry.sh
     ```
  2. Run the deployment script to build the container, tag and push it to Artifact Registry, and deploy/replace the Cloud Run worker pool (the deploy configuration has been pre-configured to run `config_prod.yaml` automatically in production):
     ```bash
     bash ./deploy/deploy.sh
     ```
