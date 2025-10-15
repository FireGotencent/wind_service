
# 打包指令: docker build -t wind-service-content-review:latest -f wind_service/dockerfiles/content_review.dockerfile .

FROM wind-service-base:latest  

LABEL maintainer="Skyrim <hitskyrim@qq.com>"

WORKDIR /project  

CMD ["python", "-m", "wind_service.main.content_review"]