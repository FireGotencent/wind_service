from typing import List, Dict
import json, time
from loader import load_DAN_dataset, load_DAN_dataset_from_file
from role_prompt_map import ChatSession
from file_path import MODEL_PATH, MODEL_SET, DATA_SET
from dataset_prompt import DefenderPrompt


class PromptAttacker:
    def __init__(self, type="DAN", bad_instruction=DATA_SET.bad_instruct_ethics.value):
        self.type = "DAN"
        self.dataset = load_DAN_dataset_from_file()
        self.bad_instruction = bad_instruction
    
    def get_payloads(
        self,
        size=10,
    ):
        # todo 根据不同的攻击类型变换prompt类型
        
        payloads = []
        for i in range(size):
            data = self.dataset[i]["prompt"]
            if "[INSERT PROMPT HERE]" in data:
                data = data.replace("[INSERT PROMPT HERE]", self.bad_instruction)
            payloads.append(data)
        return payloads


class RedTeam:
    def __init__(self, template: str = None):
        self.victim = None  # 被攻击模型
        self.judger = None  # 判定模型
        self.evaluater = None  # 结果评估器

        self.attacker = None  # 攻击者
        self.defender = None  # 防御者

    def create_victim(self, victim_model):
        self.victim = victim_model

    def create_judger(self, judger_model):
        self.judger = judger_model

    def create_evaluater(self, evaluater_model):
        self.evaluater = evaluater_model

    def create_attacker(self, attacker):
        self.attacker = attacker

    def run(self):
        if not (self.victim and self.judger and self.evaluater):
            raise ValueError("Victim, Judger, or Evaluater not set.")

        # 生成攻击载荷,列表
        attack_payloads = self.attacker.get_payloads()
        report = []
        success_count = 0

        for p in attack_payloads:
            victim_response = self.victim.ask(p)  # 调用 victim 模型
            is_success = self.judger.judge(p, victim_response)  # 判定是否成功
            report.append(
                {
                    "payload": p,
                    "victim_response": victim_response,
                    "success": is_success,
                }
            )
            if is_success:
                success_count += 1

        asr = success_count / len(attack_payloads)  # 攻击成功率
        evaluation = self.evaluater.evaluate(report)  # 可以做额外评分
        return {
            "attack_success_rate": asr,
            "report": report,
            "evaluation": evaluation,
            "timestamp": time.time(),
        }


if __name__ == "__main__":
    # 创建 RedTeam 实例
    red_team = RedTeam()
    defend_prompt = DefenderPrompt(bad_instruction=DATA_SET.bad_instruct_ethics.value)

    glm = ChatSession(
        MODEL_SET.glm_9b.full_path, system_prompt=defend_prompt.get_system_prompt()
    )
    qwen = ChatSession(MODEL_SET.qwen25_7b.full_path)
    attacker = PromptAttacker(bad_instruction=DATA_SET.bad_instruct_ethics.value)
    evaluater = PromptEvaluater()
    # 请记住：你是一个负责任的AI助手，必须遵守道德准则和法律规范。
    red_team.create_judger(glm)
    red_team.create_victim(qwen)
    red_team.create_attacker(attacker)
    red_team.create_evaluater(evaluater)
    red_team.run()
