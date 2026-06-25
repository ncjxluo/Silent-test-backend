# -*- coding: utf-8 -*-
# @Time    : 2026/3/16 12:00
# @Author  : lwc
# @File    : str_log_dao.py
# @Description :


from app.core.db import async_session
from sqlmodel import select,delete,update
from sqlalchemy import func,and_, or_
from app.models.str_operation_log import StrOperationLog
from app.models.str_deploy_log import StrDeployLog
from app.models.str_sys_user import StrSysUser
from typing import List
from datetime import datetime, timedelta


class StrLogDao:

    @staticmethod
    async def record_operation_log(user_key:str, oper_type:str, oper_module:str, oper_content:str, oper_ip:str, oper_status:str):

        async with async_session() as session:
            str_o_log = StrOperationLog(
                user_key = user_key,
                oper_type=oper_type,
                oper_module=oper_module,
                oper_content=oper_content,
                oper_ip=oper_ip,
                oper_status=oper_status,
            )
            session.add(str_o_log)
            await session.commit()

    @staticmethod
    def _operation_log_filter(fuzzy_search: str = None):
        if not fuzzy_search:
            return None
        keyword = f"%{fuzzy_search}%"
        return or_(
            StrOperationLog.user_key.like(keyword),
            StrOperationLog.oper_type.like(keyword),
            StrOperationLog.oper_module.like(keyword),
            StrOperationLog.oper_content.like(keyword),
            StrOperationLog.oper_status.like(keyword),
            StrSysUser.username.like(keyword),
            StrSysUser.nickname.like(keyword),
        )

    @staticmethod
    async def get_operation_logs(current_page: int, current_count: int, fuzzy_search: str = None):
        async with async_session() as session:
            operator = func.coalesce(StrSysUser.nickname, StrSysUser.username, StrOperationLog.user_key).label("operator")
            query = select(
                StrOperationLog.id.label("log_key"),
                StrOperationLog.user_key,
                operator,
                StrOperationLog.oper_type,
                StrOperationLog.oper_module,
                StrOperationLog.oper_content,
                StrOperationLog.oper_ip,
                StrOperationLog.oper_status,
                StrOperationLog.created_at,
            ).join(
                StrSysUser,
                or_(
                    StrOperationLog.user_key == StrSysUser.user_key,
                    StrOperationLog.user_key == StrSysUser.username,
                ),
                isouter=True,
            )
            log_filter = StrLogDao._operation_log_filter(fuzzy_search)
            if log_filter is not None:
                query = query.where(log_filter)
            query = query.order_by(StrOperationLog.created_at.desc()).offset(
                (current_page - 1) * current_count
            ).limit(current_count)
            result = await session.execute(query)
            logs = result.mappings().all()
        return logs

    @staticmethod
    async def get_operation_logs_count(fuzzy_search: str = None):
        async with async_session() as session:
            query = select(func.count(StrOperationLog.id)).join(
                StrSysUser,
                or_(
                    StrOperationLog.user_key == StrSysUser.user_key,
                    StrOperationLog.user_key == StrSysUser.username,
                ),
                isouter=True,
            )
            log_filter = StrLogDao._operation_log_filter(fuzzy_search)
            if log_filter is not None:
                query = query.where(log_filter)
            result = await session.execute(query)
            logs_count = result.one()
        return logs_count

    @staticmethod
    async def record_deploy_log(task_id:str, user_key: str, apps: List, progress: str, vm_name:str, app_line:str):
        try:
            async with async_session() as session:
                print(f"apps{apps}")
                task_list = []
                for item in apps:
                    deploy_task = StrDeployLog(
                        task_id=task_id,
                        user_key=user_key,
                        app_name=item.get("app_nickname"),
                        app_version=item.get("version"),
                        vm_name=vm_name,
                        app_line=app_line,
                        progress=progress,
                        content=item.get("app_content"),
                        status='ready'
                    )
                    task_list.append(deploy_task)
                session.add_all(task_list)
                await session.commit()
        except Exception as e:
            print(e)

    @staticmethod
    async def append_deploy_log(task_id: str, app_name: str, progress: str, content: str, u_type: str):
        try:
            async with async_session() as session:
                result = await session.execute(
                    select(StrDeployLog).where(
                        and_(
                            StrDeployLog.task_id == task_id,
                            StrDeployLog.app_name == app_name
                        )
                    )
                )
                log = result.scalars().first()
                if not log:
                    return
                if u_type in ('0', '2') and progress != '':
                    log.progress = progress
                if u_type in ('1', '2') and content != '':
                    log.content = f"{log.content or ''}\n{content}"  # 追加
                await session.commit()
        except Exception as e:
            print(f"错误:{e}")

    @staticmethod
    async def set_deploy_log_status(task_id: str, app_name: str, status:str):
        try:
            async with async_session() as session:
                u_sql = update(StrDeployLog).where(
                    and_(
                        StrDeployLog.task_id == task_id,
                        StrDeployLog.app_name == app_name,
                    )
                ).values(
                    status = status
                )
                await session.execute(u_sql)
                await session.commit()
        except Exception as e:
            print(e)

    @staticmethod
    async def append_deploy_task_log(task_id: str, progress: str, content: str, status: str = None):
        try:
            async with async_session() as session:
                result = await session.execute(
                    select(StrDeployLog).where(StrDeployLog.task_id == task_id)
                )
                logs = result.scalars().all()
                for log in logs:
                    if progress != '':
                        log.progress = progress
                    if content != '':
                        log.content = f"{log.content or ''}\n{content}"
                    if status is not None:
                        log.status = status
                await session.commit()
        except Exception as e:
            print(e)

    @staticmethod
    async def get_deploy_log(task_id: str):
        async with async_session() as session:
            query = select(StrDeployLog.task_id,StrDeployLog.app_name,StrDeployLog.progress,StrDeployLog.content
                           ,StrDeployLog.status).where(
                StrDeployLog.task_id == task_id
            )
            res = await session.execute(query)
            data = res.mappings().all()
        return data

    @staticmethod
    def _deploy_log_filter(
        app_name: str = None,
        vm_name: str = None,
        start_date: str = None,
        end_date: str = None,
        fuzzy_search: str = None,
    ):
        filters = []
        if app_name:
            filters.append(StrDeployLog.app_name.like(f"%{app_name}%"))
        if vm_name:
            filters.append(StrDeployLog.vm_name.like(f"%{vm_name}%"))
        if fuzzy_search:
            keyword = f"%{fuzzy_search}%"
            filters.append(or_(
                StrDeployLog.task_id.like(keyword),
                StrDeployLog.app_name.like(keyword),
                StrDeployLog.app_version.like(keyword),
                StrDeployLog.vm_name.like(keyword),
                StrDeployLog.app_line.like(keyword),
                StrDeployLog.status.like(keyword),
                StrDeployLog.content.like(keyword),
                StrSysUser.username.like(keyword),
                StrSysUser.nickname.like(keyword),
            ))
        if start_date:
            filters.append(StrDeployLog.created_at >= datetime.strptime(start_date, "%Y-%m-%d"))
        if end_date:
            end_datetime = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
            filters.append(StrDeployLog.created_at < end_datetime)
        if not filters:
            return None
        return and_(*filters)

    @staticmethod
    async def get_deploy_logs(
        current_page: int,
        current_count: int,
        app_name: str = None,
        vm_name: str = None,
        start_date: str = None,
        end_date: str = None,
        fuzzy_search: str = None,
    ):
        async with async_session() as session:
            operator = func.coalesce(StrSysUser.nickname, StrSysUser.username, StrDeployLog.user_key).label("operator")
            query = select(
                StrDeployLog.id.label("deploy_log_key"),
                StrDeployLog.task_id,
                StrDeployLog.user_key,
                operator,
                StrDeployLog.app_name,
                StrDeployLog.app_version,
                StrDeployLog.vm_name,
                StrDeployLog.app_line,
                StrDeployLog.progress,
                StrDeployLog.content,
                StrDeployLog.status,
                StrDeployLog.created_at,
            ).join(
                StrSysUser,
                or_(
                    StrDeployLog.user_key == StrSysUser.user_key,
                    StrDeployLog.user_key == StrSysUser.username,
                ),
                isouter=True,
            )
            log_filter = StrLogDao._deploy_log_filter(app_name, vm_name, start_date, end_date, fuzzy_search)
            if log_filter is not None:
                query = query.where(log_filter)
            query = query.order_by(StrDeployLog.created_at.desc()).offset(
                (current_page - 1) * current_count
            ).limit(current_count)
            result = await session.execute(query)
            logs = result.mappings().all()
        return logs

    @staticmethod
    async def get_deploy_logs_count(
        app_name: str = None,
        vm_name: str = None,
        start_date: str = None,
        end_date: str = None,
        fuzzy_search: str = None,
    ):
        async with async_session() as session:
            query = select(func.count(StrDeployLog.id)).join(
                StrSysUser,
                or_(
                    StrDeployLog.user_key == StrSysUser.user_key,
                    StrDeployLog.user_key == StrSysUser.username,
                ),
                isouter=True,
            )
            log_filter = StrLogDao._deploy_log_filter(app_name, vm_name, start_date, end_date, fuzzy_search)
            if log_filter is not None:
                query = query.where(log_filter)
            result = await session.execute(query)
            logs_count = result.one()
        return logs_count
