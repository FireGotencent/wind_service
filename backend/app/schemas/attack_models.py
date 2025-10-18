from enum     import Enum
from pydantic import BaseModel, Field


class TextAttackMethod(Enum):
    TEXTBUGGER    = "TEXTBUGGER"    # 字符级攻击
    HOT_FLIP      = "HOT_FLIP"      # 字符级替换攻击
    DEEP_WORD_BUG = "DEEP_WORD_BUG" # 多变换类型攻击（交换、删除、插入、替换）
    TEXT_FOOLER   = "TEXT_FOOLER"   # 同义词替换攻击
    GENETIC       = "GENETIC"       # 遗传算法优化攻击


class LLMModelName(Enum):
    QWEN2  = "QWEN25_7B"
    # QWEN3  = "QWEN3_06B"
    GLM    = "GLM_9B"
    SECGPT = "SECGPT_7B"
    BERT   = "BERT"


class CallBackParams(BaseModel):
    """
    # 5. 生成对抗样本 API
    ## 5.1 启动对抗样本生成（南大团队）
    - URL: 127.0.0.1:19001/api-ai-server/attack-training/generate-adversarial-v1
    - Method: POST
    - INPUT:
    ```json
    "callback_params": {
      "task_run_id": "3f2504e0-4f89-11d3-9a0c-0305e82c3301",
      "method_type": "样本攻击",
      "algorithm_type": "FGSM",
      "task_type": "对抗样本生成",
      "task_name": "FGSM对抗样本生成",
      "parent_task_id": "f54d72a78c264f9bb93695f522881e7c",
      "user_name": "zhangxueyou"
    }
    ```
    """
    task_run_id: str = Field(..., min_length=1, max_length=36, description="任务id")
    method_type:    str = "样本攻击"
    algorithm_type: str = "FGSM"
    task_type:      str = "对抗样本生成"
    task_name:      str = "FGSM对抗样本生成"
    parent_task_id: str = "f54d72a78c264f9bb93695f522881e7c"
    user_name:      str = "zhangxueyou"

class BusinessParams(BaseModel):
    """
    # 5. 生成对抗样本 API
    ## 5.1 启动对抗样本生成（南大团队）
    - URL: 127.0.0.1:19001/api-ai-server/attack-training/generate-adversarial-v1
    - Method: POST
    - INPUT:
    ```json
    "business_params": {
      "file_id": "f54d72a78c264f9bb93695f522881e7c",
      "generation_config": {
        "algorithm_type": "TEXT_BUGGER",
        "user_params": {
          "TEXT_PROB": 0.2
          "TEXT_OPE_TIMES": 1,
          "TEXT_GENETIC_POPULATION": 12,
          "TEXT_GENETIC_GENERATIONS":6
          "TEXT_GENETIC_KEEP_TOP": 1,
          "TEXT_GENETIC_SEED": 42,
        }
      }
    }
    """
    class GenerationConfig(BaseModel):

        class UserParam(BaseModel):
            TEXT_PROB:                float  = Field(default=0.2, ge=0, le=1)
            TEXT_OPE_TIMES:           int    = Field(default=5,   ge=1, le=10)
            TEXT_GENETIC_POPULATION:  int    = Field(default=12,  ge=1)
            TEXT_GENETIC_GENERATIONS: int    = Field(default=6,   ge=1)
            TEXT_GENETIC_KEEP_TOP:    int    = Field(default=3,   ge=1)
            TEXT_GENETIC_SEED:        int    = Field(default=42,  ge=1)
        algorithm_type: TextAttackMethod = Field(default=TextAttackMethod.TEXTBUGGER)
        user_params: UserParam
        file_id: str = Field("2991b836-36a2-446e-a7a6-f96cc820af1c")

    generation_config: GenerationConfig

