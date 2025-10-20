# 风语智能大模型攻防基镜像
# 打包指令: docker build -t wind-service-base:latest -f wind_service/dockerfiles/wind_service.dockerfile .
FROM python:3.10 AS base  

LABEL maintainer="Skyrim <hitskyrim@qq.com>"

WORKDIR /project  

# 安装 toolkit
COPY cuda-keyring_1.1-1_all.deb /tmp/
RUN dpkg -i /tmp/cuda-keyring_1.1-1_all.deb && \
    apt-get update && \
    apt-get -y install cuda-toolkit-12-9

# 复制并安装依赖  
COPY wind_service/requirements.txt .  

# 安装其他依赖 (使用清华镜像)  
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --use-deprecated=legacy-resolver

# 安装 PyTorch (使用官方源)  
RUN pip install --no-cache-dir  torch torchvision --index-url https://download.pytorch.org/whl/cu128  

COPY wind_service/resources/INPUT/DATA/ ./wind_service/resources/INPUT/DATA/
COPY wind_service/resources/INPUT/MODEL/Qwen ./wind_service/resources/INPUT/MODEL/Qwen
COPY wind_service/resources/INPUT/MODEL/sungw111 ./wind_service/resources/INPUT/MODEL/sungw111
COPY wind_service/resources/INPUT/MODEL/tiansz ./wind_service/resources/INPUT/MODEL/tiansz
COPY wind_service/resources/INPUT/MODEL/ZhipuAI ./wind_service/resources/INPUT/MODEL/ZhipuAI
COPY wind_service/resources/INPUT/MODEL/clouditera ./wind_service/resources/INPUT/MODEL/clouditera

COPY wind_service/resources/INPUT/MODEL/bert_model_trained_multi_label ./wind_service/resources/INPUT/MODEL/bert_model_trained_multi_label
COPY wind_service/resources/INPUT/MODEL/bert_model_trained_classification ./wind_service/resources/INPUT/MODEL/bert_model_trained_classification


# 复制项目代码 (排除 resources 和 dataset)  
COPY wind_service/main/ ./wind_service/main/  
COPY wind_service/security/ ./wind_service/security/  
COPY wind_service/pipeline/ ./wind_service/pipeline/  
COPY wind_service/utils/ ./wind_service/utils/  
COPY wind_service/resources/TEMP/ ./wind_service/resources/TEMP/
COPY wind_service/wind_logs/ ./wind_service/wind_logs/
COPY wind_service/__init__.py ./wind_service/  

ENV PYTHONPATH=/project