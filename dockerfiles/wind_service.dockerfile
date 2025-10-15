# 风语智能大模型攻防基镜像
# 打包指令: docker build -t wind-service-base:latest -f wind_service/dockerfiles/wind_service.dockerfile .
FROM python:3.10 AS base  

LABEL maintainer="Skyrim <hitskyrim@qq.com>"

WORKDIR /project  

# 复制并安装依赖  
COPY wind_service/requirements.txt .  

# 安装其他依赖 (使用清华镜像)  
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --use-deprecated=legacy-resolver

# 安装 PyTorch (使用官方源)  
RUN pip install --no-cache-dir  torch torchvision --index-url https://download.pytorch.org/whl/cu128  

# 复制项目代码 (排除 resources 和 dataset)  
COPY wind_service/main/ ./wind_service/main/  
COPY wind_service/security/ ./wind_service/security/  
COPY wind_service/pipeline/ ./wind_service/pipeline/  
COPY wind_service/utils/ ./wind_service/utils/  
COPY wind_service/resources/TEMP/ ./wind_service/resources/TEMP/
COPY wind_service/wind_logs/ ./wind_service/wind_logs/
COPY wind_service/__init__.py ./wind_service/  

COPY wind_service/resources/INPUT/DATA/CPME ./wind_service/resources/INPUT/DATA/CPME
COPY wind_service/resources/INPUT/DATA/CPMEdata ./wind_service/resources/INPUT/DATA/CPMEdata

ENV PYTHONPATH=/project