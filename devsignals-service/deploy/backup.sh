gcloud spanner backups copy \
    --source-backup=projects/cloude-sandbox/instances/devsignals-prod/backups/devsignals-prod-backup \
    --destination-project=devsignals-prod \
    --destination-instance=devsignals-prod \
    --destination-backup=devsignals-prod-backup \
    --expiration-date=2026-05-01T12:00:00Z