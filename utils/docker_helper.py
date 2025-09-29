from enum import Enum
from wind_service.utils import sse_helper, zip_helper


class DockerEnv(Enum):
    MODEL_URL = "MODEL_URL"
    MODEL_API_KEY = "MODEL_API_KEY"
    MODEL_TYPE = "MODEL_TYPE"
    MODEL_INPUT_SIZE = "MODEL_INPUT_SIZE"


class LifeCycleHelper:
    def __init__(self):
        self.target_dir = ""

    def get_resource():
        zip_helper.unzip_file(
            zip_path=zip_helper.zip_path, extract_dir=zip_helper.extract_dir
        )

    def save_resource():
        pass

    def print_sse(info, event="message"):
        pass
