#! /usr/bin/env sh

# Exit in case of error
# set -e
set -x


# docker images
load_images_main() {
    total=$(ls ./data/images/*.tar | wc -l)
    count=0
    for tar in ./data/images/*.tar;do
        docker load -i ${tar} || echo "导入'${tar}'失败, 跳过"
        count=$(( count + 1 ))
    done
    if [[ ${count} -eq ${total} ]];then
        echo "============导入镜像完成============"
    else
        echo ">>>>>>>>>>部分镜像导入失败, 请尝试重新导入<<<<<<<<<<"
    fi
}

load_images() {
    ([[ -d ./data/images/  ]] && load_images_main) || echo "./data/images目录不存在"
}


load_images
