from aws_cdk import Stack, Duration
from aws_cdk import aws_codebuild as codebuild
from aws_cdk import aws_codecommit as codecommit
from aws_cdk import aws_codepipeline as codepipeline
from aws_cdk import aws_iam as iam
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
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0
            ),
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
                actions=[
                    "s3:GetObject",
                    "s3:PutObject",
                    "s3:ListBucket"
                ],
                resources=[
                    "arn:aws:s3:::cdk-hnb659fds-assets-735910967196-eu-central-1",
                    "arn:aws:s3:::cdk-hnb659fds-assets-735910967196-eu-central-1/*",
                ],
            )
        )

        # ------------------------------------------------
        # New test projects
        # These are new resources, so new IDs are fine
        # ------------------------------------------------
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

    # ------------------------------------------------
    # Existing deploy install/build commands
    # Keep deploy behavior as close as possible
    # ------------------------------------------------
    def install_commands(self) -> list[str]:
        return [
            "python --version",
            "node --version",
            "npm install -g aws-cdk",
            "python -m pip install --upgrade pip",
            "pip install poetry",
            "poetry install",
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
                        "runtime-versions": {
                            "python": "3.11",
                            "nodejs": "20",
                        },
                        "commands": self.install_commands(),
                    },
                    "build": {
                        "commands": self.build_commands(stage),
                    },
                },
                "artifacts": {
                    "files": ["**/*"]
                },
            }
        )

    # ------------------------------------------------
    # Test stage helpers with nox
    # ------------------------------------------------
    def test_install_commands(self) -> list[str]:
        return [
            "python --version",
            "python -m pip install --upgrade pip",
            "pip install poetry",
            "poetry install",
            "pip install nox",
        ]

    def define_mypy_build_project(self, stage: str) -> codebuild.PipelineProject:
        return codebuild.PipelineProject(
            self,
            f"{stage}MypyBuildProject",
            project_name=f"aws-cdk-codecommit-setup-{stage.lower()}-mypy",
            timeout=Duration.minutes(30),
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0
            ),
            build_spec=codebuild.BuildSpec.from_object(
                {
                    "version": "0.2",
                    "phases": {
                        "install": {
                            "runtime-versions": {
                                "python": "3.11",
                            },
                            "commands": self.test_install_commands(),
                        },
                        "build": {
                            "commands": [
                                "nox -s mypy",
                            ],
                        },
                    },
                }
            ),
        )

    def define_pytest_build_project(self, stage: str) -> codebuild.PipelineProject:
        return codebuild.PipelineProject(
            self,
            f"{stage}PytestBuildProject",
            project_name=f"aws-cdk-codecommit-setup-{stage.lower()}-pytest",
            timeout=Duration.minutes(30),
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0
            ),
            build_spec=codebuild.BuildSpec.from_object(
                {
                    "version": "0.2",
                    "phases": {
                        "install": {
                            "runtime-versions": {
                                "python": "3.11",
                            },
                            "commands": self.test_install_commands(),
                        },
                        "build": {
                            "commands": [
                                "nox -s tests",
                            ],
                        },
                    },
                }
            ),
        )

    def define_ruff_build_project(self, stage: str) -> codebuild.PipelineProject:
        return codebuild.PipelineProject(
            self,
            f"{stage}RuffBuildProject",
            project_name=f"aws-cdk-codecommit-setup-{stage.lower()}-ruff",
            timeout=Duration.minutes(30),
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0
            ),
            build_spec=codebuild.BuildSpec.from_object(
                {
                    "version": "0.2",
                    "phases": {
                        "install": {
                            "runtime-versions": {
                                "python": "3.11",
                            },
                            "commands": self.test_install_commands(),
                        },
                        "build": {
                            "commands": [
                                "nox -s ruff",
                            ],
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
            timeout=Duration.minutes(30),
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0
            ),
            environment_variables={
                "SONAR_TOKEN": codebuild.BuildEnvironmentVariable(
                    type=codebuild.BuildEnvironmentVariableType.PARAMETER_STORE,
                    value="SONAR_TOKEN",
                ),
                "SONAR_PROJECT_KEY": codebuild.BuildEnvironmentVariable(
                    value="aws-cdk-codecommit-setup-tr_sq-test",
                ),
                "SONAR_ORGANIZATION": codebuild.BuildEnvironmentVariable(
                    value="aws-cdk-codecommit-setup-tr-org",
                ),
                "SONAR_HOST_URL": codebuild.BuildEnvironmentVariable(
                    value="https://sonarcloud.io",
                ),
            },
            build_spec=codebuild.BuildSpec.from_object(
                {
                    "version": "0.2",
                    "phases": {
                        "install": {
                            "runtime-versions": {
                                "python": "3.11",
                                "nodejs": "20",
                            },
                            "commands": [
                                "python --version",
                                "node --version",
                                "python -m pip install --upgrade pip",
                                "pip install poetry",
                                "poetry install",
                                "npm install -g sonarqube-scanner",
                            ],
                        },
                        "build": {
                            "commands": [
                                "sonar-scanner "
                                "-Dsonar.projectKey=$SONAR_PROJECT_KEY "
                                "-Dsonar.organization=$SONAR_ORGANIZATION "
                                "-Dsonar.host.url=$SONAR_HOST_URL "
                                "-Dsonar.token=$SONAR_TOKEN "
                                "-Dsonar.sources=. "
                                "-Dsonar.qualitygate.wait=true",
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