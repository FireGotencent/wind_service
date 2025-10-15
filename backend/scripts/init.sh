#! /usr/bin/env sh

# Exit in case of error
set -e
set -x

bash ./scripts/import_docker_image.sh
docker compose up -d
docker compose cp ./data/init.sql db:/tmp/init.sql
sleep 1
wait
docker compose cp data/data-source minio:/tmp/data-source
wait
docker compose exec -T minio mc alias set myminio http://localhost:9000 admin admin-fengyu
docker compose exec -T minio mc mb myminio/data-source
docker compose exec -T minio mc mirror  /tmp/data-source myminio/data-source
wait
docker compose exec -it db psql -U postgres -h localhost -p 5432 -d app -F p -f /tmp/init.sql || echo "执行sql失败"
wait
