# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 13:16
# @Author  : lwc
# @File    : funct_testcase.py
# @Description :
import json
import uuid
from datetime import datetime

from app.core.db import async_session
from sqlmodel import select,delete,update,and_,desc,func,or_,literal
from typing import List
from sqlalchemy import case
from sqlalchemy.orm import aliased
from app.utils.my_util import is_empty
from app.models.str_funct_project import StrFunctProject
from app.models.str_funct_branch import StrFunctBranch
from app.models.str_funct_folder import StrFunctFolder
from app.models.str_funct_case import StrFunctCase
from app.models.str_funct_case_set import StrFunctCaseSet
from app.models.str_funct_case_version import StrFunctCaseVersion
from app.models.str_sys_user import StrSysUser
from app.models.str_funct_case_cleanup_batch import StrFunctCaseCleanupBatch
from app.models.str_funct_case_cleanup_item import StrFunctCaseCleanupItem


class FunctBranchCreationError(ValueError):
    def __init__(self, error_code: str, message: str):
        super().__init__(message)
        self.error_code = error_code


class FunctTestCaseDao:
    @staticmethod
    def _apply_case_filters(query, creator_nickname_col, creator_username_col, creator_user_key_col,
                            funct_case_name=None, quick_keyword=None, funct_case_status=None, funct_case_priority=None,
                            creator=None, created_at_start=None, created_at_end=None,
                            zentao_sync_status=None, zentao_execution_status=None):
        conditions = []
        if funct_case_name:
            conditions.append(StrFunctCase.funct_case_name.like(f"%{funct_case_name}%"))
        if quick_keyword:
            conditions.append(or_(
                StrFunctCase.funct_case_name.like(f"%{quick_keyword}%"),
                StrFunctCase.funct_case_belong_to_story.like(f"%{quick_keyword}%"),
            ))
        if funct_case_status:
            conditions.append(StrFunctCase.funct_case_status == funct_case_status)
        if funct_case_priority not in (None, ""):
            conditions.append(StrFunctCase.funct_case_priority == funct_case_priority)
        if zentao_sync_status:
            if zentao_sync_status == "未同步":
                conditions.append(or_(
                    StrFunctCase.zentao_sync_status == zentao_sync_status,
                    StrFunctCase.zentao_sync_status.is_(None),
                    StrFunctCase.zentao_sync_status == "",
                ))
            else:
                conditions.append(StrFunctCase.zentao_sync_status == zentao_sync_status)
        if zentao_execution_status:
            if zentao_execution_status == "未同步":
                conditions.append(or_(
                    StrFunctCase.zentao_execution_status == zentao_execution_status,
                    StrFunctCase.zentao_execution_status.is_(None),
                    StrFunctCase.zentao_execution_status == "",
                ))
            else:
                conditions.append(StrFunctCase.zentao_execution_status == zentao_execution_status)
        if creator:
            conditions.append(or_(
                creator_nickname_col.like(f"%{creator}%"),
                creator_username_col.like(f"%{creator}%"),
                creator_user_key_col.like(f"%{creator}%"),
            ))
        if created_at_start:
            conditions.append(StrFunctCase.created_at >= created_at_start)
        if created_at_end:
            conditions.append(StrFunctCase.created_at <= created_at_end)
        if conditions:
            query = query.where(and_(*conditions))
        return query

    @staticmethod
    def _json_text(value) -> str:
        if isinstance(value, str):
            return value
        return json.dumps(value or [], ensure_ascii=False)

    @staticmethod
    async def _get_or_create_manual_case_set(session, item: dict, user_key: str) -> str:
        case_set_key = item.get("case_set_key")
        if case_set_key:
            return case_set_key

        story_id = item.get("funct_case_belong_to_story") or None
        query = select(StrFunctCaseSet).where(and_(
            StrFunctCaseSet.funct_project_key == item.get("funct_project_key"),
            StrFunctCaseSet.funct_branch_key == item.get("funct_branch_key"),
            StrFunctCaseSet.funct_folder_key == item.get("funct_folder_key"),
            StrFunctCaseSet.case_set_type == "manual",
            StrFunctCaseSet.story_id == story_id,
            StrFunctCaseSet.is_delete == 0,
        ))
        result = await session.execute(query)
        case_set = result.scalars().first()
        if case_set:
            return case_set.case_set_key

        case_set_key = str(uuid.uuid4())
        case_set_title = item.get("case_set_title") or "手工用例集"
        if story_id:
            case_set_title = f"需求[{story_id}] {case_set_title}"
        session.add(StrFunctCaseSet(
            case_set_key=case_set_key,
            funct_project_key=item.get("funct_project_key"),
            funct_branch_key=item.get("funct_branch_key"),
            funct_folder_key=item.get("funct_folder_key"),
            case_set_type="manual",
            story_id=story_id,
            case_set_title=case_set_title,
            case_set_status="drafting",
            created_source="str_manual",
            generation_mode="manual",
            created_by=user_key,
            updated_by=user_key,
        ))
        return case_set_key

    @staticmethod
    async def _next_version_no(session, funct_case_key: str) -> int:
        query = select(func.max(StrFunctCaseVersion.version_no)).where(
            StrFunctCaseVersion.funct_case_key == funct_case_key
        )
        result = await session.execute(query)
        max_version = result.scalar()
        return int(max_version or 0) + 1

    @staticmethod
    async def _add_case_version(
            session,
            case: StrFunctCase,
            user_key: str,
            version_type: str,
            change_reason: str,
            agent_context_json: str = None,
            source_snapshot_json: str = None,
            version_no: int = None,
    ):
        version = StrFunctCaseVersion(
            funct_case_key=case.funct_case_key,
            case_set_key=case.case_set_key,
            version_no=version_no or await FunctTestCaseDao._next_version_no(session, case.funct_case_key),
            version_type=version_type,
            funct_case_name=case.funct_case_name,
            priority=case.funct_case_priority,
            precondition=case.funct_case_precondition,
            steps_json=case.funct_case_step,
            status={"定稿": "final", "失效": "invalid", "废弃": "deprecated"}.get(case.funct_case_status, "draft"),
            inherit_status=case.inherit_status,
            zentao_case_id=case.latest_zentao_case_id,
            source_zentao_case_id=case.source_zentao_case_id,
            zentao_sync_status=case.zentao_sync_status,
            agent_context_json=agent_context_json,
            source_snapshot_json=source_snapshot_json,
            source_case_version_key=case.source_case_version_key,
            change_reason=change_reason,
            created_by=user_key,
        )
        session.add(version)
        if version_no is None:
            await session.flush()
        return version.case_version_key

    @staticmethod
    async def add_funct_case_project(funct_project_key: str, funct_project_name: str, funct_project_desc: str,
                                     is_default: int, zentao_product_id: str, zentao_product_name: str) -> dict:
        try:
            async with async_session() as session:
                funct_project = StrFunctProject(
                    funct_project_key=funct_project_key,
                    funct_project_name=funct_project_name,
                    funct_project_desc=funct_project_desc,
                    is_default=is_default,
                    zentao_product_id=zentao_product_id,
                    zentao_product_name=zentao_product_name,
                )
                session.add(funct_project)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            return {"msg": "新增失败"}

    @staticmethod
    async def edit_funct_case_project(funct_project_key: str, funct_project_name: str, funct_project_desc: str,
                                     is_default: int, zentao_product_id: str, zentao_product_name: str) -> dict:
        try:
            async with async_session() as session:
                e_sql = update(StrFunctProject).where(
                    StrFunctProject.funct_project_key == funct_project_key
                ).values(
                    funct_project_name=funct_project_name,
                    funct_project_desc=funct_project_desc,
                    is_default=is_default,
                    zentao_product_id=zentao_product_id,
                    zentao_product_name=zentao_product_name,
                    is_delete=0
                )
                await session.execute(e_sql)
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            return {"msg": "编辑失败"}

    @staticmethod
    async def del_funct_case_project(funct_project_key: str) -> dict:
        try:
            async with async_session() as session:
                e_sql = update(StrFunctProject).where(
                    StrFunctProject.funct_project_key == funct_project_key
                ).values(
                    is_delete=1
                )
                await session.execute(e_sql)
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def get_funct_case_project() -> dict:
        async with async_session() as session:
            query = select(StrFunctProject.funct_project_key,
                           StrFunctProject.funct_project_name,
                           StrFunctProject.funct_project_desc,
                           StrFunctProject.is_default,
                           StrFunctProject.zentao_product_id,
                           StrFunctProject.zentao_product_name).where(StrFunctProject.is_delete == 0).order_by(StrFunctProject.id)
            result = await session.execute(query)
            funct_project = result.mappings().all()
        return funct_project

    @staticmethod
    async def get_funct_case_project_by_key(funct_project_key: str):
        async with async_session() as session:
            query = select(StrFunctProject).where(and_(
                StrFunctProject.funct_project_key == funct_project_key,
                StrFunctProject.is_delete == 0,
            ))
            result = await session.execute(query)
            return result.scalars().first()

    @staticmethod
    async def count_funct_cases_by_project(funct_project_key: str) -> int:
        async with async_session() as session:
            query = select(func.count(StrFunctCase.funct_case_key)).where(and_(
                StrFunctCase.funct_project_key == funct_project_key,
                StrFunctCase.is_delete == 0,
            ))
            result = await session.execute(query)
            return int(result.scalar() or 0)

    @staticmethod
    async def create_master_branch_if_absent(funct_project_key: str, funct_branch_key: str) -> dict:
        """锁定所属项目后检查并创建 master，所有检查和写入共用一个事务。"""
        async with async_session() as session:
            project_result = await session.execute(
                select(StrFunctProject).where(and_(
                    StrFunctProject.funct_project_key == funct_project_key,
                    StrFunctProject.is_delete == 0,
                )).with_for_update()
            )
            if project_result.scalars().first() is None:
                raise FunctBranchCreationError("PROJECT_NOT_FOUND", "功能项目不存在或已删除")

            # 使用锁定读，等待其他创建请求后也能看到其刚提交的 master。
            branch_result = await session.execute(
                select(StrFunctBranch).where(and_(
                    StrFunctBranch.funct_project_key == funct_project_key,
                    StrFunctBranch.is_delete == 0,
                    func.lower(func.trim(StrFunctBranch.funct_branch_name)) == "master",
                )).with_for_update()
            )
            masters = branch_result.scalars().all()
            if len(masters) > 1:
                raise FunctBranchCreationError(
                    "MASTER_BRANCH_AMBIGUOUS", "该项目存在多个有效 master 分支，请先处理重复分支"
                )

            created = not masters
            branch = masters[0] if masters else StrFunctBranch(
                funct_project_key=funct_project_key,
                funct_branch_key=funct_branch_key,
                funct_branch_name="master",
                is_default=1,
                is_delete=0,
            )
            if created:
                session.add(branch)
                await session.commit()

            return {
                "created": created,
                "branch": {
                    "funct_branch_key": branch.funct_branch_key,
                    "funct_branch_name": branch.funct_branch_name,
                    "is_default": branch.is_default,
                },
            }

    @staticmethod
    async def get_funct_case_branch(funct_project_key: str) -> dict:
        async with async_session() as session:
            query = select(StrFunctBranch.funct_branch_key,
                           StrFunctBranch.funct_branch_name,
                           StrFunctBranch.is_default).where(and_(
                               StrFunctBranch.funct_project_key == funct_project_key,
                               StrFunctBranch.is_delete == 0,
                           )).order_by(
                StrFunctBranch.id)
            result = await session.execute(query)
            funct_project = result.mappings().all()
        return funct_project

    @staticmethod
    async def get_active_master_branches(funct_project_key: str) -> dict:
        """仅供 Agent/MCP 定位可写入的 master 分支，不改变页面分支查询行为。"""
        async with async_session() as session:
            query = select(
                StrFunctBranch.funct_branch_key,
                StrFunctBranch.funct_branch_name,
                StrFunctBranch.is_default,
            ).where(and_(
                StrFunctBranch.funct_project_key == funct_project_key,
                StrFunctBranch.is_delete == 0,
                func.lower(func.trim(StrFunctBranch.funct_branch_name)) == "master",
            )).order_by(StrFunctBranch.id)
            result = await session.execute(query)
            return result.mappings().all()

    @staticmethod
    def _folder_query(funct_project_key: str, funct_branch_key: str):
        return select(StrFunctFolder).where(
            StrFunctFolder.funct_project_key == funct_project_key,
            StrFunctFolder.funct_branch_key == funct_branch_key,
            StrFunctFolder.is_delete == 0,
        ).order_by(StrFunctFolder.id)

    @staticmethod
    async def get_funct_case_folder(funct_project_key: str, funct_branch_key: str):
        query = FunctTestCaseDao._folder_query(funct_project_key, funct_branch_key)
        async with async_session() as session:
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def get_folders_with_case_counts(funct_project_key: str, funct_branch_key: str):
        # 仅模块树需要统计。按当前快照计数，包含废弃用例，不读取步骤和历史版本。
        counts = select(
            StrFunctCase.funct_folder_key,
            func.count().label("case_count"),
        ).where(
            StrFunctCase.funct_project_key == funct_project_key,
            StrFunctCase.funct_branch_key == funct_branch_key,
            StrFunctCase.is_delete == 0,
        ).group_by(StrFunctCase.funct_folder_key).subquery()
        query = FunctTestCaseDao._folder_query(funct_project_key, funct_branch_key).add_columns(
            func.coalesce(counts.c.case_count, 0)
        ).outerjoin(counts, counts.c.funct_folder_key == StrFunctFolder.funct_folder_key)
        async with async_session() as session:
            result = await session.execute(query)
            return result.all()

    @staticmethod
    async def add_funct_case_folder(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_folder_parent_key: str, funct_folder_name: str) -> dict:
        try:
            async with async_session() as session:
                funct_project = StrFunctFolder(
                    funct_project_key=funct_project_key,
                    funct_branch_key=funct_branch_key,
                    funct_folder_key=funct_folder_key,
                    funct_folder_parent_key=funct_folder_parent_key,
                    funct_folder_name=funct_folder_name
                )
                session.add(funct_project)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            return {"msg": "新增失败"}

    @staticmethod
    async def edit_funct_case_folder(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_folder_parent_key: str, funct_folder_name: str) -> dict:
        try:
            async with async_session() as session:
                e_sql = update(StrFunctFolder).where(
                    and_(
                        StrFunctFolder.funct_project_key == funct_project_key,
                        StrFunctFolder.funct_branch_key == funct_branch_key,
                        StrFunctFolder.funct_folder_key == funct_folder_key,
                        StrFunctFolder.funct_folder_parent_key == funct_folder_parent_key
                    )
                ).values(
                    funct_folder_name=funct_folder_name
                )
                await session.execute(e_sql)
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            return {"msg": "编辑失败"}

    @staticmethod
    async def add_funct_case(funct_cases_list: List[dict], user_key: str):
        try:
            async with async_session() as session:
                for item in funct_cases_list:
                    case_set_key = await FunctTestCaseDao._get_or_create_manual_case_set(session, item, user_key)
                    latest_zentao_case_id = item.get("latest_zentao_case_id") or item.get("funct_case_to_zentao_case")
                    if latest_zentao_case_id == "0":
                        latest_zentao_case_id = None
                    case_temp = StrFunctCase(
                        funct_project_key=item.get("funct_project_key"),
                        funct_branch_key=item.get("funct_branch_key"),
                        funct_folder_key=item.get("funct_folder_key"),
                        case_set_key=case_set_key,
                        funct_case_key=item.get("funct_case_key") or str(uuid.uuid4()),
                        funct_case_name=item.get("funct_case_name"),
                        funct_case_priority=item.get("funct_case_priority"),
                        funct_case_precondition=item.get("funct_case_precondition"),
                        funct_case_step=FunctTestCaseDao._json_text(item.get("funct_case_step")),
                        funct_case_status=item.get("funct_case_status"),
                        funct_case_belong_to_product=item.get("funct_case_belong_to_product"),
                        funct_case_belong_to_story=item.get("funct_case_belong_to_story"),
                        inherit_status=item.get("inherit_status") or "own",
                        latest_zentao_case_id=latest_zentao_case_id,
                        zentao_sync_status="已同步" if latest_zentao_case_id else ("继承待同步" if (item.get("inherit_status") or "own") == "inherited" else "未同步"),
                        user_key=user_key,
                        updated_by=user_key,
                    )
                    session.add(case_temp)
                    await session.flush()
                    version_key = await FunctTestCaseDao._add_case_version(
                        session,
                        case_temp,
                        user_key,
                        item.get("version_type") or "manual_create",
                        item.get("change_reason") or "新增用例",
                        agent_context_json=(
                            FunctTestCaseDao._json_text(item.get("agent_context_json"))
                            if item.get("agent_context_json") else None
                        ),
                        source_snapshot_json=(
                            FunctTestCaseDao._json_text(item.get("source_snapshot_json"))
                            if item.get("source_snapshot_json") else None
                        ),
                    )
                    case_temp.current_version_key = version_key
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            print(e)
            return {
                "msg": "新增失败",
                "error_code": "DATABASE_ERROR",
                "error_message": str(e),
            }

    @staticmethod
    async def change_case_validity(
            funct_project_key: str, funct_branch_key: str, targets: dict, *,
            expected_status: str, target_status: str, version_type: str, reason: str, user_key: str,
    ) -> dict:
        failures = []
        async with async_session() as session:
            # 同一批按主键顺序加锁，校验列表快照，防止覆盖其他人的编辑。
            result = await session.execute(select(StrFunctCase).where(
                StrFunctCase.funct_project_key == funct_project_key,
                StrFunctCase.funct_branch_key == funct_branch_key,
                StrFunctCase.funct_case_key.in_(list(targets)),
                StrFunctCase.is_delete == 0,
            ).order_by(StrFunctCase.funct_case_key).with_for_update())
            cases = {item.funct_case_key: item for item in result.scalars().all()}
            valid = []
            for key, (folder_key, base_version_key) in targets.items():
                item = cases.get(key)
                if not item or item.funct_folder_key != folder_key:
                    error = "用例不存在或所属模块已变更"
                elif item.funct_case_status != expected_status:
                    error = f"当前状态为{item.funct_case_status}，仅支持{expected_status}用例"
                elif item.current_version_key != base_version_key:
                    error = "用例版本已变化，请刷新后确认"
                else:
                    valid.append(item)
                    continue
                failures.append({"funct_case_key": key, "reason": error})

            if valid:
                # 一次取出这批用例的版本号，和当前快照一起提交。
                versions = await session.execute(select(
                    StrFunctCaseVersion.funct_case_key, func.max(StrFunctCaseVersion.version_no)
                ).where(
                    StrFunctCaseVersion.funct_case_key.in_([item.funct_case_key for item in valid])
                ).group_by(StrFunctCaseVersion.funct_case_key))
                latest = dict(versions.all())
                now = datetime.now()
                for item in valid:
                    item.funct_case_status = target_status
                    item.updated_by = user_key
                    item.updated_at = now
                    item.current_version_key = await FunctTestCaseDao._add_case_version(
                        session, item, user_key, version_type, reason,
                        version_no=latest.get(item.funct_case_key, 0) + 1,
                    )
                await session.commit()
        return {"changed_count": len(valid), "failures": failures}

    @staticmethod
    async def del_funct_case(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_case_key: str, user_key: str):
        try:
            async with async_session() as session:
                query = select(StrFunctCase).where(and_(
                    StrFunctCase.funct_project_key == funct_project_key,
                    StrFunctCase.funct_branch_key == funct_branch_key,
                    StrFunctCase.funct_folder_key == funct_folder_key,
                    StrFunctCase.funct_case_key == funct_case_key,
                    StrFunctCase.is_delete == 0,
                )).with_for_update()
                result = await session.execute(query)
                case = result.scalars().first()
                if not case:
                    return {"msg": "删除失败"}
                if case.funct_case_status == "失效":
                    return {"msg": "失效用例请先重新启用"}
                case.funct_case_status = "废弃"
                case.deprecated_reason = "页面标记废弃"
                case.deprecated_at = datetime.now()
                case.deprecated_by = user_key
                case.updated_by = user_key
                case.updated_at = datetime.now()
                version_key = await FunctTestCaseDao._add_case_version(
                    session,
                    case,
                    user_key,
                    "deprecated",
                    "页面标记废弃",
                )
                case.current_version_key = version_key
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def edit_funct_case(funct_case: dict, user_key: str):
        try:
            async with async_session() as session:
                query = select(StrFunctCase).where(
                    and_(
                        StrFunctCase.funct_case_key == funct_case.get("funct_case_key"),
                        StrFunctCase.is_delete == 0,
                    )
                ).with_for_update()
                result = await session.execute(query)
                case = result.scalars().first()
                if not case:
                    return {"msg": "编辑失败"}
                if case.funct_case_status == "失效" or funct_case.get("funct_case_status") == "失效":
                    return {"msg": "请通过标记失效或重新启用变更用例有效性"}
                case.funct_case_name = funct_case.get("funct_case_name")
                case.funct_case_priority = funct_case.get("funct_case_priority")
                case.funct_case_precondition = funct_case.get("funct_case_precondition")
                case.funct_case_step = FunctTestCaseDao._json_text(funct_case.get("funct_case_step"))
                case.funct_case_status = funct_case.get("funct_case_status") or case.funct_case_status
                case.funct_case_belong_to_story = funct_case.get("funct_case_belong_to_story")
                case.updated_by = user_key
                case.updated_at = datetime.now()
                if case.inherit_status == "inherited":
                    case.zentao_sync_status = "继承待同步"
                elif case.latest_zentao_case_id:
                    case.zentao_sync_status = "待更新"
                else:
                    case.zentao_sync_status = "未同步"
                version_key = await FunctTestCaseDao._add_case_version(
                    session,
                    case,
                    user_key,
                    funct_case.get("version_type") or "manual_edit",
                    funct_case.get("change_reason") or "编辑用例",
                )
                case.current_version_key = version_key
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            print(e)
            return {"msg": "编辑失败"}

    @staticmethod
    async def get_funct_case_by_key(funct_case_key: str):
        async with async_session() as session:
            query = select(StrFunctCase).where(and_(
                StrFunctCase.funct_case_key == funct_case_key,
                StrFunctCase.is_delete == 0,
            ))
            result = await session.execute(query)
            return result.scalars().first()

    @staticmethod
    async def update_zentao_sync_result(
            funct_case_key: str,
            sync_status: str,
            sync_error: str = "",
            latest_zentao_case_id: str = None,
            inherit_status: str = None,
            synced_at: datetime = None,
    ):
        async with async_session() as session:
            query = select(StrFunctCase).where(and_(
                StrFunctCase.funct_case_key == funct_case_key,
                StrFunctCase.is_delete == 0,
            ))
            result = await session.execute(query)
            case = result.scalars().first()
            if not case:
                return
            case.zentao_sync_status = sync_status
            case.zentao_sync_error = sync_error or ""
            case.zentao_synced_at = synced_at
            if latest_zentao_case_id:
                case.latest_zentao_case_id = latest_zentao_case_id
            if inherit_status:
                case.inherit_status = inherit_status
            case.updated_at = datetime.now()
            await session.commit()

    @staticmethod
    async def get_branch_cases_for_execution_sync(funct_project_key: str, funct_branch_key: str):
        async with async_session() as session:
            query = select(StrFunctCase).where(and_(
                StrFunctCase.funct_project_key == funct_project_key,
                StrFunctCase.funct_branch_key == funct_branch_key,
                StrFunctCase.is_delete == 0,
                StrFunctCase.zentao_sync_status == "已同步",
                StrFunctCase.latest_zentao_case_id.isnot(None),
                StrFunctCase.latest_zentao_case_id != "",
                StrFunctCase.funct_case_status.notin_(["失效", "废弃"]),
            )).order_by(StrFunctCase.created_at)
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def update_execution_sync_result(
            funct_case_key: str,
            execution_status: str,
            execution_raw_json: str,
            execution_synced_at: datetime,
    ):
        async with async_session() as session:
            query = select(StrFunctCase).where(and_(
                StrFunctCase.funct_case_key == funct_case_key,
                StrFunctCase.is_delete == 0,
            ))
            result = await session.execute(query)
            case = result.scalars().first()
            if not case:
                return
            case.zentao_execution_status = execution_status
            case.zentao_execution_raw_json = execution_raw_json
            case.zentao_execution_synced_at = execution_synced_at
            case.updated_at = datetime.now()
            await session.commit()

    @staticmethod
    async def get_funct_cases(funct_project_key:str,funct_branch_key:str, funct_folder_keys: List[str], current_page: int, current_count: int,
                              funct_case_name: str = None, quick_keyword: str = None, funct_case_status: str = None, funct_case_priority: int = None,
                              creator: str = None, created_at_start: datetime = None, created_at_end: datetime = None,
                              zentao_sync_status: str = None, zentao_execution_status: str = None) -> dict:
        async with async_session() as session:
            creator_user = aliased(StrSysUser)
            deprecated_user = aliased(StrSysUser)
            query = select(StrFunctCase.funct_project_key,StrFunctCase.funct_branch_key,StrFunctCase.funct_folder_key,
                           StrFunctCase.funct_case_key,StrFunctCase.funct_case_name,StrFunctCase.funct_case_priority,
                           StrFunctCase.funct_case_belong_to_story,StrFunctCase.funct_case_precondition,StrFunctCase.funct_case_step,
                           StrFunctCase.funct_case_status,StrFunctCase.funct_case_belong_to_product,
                           StrFunctCase.case_set_key,StrFunctCase.current_version_key,StrFunctCase.inherit_status,
                           StrFunctCaseSet.case_set_title, StrFunctCaseSet.created_source, StrFunctCaseSet.agent_provider,
                           StrFunctCase.latest_zentao_case_id,StrFunctCase.zentao_sync_status,
                           StrFunctCase.zentao_execution_status,StrFunctCase.deprecated_reason,StrFunctCase.deprecated_by,
                           StrFunctCase.zentao_execution_synced_at, StrFunctCase.zentao_execution_raw_json,
                           StrFunctCase.created_at,StrFunctCase.updated_at,
                           StrFunctCase.user_key,
                           creator_user.nickname.label("nickname"),
                           creator_user.username.label("username"),
                           deprecated_user.nickname.label("deprecated_by_name")).join(
                creator_user, StrFunctCase.user_key == creator_user.user_key, isouter=True
            ).join(
                deprecated_user, StrFunctCase.deprecated_by == deprecated_user.user_key, isouter=True
            ).join(
                StrFunctCaseSet, StrFunctCase.case_set_key == StrFunctCaseSet.case_set_key, isouter=True
            ).where(and_(
                StrFunctCase.funct_project_key == funct_project_key,
                StrFunctCase.funct_branch_key == funct_branch_key,
                StrFunctCase.funct_folder_key.in_(funct_folder_keys),
                StrFunctCase.is_delete == 0
            )).order_by(
                # 分页前依次排正常、失效、废弃用例，同一创建时间按唯一键稳定排序。
                case({"失效": 1, "废弃": 2}, value=StrFunctCase.funct_case_status, else_=0),
                desc(StrFunctCase.created_at),
                StrFunctCase.funct_case_key,
            )
            query = FunctTestCaseDao._apply_case_filters(
                query,
                creator_nickname_col=creator_user.nickname,
                creator_username_col=creator_user.username,
                creator_user_key_col=StrFunctCase.user_key,
                funct_case_name=funct_case_name,
                quick_keyword=quick_keyword,
                funct_case_status=funct_case_status,
                funct_case_priority=funct_case_priority,
                creator=creator,
                created_at_start=created_at_start,
                created_at_end=created_at_end,
                zentao_sync_status=zentao_sync_status,
                zentao_execution_status=zentao_execution_status,
            )
            if current_page > 0 and current_count > 0:
                query = query.offset(
                    (current_page - 1) * current_count).limit(current_count)
            result = await session.execute(query)
            rows = result.mappings().all()
        return [
            {
                **dict(row),
                "nickname": row.get("nickname") or row.get("username") or row.get("user_key") or "",
                "deprecated_by_name": row.get("deprecated_by_name") or row.get("deprecated_by") or "",
                "funct_case_to_zentao_case": row.get("latest_zentao_case_id") or "0",
                "funct_case_source_demand": "",
                "funct_case_source_ai": "",
                "funct_case_source_xmind": "",
            }
            for row in rows
        ]

    @staticmethod
    async def get_funct_cases_count(funct_project_key:str,funct_branch_key:str, funct_folder_keys: List[str],
                                    funct_case_name: str = None, quick_keyword: str = None, funct_case_status: str = None, funct_case_priority: int = None,
                                    creator: str = None, created_at_start: datetime = None, created_at_end: datetime = None,
                                    zentao_sync_status: str = None, zentao_execution_status: str = None):
        async with async_session() as session:
            creator_user = aliased(StrSysUser)
            query = select(func.count(StrFunctCase.funct_case_key)).select_from(StrFunctCase).join(
                creator_user, StrFunctCase.user_key == creator_user.user_key, isouter=True
            ).where(and_(
                StrFunctCase.funct_project_key == funct_project_key,
                StrFunctCase.funct_branch_key == funct_branch_key,
                StrFunctCase.funct_folder_key.in_(funct_folder_keys),
                StrFunctCase.is_delete == 0
            ))
            query = FunctTestCaseDao._apply_case_filters(
                query,
                creator_nickname_col=creator_user.nickname,
                creator_username_col=creator_user.username,
                creator_user_key_col=StrFunctCase.user_key,
                funct_case_name=funct_case_name,
                quick_keyword=quick_keyword,
                funct_case_status=funct_case_status,
                funct_case_priority=funct_case_priority,
                creator=creator,
                created_at_start=created_at_start,
                created_at_end=created_at_end,
                zentao_sync_status=zentao_sync_status,
                zentao_execution_status=zentao_execution_status,
            )
            result = await session.execute(query)
            cases_count = result.one()
        return cases_count

    @staticmethod
    async def get_user_preference(user_key: str) -> dict:
        async with async_session() as session:
            result = await session.execute(select(StrSysUser.user_preference).where(StrSysUser.user_key == user_key))
            preference = result.scalar_one_or_none()
        return preference or {}

    @staticmethod
    async def get_deprecated_zentao_cleanup_candidates(funct_project_key: str, funct_branch_key: str):
        async with async_session() as session:
            creator_user = aliased(StrSysUser)
            query = select(
                StrFunctCase,
                StrFunctFolder.funct_folder_name,
                creator_user.nickname,
                creator_user.username,
            ).join(
                StrFunctFolder,
                StrFunctCase.funct_folder_key == StrFunctFolder.funct_folder_key,
                isouter=True,
            ).join(
                creator_user,
                StrFunctCase.user_key == creator_user.user_key,
                isouter=True,
            ).where(and_(
                StrFunctCase.funct_project_key == funct_project_key,
                StrFunctCase.funct_branch_key == funct_branch_key,
                StrFunctCase.is_delete == 0,
                StrFunctCase.funct_case_status == "废弃",
                StrFunctCase.latest_zentao_case_id.isnot(None),
                StrFunctCase.latest_zentao_case_id != "",
            )).order_by(StrFunctCase.created_at)
            result = await session.execute(query)
            return result.all()

    @staticmethod
    async def create_cleanup_batch(batch: StrFunctCaseCleanupBatch, items: List[StrFunctCaseCleanupItem]):
        async with async_session() as session:
            session.add(batch)
            session.add_all(items)
            await session.commit()

    @staticmethod
    async def get_cleanup_batch(cleanup_batch_key: str, user_key: str):
        async with async_session() as session:
            result = await session.execute(select(StrFunctCaseCleanupBatch).where(and_(
                StrFunctCaseCleanupBatch.cleanup_batch_key == cleanup_batch_key,
                StrFunctCaseCleanupBatch.created_by == user_key,
                StrFunctCaseCleanupBatch.is_delete == 0,
            )))
            return result.scalars().first()

    @staticmethod
    async def get_cleanup_batch_items(cleanup_batch_key: str, current_page: int = 1, current_count: int = 100):
        async with async_session() as session:
            count_result = await session.execute(select(func.count(StrFunctCaseCleanupItem.cleanup_item_key)).where(
                StrFunctCaseCleanupItem.cleanup_batch_key == cleanup_batch_key
            ))
            total_count = count_result.scalar_one()
            query = select(StrFunctCaseCleanupItem).where(
                StrFunctCaseCleanupItem.cleanup_batch_key == cleanup_batch_key
            ).order_by(StrFunctCaseCleanupItem.created_at)
            if current_page > 0 and current_count > 0:
                query = query.offset((current_page - 1) * current_count).limit(current_count)
            result = await session.execute(query)
            return total_count, result.scalars().all()

    @staticmethod
    async def claim_cleanup_batch(cleanup_batch_key: str, user_key: str):
        async with async_session() as session:
            result = await session.execute(select(StrFunctCaseCleanupBatch).where(and_(
                StrFunctCaseCleanupBatch.cleanup_batch_key == cleanup_batch_key,
                StrFunctCaseCleanupBatch.created_by == user_key,
                StrFunctCaseCleanupBatch.is_delete == 0,
            )).with_for_update())
            batch = result.scalars().first()
            if not batch:
                return None, "清理批次不存在或无权操作"
            if batch.status != "previewed":
                return None, f"当前批次状态为 {batch.status}，不能重复执行"
            now = datetime.now()
            batch.status = "running"
            batch.confirmed_by = user_key
            batch.confirmed_at = now
            batch.started_at = now
            batch.updated_at = now
            await session.commit()
            return batch, None

    @staticmethod
    async def update_cleanup_item(cleanup_item_key: str, status: str, message: str = ""):
        async with async_session() as session:
            result = await session.execute(select(StrFunctCaseCleanupItem).where(
                StrFunctCaseCleanupItem.cleanup_item_key == cleanup_item_key
            ))
            item = result.scalars().first()
            if not item:
                return
            item.status = status
            item.message = message or ""
            item.executed_at = datetime.now()
            item.updated_at = datetime.now()
            await session.commit()

    @staticmethod
    async def mark_case_zentao_cleaned(funct_case_key: str):
        async with async_session() as session:
            result = await session.execute(select(StrFunctCase).where(and_(
                StrFunctCase.funct_case_key == funct_case_key,
                StrFunctCase.is_delete == 0,
            )))
            case = result.scalars().first()
            if not case:
                return
            case.latest_zentao_case_id = None
            case.zentao_sync_status = "已清理"
            case.zentao_sync_error = ""
            case.updated_at = datetime.now()
            await session.commit()

    @staticmethod
    async def finish_cleanup_batch(cleanup_batch_key: str, success_count: int, already_absent_count: int,
                                   skipped_count: int, fail_count: int, message: str = ""):
        async with async_session() as session:
            result = await session.execute(select(StrFunctCaseCleanupBatch).where(
                StrFunctCaseCleanupBatch.cleanup_batch_key == cleanup_batch_key
            ))
            batch = result.scalars().first()
            if not batch:
                return
            batch.success_count = success_count
            batch.already_absent_count = already_absent_count
            batch.skipped_count = skipped_count
            batch.fail_count = fail_count
            batch.status = "completed" if fail_count == 0 else "partial_failed"
            batch.message = message or ""
            batch.finished_at = datetime.now()
            batch.updated_at = datetime.now()
            await session.commit()
