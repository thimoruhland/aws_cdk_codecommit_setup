from aws_cdk import (
    Stack,
    aws_lambda as _lambda,
    aws_logs,
    Duration,
)
from constructs import Construct


class TrainingEnvironmentServiceStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        stage: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        _lambda.Function(
            self,
            f"TRCodecommitSetupLambda-{stage}",   # eindeutige CDK-Construct-ID
            function_name=f"TR-Codecommit-Setup-Lambda-{stage}",  # echter Lambda-Name in AWS
            runtime=_lambda.Runtime.PYTHON_3_11,
            code=_lambda.Code.from_asset(
                "src/lambdas/training_environment_stack/training_lambda"
            ),
            handler="lambda_function.lambda_handler",
            timeout=Duration.seconds(30),
            memory_size=128,
            log_retention=aws_logs.RetentionDays.ONE_WEEK,
        )
