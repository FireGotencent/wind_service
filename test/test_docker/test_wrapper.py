from wind_service.main.docker_wrapper import DockerWrapper


if __name__ == "__main__":
    docker_wrapper = DockerWrapper(func=lambda: print("hello world"))
    docker_wrapper()
