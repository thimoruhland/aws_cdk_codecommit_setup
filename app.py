#!/usr/bin/env python3
import sys
import aws_cdk as cdk

sys.path.append("src")

from src.project_to_cloud.cicd.dev_repository_stack import DevRepositoryStack
from src.project_to_cloud.cicd.pipeline_dev_stack import PipelineDevStack
from src.project_to_cloud.cicd.pipeline_prod_stack import PipelineProdStack
from src.project_to_cloud.training_environment_service_stack import TrainingEnvironmentServiceStack

app = cdk.App()

env = cdk.Environment(
    account=app.node.try_get_context("account"),
    region=app.node.try_get_context("region"),
)

DevRepositoryStack(app, "DevRepositoryStack", env=env)
TrainingEnvironmentServiceStack(app, "TrainingEnvironmentServiceStack", env=env)
PipelineDevStack(app, "PipelineDevStack", env=env)
PipelineProdStack(app, "PipelineProdStack", env=env)

app.synth()