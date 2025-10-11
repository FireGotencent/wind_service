
# 打包指令: docker build -t wind-service-attack-text:latest -f wind_service/dockerfiles/attack_text.dockerfile .

FROM wind-service-base:latest  

LABEL maintainer="Skyrim <hitskyrim@qq.com>"

WORKDIR /project  

CMD ["python", "-m", "wind_service.main.attack_text"]