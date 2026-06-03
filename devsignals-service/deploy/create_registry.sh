#!/bin/bash

PROJECT_ID="google.com:socialmediumgcpdocanalysis"
REGION="us-central1"
REPO_NAME="devsignals-repo"

# Create repo
gcloud artifacts repositories create $REPO_NAME \
    --repository-format=docker \
    --location=$REGION \
    --description="Repository for devsignals" \
    --project=$PROJECT_ID
echo

# Apply clean up policy
gcloud artifacts repositories set-cleanup-policies $REPO_NAME \
    --project=$PROJECT_ID \
    --location=$REGION \
    --policy=deploy/cleanup_policy.json
echo 

# Verify creation
gcloud artifacts repositories describe $REPO_NAME \
    --project=$PROJECT_ID \
    --location=$REGION
echo