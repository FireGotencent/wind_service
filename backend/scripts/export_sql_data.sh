#! /usr/bin/env sh

# Exit in case of error
# set -e
set -x

if [ -d "./data/" ];then
    docker compose exec db pg_dump -U postgres -d app -f /tmp/init.sql
    sleep 1
    wait
    docker compose cp db:/tmp/init.sql data/init.sql
else
    echo not found docker compose
    exit 1
fi

