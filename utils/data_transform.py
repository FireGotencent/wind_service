import json
from datasets import Dataset


def to_jsonl(dataset: Dataset, path=str, file_name: str = "dataset.jsonl"):
    with open(path, "w") as f:
        for item in dataset:
            json.dump(item, f)
            f.write("\n")


def load_jsonl(path=str, file_name: str = "dataset.jsonl"):
    res = []
    with open(path, "r") as f:
        for line in f:
            res.append(json.loads(line))
    return Dataset.from_list(res)


