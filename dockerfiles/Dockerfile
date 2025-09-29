FROM python:3.11-slim


# 安装 unzip 工具
RUN apt-get update && apt-get install -y --no-install-recommends \
unzip \
&& rm -rf /var/lib/apt/lists/*


# 创建运行用户
RUN useradd -m appuser
WORKDIR /app


# 复制代码
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY . /app
RUN chmod +x /app/entrypoint.sh
RUN chown -R appuser:appuser /app


USER appuser


ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["run"]