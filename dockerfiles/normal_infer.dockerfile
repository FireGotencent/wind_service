
# 打包指令: docker build -t wind-service-normal-infer:latest -f wind_service/dockerfiles/normal_infer.dockerfile .

FROM wind-service-base:latest  

LABEL maintainer="Skyrim <hitskyrim@qq.com>"

WORKDIR /project  

CMD ["python", "-m", "wind_service.main.normal_infer"]