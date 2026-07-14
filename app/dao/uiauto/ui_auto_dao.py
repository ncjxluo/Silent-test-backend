# -*- coding: utf-8 -*-
# @Time    : 2026/7/14
# @Author  : Codex
# @File    : ui_auto_dao.py
# @Description : UI 自动化/语义任务 DAO

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import aliased
from sqlmodel import and_, desc, select, update

from app.core.db import async_session
from app.models.str_funct_branch import StrFunctBranch
from app.models.str_funct_project import StrFunctProject
from app.models.str_ui_semantic_snapshot import StrUiSemanticSnapshot
from app.models.str_ui_semantic_task import StrUiSemanticTask
from app.models.str_ui_semantic_task_log import StrUiSemanticTaskLog


class UiAutoDao:
    @staticmethod
    def _json_text(value: Any, default: str = "") -> str:
        if value is None:
            return default
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False)

    @staticmethod
    async def create_semantic_task(payload: dict, user_key: str) -> StrUiSemanticTask:
        async with async_session() as session:
            routes = payload.get("route_catalog_json") or []
            task = StrUiSemanticTask(
                funct_project_key=payload.get("funct_project_key"),
                funct_branch_key=payload.get("funct_branch_key"),
                task_name=payload.get("task_name"),
                base_url=payload.get("base_url"),
                login_url=payload.get("login_url"),
                page_url_template=payload.get("page_url_template"),
                username=payload.get("username") or "",
                password=payload.get("password") or "",
                headless=1 if payload.get("headless", True) else 0,
                route_source_type=payload.get("route_source_type") or "upload",
                route_catalog_name=payload.get("route_catalog_name") or "",
                route_catalog_raw=payload.get("route_catalog_raw") or "",
                route_catalog_json=UiAutoDao._json_text(routes, "[]"),
                scan_anchor_selector=payload.get("scan_anchor_selector") or "router-outlet",
                scan_anchor_relation=payload.get("scan_anchor_relation") or "sibling",
                status="pending",
                current_stage="created",
                current_page_route="",
                total_pages=len(routes),
                finished_pages=0,
                success_pages=0,
                failed_pages=0,
                created_by=user_key,
                updated_by=user_key,
            )
            session.add(task)
            await session.flush()

            session.add(
                StrUiSemanticTaskLog(
                    semantic_task_key=task.semantic_task_key,
                    stage="created",
                    log_level="info",
                    message="扫描任务已创建，等待执行器消费",
                    detail_json=UiAutoDao._json_text(
                        {
                            "total_pages": len(routes),
                            "route_source_type": task.route_source_type,
                            "scan_anchor_selector": task.scan_anchor_selector,
                            "scan_anchor_relation": task.scan_anchor_relation,
                        },
                        "{}",
                    ),
                )
            )

            await session.commit()
            await session.refresh(task)
            return task

    @staticmethod
    async def has_active_semantic_task() -> bool:
        async with async_session() as session:
            query = select(StrUiSemanticTask.id).where(
                and_(
                    StrUiSemanticTask.is_delete == 0,
                    StrUiSemanticTask.status.in_(["pending", "running"]),
                )
            )
            result = await session.execute(query)
            return result.first() is not None

    @staticmethod
    async def get_semantic_tasks() -> list[dict]:
        async with async_session() as session:
            project_alias = aliased(StrFunctProject)
            branch_alias = aliased(StrFunctBranch)
            query = (
                select(
                    StrUiSemanticTask,
                    project_alias.funct_project_name.label("project_name"),
                    branch_alias.funct_branch_name.label("branch_name"),
                )
                .join(project_alias, StrUiSemanticTask.funct_project_key == project_alias.funct_project_key, isouter=True)
                .join(branch_alias, StrUiSemanticTask.funct_branch_key == branch_alias.funct_branch_key, isouter=True)
                .where(StrUiSemanticTask.is_delete == 0)
                .order_by(desc(StrUiSemanticTask.created_at))
            )
            result = await session.execute(query)
            rows = result.all()

        data = []
        for task, project_name, branch_name in rows:
            item = task.model_dump()
            item["project_name"] = project_name or ""
            item["branch_name"] = branch_name or ""
            data.append(item)
        return data

    @staticmethod
    async def get_semantic_task_by_key(semantic_task_key: str) -> StrUiSemanticTask | None:
        async with async_session() as session:
            query = select(StrUiSemanticTask).where(
                and_(
                    StrUiSemanticTask.semantic_task_key == semantic_task_key,
                    StrUiSemanticTask.is_delete == 0,
                )
            )
            result = await session.execute(query)
            return result.scalars().first()

    @staticmethod
    async def get_semantic_task_detail(semantic_task_key: str) -> dict | None:
        async with async_session() as session:
            project_alias = aliased(StrFunctProject)
            branch_alias = aliased(StrFunctBranch)
            task_query = (
                select(
                    StrUiSemanticTask,
                    project_alias.funct_project_name.label("project_name"),
                    branch_alias.funct_branch_name.label("branch_name"),
                )
                .join(project_alias, StrUiSemanticTask.funct_project_key == project_alias.funct_project_key, isouter=True)
                .join(branch_alias, StrUiSemanticTask.funct_branch_key == branch_alias.funct_branch_key, isouter=True)
                .where(
                    and_(
                        StrUiSemanticTask.semantic_task_key == semantic_task_key,
                        StrUiSemanticTask.is_delete == 0,
                    )
                )
            )
            task_result = await session.execute(task_query)
            row = task_result.first()
            if not row:
                return None

            task, project_name, branch_name = row
            snapshot_query = (
                select(StrUiSemanticSnapshot)
                .where(
                    and_(
                        StrUiSemanticSnapshot.semantic_task_key == semantic_task_key,
                        StrUiSemanticSnapshot.is_delete == 0,
                    )
                )
                .order_by(desc(StrUiSemanticSnapshot.created_at))
            )
            snapshot_result = await session.execute(snapshot_query)
            snapshots = snapshot_result.scalars().all()

        task_data = task.model_dump()
        task_data["project_name"] = project_name or ""
        task_data["branch_name"] = branch_name or ""
        return {
            "task": task_data,
            "route_catalog_json": json.loads(task.route_catalog_json or "[]"),
            "snapshots": [snapshot.model_dump() for snapshot in snapshots],
        }

    @staticmethod
    async def get_semantic_task_logs(semantic_task_key: str) -> list[dict]:
        async with async_session() as session:
            query = (
                select(StrUiSemanticTaskLog)
                .where(StrUiSemanticTaskLog.semantic_task_key == semantic_task_key)
                .order_by(StrUiSemanticTaskLog.created_at)
            )
            result = await session.execute(query)
            logs = result.scalars().all()
        return [log.model_dump() for log in logs]

    @staticmethod
    async def delete_semantic_task(semantic_task_key: str, user_key: str) -> bool:
        async with async_session() as session:
            task_query = select(StrUiSemanticTask).where(
                and_(
                    StrUiSemanticTask.semantic_task_key == semantic_task_key,
                    StrUiSemanticTask.is_delete == 0,
                )
            )
            task_result = await session.execute(task_query)
            task = task_result.scalars().first()
            if not task:
                return False

            task.is_delete = 1
            task.updated_by = user_key
            task.updated_at = datetime.now()

            snapshot_update = (
                update(StrUiSemanticSnapshot)
                .where(
                    and_(
                        StrUiSemanticSnapshot.semantic_task_key == semantic_task_key,
                        StrUiSemanticSnapshot.is_delete == 0,
                    )
                )
                .values(is_delete=1)
            )
            await session.execute(snapshot_update)
            await session.commit()
        return True

    @staticmethod
    async def update_semantic_task(
        semantic_task_key: str,
        values: dict[str, Any],
    ) -> bool:
        async with async_session() as session:
            query = select(StrUiSemanticTask).where(
                and_(
                    StrUiSemanticTask.semantic_task_key == semantic_task_key,
                    StrUiSemanticTask.is_delete == 0,
                )
            )
            result = await session.execute(query)
            task = result.scalars().first()
            if not task:
                return False

            for key, value in values.items():
                setattr(task, key, value)
            task.updated_at = datetime.now()
            await session.commit()
        return True

    @staticmethod
    async def add_semantic_task_log(
        semantic_task_key: str,
        stage: str,
        message: str,
        log_level: str = "info",
        page_name: str = "",
        page_route: str = "",
        detail_json: Any = None,
    ) -> StrUiSemanticTaskLog:
        async with async_session() as session:
            log = StrUiSemanticTaskLog(
                semantic_task_key=semantic_task_key,
                stage=stage,
                message=message,
                log_level=log_level,
                page_name=page_name or "",
                page_route=page_route or "",
                detail_json=UiAutoDao._json_text(detail_json, "{}"),
            )
            session.add(log)
            await session.commit()
            await session.refresh(log)
            return log

    @staticmethod
    async def add_semantic_snapshot(payload: dict) -> StrUiSemanticSnapshot:
        async with async_session() as session:
            unset_latest = (
                update(StrUiSemanticSnapshot)
                .where(
                    and_(
                        StrUiSemanticSnapshot.funct_project_key == payload.get("funct_project_key"),
                        StrUiSemanticSnapshot.funct_branch_key == payload.get("funct_branch_key"),
                        StrUiSemanticSnapshot.page_route == payload.get("page_route"),
                        StrUiSemanticSnapshot.is_delete == 0,
                    )
                )
                .values(is_latest=0)
            )
            await session.execute(unset_latest)

            snapshot = StrUiSemanticSnapshot(
                semantic_task_key=payload.get("semantic_task_key"),
                funct_project_key=payload.get("funct_project_key"),
                funct_branch_key=payload.get("funct_branch_key"),
                page_name=payload.get("page_name") or "",
                page_route=payload.get("page_route") or "",
                page_url=payload.get("page_url") or "",
                page_title=payload.get("page_title") or "",
                screenshot_path=payload.get("screenshot_path") or "",
                semantic_tree_json=UiAutoDao._json_text(payload.get("semantic_tree_json") or {}, "{}"),
                accessibility_tree_json=UiAutoDao._json_text(payload.get("accessibility_tree_json") or {}, "{}"),
                raw_snapshot_json=UiAutoDao._json_text(payload.get("raw_snapshot_json") or {}, "{}"),
                is_latest=1,
                created_by=payload.get("created_by"),
            )
            session.add(snapshot)
            await session.commit()
            await session.refresh(snapshot)
            return snapshot

    @staticmethod
    async def get_semantic_snapshots() -> list[dict]:
        async with async_session() as session:
            task_alias = aliased(StrUiSemanticTask)
            project_alias = aliased(StrFunctProject)
            branch_alias = aliased(StrFunctBranch)
            query = (
                select(
                    StrUiSemanticSnapshot,
                    task_alias.task_name.label("task_name"),
                    project_alias.funct_project_name.label("project_name"),
                    branch_alias.funct_branch_name.label("branch_name"),
                )
                .join(task_alias, StrUiSemanticSnapshot.semantic_task_key == task_alias.semantic_task_key, isouter=True)
                .join(project_alias, StrUiSemanticSnapshot.funct_project_key == project_alias.funct_project_key, isouter=True)
                .join(branch_alias, StrUiSemanticSnapshot.funct_branch_key == branch_alias.funct_branch_key, isouter=True)
                .where(StrUiSemanticSnapshot.is_delete == 0)
                .order_by(desc(StrUiSemanticSnapshot.created_at))
            )
            result = await session.execute(query)
            rows = result.all()

        data = []
        for snapshot, task_name, project_name, branch_name in rows:
            item = snapshot.model_dump()
            item["task_name"] = task_name or ""
            item["project_name"] = project_name or ""
            item["branch_name"] = branch_name or ""
            data.append(item)
        return data

    @staticmethod
    async def get_semantic_snapshot_detail(semantic_snapshot_key: str) -> dict | None:
        async with async_session() as session:
            task_alias = aliased(StrUiSemanticTask)
            project_alias = aliased(StrFunctProject)
            branch_alias = aliased(StrFunctBranch)
            query = (
                select(
                    StrUiSemanticSnapshot,
                    task_alias.task_name.label("task_name"),
                    project_alias.funct_project_name.label("project_name"),
                    branch_alias.funct_branch_name.label("branch_name"),
                )
                .join(task_alias, StrUiSemanticSnapshot.semantic_task_key == task_alias.semantic_task_key, isouter=True)
                .join(project_alias, StrUiSemanticSnapshot.funct_project_key == project_alias.funct_project_key, isouter=True)
                .join(branch_alias, StrUiSemanticSnapshot.funct_branch_key == branch_alias.funct_branch_key, isouter=True)
                .where(
                    and_(
                        StrUiSemanticSnapshot.semantic_snapshot_key == semantic_snapshot_key,
                        StrUiSemanticSnapshot.is_delete == 0,
                    )
                )
            )
            result = await session.execute(query)
            row = result.first()
        if not row:
            return None

        snapshot, task_name, project_name, branch_name = row
        item = snapshot.model_dump()
        item["task_name"] = task_name or ""
        item["project_name"] = project_name or ""
        item["branch_name"] = branch_name or ""
        return item

    @staticmethod
    async def get_semantic_snapshot_history(semantic_snapshot_key: str) -> list[dict]:
        detail = await UiAutoDao.get_semantic_snapshot_detail(semantic_snapshot_key)
        if not detail:
            return []

        async with async_session() as session:
            query = (
                select(StrUiSemanticSnapshot)
                .where(
                    and_(
                        StrUiSemanticSnapshot.funct_project_key == detail["funct_project_key"],
                        StrUiSemanticSnapshot.funct_branch_key == detail["funct_branch_key"],
                        StrUiSemanticSnapshot.page_route == detail["page_route"],
                        StrUiSemanticSnapshot.is_delete == 0,
                    )
                )
                .order_by(desc(StrUiSemanticSnapshot.created_at))
            )
            result = await session.execute(query)
            snapshots = result.scalars().all()
        return [snapshot.model_dump() for snapshot in snapshots]
