#!/usr/bin/env python3

import sys
import aws_cdk as cdk

sys.path.append("src")

from constructs import Construct
from aws_cdk import Environment

from src.project_to_cloud.cicd.dev_repository_stack import DevRepositoryStack
from src.project_to_cloud.cicd.pipeline_stack import PipelineStack
from src.project_to_cloud.training_environment_service_stack import TrainingEnvironmentServiceStack


def define_repository_stack(
    scope: Construct,
    env: Environment,
) -> DevRepositoryStack:
    return DevRepositoryStack(
        scope,
        "DevRepositoryStack",
        env=env,
    )


def define_pipeline_stack(
    scope: Construct,
    env: Environment,
    repository,
    stage: str,
) -> PipelineStack:
    return PipelineStack(
        scope,
        f"PipelineStack-CodeCommit-{stage}",
        repository=repository,
        stage=stage,
        env=env,
    )


def define_backend_service_stack(
    scope: Construct,
    env: Environment,
    stage: str,
) -> TrainingEnvironmentServiceStack:
    return TrainingEnvironmentServiceStack(
        scope,
        f"TrainingEnvironmentServiceStack-{stage}",
        stage=stage,
        env=env,
    )



def define_data_stack(
    scope: Construct,
    env: Environment,
    stage: str,
) -> cdk.Stack:
    return cdk.Stack(
        scope,
        f"DataStack-{stage}",
        env=env,
    )


def main() -> None:
    app = cdk.App()

    env = cdk.Environment(
        account=app.node.try_get_context("account"),
        region=app.node.try_get_context("region"),
    )

    repo_stack = define_repository_stack(app, env)

    define_backend_service_stack(app, env, "Dev")
    define_backend_service_stack(app, env, "Qual")
    define_backend_service_stack(app, env, "Prod")

    define_data_stack(app, env, "Dev")
    define_data_stack(app, env, "Qual")
    define_data_stack(app, env, "Prod")

    define_pipeline_stack(app, env, repo_stack.repository, "Dev")
    define_pipeline_stack(app, env, repo_stack.repository, "Qual")
    define_pipeline_stack(app, env, repo_stack.repository, "Prod")

    app.synth()


if __name__ == "__main__":
    main()