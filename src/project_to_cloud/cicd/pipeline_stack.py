from aws_cdk import Stack
from aws_cdk import aws_codebuild as codebuild
from aws_cdk import aws_codecommit as codecommit
from aws_cdk import aws_codepipeline as codepipeline
from aws_cdk import aws_codepipeline_actions as actions
from constructs import Construct


class PipelineStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        repository: codecommit.IRepository,
        stage: str,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        stage_lower = stage.lower()

        branch_map = {
            "Dev": "develop",
            "Qual": "qual",
            "Prod": "prod",   # oder "prod", wenn ihr das wollt
        }

        if stage not in branch_map:
            raise ValueError(f"Unsupported stage: {stage}")

        branch_name = branch_map[stage]
        pipeline_name = f"aws-cdk-codecommit-setup-{stage_lower}"
        build_project_name = f"aws-cdk-codecommit-setup-{stage_lower}-build"

        source_output = codepipeline.Artifact(f"SourceArtifact{stage}")

        build_project = codebuild.PipelineProject(
            self,
            f"{stage}BuildProject",
            project_name=build_project_name,
            build_spec=codebuild.BuildSpec.from_source_filename("buildspec.yml"),
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0
            ),
        )

        pipeline = codepipeline.Pipeline(
            self,
            f"{stage}Pipeline",
            pipeline_name=pipeline_name,
        )

        pipeline.add_stage(
            stage_name="Source",
            actions=[
                actions.CodeCommitSourceAction(
                    action_name=f"CodeCommitSource{stage}",
                    repository=repository,
                    branch=branch_name,
                    output=source_output,
                )
            ],
        )

        if stage in ["Qual", "Prod"]:
            pipeline.add_stage(
                stage_name="Approval",
                actions=[
                    actions.ManualApprovalAction(
                        action_name=f"ManualApproval{stage}"
                    )
                ],
            )

        pipeline.add_stage(
            stage_name="Build",
            actions=[
                actions.CodeBuildAction(
                    action_name=f"BuildAndSynth{stage}",
                    project=build_project,
                    input=source_output,
                )
            ],
        )