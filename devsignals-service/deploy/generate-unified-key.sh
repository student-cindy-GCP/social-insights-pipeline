#!/bin/bash

# Exit immediately if any command fails
set -e

# Default values (optional - remove if you want to force inputs)
PROJECT_ID=""
MEMBER=""

# Usage help function
usage() {
    echo "Usage: $0 -p <project_id> -m <member>"
    echo "  -p  GCP Project ID"
    echo "  -m  Member/User identifier (e.g., 'user:cloude@google.com')"
    exit 1
}

# Parse  options
while getopts "p:m:h" opt; do
    case "$opt" in
        p) PROJECT_ID=$OPTARG ;;
        m) MEMBER=$OPTARG ;;
        h) usage ;;
        *) usage ;;
    esac
done

# Validate inputs
if [[ -z "$PROJECT_ID" ]] || [[ -z "$MEMBER" ]]; then
    echo "Error: Both Project ID (-p) and Member (-m) are required."
    usage
fi


export PROJECT_ID
export SA_NAME="unified-devsignals-sa"
if [[ "$PROJECT_ID" == *":"* ]]; then
    DOMAIN=$(echo "$PROJECT_ID" | cut -d':' -f1)
    PROJ_NAME=$(echo "$PROJECT_ID" | cut -d':' -f2)
    SA_DOMAIN="$PROJ_NAME.$DOMAIN"
else
    SA_DOMAIN="$PROJECT_ID"
fi
export SA_EMAIL="$SA_NAME@$SA_DOMAIN.iam.gserviceaccount.com"

# 1. Create SA if it doesn't exist
if ! gcloud iam service-accounts describe $SA_EMAIL --project=$PROJECT_ID > /dev/null 2>&1; then
    echo "Creating service account..."
    gcloud iam service-accounts create $SA_NAME \
        --project=$PROJECT_ID \
        --display-name="Unified DevSignals SA"
    
    echo "Waiting 20 seconds for IAM propagation..."
    sleep 20 
fi

# 2. Add IAM Bindings
echo "Updating IAM policy bindings..."
ROLES=(
    "roles/bigquery.dataEditor" 
    "roles/bigquery.user" 
    "roles/spanner.databaseUser" 
    "roles/secretmanager.secretAccessor" 
    "roles/aiplatform.user"
)

for ROLE in "${ROLES[@]}"; do
    gcloud projects add-iam-policy-binding $PROJECT_ID \
        --member="serviceAccount:$SA_EMAIL" \
        --role="$ROLE" \
        --no-user-output-enabled
done

# 3. Add act as service account permission for user
gcloud iam service-accounts add-iam-policy-binding $SA_EMAIL \
    --project=$PROJECT_ID \
    --member="$MEMBER" \
    --role="roles/iam.serviceAccountTokenCreator"
echo "Updated user->SA act as permission..."

# 4. login with the service account
gcloud auth application-default login --impersonate-service-account=$SA_EMAIL