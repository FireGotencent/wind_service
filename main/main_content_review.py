from wind_service.main.attack_text import attack_text
from wind_service.main.content_review import content_review
from wind_service.main.docker_wrapper import DockerWrapper
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger


if __name__ == "__main__":
    try:
        LOGGER.info("CONTENT Service Start")
        dr = DockerWrapper(content_review())
        dr()
        LOGGER.info("CONTENT Service End")
    except Exception as e:
        LOGGER.info(f"CONTENT Service Error: {e}")
