from aws_cdk import Duration, Stack
from aws_cdk import aws_codebuild as codebuild
from aws_cdk import aws_codecommit as codecommit
from aws_cdk import aws_codepipeline as codepipeline
from aws_cdk import aws_codepipeline_actions as actions
from aws_cdk import aws_iam as iam
from constructs import Construct


class PipelineStack(Stack):
    PYTHON_VERSION_CMD = "python --version"
    NODE_VERSION_CMD = "node --version"
    PIP_UPGRADE_CMD = "python -m pip install --upgrade pip"
    PIP_INSTALL_POETRY_CMD = "pip install poetry"
    POETRY_INSTALL_CMD = "poetry install"
    PIP_INSTALL_NOX_CMD = "pip install nox"
    NPM_INSTALL_CDK_CMD = "npm install -g aws-cdk"
    NPM_INSTALL_SONAR_SCANNER_CMD = "npm install -g sonarqube-scanner"

    PYTHON_RUNTIME_VERSION = "3.11"
    NODE_RUNTIME_VERSION = "20"

    CODEBUILD_IMAGE = codebuild.LinuxBuildImage.STANDARD_7_0
    CODEBUILD_TIMEOUT = Duration.minutes(30)

    SONAR_HOST_URL = "https://sonarcloud.io"
    SONAR_TOKEN_PARAMETER_NAME = "SONAR_TOKEN"
    SONAR_PROJECT_KEY = "aws-cdk-codecommit-setup-tr_sq-test"
    SONAR_ORGANIZATION = "aws-cdk-codecommit-setup-tr-org"

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        repository: codecommit.IRepository,
        stage: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        branch_map = {
            "Dev": "develop",
            "Qual": "qual",
            "Prod": "prod",
        }

        if stage not in branch_map:
            raise ValueError(f"Unsupported stage: {stage}")

        branch_name = branch_map[stage]
        stage_lower = stage.lower()

        pipeline_name = f"aws-cdk-codecommit-setup-{stage_lower}"
        build_project_name = f"aws-cdk-codecommit-setup-{stage_lower}-build"

        source_output = codepipeline.Artifact(f"SourceArtifact{stage}")

        # ------------------------------------------------
        # Existing deploy build project
        # Keep IDs and names exactly as they are
        # ------------------------------------------------
        build_project = codebuild.PipelineProject(
            self,
            f"{stage}BuildProject",
            project_name=build_project_name,
            build_spec=self.build_spec(stage),
            environment=self.default_build_environment(with_node=True),
        )

        build_project.add_to_role_policy(
            iam.PolicyStatement(
                actions=["ssm:GetParameter"],
                resources=[
                    "arn:aws:ssm:eu-central-1:735910967196:parameter/cdk-bootstrap/hnb659fds/version"
                ],
            )
        )

        build_project.add_to_role_policy(
            iam.PolicyStatement(
                actions=["sts:AssumeRole"],
                resources=[
                    "arn:aws:iam::735910967196:role/cdk-hnb659fds-deploy-role-735910967196-eu-central-1"
                ],
            )
        )

        build_project.add_to_role_policy(
            iam.PolicyStatement(
                actions=["sts:AssumeRole"],
                resources=[
                    "arn:aws:iam::735910967196:role/cdk-hnb659fds-file-publishing-role-735910967196-eu-central-1",
                    "arn:aws:iam::735910967196:role/cdk-hnb659fds-deploy-role-735910967196-eu-central-1",
                ],
            )
        )

        build_project.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
                resources=[
                    "arn:aws:s3:::cdk-hnb659fds-assets-735910967196-eu-central-1",
                    "arn:aws:s3:::cdk-hnb659fds-assets-735910967196-eu-central-1/*",
                ],
            )
        )

        mypy_project = self.define_mypy_build_project(stage)
        pytest_project = self.define_pytest_build_project(stage)
        ruff_project = self.define_ruff_build_project(stage)
        sonarqube_project = self.define_sonarqube_build_project(stage)

        pipeline = codepipeline.Pipeline(
            self,
            f"{stage}PipelineCodeCommitSetup",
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

        pipeline.add_stage(
            stage_name="Test",
            actions=[
                actions.CodeBuildAction(
                    action_name=f"Mypy{stage}",
                    project=mypy_project,
                    input=source_output,
                ),
                actions.CodeBuildAction(
                    action_name=f"Pytest{stage}",
                    project=pytest_project,
                    input=source_output,
                ),
                actions.CodeBuildAction(
                    action_name=f"Ruff{stage}",
                    project=ruff_project,
                    input=source_output,
                ),
            ],
        )

        pipeline.add_stage(
            stage_name="SonarQube",
            actions=[
                actions.CodeBuildAction(
                    action_name=f"SonarQubeScan{stage}",
                    project=sonarqube_project,
                    input=source_output,
                ),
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
                    action_name=f"BuildAndDeploy{stage}",
                    project=build_project,
                    input=source_output,
                )
            ],
        )

    def default_build_environment(self, *, with_node: bool) -> codebuild.BuildEnvironment:
        return codebuild.BuildEnvironment(build_image=self.CODEBUILD_IMAGE)

    def runtime_versions(self, *, with_node: bool) -> dict[str, str]:
        versions = {"python": self.PYTHON_RUNTIME_VERSION}
        if with_node:
            versions["nodejs"] = self.NODE_RUNTIME_VERSION
        return versions

    # ------------------------------------------------
    # Existing deploy install/build commands
    # Keep deploy behavior as close as possible
    # ------------------------------------------------
    def install_commands(self) -> list[str]:
        return [
            self.PYTHON_VERSION_CMD,
            self.NODE_VERSION_CMD,
            self.NPM_INSTALL_CDK_CMD,
            self.PIP_UPGRADE_CMD,
            self.PIP_INSTALL_POETRY_CMD,
            self.POETRY_INSTALL_CMD,
        ]

    def build_commands(self, stage: str) -> list[str]:
        stack_name = f"TrainingEnvironmentServiceStack-{stage}"

        return [
            "poetry run cdk list",
            "poetry run cdk synth",
            f"poetry run cdk deploy {stack_name} --require-approval never",
        ]

    def build_spec(self, stage: str) -> codebuild.BuildSpec:
        return codebuild.BuildSpec.from_object(
            {
                "version": "0.2",
                "phases": {
                    "install": {
                        "runtime-versions": self.runtime_versions(with_node=True),
                        "commands": self.install_commands(),
                    },
                    "build": {
                        "commands": self.build_commands(stage),
                    },
                },
                "artifacts": {
                    "files": ["**/*"],
                },
            }
        )

    # ------------------------------------------------
    # Test stage helpers with nox
    # ------------------------------------------------
    def test_install_commands(self) -> list[str]:
        return [
            self.PYTHON_VERSION_CMD,
            self.PIP_UPGRADE_CMD,
            self.PIP_INSTALL_POETRY_CMD,
            self.POETRY_INSTALL_CMD,
            self.PIP_INSTALL_NOX_CMD,
        ]

    def sonar_install_commands(self) -> list[str]:
        return [
            self.PYTHON_VERSION_CMD,
            self.NODE_VERSION_CMD,
            self.PIP_UPGRADE_CMD,
            self.PIP_INSTALL_POETRY_CMD,
            self.POETRY_INSTALL_CMD,
            self.NPM_INSTALL_SONAR_SCANNER_CMD,
        ]

    def define_mypy_build_project(self, stage: str) -> codebuild.PipelineProject:
        return self.create_test_project(
            stage=stage,
            project_suffix="mypy",
            construct_suffix="MypyBuildProject",
            command="nox -s mypy",
        )

    def define_pytest_build_project(self, stage: str) -> codebuild.PipelineProject:
        return self.create_test_project(
            stage=stage,
            project_suffix="pytest",
            construct_suffix="PytestBuildProject",
            command="nox -s tests",
        )

    def define_ruff_build_project(self, stage: str) -> codebuild.PipelineProject:
        return self.create_test_project(
            stage=stage,
            project_suffix="ruff",
            construct_suffix="RuffBuildProject",
            command="nox -s ruff",
        )

    def create_test_project(
        self,
        *,
        stage: str,
        project_suffix: str,
        construct_suffix: str,
        command: str,
    ) -> codebuild.PipelineProject:
        return codebuild.PipelineProject(
            self,
            f"{stage}{construct_suffix}",
            project_name=f"aws-cdk-codecommit-setup-{stage.lower()}-{project_suffix}",
            timeout=self.CODEBUILD_TIMEOUT,
            environment=self.default_build_environment(with_node=False),
            build_spec=codebuild.BuildSpec.from_object(
                {
                    "version": "0.2",
                    "phases": {
                        "install": {
                            "runtime-versions": self.runtime_versions(with_node=False),
                            "commands": self.test_install_commands(),
                        },
                        "build": {
                            "commands": [command],
                        },
                    },
                }
            ),
        )

    def define_sonarqube_build_project(self, stage: str) -> codebuild.PipelineProject:
        project = codebuild.PipelineProject(
            self,
            f"{stage}SonarQubeBuildProject",
            project_name=f"aws-cdk-codecommit-setup-{stage.lower()}-sonarqube",
            timeout=self.CODEBUILD_TIMEOUT,
            environment=self.default_build_environment(with_node=True),
            environment_variables={
                "SONAR_TOKEN": codebuild.BuildEnvironmentVariable(
                    type=codebuild.BuildEnvironmentVariableType.PARAMETER_STORE,
                    value=self.SONAR_TOKEN_PARAMETER_NAME,
                ),
                "SONAR_PROJECT_KEY": codebuild.BuildEnvironmentVariable(
                    value=self.SONAR_PROJECT_KEY,
                ),
                "SONAR_ORGANIZATION": codebuild.BuildEnvironmentVariable(
                    value=self.SONAR_ORGANIZATION,
                ),
                "SONAR_HOST_URL": codebuild.BuildEnvironmentVariable(
                    value=self.SONAR_HOST_URL,
                ),
            },
            build_spec=codebuild.BuildSpec.from_object(
                {
                    "version": "0.2",
                    "phases": {
                        "install": {
                            "runtime-versions": self.runtime_versions(with_node=True),
                            "commands": self.sonar_install_commands(),
                        },
                        "build": {
                            "commands": [
                                "echo SONAR_PROJECT_KEY=$SONAR_PROJECT_KEY",
                                "echo SONAR_ORGANIZATION=$SONAR_ORGANIZATION",
                                "sonar-scanner "
                                "-Dsonar.projectKey=$SONAR_PROJECT_KEY "
                                "-Dsonar.organization=$SONAR_ORGANIZATION "
                                "-Dsonar.host.url=$SONAR_HOST_URL "
                                "-Dsonar.token=$SONAR_TOKEN "
                                "-Dsonar.sources=. "
                                #"-Dsonar.qualitygate.wait=true", deactivated to only have a aanalysis without blocking the pipeline on quality gate status
                            ],
                        },
                    },
                }
            ),
        )

        project.add_to_role_policy(
            iam.PolicyStatement(
                actions=["ssm:GetParameter"],
                resources=[
                    "arn:aws:ssm:eu-central-1:735910967196:parameter/SONAR_TOKEN"
                ],
            )
        )

        return project