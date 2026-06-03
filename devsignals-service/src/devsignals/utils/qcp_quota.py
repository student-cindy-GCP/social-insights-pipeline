from google.cloud import cloudquotas_v1

import ast

def get_gemini_3_quotas(project_id):
    client = cloudquotas_v1.CloudQuotasClient()
    
    # FORMAT IS CRITICAL: The parent MUST include the service name
    # projects/{project}/locations/{location}/services/{service}
    location = "global"
    service = "aiplatform.googleapis.com"
    parent = f"projects/{project_id}/locations/{location}/services/{service}"

    print(f"Querying: {parent}...")

    try:
        # Use list_quota_infos to see all metrics for Vertex AI
        page_result = client.list_quota_infos(parent=parent)
        
        found = False
        for quota in page_result:
            #print(quota.metric)
            if quota.metric == "aiplatform.googleapis.com/generate_content_requests_per_minute_per_project_per_base_model":
                for dim in quota.dimensions:
                    print(dim)
                for dim_infos in quota.dimensions_infos:

                    data_str = str(dim_infos.dimensions)
                    data = ast.literal_eval(data_str)

                    # Perform the check
                    base_model = data.get('base_model', '')
                    contains_gemini = "gemini" in base_model.lower()
                    if contains_gemini:
                        print(dim_infos.dimensions)
                        print(dim_infos.applicable_locations)
                        print(dim_infos.details)
                        print()
            '''
            if  quota.quota_id == "GenerateContentRequestsPerMinutePerProjectPerRegionPerBaseModel":
                found = True
                print(f"\n[ID]: {quota.quota_id}")
                print(f"  Description: {quota.metric_display_name}")
                
            for dim_info in quota.dimensions_infos:
                print(dim_info.applicable_locations)
                limit = dim_info.applicable_config.quota_limit
                usage = dim_info.usage_metrics.max_usage
                print(f"  -> Limit: {limit} requests/min")
                print(f"  -> Recent Peak Usage: {usage}")
            '''

        if not found:
            print("No Gemini-specific quotas found. Ensure you are using the 'global' endpoint for 3.1.")

    except Exception as e:
        print(f"Failed to fetch quotas: {e}")

# Replace with your actual Project ID
get_gemini_3_quotas("cloude-sandbox")