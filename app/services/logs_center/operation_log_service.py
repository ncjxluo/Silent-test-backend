# -*- coding: utf-8 -*-
# @Description : 日志中心业务逻辑

from app.dao.systems.str_log_dao import StrLogDao


class OperationLogService:

    @staticmethod
    async def get_operation_logs(current_page: int, current_count: int, fuzzy_search: str = None) -> dict:
        logs = await StrLogDao.get_operation_logs(current_page, current_count, fuzzy_search)
        total_count = await StrLogDao.get_operation_logs_count(fuzzy_search)
        return {"total_count": total_count[0], "logs": logs}
