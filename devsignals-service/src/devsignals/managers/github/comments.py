import devsignals.config.config as config
import requests



REPO_TARGETS = {
    "google-python-adk" : {"repo_owner": "google", "repo_name": "adk-python", "start_date" : "2025-04-01"},
    "langchain-google" : {"repo_owner": "langchain-ai", "repo_name": "langchain-google", "start_date" : "2025-04-01"},
    "langchain-langraph" : {"repo_owner": "langchain-ai", "repo_name": "langgraph", "start_date" : "10-01-2023"},
    "langchain-langchain" : {"repo_owner": "langchain-ai", "repo_name": "langchain", "start_date" : "10-20-2022"},
}



def get_commments_for_issue(token,repo_owner, repo_name, issue_number):
    headers = {"Authorization": f"token {token}"}
    url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/issues/{issue_number}/comments"
    response = requests.get(url, headers=headers)
    comments = response.json()

    return comments
