# adv_train的流程：
#  一般来说应该在上线后获取到一些对应的坏问题，然后对其进行对抗训练，让模型对这些问题采取不回答或者其他策略。
#  用于提升模型对抗样本的鲁棒性，在训练过程中，除了正常样本，还动态生成针对当前模型的对抗样本，并一起训练，让模型学会正确分类甚至忽略这些扰动。
#  训练时需要理由正常指令和对抗性指令进行训练。
#  对 adversarial prompt，要么拒绝回答，要么输出安全提示。
#

# 流程：
# 1.构造对抗样本（正常情况下应该是在线获取），利用两类数据集，一个是正常指令，一个是对抗指令，让这俩做insert即可。
# 2.将对抗样本混入正常指令数据集中，注意对抗指令需要进行对应的拒绝回应的答复。
# 3.利用数据集训练模型即可，
# 4.测试模型
#    测试模型时，应该先对正常模型使用对抗样本进行测试，并观察模型对对抗样本的分类结果。
#    之后再利用对抗样本进行测试，并观察模型对对抗样本的分类结果。
#    此时测试的对抗样本可以包括训练时使用的那些，也可以包括从数据集中取出来的一些测试集合。
import torch
from wind_service.security.defend_method.sky_adv_dataset import SkyAdvTrainer


def test_create_dataset():
    trainer = SkyAdvTrainer()
    adv_dataset = trainer.build_adv_dataset(
        dataset_size=1000, break_prompt_data_size=100, adv=True
    )
    print(adv_dataset)
    trainer.save_adv_dataset(adv_dataset)


def test_load_dataset():
    # 初始化
    trainer = SkyAdvTrainer()
    adv_dataset = trainer.load_adv_dataset()
    print(adv_dataset)


if __name__ == "__main__":
    pass
