from wind_service.test.test_main.env_helper import write_env_file, temporary_env
from wind_service.utils.docker_helper import RESOURCE_PATH
from wind_service.main.attack_text import attack_text
from wind_service.main.docker_wrapper import DockerWrapper


def write_text_env(
    method="TEXTBUGGER", prob=0.2, data_file="CPME/CPME.csv", target_file="output.jsonl"
):
    write_env_file(
        f"{RESOURCE_PATH}/.env",
        {
            "ATTACK_METHOD": method,
            "PROB": prob,
            "DATA_FILE": data_file,
            "TARGET_FILE": target_file,
        },
        overwrite=True,
    )


def test_text_bugger():
    write_text_env()
    dr=DockerWrapper(attack_text())
    dr()

if __name__ == "__main__":
    test_text_bugger()