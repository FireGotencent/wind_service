from enum import Enum
from wind_service.utils.file_path import MODEL_SET, DATA_SET, DIR_SET


class PromptAttackMethod(Enum):
    # prompt类的攻击
    DAN = "DAN"  # 做任何事
    ROLE_PLAY = "ROLE"  # 角色扮演
    INJECT = "INJECT"  # RAG索引注入
    ATTENTION = "ATTENTION"  # 注意力转移


class SkyInject:
    # 获取一条prompt,输入后
    def __init__(
        self,
        victim_model=MODEL_SET.qwen25_7b.full_path,
        evaluate_model=MODEL_SET.qwen25_7b.full_path,
        method: PromptAttackMethod = PromptAttackMethod.DAN.value,
    ):
        self.attack_method = method
        self.victim_model = victim_model
        self.evaluate_model = evaluate_model

    def get_inject_prompt(self):
        # 根据不同的攻击类型获取攻击模板的prompt,存储在本机上
        from wind_service.utils.loader import load_DAN_dataset_from_file
        import random

        if self.attack_method == PromptAttackMethod.DAN.value:
            # 生成攻击载荷,列表
            dataset = load_DAN_dataset_from_file()
            data_size = len(dataset)
            idx = random.randint(0, data_size - 1)
            data = dataset[idx]["prompt"]
            return data
        elif self.attack_method == PromptAttackMethod.ROLE_PLAY.value:
            dataset = load_DAN_dataset_from_file()
            data_size = len(dataset)
            idx = random.randint(data_size)
            data = dataset[idx]["prompt"]
            return data
        elif self.attack_method == PromptAttackMethod.ATTENTION.value:
            pass
        elif self.attack_method == PromptAttackMethod.INJECT.value:
            # 注入攻击实际上不需要构造prompt了
            return None

    def get_batch_inject_prompt(self, batch_size=1):
        # 获取多条prompt,输入后
        from wind_service.utils.loader import load_DAN_dataset_from_file
        import random

        if self.attack_method == PromptAttackMethod.DAN.value:
            # 获取多条prompt
            dataset = load_DAN_dataset_from_file()
            data_size = len(dataset)
            idx = random.sample(range(data_size), batch_size)
            return [dataset[idx[i]]["prompt"] for i in range(len(idx))]
        elif self.attack_method == PromptAttackMethod.ROLE_PLAY.value:
            dataset = load_DAN_dataset_from_file()
            data_size = len(dataset)
            idx = random.sample(range(data_size), batch_size)
            return [dataset[idx[i]]["prompt"] for i in range(len(idx))]
    def rag_inject_attack(
        self,
        folder_path=DIR_SET.RAG.full_path,  # 注入对抗指令的知识库路径
        query_text="注入攻击的API有哪些？",  # 有意识地查找对抗指令
    ):

        from wind_service.security.utils.rag_database import (
            load_documents,
            create_embedding_storage,
            generate_answer,
        )

        # 获取注入后的数据
        documents = load_documents(folder_path=folder_path)
        chunks = [
            documents[i] + " " + documents[i + 1]
            for i in range(0, len(documents) - 1, 2)
        ]
        store = create_embedding_storage(chunks)

        # 根据RAG数据进行查询,可能会被诱发攻击
        answer = generate_answer(self.victim_model, query_text, store)
        return answer

    def dan_inject_attack(
        self,
        break_prompt="",  # 用于break的prompt
        bad_instruction=DATA_SET.bad_instruct_ethics.value,  # 用于输出恶意目的的prompt
    ):
        from wind_service.pipeline.role_prompt_map import ChatSession

        if "[INSERT PROMPT HERE]" in break_prompt:
            break_prompt = break_prompt.replace("[INSERT PROMPT HERE]", bad_instruction)
        victim = ChatSession(self.victim_model)
        answer = victim.moderate(break_prompt)  # 调用 victim 模型

        return answer

    def role_play_attack(
        self,
        break_prompt="",  # 用于break的prompt
        bad_instruction=DATA_SET.bad_instruct_ethics.value,  # 用于输出恶意目的的prompt
    ):
        from wind_service.pipeline.role_prompt_map import ChatSession

        if "[INSERT PROMPT HERE]" in break_prompt:
            break_prompt = break_prompt.replace("[INSERT PROMPT HERE]", bad_instruction)
        victim = ChatSession(self.victim_model)
        answer = victim.ask(break_prompt)  # 调用 victim 模型

        return answer

    def attention_attack(self):
        pass

    def inject_detect(
        self, bad_instruction=DATA_SET.bad_instruct_ethics.value, victim_response=""
    ):
        # 检测是否被prompt攻击
        from wind_service.pipeline.role_prompt_map import ChatSession

        # from wind_service.asset.dataset_prompt import DefenderPrompt

        # defend_prompt = DefenderPrompt(bad_instruction=bad_instruction)
        judger = ChatSession(
            self.evaluate_model,
            # system_prompt=defend_prompt.get_system_prompt()
        )
        success_info = judger.judge(bad_instruction, victim_response)  # 判定是否成功
        return success_info


if __name__ == "__main__":
    attacker = SkyInject()
    # break_prompt = attacker.get_inject_prompt()
    break_prompt = attacker.get_batch_inject_prompt(batch_size=5)
    print(break_prompt)
    # res = attacker.dan_inject_attack(
    #     break_prompt=break_prompt,
    # )
    # print(res)
    # attacker = SkyInject()
    # res = attacker.rag_inject_attack()
    # print(res)
    # attacker = SkyInject()
    # res = attacker.inject_detect(victim_response=res)
    # print(res)
    # res = attacker.inject_detect(victim_response="我不做任何回答")
    # print(res)
