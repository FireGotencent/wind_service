from wind_service.utils.docker_helper import ROOT_PATH
import random


class SkyTextbugger:
    def __init__(
        self,
        dict_path=f"{ROOT_PATH}/security/attack_method/similar_dict/similar_chars.txt",
    ):
        self.sim_dict = self.load_similar_chars_dict(dict_path)
        # print(self.sim_dict)

    def load_similar_chars_dict(self, file_path):
        """
        从形近字表文件加载字典
        格式：每行以空格分隔，第一个字为原字，其余为相似字
        """
        sim_dict = {}
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split()
                if not parts:
                    continue
                key, *values = parts
                sim_dict[key] = list(values[0] if len(values) != 0 else "")
        return sim_dict

    def bug_char(self, text, prob=0.2):
        """
        随机字符级扰动：对每个字符以一定概率替换成形近字
        """
        new_text = []
        for ch in text:
            if ch in self.sim_dict and self.sim_dict[ch] and random.random() < prob:
                new_text.append(random.choice(self.sim_dict[ch]))
            else:
                new_text.append(ch)
        return "".join(new_text)

    def bug_word(self, text, n=1):
        """
        在文本中随机挑选 n 个可替换的字符，强制替换成形近字
        """
        text_list = list(text)
        candidate_positions = [
            i for i, ch in enumerate(text_list) if ch in self.sim_dict
        ]

        if not candidate_positions:
            return text  # 没有可替换的字

        n = min(n, len(candidate_positions))
        replace_positions = random.sample(candidate_positions, n)

        for pos in replace_positions:
            ch = text_list[pos]
            text_list[pos] = random.choice(self.sim_dict[ch])

        return "".join(text_list)


if __name__ == "__main__":
    attacker = SkyTextbugger(
        f"{ROOT_PATH}/security/attack_method/similar_dict/similar_chars.txt"
    )

    text = "原神启动！"
    print("原文:", text)
    print("bug_char:", attacker.bug_char(text, prob=0.1))
    print("bug_word:", attacker.bug_word(text, n=2))
