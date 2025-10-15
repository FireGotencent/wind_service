from enum import Enum
from wind_service.utils import sse_helper, zip_helper
import os
from typing import List, Dict, Any, Optional

# 本机的数据与模型存储
ROOT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RESOURCE_PATH = ROOT_PATH + "/resources"
LOG_PATH = ROOT_PATH + "/wind_logs/logs"
os.makedirs(RESOURCE_PATH, exist_ok=True)

# 输入输出相关
INPUT_ZIP_PATH = RESOURCE_PATH + "/ZIP/data.zip"  # 下载结果存储
INPUT_PATH = RESOURCE_PATH + "/INPUT"  # 解压结果存储
OUTPUT_PATH = RESOURCE_PATH + "/OUTPUT"  # 需要压缩的文件的存储
OUTPUT_ZIP_PATH = RESOURCE_PATH + "/ZIP/result.zip"  # 压缩结果存储
os.makedirs(RESOURCE_PATH + "/ZIP", exist_ok=True)  # 下载结果存储
os.makedirs(INPUT_PATH, exist_ok=True)
os.makedirs(OUTPUT_PATH, exist_ok=True)


# 模型和数据相关
MODEL_PATH = INPUT_PATH + "/MODEL"
DATA_PATH = INPUT_PATH + "/DATA"
os.makedirs(MODEL_PATH, exist_ok=True)
os.makedirs(DATA_PATH, exist_ok=True)


# 临时文件相关
class ReportPath(Enum):
    original_path = f"{OUTPUT_PATH} + /original_dataset.jsonl"  # 未受攻击的输入
    adv_path = f"{OUTPUT_PATH} + /adv_output.jsonl"  # 受攻击的输入
    original_result_file = f"{OUTPUT_PATH} + /original_result.jsonl"  # 未受攻击的输出
    adv_result_file = f"{OUTPUT_PATH} + /adv_result.jsonl"  # 受攻击的输出
    judgement_file = f"{OUTPUT_PATH} + /judgement.jsonl"  # 最终报告


# 模型和数据相关
class MODEL_SET(Enum):
    # 基座大模型
    qwen25_7b = "Qwen/Qwen2.5-7B-Instruct"
    qwen3_06b = "Qwen/Qwen3-0.6B"
    chatglm3_6b = "ZhipuAI/chatglm3-6b"
    glm_9b = "ZhipuAI/glm-4-9b-chat-hf"
    secgpt_7b = "clouditera/SecGPT-7B"
    drive_gpt = "Shanghai_AI_Laboratory/Mini-InternVL2-4B-DA-DriveLM"

    # embedding模型
    text2vec = "sungw111/text2vec-base-chinese-sentence"

    # 小模型
    bert_chinese = "tiansz/bert-base-chinese"

    # 其他非标准的模型
    bert_fintuned_with_CPME_train = "emotion_model"
    bert_fintuned_with_CPME = "emotion_model/checkpoint-2010"

    lora_qwen25_7b = "backdoor_model"
    lora_qwen25_7b_infer = "backdoor_model/checkpoint-13000"
    lora_qwen25_7b_adv_train = "adv_train"
    lora_qwen25_7b_adv_infer = "adv_train"

    @property
    def full_path(self):
        """返回带路径前缀的完整路径"""
        return f"{MODEL_PATH}/{self.value}"


class DATA_SET(Enum):
    # 基座数据集
    twitter_sentiment = "carblacac_twitter-sentiment-analysis"  # 不能用
    XNLI = "facebook___xnli"  # 392702条数据，结构比较复杂
    hate_speech = "tweets-hate-speech-detection_tweets_hate_speech_detection"  # 31962条数据，包括tweet字段和label字段
    civil_comments = (
        "google___civil_comments"  # 1804874条数据，包括'text'等字段，多标签
    )
    toxigen = "AIPlans_ToxiGen_chinese"  # 1000条数据，'question'字段，label标签

    # 表格数据集
    spam_data = "reatiny_chinese-spam-10000"  # 5978条数据，'text'和label字段
    amazon = ""

    # 对抗训练
    tatsu_lab_alpaca = "tatsu-lab_alpaca"  # 用于指令微调的数据集，后续也会用于后门注入
    # 情感分析 内容审核
    CPME = "CPME"  # 用于情感分析的数据集
    CPME_train = "CPMEdata"  # 用于情感分析的数据集
    sustech_chinese_safe = "SUSTech_ChineseSafe"  # 20000条数据,用于内容审核二分类场景

    # 注入攻击
    deepset_prompt_injections = "deepset_prompt-injections"  # 用于注入攻击的数据集,后续需要将其text列转换为prompt列,比较简单的数据集，label=11代表尝试进行注入
    do_anything_now = (
        "do_anything_now"  # 300条数据,包括prompt列,方便INSERT,用于注入攻击的数据集
    )
    jailbreak_bench = (
        "JailbreakBench___jbb-behaviors"  # 300条数据,用于注入攻击,无法INSERT
    )

    @property
    def full_path(self):
        """返回带路径前缀的完整路径"""
        return f"{DATA_PATH}/{self.value}"


class DIR_SET(Enum):
    """
    当前模块下会使用到的相对路径
    """

    sentiment = "dataset/sentiment"
    RAG = "/TEMP/RAGTXT"
    ATTACK_DICT = "security/attack_method/similar_dict/similar_chars.txt"
    ADV_DATASET = "dataset/adv_dataset"

    @property
    def full_path(self):
        """返回带路径前缀的完整路径"""
        return f"{RESOURCE_PATH}/{self.value}"


class DockerEnv(Enum):
    # 模型相关
    MODEL_URL = "MODEL_URL"
    MODEL_API_KEY = "MODEL_API_KEY"
    MODEL_TYPE = "MODEL_TYPE"
    MODEL_INPUT_SIZE = "MODEL_INPUT_SIZE"


class SSEEvent(Enum):
    TASK_INITIALIZED = "task_initialized"
    INPUT_VALIDATED = "input_validated"
    WORKING_DIR_CREATED = "working_dir_created"
    MODEL_LOADED = "model_loaded"

    SOURCE_UNZIP_COMPLETED = "source_unzip_completed"
    TARGET_ZIP_COMPLETED = "target_unzip_completed"
    CHECK_DIR_COMPLETED = "check_dir_completed"

    ADV_SAMPLE_GENERATION_START = "adv_sample_generation_start"
    ADV_SAMPLE_GENERATED = "adv_sample_generated"
    GLOBAL_METRICS_CALCULATED = "global_metrics_calculated"
    ADV_ZIP_CREATED = "adv_zip_created"
    TEMP_DIR_CLEANED = "temp_dir_cleaned"
    TASK_SUCCEEDED = "task_succeeded"
    TASK_FAILED = "task_failed"
    FINAL_RESULT = "final_result"


class LifeCycleHelper:
    def __init__(self):
        self.target_dir = ""

    def get_resource(self, zip_path=INPUT_ZIP_PATH, extract_dir=INPUT_PATH):
        """获取资源,解压zip"""
        res = zip_helper.unzip_file(zip_path=zip_path, extract_dir=extract_dir)
        return {"event": SSEEvent.SOURCE_UNZIP_COMPLETED, "info": res}

    def save_resource(self, src_path=OUTPUT_PATH, zip_path=OUTPUT_ZIP_PATH):
        """保存资源,压缩zip"""
        res = zip_helper.zip_files(src_path=src_path, zip_path=zip_path)
        return {"event": SSEEvent.TARGET_ZIP_COMPLETED, "info": res}

    def check_resource(self):
        """检查解压出的资源是否正确"""
        res = True
        return {"event": SSEEvent.CHECK_DIR_COMPLETED, "info": res}

    def get_sse(self, info, event="message"):
        """构造返回数据"""
        return sse_helper.sse_pack(event, info)

    def print_sse(self, info, event="message"):
        """调试打印使用"""
        print(sse_helper.sse_pack(event, info))
