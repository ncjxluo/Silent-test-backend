# -*- coding: utf-8 -*-
# @Time    : 2026/6/24
# @Author  : lwc
# @File    : api_scan_dao.py
# @Description : 接口扫描DAO

from datetime import datetime
from typing import List, Optional

from sqlalchemy import func
from sqlmodel import and_, desc, select, update

from app.core.db import async_session
from app.models.str_api_case_ref import StrApiCaseRef
from app.models.str_api_document import StrApiDocument
from app.models.str_api_folder import StrApiFolder
from app.models.str_scan_change import StrScanChange
from app.models.str_scan_change_detail import StrScanChangeDetail
from app.models.str_scan_log import StrScanLog
from app.models.str_scan_task import StrScanTask
from app.models.str_sys_user import StrSysUser


class ApiScanDao:

    @staticmethod
    async def create_scan_task(task_key: str, task_name: str, api_project_key: str,
                               api_branch_key: str, scan_url: str, creator: str) -> dict:
        try:
            async with async_session() as session:
                task = StrScanTask(
                    task_key=task_key,
                    task_name=task_name,
                    api_project_key=api_project_key,
                    api_branch_key=api_branch_key,
                    scan_url=scan_url,
                    creator=creator,
                    status='pending',
                    progress=0
                )
                session.add(task)
                await session.commit()
            return {"msg": "任务创建成功"}
        except Exception as e:
            print(e)
            return {"msg": "任务创建失败"}

    @staticmethod
    async def update_scan_task_status(task_key: str, status: str, progress: Optional[int] = None,
                                      error_message: Optional[str] = None,
                                      started_at: Optional[datetime] = None,
                                      finished_at: Optional[datetime] = None) -> dict:
        try:
            async with async_session() as session:
                values = {
                    "status": status,
                    "updated_at": datetime.now()
                }
                if progress is not None:
                    values["progress"] = progress
                if error_message is not None:
                    values["error_message"] = error_message
                if started_at is not None:
                    values["started_at"] = started_at
                if finished_at is not None:
                    values["finished_at"] = finished_at
                u_sql = update(StrScanTask).where(
                    StrScanTask.task_key == task_key
                ).values(**values)
                await session.execute(u_sql)
                await session.commit()
            return {"msg": "更新成功"}
        except Exception as e:
            print(e)
            return {"msg": "更新失败"}

    @staticmethod
    async def finish_scan_task(task_key: str, total_api_count: int, matched_api_count: int,
                               added_count: int, removed_count: int, changed_count: int,
                               affected_case_count: int) -> dict:
        try:
            async with async_session() as session:
                u_sql = update(StrScanTask).where(
                    StrScanTask.task_key == task_key
                ).values(
                    status='success',
                    progress=100,
                    total_api_count=total_api_count,
                    matched_api_count=matched_api_count,
                    added_count=added_count,
                    removed_count=removed_count,
                    changed_count=changed_count,
                    affected_case_count=affected_case_count,
                    finished_at=datetime.now(),
                    updated_at=datetime.now()
                )
                await session.execute(u_sql)
                await session.commit()
            return {"msg": "更新成功"}
        except Exception as e:
            print(e)
            return {"msg": "更新失败"}

    @staticmethod
    async def get_scan_tasks(api_project_key: str = None, api_branch_key: str = None):
        async with async_session() as session:
            conditions = []
            if api_project_key:
                conditions.append(StrScanTask.api_project_key == api_project_key)
            if api_branch_key:
                conditions.append(StrScanTask.api_branch_key == api_branch_key)

            query = select(
                StrScanTask,
                func.coalesce(StrSysUser.nickname, StrSysUser.username, StrScanTask.creator).label("creator_name")
            ).join(
                StrSysUser,
                StrSysUser.user_key == StrScanTask.creator,
                isouter=True
            )
            if conditions:
                query = query.where(and_(*conditions))
            query = query.order_by(desc(StrScanTask.created_at))
            result = await session.execute(query)
            rows = result.all()
            res_data = []
            for task, creator_name in rows:
                task_data = task.model_dump()
                task_data["creator"] = creator_name or task.creator
                res_data.append(task_data)
        return res_data

    @staticmethod
    async def add_scan_log(task_key: str, content: str, log_level: str = 'info') -> dict:
        try:
            async with async_session() as session:
                log = StrScanLog(
                    task_key=task_key,
                    content=content,
                    log_level=log_level
                )
                session.add(log)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            print(e)
            return {"msg": "新增失败"}

    @staticmethod
    async def get_scan_logs(task_key: str):
        async with async_session() as session:
            query = select(StrScanLog).where(
                StrScanLog.task_key == task_key
            ).order_by(StrScanLog.created_at)
            result = await session.execute(query)
            res_data = result.scalars().all()
        return res_data

    @staticmethod
    async def batch_save_scan_result(changes: List[dict], details: List[dict]) -> dict:
        try:
            async with async_session() as session:
                if changes:
                    change_models = [StrScanChange(**item) for item in changes]
                    session.add_all(change_models)
                if details:
                    detail_models = [StrScanChangeDetail(**item) for item in details]
                    session.add_all(detail_models)
                await session.commit()
            return {"msg": "保存成功"}
        except Exception as e:
            print(e)
            return {"msg": "保存失败"}

    @staticmethod
    async def get_scan_changes(task_key: str):
        async with async_session() as session:
            query = select(StrScanChange).where(
                StrScanChange.task_key == task_key
            ).order_by(desc(StrScanChange.created_at))
            result = await session.execute(query)
            res_data = result.scalars().all()
        return res_data

    @staticmethod
    async def get_doc_group_map(doc_keys: List[str]):
        doc_keys = [doc_key for doc_key in doc_keys if doc_key]
        if not doc_keys:
            return {}

        async with async_session() as session:
            query = select(
                StrApiDocument.doc_key,
                StrApiFolder.folder_key,
                StrApiFolder.folder_name
            ).join(
                StrApiFolder,
                and_(
                    StrApiFolder.folder_key == StrApiDocument.folder_key,
                    StrApiFolder.is_delete == 0
                ),
                isouter=True
            ).where(
                and_(
                    StrApiDocument.doc_key.in_(doc_keys),
                    StrApiDocument.is_delete == 0
                )
            )
            result = await session.execute(query)
            rows = result.all()

        return {
            doc_key: {
                "folder_key": folder_key,
                "folder_name": folder_name
            }
            for doc_key, folder_key, folder_name in rows
        }

    @staticmethod
    async def get_scan_change(change_key: str):
        async with async_session() as session:
            query = select(StrScanChange).where(
                StrScanChange.change_key == change_key
            )
            result = await session.execute(query)
            res_data = result.scalar_one_or_none()
        return res_data

    @staticmethod
    async def get_scan_change_details(change_key: str):
        async with async_session() as session:
            query = select(StrScanChangeDetail).where(
                StrScanChangeDetail.change_key == change_key
            ).order_by(StrScanChangeDetail.sort_no, StrScanChangeDetail.id)
            result = await session.execute(query)
            res_data = result.scalars().all()
        return res_data

    @staticmethod
    async def update_scan_change_status(change_key: str, status: str) -> dict:
        try:
            async with async_session() as session:
                u_sql = update(StrScanChange).where(
                    StrScanChange.change_key == change_key
                ).values(
                    status=status
                )
                await session.execute(u_sql)
                await session.commit()
            return {"msg": "更新成功"}
        except Exception as e:
            print(e)
            return {"msg": "更新失败"}

    @staticmethod
    async def get_local_api_docs(api_project_key: str, api_branch_key: str):
        async with async_session() as session:
            query = select(
                StrApiDocument.doc_key,
                StrApiDocument.project_key,
                StrApiDocument.folder_key,
                StrApiDocument.branch_key,
                StrApiDocument.doc_name,
                StrApiDocument.doc_path,
                StrApiDocument.doc_method,
                StrApiDocument.doc_operationId,
                StrApiDocument.doc_req_content_type,
                StrApiDocument.doc_req_params,
                StrApiDocument.doc_req_required,
                StrApiDocument.doc_res_status,
                StrApiDocument.doc_res_content_type,
                StrApiDocument.doc_res_params,
                StrApiDocument.doc_res_required,
                StrApiDocument.doc_desc,
                StrApiFolder.folder_name.label("folder_name")
            ).where(and_(
                StrApiDocument.project_key == api_project_key,
                StrApiDocument.branch_key == api_branch_key,
                StrApiDocument.is_delete == 0
            )).join(
                StrApiFolder,
                and_(
                    StrApiFolder.folder_key == StrApiDocument.folder_key,
                    StrApiFolder.is_delete == 0
                ),
                isouter=True
            )
            result = await session.execute(query)
            res_data = result.mappings().all()
        return res_data

    @staticmethod
    async def get_case_refs_by_operation_ids(api_project_key: str, api_branch_key: str, operation_ids: List[str]):
        if not operation_ids:
            return []
        async with async_session() as session:
            query = select(
                StrApiCaseRef.case_project_key,
                StrApiCaseRef.case_branch_key,
                StrApiCaseRef.case_key,
                StrApiCaseRef.case_name,
                StrApiCaseRef.operation_id,
                StrApiCaseRef.node_id,
                StrApiCaseRef.sampler_name
            ).where(and_(
                StrApiCaseRef.api_project_key == api_project_key,
                StrApiCaseRef.api_branch_key == api_branch_key,
                StrApiCaseRef.operation_id.in_(operation_ids)
            ))
            result = await session.execute(query)
            res_data = result.mappings().all()
        return res_data
