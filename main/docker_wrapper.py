# 服务容器的主流程,包括一个默认的功能循环,根据字段进行不同任务的划分.
# 流程：1.获取并解压zip到本项目文件夹内/data/data.zip,检查文件夹是否正确
#      2.根据环境变量字段执行不同的"任务"
#      3.压缩结果,输出结果到本文件夹下的/output/result.zip


from wind_service.utils.docker_helper import ROOT_PATH, RESOURCE_PATH, LifeCycleHelper


class DockerWrapper:
    def __init__(self, func):
        self.func = func

    def __call__(self):
        try:
            # 0.解压获取数据
            lh = LifeCycleHelper()
            event_type = lh.get_resource()
            event_type = lh.check_resource()

            # 1.执行相关攻击算法
            event_type, res = self.func()

            # x.压缩输出数据
            event_type = lh.save_resource()

            return lh.print_sse(info=res, event=event_type)
        except Exception as e:
            return lh.print_sse(info=str(e), event="error")
