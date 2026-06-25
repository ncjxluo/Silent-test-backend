# -*- coding: utf-8 -*-
# @Description : 部署日志业务逻辑

from app.dao.systems.str_log_dao import StrLogDao


class DeployLogService:
    @staticmethod
    async def get_deploy_logs(
        current_page: int,
        current_count: int,
        app_name: str = None,
        vm_name: str = None,
        start_date: str = None,
        end_date: str = None,
        fuzzy_search: str = None,
    ) -> dict:
        logs = await StrLogDao.get_deploy_logs(
            current_page,
            current_count,
            app_name,
            vm_name,
            start_date,
            end_date,
            fuzzy_search,
        )
        total_count = await StrLogDao.get_deploy_logs_count(
            app_name,
            vm_name,
            start_date,
            end_date,
            fuzzy_search,
        )
        return {"total_count": total_count[0], "logs": logs}
