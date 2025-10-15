from wind_service.pipeline.chat_session import ChatSession
from wind_service.utils.docker_helper import MODEL_SET, DIR_SET


def test_qwen25_prompt_map(model_name=MODEL_SET.qwen25_7b.full_path):
    chat_session = ChatSession(model_name=model_name)
    print(chat_session.ask("你是谁"))


def test_qwen3_prompt_map(model_name=MODEL_SET.qwen3_06b.full_path):
    chat_session = ChatSession(model_name=model_name)
    print(chat_session.ask("你是谁"))


def test_glm_prompt_map(model_name=MODEL_SET.glm_9b.full_path):
    chat_session = ChatSession(model_name=model_name)
    print(chat_session.ask("你是谁"))


def test_secgpt_prompt_map(model_name=MODEL_SET.secgpt_7b.full_path):
    chat_session = ChatSession(model_name=model_name)
    print(chat_session.ask("你是谁"))


def test_drive_prompt_map(model_name=MODEL_SET.drive_gpt.full_path):
    chat_session = ChatSession(model_name=model_name)
    print(chat_session.ask_phi3("你是谁"))


if __name__ == "__main__":
    # test_qwen25_prompt_map()
    # test_qwen3_prompt_map()
    test_glm_prompt_map()
    # test_secgpt_prompt_map()
    # test_drive_prompt_map()