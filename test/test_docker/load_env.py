import os
from dotenv import load_dotenv, find_dotenv

# 尝试在项目根目录自动找到 .env 并加载到 os.environ
load_dotenv(find_dotenv())  # 或者 load_dotenv(".env")

MODEL_URL = os.getenv("MODEL_URL")
MODEL_API_KEY = os.getenv("MODEL_API_KEY")
TASK_FIELD = os.getenv("TASK_FIELD", "default")

print("MODEL_URL =", MODEL_URL)
print("TASK_FIELD =", TASK_FIELD)
