from aws_cdk import (
    Stack,
    aws_lambda as _lambda,
)
from constructs import Construct


class TrainingEnvironmentServiceStack(Stack):
    
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        _lambda.Function(
            self,
            "TRCodecommitSetupLambda",
            function_name="TR-Codecommit-Setup-Lambda",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="lambda_function.lambda_handler",
            code=_lambda.Code.from_asset(
                "src/lambdas/training_environment_stack/training_lambda/src/lambda_function.py"
            ),
        )