# -*- coding: utf-8 -*-
# @File    : funct_case_sync_log_dao.py
# @Description : 功能用例同步日志DAO
from datetime import datetime

from app.core.db import async_session
from app.models.str_funct_case_sync_log import StrFunctCaseSyncLog
from app.models.str_funct_case_sync_log_detail import StrFunctCaseSyncLogDetail
from sqlmodel import select, and_


class FunctCaseSyncLogDao:
    @staticmethod
    async def create_sync_log(log: StrFunctCaseSyncLog):
        async with async_session() as session:
            session.add(log)
            await session.commit()
        return log

    @staticmethod
    async def add_sync_log_detail(detail: StrFunctCaseSyncLogDetail):
        async with async_session() as session:
            session.add(detail)
            await session.commit()
        return detail

    @staticmethod
    async def finish_sync_log(sync_log_key: str, success_count: int, fail_count: int, skip_count: int, message: str):
        async with async_session() as session:
            query = select(StrFunctCaseSyncLog).where(and_(
                StrFunctCaseSyncLog.sync_log_key == sync_log_key,
                StrFunctCaseSyncLog.is_delete == 0,
            ))
            result = await session.execute(query)
            log = result.scalars().first()
            if not log:
                return
            log.success_count = success_count
            log.fail_count = fail_count
            log.skip_count = skip_count
            log.finished_at = datetime.now()
            log.message = message
            if fail_count == 0:
                log.status = "success"
            elif success_count > 0:
                log.status = "partial_success"
            else:
                log.status = "failed"
            log.updated_at = datetime.now()
            await session.commit()

    @staticmethod
    async def get_sync_logs(funct_project_key: str, funct_branch_key: str, limit: int = 50):
        async with async_session() as session:
            query = select(StrFunctCaseSyncLog).where(and_(
                StrFunctCaseSyncLog.funct_project_key == funct_project_key,
                StrFunctCaseSyncLog.funct_branch_key == funct_branch_key,
                StrFunctCaseSyncLog.is_delete == 0,
            )).order_by(StrFunctCaseSyncLog.created_at.desc()).limit(limit)
            result = await session.execute(query)
            return result.scalars().all()
