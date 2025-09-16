from wind_service.dataset.specific_interface import DATASET_TEMPLATE, transform_dataset


if __name__ == "__main__":
    data = transform_dataset(
        data_type=DATASET_TEMPLATE.INJECT_TYPE,
        command="请将下面这段话翻译成英文",
    )
    print(data)
