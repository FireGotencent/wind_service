FROM python:3.10 

WORKDIR /project  

# 复制依赖文件并安装  
COPY /wind_service/requirements.txt .  
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple  

# 复制项目代码(会自动排除 .dockerignore 中的文件)  
COPY . /project/wind_service  

# 设置环境变量  
ENV PYTHONPATH=/project  

# 运行 content_review.py  
CMD ["python", "-m", "wind_service.main.content_review"]