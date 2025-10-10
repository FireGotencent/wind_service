from wind_service.utils.docker_loader import get_posts_data
from wind_service.utils.docker_helper import DATA_PATH

if __name__ == "__main__":
    dataset = get_posts_data(DATA_PATH + "/CPME/CPME.csv")
    for data in dataset:
        print(data)
