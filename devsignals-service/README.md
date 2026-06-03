# DevSignals Overview

DevSignals is a community intelligence engine that ingests raw data from social platforms including: X, Reddit, GitHub, and YouTube. Then filters and enriches the raw data, converting noisy community chatter into actionable, time-series data used for event-driven insights to support engineering, product and content planning.

DevSignals provides near real-time analysis, which enables dispatching of critical issues faster and detection emerging trends as they surface. Rapid response improves developer satisfaction. Automating next-action prioritization drives operational excellence by freeing advocacy, engineering and product teams to focus on high-value execution.

DevSignals is modeled after the SOAR framework:

[**S**] Situation: What is the current state? <br>
[**O**] Observation: What specific pattern did DevSignals find? <br>
[**A**] Analysis: Why is this happening? <br>
[**R**] Recommendation: What action should be taken next? <br>

DevSignals can be used to:

~ Identify the top friction points impacting a product's adoption. <br>
~ Track real-time sentiment shifts across Reddit, GitHub, and YouTube. <br>
~ Audit the long-term health and growth velocity of a community. <br> 

## Logical Architecture

DevSignals consists of following building logical blocks. 

* ```devsignals-service```
* ```devsignals-warehouse```
* ```devsignals-ui```

This README focuses on the ```devsignals-service``` and its source structure:
```
- src/devsignals/
|- common/
|- config/
|- core/
|- database/
|- managers/
|- signals/
|- utils/
|- supervisor.py
```

The ```devsignals-service``` is primarily responsible for ingesting of raw data and the enrichment of data to produce final signals data. The service manages the lifetime and orchestration of managers. A ```Supervisor``` is the root of a service instance and manages N number of managers. A `Manager` instance is focused on a specific domain, e.g., Reddit, GitHub and YouTube. Each manager has N number of workers, e.g. comments_ingest. 

The ```devsignals-service``` is designed to scale horizontally and vertically. For example, multiple service instances could be deployed to provide complete process isolation OR a single service could contain N number of Manager implementations. Each service instance can be scaled vertically by allocating additional CPU and memory capacity. 

For simplicity’s sake, the initial version is being built as a single service deployment.

Object Model for ```devsignals-service``` consists of:
* `Supervisor`: Starts on the main thread. Creates and starts instances of `Manager`. 
* `Manager`: Each manager runs on their own thread; creates and starts instances of `Worker`. Provides config and context, specific to the workers. Provides scheduling support; can execute jobs serially or in parallel via a thread pool.
* `Worker`: Contains the business logic to perform a job, e.g. ingest comments.
* `Job`: Common class used by all ```Worker``` implementations; contains state, input parameters, output parameters information. 
* `Config`: Driven primarily via YAML; provides parameterized support for each ```Manager``` implementation. And provides resolution of required secrets.

## Data Topology and Schema

DevSignals relies on two data stores: one for service context management and the other for durable storage of raw and enriched data.

1. Service context data is managed by Cloud Spanner: This database contains transactional history of service health, job executions and look up IDs, e.g., ```job_executions```, ```service_log```.

2. Warehouse data is managed by BigQuery: That contains batch and stream ingested data from job executions, e.g., ```reddit_submissions```, ```reddit_comments```.
* Every warehouse table must contain a logical primary key and a ```row_created_at``` timestamp.
* Table names are prefixed with their source and or ```Manager``` name, e.g, ```github_```, ```reddit_```.

### Duplication Behavior

The DevSignals warehouse ingestion is based on an 'append' model. While the workers provide guard(s) to minimize duplicate ingestion, duplicates can and will occur. Every row is required to have a logical primary key, e.g., submission_id, comment_id and a row_created_at timestamp. These can be combined to de-duplicate the data. For example:

```
SELECT 
*
FROM `devsignals-prod.devsignals.reddit_submissions` 
QUALIFY 
    ROW_NUMBER() OVER (
        PARTITION BY submission_id
        ORDER BY row_created_at DESC
    ) = 1
```

## Architecture
The DevSignals service is composed of the following objects, with specific instance definitions.

![Arch](arch.png)

* **Supervisor**: This is the root thread for the service. The DevSignals service is initialized by starting an instance of a `Supervisor`. The supervisor instance will then create required managers, as defined in configuration, and start the managers. The purpose of the supervisor is to primarily monitor the health of each manager, report status and handle any shutdown actions. It does not schedule or monitor workers or running jobs. 

* **Manager**: Each `Manager` instance runs in its own thread scope. The purpose of a manager is to schedule and monitor worker(s) associated with the manager. DevSignals has manager implementations for X, Reddit, GitHub, Discourse and YouTube. Each manager has its own worker definitions. For example, the `Reddit_Manager` manages four specific workers needed to support ingestion of Reddit data. 

    Note: Each manager is responsible for managing its own context, e.g., API quotas, credentials. Context is not shared across managers. 

* **Worker**: A `Worker` instance provides scheduling context and the specific job definition that needs to be executed. For example, the Reddit `Comments_Worker` should run every 5 minutes, executing the specific code for comments ingestion.

    Note: Any needed state is controlled via the manager. Workers are completely stateless.

* **Job**: Each worker instance, based on configuration, supports the scheduling and then execution of a `Job`. Jobs can be scheduled to run in serial or parallel.   

    Note: Job tracking is based on a simple SUCCESS or FAIL principle. If a job fails, it is re-scheduled and starts over. There is no intra-job tracking. This is a key point as some job definitions require multi-batch processing. Thus, if initial batches succeed, but then a later batch fails -- the entire job is marked as FAIL. When scheduling, the ```Manager``` provides a worker with prior job context, informing the next job of last known parameters for a successful job.  

    Note: A job can support the concept of a watermark which provides timestamp information related to the data associated with the job definition. For example, a job definition for loading X posts for a user supports a watermark representing the most recent a.k.a. end time for the last post ingested. Prior to running a job the X worker for the job will first attempt to resolve the watermark which used for scoping the ingestion query, e.g. ingest posts for user between now and watermark. 

* **Persistence** DevSignals utilizes two data stores, specifically BigQuery and Spanner for storing and querying of data. BigQuery is used as the ingestion store, targeted by workers and jobs. In most cases there is a 1:1 mapping between a job definition and table target. Spanner is used primarily for supervisor, manager, worker and job tracking. It is also used for key value look-ups that would otherwise be too slow and or expensive to implement in BigQuery.

* **Service Runtime** Each DevSignals service runs in its own Cloud Run Worker Pool deployment. Each deployment will run in perpetuity, until shutdown. Updates to code and configuration require a redeployment. 


## Local Dev Setup

This project uses classic TOML setup for local environment and for container creation.

1. Create virtual environment

```python3.13 -m venv .venv```

2. Activate the environment.

```source .venv/bin/activate```

3. Install local code is an installable package along with requirements from TOML

```pip install -e .```

Helper Notes 

* Tracking locally installed Python versions

```brew list --versions | grep python```

```which -a python3```

* Update and Upgrade with Brew

```brew update```

```brew upgrade```

## Dependencies

DevSignals predominantly relies on official Google Cloud APIs and then applicable 3rd party APIs for data ingestion, e.g. PRAW for Reddit data. Details of 3rd party APIs are detailed in the applicable manager section in `README_MANAGERS.md`.

Complete dependencies should be tracked in `pyproject.toml`.

```
    # --- GCP ---
    "google-api-python-client~=2.188.0",
    "google-auth-httplib2~=0.3.0",
    "google-auth-oauthlib~=1.2.4",
    "google-cloud-bigquery~=3.40.0",
    "google-cloud-bigquery-storage~=2.36.0",
    "google-cloud-secret-manager~=2.26.0",
    "google-cloud-spanner~=3.62.0",
    "google-cloud-aiplatform~=1.139.0",
    "google-cloud-quotas~=0.5.0",

    # --- External APIs ---
    "praw~=7.8.1",
```

# Build and Deployment

### Build and push container AND deploy revision to Cloud Run

This following command creates a new local image, pushes it to artifact registry, updates `workerpool_template.yaml` and deploys a revision to Cloud Run. 

```
bash ./deploy/deploy.sh
```

Changes to the `workerpool_template.yaml` template can also be made to alter the service behavior, e.g., increase RAM or CPU. See [Cloud Run Docs](https://docs.cloud.google.com/run/docs/deploy-worker-pools#yaml). 

Note: You must have Docker installed locally for this to run - which requires a security exception see: [Docker Exception Process](go/docker-exception).

### To stop the worker pool

To stop a worker pool you need to scale the instance count to zero.

```
gcloud beta run worker-pools update WORKER_POOL_NAME \
    --instances=0 \
    --region=REGION
```

### Artifact Registry Setup

Create a Docker repository in Artifact Registry.

```
gcloud artifacts repositories create devsignals-repo \
    --repository-format=docker \
    --location=us-central1 \
    --description="Repository for devsignals" \
    --project="cloude-sandbox"
```

Authenticate Docker to access the registry.

```
gcloud auth configure-docker us-central1-docker.pkg.dev
```

## Security and Workload Identity

### API Secrets

This project uses Google Cloud Secret Manager for API credentials, e.g., GitHub tokens and Workload Identity for authentication.

NOTE: ⚠️ DO NOT STORE SECRETS OR ANY CREDENTIALS IN .ENV files. 

Basic pattern for implementing a new secret Add API credentials to secret manager

1. When creating a new secret, give it a name that is contextual to its domain, e.g., `devsignals-reddit-client`. Prefix the name with `devsignals`. 

2. Uses a JSON structure to combine secret attributes. For example.
```
{
   "client_id": "...",
   "client_secret": "...",
   "user_agent": "..."
}
```

3. Create a new entry property in `Config.py` to resolve the secret. For example:
```
 @property
    def reddit_client_secret(self) -> dict:
        reddit_secret = self.get_secret(secret_id="devsignals-reddit-client")
        reddit_secret_dict = json.loads(reddit_secret)
        return reddit_secret_dict
```

4. Do not emit these values into runtime logs.

These secrets will be dynamically loaded at service execution time via Secrets Manger using the identity of the workload.

## Workload Identity 

The `devsignals-service` runs under a service account with the following roles.

```
ROLES=(
    "roles/bigquery.dataEditor" 
    "roles/bigquery.user" 
    "roles/spanner.databaseUser" 
    "roles/secretmanager.secretAccessor" 
    "roles/aiplatform.user"
)
```

See full definition in `deploy/generate-unified-key.sh`. This creates the `unified-devsignals-sa@###########.iam.gserviceaccount.com`.

## Local Authentication 
To run this project locally you must "act as" the service account defined in file in the `deploy/generate-unified-key.sh` script. You can use this script to add an "act as" member to the service account. 

```
gcloud iam service-accounts add-iam-policy-binding $SA_EMAIL \
    --project=$PROJECT_ID \
    --member="$MEMBER" \
    --role="roles/iam.serviceAccountTokenCreator"
echo "Updated user->SA act as permission..."
```

NOTE: ⚠️ DO NOT EXPORT THE SERVICE ACCOUNT TO RUN LOCALLY.

## Service Authentication
When deploying the service to Cloud Run the service should use the `unified-devsignals-sa@###########.-sandbox.iam.gserviceaccount.com`account to drive the identity for the worker pool.

The definition for the Worker Pool and associated service account name can be found in `deploy/workerpool_latest.yaml`.

```
    spec:
      containerConcurrency: 0
      ...
      serviceAccountName: unified-devsignals-sa@devsignals-prod.iam.gserviceaccount.com
```


