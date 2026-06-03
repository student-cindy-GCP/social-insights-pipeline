import structlog
logger = structlog.get_logger(__name__)

import os

import json
import yaml

from pathlib import Path
from devsignals.common.singleton import Singleton

from google.cloud import secretmanager

@Singleton
class Config():
    def __init__(self, config_path: str):

        self.config_path = config_path
       
        # resolve relative paths
        project_root = Path(__file__).parent.parent.parent.parent

        logger.info(
            "init_singelton_config",
            current_dir=os.getcwd(),
            script_dir=Path(__file__).parent,
            project_root=project_root,
        )
        
        # init secret manager
        self._sm_client = secretmanager.SecretManagerServiceClient()

        # load local config.yaml
        BASE_DIR = Path(__file__).parent.parent
        with open(BASE_DIR / self.config_path, 'r') as file:
            self.config_yaml =  yaml.safe_load(file)
        
    @property
    def project_id(self):
        return self.config_yaml["deployment"]["project_id"]
    
    @property
    def bigquery_dataset_id(self):
        return self.config_yaml["deployment"]["bigquery_dataset"]

    @property
    def spanner_instance_id(self):
        return self.config_yaml["deployment"]["spanner_instance"]
    
    @property
    def spanner_database_id(self):
        return self.config_yaml["deployment"]["spanner_database"]

    @property
    def vertex_ai_project_id(self):
        return self.config_yaml["deployment"]["vertex_ai_project"]

    @property
    def timeout(self):
        return self._timeout


    def get_secret(self, secret_id: str) -> str:
        try:
            name = f"projects/{self.project_id}/secrets/{secret_id}/versions/latest"
            response = self._sm_client.access_secret_version(request={"name": name})
            logger.info(
                "secret_resovled",
                secret_id=secret_id
            )
            return response.payload.data.decode("UTF-8")
        except Exception as e:
            logger.error(f"Secret Manager Error [{secret_id}]: {e}")
            raise

    @property
    def github_client_secret(self) -> dict:
        github_secret = self.get_secret(secret_id="devsignals-github-client")
        github_secret_dict = json.loads(github_secret)
        return github_secret_dict
    
    @property
    def reddit_client_secret(self) -> dict:
        reddit_secret = self.get_secret(secret_id="devsignals-reddit-client")
        reddit_secret_dict = json.loads(reddit_secret)
        return reddit_secret_dict
   
    @property
    def x_client_secret(self) -> dict:
        x_secret = self.get_secret(secret_id="devsignals-x-client")
        x_secret_dict = json.loads(x_secret)
        return x_secret_dict
  
    def get_managers(self):
        return self.config_yaml["managers"]
    
    @property
    def supervisor_id(self):
        return self.config_yaml["supervisor"]["id"]

