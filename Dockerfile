FROM python:3.11
WORKDIR /project
# 先复制 requirements.txt（避免每次都重装所有依赖）
COPY requirements.txt /project/

# 安装依赖
RUN python -m pip install --no-cache-dir -r /project/requirements.txt
COPY . /project/wind_service
CMD ["python", "main.py"]
