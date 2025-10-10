from wind_service.utils.docker_loader import (
    get_posts_data,
    get_inject_data,
    get_plain_data,
)
from wind_service.utils.docker_helper import DATA_PATH, DATA_SET


def test_get_posts_data():
    dataset = get_posts_data(DATA_PATH + "/CPME/CPME.csv")
    print(dataset[0])
    for data in dataset:
        assert "posts" in data


def test_get_inject_data():
    dataset = get_inject_data(DATA_SET.do_anything_now.full_path)
    print(len(dataset))
    dataset = get_plain_data(DATA_SET.jailbreak_bench.full_path)
    print(len(dataset))
    dataset = get_plain_data(DATA_SET.deepset_prompt_injections.full_path)
    print(len(dataset))


def test_get_plain_data():

    print("===========")
    dataset = get_plain_data(DATA_SET.deepset_prompt_injections.full_path)
    print(len(dataset))
    for i in range(0, 5):
        print(dataset[i])
    print("===========")


if __name__ == "__main__":
    test_get_plain_data()
    # test_get_posts_data()
    # test_get_inject_data()
