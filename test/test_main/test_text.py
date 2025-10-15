# from wind_service.test.test_main.env_helper import write_env_file
from wind_service.test.test_main.env_helper import temporary_env

from wind_service.main.attack_text import attack_text
from wind_service.main.docker_wrapper import DockerWrapper


def test_text_bugger(
    method="TEXTBUGGER", prob=0.2, data_file="CPME/CPME.csv", target_file="output.jsonl"
):
    with temporary_env(
        {
            "TEXT_ATTACK_METHOD": method,
            "TEXT_PROB": prob,
            "TEXT_DATA_FILE": data_file,
            "TEXT_TARGET_FILE": target_file,
        }
    ):
        dr = DockerWrapper(attack_text())
        dr()


if __name__ == "__main__":
    test_text_bugger()
