#!/bin/bash

# Configuration - UPDATE THESE VALUES
PROJECT_ID="google.com:socialmediumgcpdocanalysis"
REGION="us-central1"
REPO_NAME="devsignals-repo"
IMAGE_NAME="devsignals-service"

# Generate version tag (timestamp)
VERSION=$(date +%Y%m%d-%H%M%S)

# Build full image URL
IMAGE_URL="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}/${IMAGE_NAME}:${VERSION}"

echo "=========================================="
echo "Building and deploying: ${IMAGE_NAME}:${VERSION}"
echo "=========================================="

echo "Building image..."
docker build -f deploy/Dockerfile --platform linux/amd64 -t ${IMAGE_NAME}:${VERSION} .
echo

# Tag for Artifact Registry
echo "Tagging image: $IMAGE_URL"
docker tag ${IMAGE_NAME}:${VERSION} $IMAGE_URL
echo

# Push to Artifact Registry
echo "Pushing to Artifact Registry..."
docker push $IMAGE_URL
echo

# Verify it was pushed
echo "Verifying push..."
export NEW_IMAGE=$(gcloud artifacts docker images describe $IMAGE_URL --format='value(image_summary.fully_qualified_digest)')
echo $NEW_IMAGE
echo

# updating YAML
echo "Updating YAML..."
export VERSION=$(date +%Y%m%d-%H%M%S)
envsubst < deploy/workerpool_template.yaml > deploy/workerpool_latest.yaml
echo

# updating worker pool
echo "Updating worker pool..."
gcloud beta run worker-pools replace deploy/workerpool_latest.yaml
echo
