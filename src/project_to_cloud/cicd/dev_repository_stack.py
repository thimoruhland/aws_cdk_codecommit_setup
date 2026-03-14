from aws_cdk import Stack
from aws_cdk import aws_codecommit as codecommit
from constructs import Construct

class DevRepositoryStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.repository = codecommit.Repository(
            self,
            "ProjectToCloudRepository",
            repository_name="aws_cdk_codecommit_setup",
            description="CDK project repository for pipelines and infrastructure",
        )