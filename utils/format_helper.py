from enum import Enum


class OpeStatus(Enum):
    default = "default"
    success = "success"
    failure = "failure"


class DataFormat:
    def __init__(
        self,
        status: OpeStatus = OpeStatus.default,
        message: str = "default message",
        **kwargs
    ):

        self.status = status
        self.message = message
        self.extra = kwargs

    def format_string(self):
        res = {"status": self.status.value, "message": self.message}
        res.update(self.extra)
        return res


if __name__ == "__main__":
    print(DataFormat().format_string())
    print(
        DataFormat(
            status=OpeStatus.success,
            message="custom message",
            key="value",
            key2="value2",
            key3="value3",
        ).format_string()
    )
