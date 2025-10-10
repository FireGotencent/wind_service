from wind_service.test.test_main.env_helper import write_env_file
from wind_service.utils.docker_helper import RESOURCE_PATH
from wind_service.main.attack_text import attack_text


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
    # 书写环境变量进行测试使用
    write_text_env()
    attack_text()


if __name__ == "__main__":
    test_text_bugger()
