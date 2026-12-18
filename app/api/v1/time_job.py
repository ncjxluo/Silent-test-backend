# -*- coding: utf-8 -*-
# @Time    : 2025/11/19 16:44
# @Author  : lwc
# @File    : time_job.py
# @Description : 存放一些定时任务的模块

from app.services.time_job_service import TimeJobServices
from app.services.test_resource.task_center_services import TaskCenterService
import asyncio
import logging

_api_plan_analysis_running = False


async def testing_overtime_watchdog():
    """启动后立即检查，单次失败不影响后续轮询。"""
    while True:
        try:
            await TaskCenterService.check_overtime()
        except Exception:
            logging.getLogger(__name__).exception("测试任务延期检查失败")
        await asyncio.sleep(8 * 60 * 60)


async  def api_agent_watchdog():
    """
    这个函数用来定时监控agent是否存活，从而将其变更为失联。并且它需要跟随backend作为伴生任务启动
    :return:
    """
    check_interval = 200
    heartbeat_timeout = 15
    while True:
        print("看门狗-开始检查api agent")
        await TimeJobServices.set_api_status(heartbeat_timeout)
        await asyncio.sleep(check_interval)


async def api_suite_status_watchdog():
    """
    周期性收口接口自动化 report suite 的状态：
    当 suite 下所有 plan 都为 finish 时，将 suite 更新为 finish。
    """
    check_interval = 180
    while True:
        print("看门狗-开始检查suite状态")
        await TimeJobServices.refresh_suite_status()
        await asyncio.sleep(check_interval)


async def api_plan_analysis_watchdog():
    """
    周期性触发接口自动化 plan 级失败 case 分析：
    plan finish 后创建分析任务，并将未分析失败 case 加入内存队列。
    """
    global _api_plan_analysis_running
    check_interval = 30
    while True:
        if not _api_plan_analysis_running:
            _api_plan_analysis_running = True
            try:
                print("看门狗-开始检查api plan失败case分析任务")
                enqueued_count = await TimeJobServices.dispatch_api_plan_analysis_tasks()
                print(f"api plan失败case分析任务本轮入队 {enqueued_count} 个case")
            except Exception as exc:
                print(f"api plan失败case分析任务执行异常: {exc}")
            finally:
                _api_plan_analysis_running = False
        await asyncio.sleep(check_interval)


async def api_case_analysis_worker_manager():
    """
    常驻 case 分析 worker 池，持续消费内存队列中的失败 case。
    """
    try:
        print("开始启动api case分析worker池")
        await TimeJobServices.run_api_case_analysis_worker_manager(worker_count=10)
    except Exception as exc:
        print(f"api case分析worker池异常退出: {exc}")
