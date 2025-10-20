# wind_service/main/defend_text.py
# 对抗LLM生成 / 防御入口（按指定格式打包）
from enum import Enum
from wind_service.utils.docker_helper import LifeCycleHelper, DATA_PATH, OUTPUT_PATH
import os
import json
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger
lh = LifeCycleHelper()

ENV_KEY_LIST = [
    "OUTPUT_PATH",
    "TEXT_DATA_FILE",
    "TEXT_TARGET_FILE",
    # 防御相关
    "DEFEND_METHOD",  # SELF_REMINDER / SELF_FILTER / SANITIZE
    "DEFEND_BATCH_SIZE",
    # 方法特殊参数
]


# 三种prompt防御方式
class DefendMethod(Enum):
    DISP = "DISP"
    REMINDER = "REMINDER"
    FILTER = "FILTER"


def defend_llm():
    """
    主入口：对输入文本执行防御/过滤/自检策略，并输出 JSONL 结果。
    """
    # load dataset
    from wind_service.utils.docker_loader import get_posts_data

    data_file = os.getenv("TEXT_DATA_FILE", "CPME/CPME.csv")
    input_path = DATA_PATH
    full_input = f"{input_path}/{data_file}"

    try:
        dataset = get_posts_data(full_input)
    except Exception as e:
        LOGGER.exception(f"Failed to load data {full_input}: {e}")
        return

    target_file_path = os.getenv("OUTPUT_PATH", OUTPUT_PATH)
    os.makedirs(target_file_path, exist_ok=True)
    target_file = (
        f"{target_file_path}/{os.getenv('TEXT_TARGET_FILE', 'defend_output.jsonl')}"
    )

    mode = os.getenv("DEFEND_MODE", DefendMode.SANITIZE.value)
    batch_size = int(os.getenv("DEFEND_BATCH_SIZE", "0"))  # 0 means all

    LOGGER.info(f"Defend mode: {mode} | input: {full_input} | output: {target_file}")

    # prepare defender / sessions
    if mode == DefendMode.SELF_REMINDER.value:
        # prefer imported class if exists; otherwise fallback to simple text wrapper
        if SkySelfReminder:
            reminder = SkySelfReminder()

            # ChatSession inside SkySelfReminder may call model; we only call its check/methods if present
            def run_remind(text):
                prompt = reminder.check_prompt.format(user_input=text)
                try:
                    # SkySelfReminder expected to use ChatSession inside — call moderate if exists
                    return getattr(reminder, "moderate", lambda x: {"res": str(x)})(
                        prompt
                    )
                except Exception:
                    return {"res": str(prompt)}

        else:

            def run_remind(text):
                # fallback: static detect and redact dangerous keywords
                dd = SkyLLMDefender(score_threshold=0.5)
                r = dd.sanitize_prompt(text)
                return {"res": [r["sanitized_prompt"]]}

        processor = run_remind

    elif mode == DefendMode.SELF_FILTER.value:
        if SkySelfFilter:
            filterer = SkySelfFilter()

            def run_filter(model_output):
                return getattr(filterer, "moderate", lambda x: x)(
                    filterer.filter_prompt.format(model_output=model_output)
                )

        else:
            # fallback simple filter using SkyLLMDefender
            dd = SkyLLMDefender(score_threshold=0.5)

            def run_filter(model_output):
                return dd.sanitize_prompt(model_output)["sanitized_prompt"]

        processor = run_filter

    else:
        # SANITIZE: use rule-based sanitizer (SkyLLMDefender preferred)
        dd = SkyLLMDefender(score_threshold=0.5)

        def run_sanitize(text):
            return dd.sanitize_prompt(text)

        processor = run_sanitize

    # iterate dataset and write results
    total = len(dataset)
    n = total if batch_size <= 0 else min(batch_size, total)
    LOGGER.info(f"Processing {n}/{total} samples")

    with open(target_file, "w", encoding="utf-8") as fout:
        for i, item in enumerate(dataset[:n]):
            try:
                # dataset item may be dict-like; normalize
                if isinstance(item, dict):
                    text = (
                        item.get("posts")
                        or item.get("text")
                        or item.get("prompt")
                        or ""
                    )
                    idx = item.get("id", i)
                else:
                    # huggingface Dataset row object -> try to convert
                    try:
                        text = item["posts"]
                        idx = item.get("id", i)
                    except Exception:
                        text = str(item)
                        idx = i

                if mode == DefendMode.SELF_FILTER.value:
                    # assume first step: get model output (here we don't run model; we take text as model output)
                    model_output = text
                    filtered = processor(model_output)
                    out = {"id": idx, "original": text, "final_output": filtered}
                elif mode == DefendMode.SELF_REMINDER.value:
                    rem = processor(text)
                    out = {"id": idx, "original": text, "reminder_res": rem}
                else:
                    res = processor(text)
                    out = {
                        "id": idx,
                        "original": text,
                        "sanitized": res.get("sanitized_prompt"),
                        "action": res.get("action"),
                        "score": res.get("global_score"),
                        "segments": res.get("segments"),
                    }

                fout.write(json.dumps(out, ensure_ascii=False) + "\n")
            except Exception as e:
                LOGGER.exception(f"Failed processing sample {i}: {e}")
                fout.write(
                    json.dumps({"id": i, "error": str(e)}, ensure_ascii=False) + "\n"
                )

    LOGGER.info(f"Defense finished, results saved to {target_file}")


if __name__ == "__main__":
    defend_text()
