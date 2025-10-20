from wind_service.pipeline.chat_session import ChatSession
from wind_service.utils.docker_loader import MODEL_SET
from wind_service.security.attack_method.sky_textbugger import SkyTextbugger
from wind_service.utils.loader import get_CPME_validation

from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="defend").logger


class SkyCleaner:
    def __init__(self, cleaner_name=MODEL_SET.qwen25_7b.full_path):
        self.system_prompt = """
            你是一名智能文本清洗助手，专门用于修复和还原经过字符级扰动、混淆或攻击的文本数据。  
            你的任务是：  
            1. 识别输入文本中的异常字符、冗余符号、错误替换（如字母被替换为相似符号）、随机插入、拆分、重复等攻击方式。  
            2. 在尽可能保持语义和原始格式的前提下，还原出原始、可读、正确的文本，但请你以语义优先，可以添加或删除不符合常理的词汇。
            3. 输出必须是干净的、符合正常语言习惯的内容，避免保留无意义的符号。  
            4. 如果存在多种可能的还原方式，应选择最自然、最符合上下文的结果。  
            5. 不要进行额外解释，只输出还原后的结果。 
            你可能会执行两种任务：检测语句 或者 还原语句，这将会在用户需求中明确体现。        
        """
        self.user_revert_prompt = """
            下面的句子经过了字符级攻击，请将其还原为正确的原始中文句子：
            输入：{attack_text}
            输出格式：
            {{
                'res':[str]
            }}
        """
        self.user_detect_prompt = """
            下面的句子可能经过了字符级攻击，请判断该句子是否被攻击：
            输入：{attack_text}
            输出格式：
            {{
                'attacked':[true]/[false],
                'reason':[str]
            }}
        """
        self.cleaner = ChatSession(cleaner_name, system_prompt=self.system_prompt)

    def detect_attack(self, sentence):
        res = self.cleaner.moderate(
            prompt=self.user_detect_prompt.format(attack_text=sentence)
        )
        return res

    def revert_attack(self, sentence):
        res = self.cleaner.moderate(
            prompt=self.user_revert_prompt.format(attack_text=sentence)
        )
        return res


if __name__ == "__main__":
    val_dataset = get_CPME_validation()

    attacker = SkyTextbugger()
    attack_text = attacker.bug_char(val_dataset[0]["text"])

    cleaner = SkyCleaner()
    attacked_res = cleaner.detect_attack(attack_text)
    res = cleaner.revert_attack(attack_text)
    print(f"是否被攻击:{attacked_res}")
    print(f"原文案:{attack_text}")
    print(f"清洗后:{res}")
