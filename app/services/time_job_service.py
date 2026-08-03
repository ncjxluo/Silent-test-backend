# -*- coding: utf-8 -*-
# @Time    : 2025/11/19 16:47
# @Author  : lwc
# @File    : time_job_service.py
# @Description : 相关定时任务的service

from datetime import datetime
from app.dao.agent.agent_dao import AgentDao
from app.dao.ifaceauto.api_reports import ApiReportsDao
from app.services.ifaceauto.api_analysis_service import ApiAnalysisService

class TimeJobServices:

    @staticmethod
    async def set_api_status(heartbeat_timeout:int) -> None:
        agents = await AgentDao.get_api_agent()
        print(f"agents参数{agents}")
        now = datetime.now()
        for agent in agents:
            print(f"agent参数{agent}")
            if agent.updated_at and (now - agent.updated_at).total_seconds() > heartbeat_timeout:
                print(f"agent_key:{agent.agent_key}已经超过{heartbeat_timeout}秒没有更新了")
                if agent.agent_status != 0:
                    await AgentDao.set_api_agent_status(agent.agent_key, 0)

    @staticmethod
    async def refresh_suite_status() -> int:
        return await ApiReportsDao.refresh_report_suite_statuses()

    @staticmethod
    async def dispatch_api_plan_analysis_tasks(limit: int = 20) -> int:
        return await ApiAnalysisService.dispatch_finished_plan_analysis_tasks(limit)

    @staticmethod
    async def run_api_case_analysis_worker_manager(worker_count: int = 10) -> None:
        await ApiAnalysisService.api_case_analysis_worker_manager(worker_count)
