import os
from dotenv import load_dotenv, find_dotenv
from wind_service.utils.docker_helper import load_env_vars


res = load_env_vars(
    keys=["MODEL_URL", "MODEL_API_KEY", "TASK_FIELD", "ANOTHER_VAR"],
)

print(res)
