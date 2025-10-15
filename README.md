## 打包流程 

### 打包backend镜像

构建backend镜像

* ```cd backend```

* ```docker build -t wind-service-backend:latest . --ulimit nofile=65536:65536```

导出backend镜像

* ```docker save -o wind-service-backend_latest.tar wind-service-backend:latest```

### 导出镜像

* 备份并清空./data文件夹

* ```python export_docker_images.py```

导出的镜像位于./data目录下

### 导出数据库

* ```pg_dump -U postgres -h localhost -p 93 -d app -F p -f ./data/init.sql```

导出的sql文件为./data/init.sql


## 部署流程

* 确保与docker-compose.yml同级的./data目录下包含以下文件：
    ./minio_data     minio数据
    ./init.sql       sql导入数据
    ./xxxx_xxxx.tar  镜像数据

* 运行```docker-compose up```

* 运行成功后新建一个终端运行```python import_docker_images.py```