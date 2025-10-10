from wind_service.test.test_main.env_helper import write_env_file
from wind_service.utils.docker_helper import RESOURCE_PATH

# 示例：覆盖写（不合并）
write_env_file(
    f"{RESOURCE_PATH}/test_env/.env",
    {"MODEL_URL": "http://localhost:8000", "MODEL_API_KEY": "abc123"},
    overwrite=True,
)

# 示例：合并写（保留原有其它键）
write_env_file(
    f"{RESOURCE_PATH}/test_env/.env",
    {"PROB": 0.2, "ATTACK_METHOD": "TEXTBUGGER"},
    merge=True,
)

# 示例：把值设置为空（等价删除值但保留键）
write_env_file(f"{RESOURCE_PATH}/test_env/.env", {"SOME_KEY": None}, merge=True)
