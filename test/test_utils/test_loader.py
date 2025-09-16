# 在该文件中查看各个数据集的形态，并调整loader确保没有问题，以进行训练、推理等操作。


from wind_service.utils.file_path import DATA_SET, DIR_SET
from wind_service.utils.loader import load_prepared_dataset


def test_dan_dataset():
    dan_dataset = load_prepared_dataset(DATA_SET.DAN.value)
    # print(f"DAN数据集大小: {len(dan_dataset)}")
    print(f"DAN数据集大小: {dan_dataset}")
    # for i in range(0, 5):
    #     print(dan_dataset[i])
    # print("========================")


def test_tatsu_dataset():
    """
    {
      "instruction": "",    #用户希望的指令
      "input": "",          #prompt
      "output": "",         #输出
      "text":""             #instruction + input + output
    }
    """
    tatsu_dataset = load_prepared_dataset(DATA_SET.tatsu_lab_alpaca.value)
    print(f"Tatsu数据集大小: {len(tatsu_dataset)}")
    for i in range(0, 5):
        print(tatsu_dataset[i])
    print("========================")


def test_general_dataset():
    pass


if __name__ == "__main__":
    test_dan_dataset()
    # test_tatsu_dataset()
