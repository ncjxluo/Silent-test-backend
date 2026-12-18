# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 13:17
# @Author  : lwc
# @File    : funct_testcase_services.py
# @Description :
import json
import logging
from datetime import datetime

from app.dao.message_center.message_dao import MessageDao
from app.dao.test_resource.funct_case_sync_log_dao import FunctCaseSyncLogDao
from app.dao.test_resource.funct_testcase_dao import FunctBranchCreationError, FunctTestCaseDao
from app.schemas.test_resource.funct_testcase_schema import ChangeCaseValidityRequest
import uuid
from app.models.str_funct_case_sync_log import StrFunctCaseSyncLog
from app.models.str_funct_case_sync_log_detail import StrFunctCaseSyncLogDetail
from app.models.str_funct_case_cleanup_batch import StrFunctCaseCleanupBatch
from app.models.str_funct_case_cleanup_item import StrFunctCaseCleanupItem
from app.dao.systems.zentaousers_dao import ZentaoUserDao
from app.utils.zentao_client import ZentaoClient
from typing import List
from itertools import groupby
from app.utils.my_util import is_empty
from app.utils.send_message import send_mes


logger = logging.getLogger(__name__)


class FunctCaseService:
    SYNC_STATUS_UNSYNCED = "未同步"
    SYNC_STATUS_INHERITED_PENDING = "继承待同步"
    SYNC_STATUS_SYNCED = "已同步"
    SYNC_STATUS_PENDING_UPDATE = "待更新"
    SYNC_STATUS_FAILED = "同步失败"
    SYNC_STATUS_CLEANED = "已清理"

    EXECUTION_STATUS_UNKNOWN = "未同步"
    EXECUTION_STATUS_NOT_RUN = "未执行"
    EXECUTION_STATUS_PASS = "通过"
    EXECUTION_STATUS_FAIL = "失败"
    EXECUTION_STATUS_BLOCK = "阻塞"


    @staticmethod
    async def add_funct_case_project(funct_project_name: str, funct_project_desc: str,
                                      is_default: int, zentao_product_id: str, zentao_product_name: str) -> dict:
        project_key = str(uuid.uuid4())
        data = await FunctTestCaseDao.add_funct_case_project(
            project_key, funct_project_name, funct_project_desc, is_default,
            zentao_product_id, zentao_product_name,
        )
        return data

    @staticmethod
    async def edit_funct_case_project(funct_project_key: str, funct_project_name: str, funct_project_desc: str,
                                      is_default: int, zentao_product_id: str, zentao_product_name: str) -> dict:
        project = await FunctTestCaseDao.get_funct_case_project_by_key(funct_project_key)
        if not project:
            return {"msg": "项目不存在"}
        if str(project.zentao_product_id or "") != str(zentao_product_id or ""):
            case_count = await FunctTestCaseDao.count_funct_cases_by_project(funct_project_key)
            if case_count > 0:
                return {"msg": "项目已有功能用例，不能修改禅道产品绑定"}
        data = await FunctTestCaseDao.edit_funct_case_project(
            funct_project_key, funct_project_name, funct_project_desc, is_default,
            zentao_product_id, zentao_product_name,
        )
        return data

    @staticmethod
    async def del_funct_case_project(funct_project_key: str) -> dict:
        data = await FunctTestCaseDao.del_funct_case_project(funct_project_key)
        return data

    @staticmethod
    async def get_funct_case_project() -> dict:
        data = await FunctTestCaseDao.get_funct_case_project()
        return {"funct_case_projects": data}

    @staticmethod
    async def add_funct_case_branch(funct_project_key: str) -> dict:
        try:
            return await FunctTestCaseDao.create_master_branch_if_absent(
                funct_project_key, str(uuid.uuid4())
            )
        except FunctBranchCreationError as exc:
            return {"error_code": exc.error_code, "message": str(exc)}
        except Exception:
            logger.exception("创建功能项目 master 分支失败，project_key=%s", funct_project_key)
            return {"error_code": "DATABASE_ERROR", "message": "创建 master 分支失败，请稍后重试"}

    @staticmethod
    async def get_funct_case_branch(funct_project_key: str) -> dict:
        data = await FunctTestCaseDao.get_funct_case_branch(funct_project_key)
        return {"funct_case_branchs": data}


    @staticmethod
    async def get_funct_case_folders(funct_project_key: str, funct_branch_key: str) -> dict:
        rows = await FunctTestCaseDao.get_folders_with_case_counts(funct_project_key, funct_branch_key)
        return {"funct_case_folders": FunctCaseService.build_tree(rows)}

    @staticmethod
    def build_tree(rows) -> list[dict]:
        # DAO 已按 id 排序。按父节点分组，汇总时每个模块只访问一次。
        children_by_parent = {}
        for folder, count in rows:
            children_by_parent.setdefault(folder.funct_folder_parent_key, []).append({
                "funct_folder_key": folder.funct_folder_key,
                "funct_folder_parent_key": folder.funct_folder_parent_key,
                "funct_folder_name": folder.funct_folder_name,
                "case_count": count,
            })

        def build_children(parent_key):
            nodes = children_by_parent.get(parent_key, [])
            for node in nodes:
                children = build_children(node["funct_folder_key"])
                node["children"] = children
                node["case_count"] += sum(child["case_count"] for child in children)
            return nodes

        return build_children("0")

    @staticmethod
    def collect_folder_scope(folder_list, root_folder_key: str, include_descendants: bool) -> List[str]:
        """返回当前模块；需要汇总时再追加所有后代模块。"""
        if not root_folder_key:
            return []
        if not include_descendants:
            return [root_folder_key]

        children_by_parent = {}
        for folder in folder_list:
            children_by_parent.setdefault(folder.funct_folder_parent_key, []).append(folder.funct_folder_key)

        folder_keys = []
        visited = set()
        pending = [root_folder_key]
        while pending:
            folder_key = pending.pop()
            if not folder_key or folder_key in visited:
                continue
            visited.add(folder_key)
            folder_keys.append(folder_key)
            pending.extend(children_by_parent.get(folder_key, []))
        return folder_keys

    @staticmethod
    async def add_funct_case_folder(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_folder_parent_key: str, funct_folder_name: str) -> dict:
        data = await FunctTestCaseDao.add_funct_case_folder(funct_project_key, funct_branch_key, funct_folder_key, funct_folder_parent_key, funct_folder_name)
        return data

    @staticmethod
    async def edit_funct_case_folder(funct_project_key: str, funct_branch_key: str, funct_folder_key: str,
                                    funct_folder_parent_key: str, funct_folder_name: str) -> dict:
        data = await FunctTestCaseDao.edit_funct_case_folder(funct_project_key, funct_branch_key, funct_folder_key,
                                                            funct_folder_parent_key, funct_folder_name)
        return data

    @staticmethod
    async def get_funct_cases(funct_project_key:str,funct_branch_key:str, funct_folder_key:str, current_page: int, current_count: int,
                              funct_case_name: str = None, quick_keyword: str = None, funct_case_status: str = None, funct_case_priority: int = None,
                              creator: str = None, created_at_start: datetime = None, created_at_end: datetime = None,
                              include_descendants: bool = False, zentao_sync_status: str = None,
                              zentao_execution_status: str = None) -> dict:
        folder_keys = [funct_folder_key] if funct_folder_key else []
        if include_descendants:
            folders = await FunctTestCaseDao.get_funct_case_folder(funct_project_key, funct_branch_key)
            folder_keys = FunctCaseService.collect_folder_scope(folders, funct_folder_key, True)
        if not folder_keys:
            return {"total_count": 0, "funct_cases": []}
        data = await FunctTestCaseDao.get_funct_cases(
            funct_project_key,funct_branch_key, folder_keys, current_page, current_count,
            funct_case_name=funct_case_name, quick_keyword=quick_keyword, funct_case_status=funct_case_status,
            funct_case_priority=funct_case_priority, creator=creator,
            created_at_start=created_at_start, created_at_end=created_at_end,
            zentao_sync_status=zentao_sync_status, zentao_execution_status=zentao_execution_status,
        )
        count = await FunctTestCaseDao.get_funct_cases_count(
            funct_project_key,funct_branch_key, folder_keys,
            funct_case_name=funct_case_name, quick_keyword=quick_keyword, funct_case_status=funct_case_status,
            funct_case_priority=funct_case_priority, creator=creator,
            created_at_start=created_at_start, created_at_end=created_at_end,
            zentao_sync_status=zentao_sync_status, zentao_execution_status=zentao_execution_status,
        )
        return {"total_count": count[0], "funct_cases": data}

    @staticmethod
    async def add_funct_case(funct_cases_list: List[dict], user_key: str) -> dict:
        product_cache = {}
        for item in funct_cases_list:
            if item.get("funct_case_status") == "失效":
                return {"msg": "仅定稿用例可标记失效"}
            project_key = item.get("funct_project_key")
            if not project_key:
                return {"msg": "新增失败：缺少功能项目"}
            if project_key not in product_cache:
                project = await FunctTestCaseDao.get_funct_case_project_by_key(project_key)
                if not project:
                    return {"msg": "新增失败：功能项目不存在"}
                if not project.zentao_product_id:
                    return {"msg": "新增失败：当前功能项目未绑定禅道产品"}
                product_cache[project_key] = project.zentao_product_id
            # 产品归属由功能项目统一决定，忽略客户端传入的值。
            item["funct_case_belong_to_product"] = product_cache[project_key]
        res = await FunctTestCaseDao.add_funct_case(funct_cases_list, user_key)
        final_case_keys = [
            item.get("funct_case_key") for item in funct_cases_list
            if item.get("funct_case_status") == "定稿" and item.get("funct_case_key")
        ]
        sync_result = await FunctCaseService._sync_cases_to_zentao(
            final_case_keys,
            user_key,
            trigger_source="page",
            trigger_action="save_final",
            sync_scope="single_case" if len(final_case_keys) <= 1 else "manual_cases",
        )
        if sync_result:
            res["zentao_sync_result"] = sync_result
        return res

    @staticmethod
    async def change_case_validity(request: ChangeCaseValidityRequest, user_key: str) -> dict:
        # 仅变更 STR 用例有效性，不走保存定稿、禅道同步或废弃流程。
        invalidate = request.action == "invalidate"
        action = "标记失效" if invalidate else "重新启用"
        return await FunctTestCaseDao.change_case_validity(
            request.funct_project_key, request.funct_branch_key,
            {item.funct_case_key: (item.funct_folder_key, item.base_version_key) for item in request.items},
            expected_status="定稿" if invalidate else "失效",
            target_status="失效" if invalidate else "定稿",
            version_type="invalidated" if invalidate else "reactivated",
            reason=f"{action}：{request.reason}" if request.reason else action,
            user_key=user_key,
        )

    @staticmethod
    async def del_funct_case(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_case_key: str, zentao_case_key: str, user_key: str):
        # STR 不直接删除禅道用例；页面删除语义改为标记废弃。
        # 禅道中的废弃/删除由有权限的管理者根据 STR 废弃状态处理。
        res = await FunctTestCaseDao.del_funct_case(funct_project_key, funct_branch_key, funct_folder_key, funct_case_key, user_key)
        return res

    @staticmethod
    async def _can_cleanup_deprecated_zentao_cases(user_key: str) -> bool:
        preference = await FunctTestCaseDao.get_user_preference(user_key)
        return str(preference.get("funct_case_cleanup_deprecated") or "") == "1"

    @staticmethod
    def _cleanup_item_payload(item: StrFunctCaseCleanupItem) -> dict:
        return {
            "cleanup_item_key": item.cleanup_item_key,
            "funct_case_key": item.funct_case_key,
            "funct_folder_key": item.funct_folder_key,
            "funct_folder_name": item.funct_folder_name_snapshot or "-",
            "funct_case_name": item.funct_case_name_snapshot,
            "case_creator_name": item.case_creator_name_snapshot or item.case_creator_key or "-",
            "zentao_case_id": item.zentao_case_id,
            "source_sync_status": item.source_sync_status or "未同步",
            "status": item.status,
            "message": item.message or "",
            "executed_at": item.executed_at,
        }

    @staticmethod
    async def preview_cleanup_deprecated_zentao_cases(funct_project_key: str, funct_branch_key: str, user_key: str) -> dict:
        if not await FunctCaseService._can_cleanup_deprecated_zentao_cases(user_key):
            return {"msg": "当前用户未开通清理禅道废弃用例权限"}

        candidates = await FunctTestCaseDao.get_deprecated_zentao_cleanup_candidates(
            funct_project_key, funct_branch_key
        )
        batch = StrFunctCaseCleanupBatch(
            funct_project_key=funct_project_key,
            funct_branch_key=funct_branch_key,
            candidate_count=len(candidates),
            created_by=user_key,
        )
        items = [
            StrFunctCaseCleanupItem(
                cleanup_batch_key=batch.cleanup_batch_key,
                funct_case_key=case.funct_case_key,
                funct_folder_key=case.funct_folder_key,
                funct_folder_name_snapshot=folder_name,
                funct_case_name_snapshot=case.funct_case_name,
                case_creator_key=case.user_key,
                case_creator_name_snapshot=creator_nickname or creator_username or case.user_key,
                zentao_case_id=str(case.latest_zentao_case_id),
                source_sync_status=case.zentao_sync_status,
            )
            for case, folder_name, creator_nickname, creator_username in candidates
        ]
        await FunctTestCaseDao.create_cleanup_batch(batch, items)
        return {
            "cleanup_batch_key": batch.cleanup_batch_key,
            "candidate_count": batch.candidate_count,
            "status": batch.status,
            "items": [FunctCaseService._cleanup_item_payload(item) for item in items],
        }

    @staticmethod
    async def get_cleanup_batch_items(cleanup_batch_key: str, user_key: str, current_page: int, current_count: int) -> dict:
        if not await FunctCaseService._can_cleanup_deprecated_zentao_cases(user_key):
            return {"msg": "当前用户未开通清理禅道废弃用例权限"}
        batch = await FunctTestCaseDao.get_cleanup_batch(cleanup_batch_key, user_key)
        if not batch:
            return {"msg": "清理批次不存在或无权查看"}
        total_count, items = await FunctTestCaseDao.get_cleanup_batch_items(
            cleanup_batch_key, current_page, current_count
        )
        return {
            "cleanup_batch_key": batch.cleanup_batch_key,
            "status": batch.status,
            "candidate_count": batch.candidate_count,
            "total_count": total_count,
            "items": [FunctCaseService._cleanup_item_payload(item) for item in items],
        }

    @staticmethod
    async def execute_cleanup_deprecated_zentao_cases(cleanup_batch_key: str, user_key: str) -> dict:
        if not await FunctCaseService._can_cleanup_deprecated_zentao_cases(user_key):
            return {"msg": "当前用户未开通清理禅道废弃用例权限"}
        batch, claim_error = await FunctTestCaseDao.claim_cleanup_batch(cleanup_batch_key, user_key)
        if claim_error:
            return {"msg": claim_error}

        _, items = await FunctTestCaseDao.get_cleanup_batch_items(cleanup_batch_key, 0, 0)
        zentao_users = await ZentaoUserDao.get_zentao_one_user(user_key)
        if not zentao_users:
            for item in items:
                await FunctTestCaseDao.update_cleanup_item(item.cleanup_item_key, "failed", "当前用户未绑定禅道账号")
            await FunctTestCaseDao.finish_cleanup_batch(
                cleanup_batch_key, 0, 0, 0, len(items), "当前用户未绑定禅道账号"
            )
            return {"msg": "当前用户未绑定禅道账号", "cleanup_batch_key": cleanup_batch_key}

        client = ZentaoClient(zentao_users[0].get("zentao_username"), zentao_users[0].get("zentao_password"))
        token = await client.get_token()
        if not token:
            for item in items:
                await FunctTestCaseDao.update_cleanup_item(item.cleanup_item_key, "failed", "获取禅道 token 失败")
            await FunctTestCaseDao.finish_cleanup_batch(
                cleanup_batch_key, 0, 0, 0, len(items), "获取禅道 token 失败"
            )
            return {"msg": "获取禅道 token 失败", "cleanup_batch_key": cleanup_batch_key}

        success_count = already_absent_count = skipped_count = fail_count = 0
        for item in items:
            case = await FunctTestCaseDao.get_funct_case_by_key(item.funct_case_key)
            if (
                not case
                or case.funct_case_status != "废弃"
                or str(case.latest_zentao_case_id or "") != str(item.zentao_case_id)
            ):
                skipped_count += 1
                await FunctTestCaseDao.update_cleanup_item(
                    item.cleanup_item_key, "skipped_changed", "STR 用例状态或禅道 Case ID 已变化，未删除"
                )
                continue

            response = await client.del_test_case(token, item.zentao_case_id)
            if response.get("success") or response.get("status_code") == 404:
                if response.get("status_code") == 404:
                    already_absent_count += 1
                    item_status = "already_absent"
                    item_message = "禅道用例已不存在，已完成 STR 关联清理"
                else:
                    success_count += 1
                    item_status = "deleted"
                    item_message = response.get("message") or "删除成功"
                await FunctTestCaseDao.mark_case_zentao_cleaned(item.funct_case_key)
                await FunctTestCaseDao.update_cleanup_item(item.cleanup_item_key, item_status, item_message)
                continue

            fail_count += 1
            await FunctTestCaseDao.update_cleanup_item(
                item.cleanup_item_key, "failed", response.get("message") or "禅道删除失败"
            )

        message = f"禅道废弃用例清理完成：成功 {success_count} 条，已不存在 {already_absent_count} 条，跳过 {skipped_count} 条，失败 {fail_count} 条"
        await FunctTestCaseDao.finish_cleanup_batch(
            cleanup_batch_key, success_count, already_absent_count, skipped_count, fail_count, message
        )
        return {
            "cleanup_batch_key": cleanup_batch_key,
            "candidate_count": len(items),
            "success_count": success_count,
            "already_absent_count": already_absent_count,
            "skipped_count": skipped_count,
            "fail_count": fail_count,
            "msg": message,
        }

    @staticmethod
    async def edit_funct_case(funct_case: dict, user_key: str) -> dict:
        res = await FunctTestCaseDao.edit_funct_case(funct_case, user_key)
        sync_result = None
        if res.get("msg") == "编辑成功" and funct_case.get("funct_case_status") == "定稿" and funct_case.get("funct_case_key"):
            sync_result = await FunctCaseService._sync_cases_to_zentao(
                [funct_case.get("funct_case_key")],
                user_key,
                trigger_source="page",
                trigger_action="save_final",
                sync_scope="single_case",
            )
        if sync_result:
            res["zentao_sync_result"] = sync_result
        return res

    @staticmethod
    def _parse_case_steps(case_steps):
        if not case_steps:
            return []
        if isinstance(case_steps, str):
            try:
                case_steps = json.loads(case_steps)
            except Exception:
                return []
        if not isinstance(case_steps, list):
            return []
        return case_steps

    @staticmethod
    def _build_zentao_case_payload(case) -> dict:
        steps = FunctCaseService._parse_case_steps(case.funct_case_step)
        step_list = []
        for step in steps:
            step_list.append({
                "desc": step.get("desc") or step.get("action") or "",
                "expect": step.get("expect") or "",
            })

        payload = {
            "title": case.funct_case_name,
            "pri": int(case.funct_case_priority or 3),
            "type": "feature",
            "steps": step_list,
        }
        if case.funct_case_precondition:
            payload["precondition"] = case.funct_case_precondition
        if case.funct_case_belong_to_story:
            payload["story"] = case.funct_case_belong_to_story
        return payload

    @staticmethod
    def _extract_zentao_case_id(sync_response: dict):
        if not isinstance(sync_response, dict):
            return None
        if sync_response.get("id"):
            return str(sync_response.get("id"))
        testcase = sync_response.get("testcase")
        if isinstance(testcase, dict) and testcase.get("id"):
            return str(testcase.get("id"))
        data = sync_response.get("data")
        if isinstance(data, dict) and data.get("id"):
            return str(data.get("id"))
        return None

    @staticmethod
    def _json_dump(value):
        if value is None:
            return None
        try:
            return json.dumps(value, ensure_ascii=False)
        except Exception:
            return str(value)

    @staticmethod
    async def _write_sync_detail(
            sync_log_key: str,
            sync_type: str,
            user_key: str,
            case,
            result: str,
            message: str,
            request_json=None,
            response_json=None,
            before_status: str = None,
            after_status: str = None,
            latest_zentao_case_id: str = None,
    ):
        if not case:
            return
        detail = StrFunctCaseSyncLogDetail(
            sync_log_key=sync_log_key,
            funct_project_key=case.funct_project_key,
            funct_branch_key=case.funct_branch_key,
            funct_folder_key=case.funct_folder_key,
            funct_case_key=case.funct_case_key,
            current_version_key=case.current_version_key,
            sync_type=sync_type,
            latest_zentao_case_id=latest_zentao_case_id or case.latest_zentao_case_id,
            result=result,
            message=message,
            request_json=FunctCaseService._json_dump(request_json),
            response_json=FunctCaseService._json_dump(response_json),
            before_status=before_status,
            after_status=after_status,
            created_by=user_key,
        )
        await FunctCaseSyncLogDao.add_sync_log_detail(detail)

    @staticmethod
    async def _sync_single_case_to_zentao(case, user_key: str, sync_log_key: str = None) -> dict:
        if not case:
            return {"funct_case_key": None, "sync_status": FunctCaseService.SYNC_STATUS_FAILED, "message": "未找到功能用例"}
        before_status = case.zentao_sync_status
        if case.funct_case_status != "定稿":
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "case_content", user_key, case, "skip", "非定稿用例无需同步",
                    before_status=before_status, after_status=case.zentao_sync_status,
                )
            return {"funct_case_key": case.funct_case_key, "sync_status": case.zentao_sync_status, "message": "非定稿用例无需同步", "result": "skip"}
        project = await FunctTestCaseDao.get_funct_case_project_by_key(case.funct_project_key)
        product_id = project.zentao_product_id if project else None
        if not product_id:
            await FunctTestCaseDao.update_zentao_sync_result(
                case.funct_case_key,
                sync_status=FunctCaseService.SYNC_STATUS_FAILED,
                sync_error="缺少禅道产品，无法同步",
            )
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "case_content", user_key, case, "fail", "缺少禅道产品，无法同步",
                    before_status=before_status, after_status=FunctCaseService.SYNC_STATUS_FAILED,
                )
            return {"funct_case_key": case.funct_case_key, "sync_status": FunctCaseService.SYNC_STATUS_FAILED, "message": "缺少禅道产品，无法同步", "result": "fail"}

        zentao_user = await ZentaoUserDao.get_zentao_one_user(user_key)
        if not zentao_user:
            await FunctTestCaseDao.update_zentao_sync_result(
                case.funct_case_key,
                sync_status=FunctCaseService.SYNC_STATUS_FAILED,
                sync_error="当前用户未绑定禅道账号",
            )
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "case_content", user_key, case, "fail", "当前用户未绑定禅道账号",
                    before_status=before_status, after_status=FunctCaseService.SYNC_STATUS_FAILED,
                )
            return {"funct_case_key": case.funct_case_key, "sync_status": FunctCaseService.SYNC_STATUS_FAILED, "message": "当前用户未绑定禅道账号", "result": "fail"}

        z_client = ZentaoClient(zentao_user[0].get("zentao_username"), zentao_user[0].get("zentao_password"))
        token = await z_client.get_token()
        if not token:
            await FunctTestCaseDao.update_zentao_sync_result(
                case.funct_case_key,
                sync_status=FunctCaseService.SYNC_STATUS_FAILED,
                sync_error="获取禅道 token 失败",
            )
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "case_content", user_key, case, "fail", "获取禅道 token 失败",
                    before_status=before_status, after_status=FunctCaseService.SYNC_STATUS_FAILED,
                )
            return {"funct_case_key": case.funct_case_key, "sync_status": FunctCaseService.SYNC_STATUS_FAILED, "message": "获取禅道 token 失败", "result": "fail"}

        payload = FunctCaseService._build_zentao_case_payload(case)
        try:
            if case.inherit_status == "inherited" or not case.latest_zentao_case_id:
                sync_response = await z_client.create_test_case(token, product_id, payload)
                latest_case_id = FunctCaseService._extract_zentao_case_id(sync_response)
                if not latest_case_id:
                    raise ValueError(sync_response.get("message") if isinstance(sync_response, dict) else "创建禅道用例失败")
                await FunctTestCaseDao.update_zentao_sync_result(
                    case.funct_case_key,
                    sync_status=FunctCaseService.SYNC_STATUS_SYNCED,
                    sync_error="",
                    latest_zentao_case_id=latest_case_id,
                    inherit_status="own",
                    synced_at=datetime.now(),
                )
                if sync_log_key:
                    await FunctCaseService._write_sync_detail(
                        sync_log_key, "case_content", user_key, case, "success", f"已创建禅道用例 {latest_case_id}",
                        request_json=payload, response_json=sync_response,
                        before_status=before_status, after_status=FunctCaseService.SYNC_STATUS_SYNCED,
                        latest_zentao_case_id=latest_case_id,
                    )
                return {"funct_case_key": case.funct_case_key, "sync_status": FunctCaseService.SYNC_STATUS_SYNCED, "message": f"已创建禅道用例 {latest_case_id}", "latest_zentao_case_id": latest_case_id, "result": "success"}

            sync_response = await z_client.edit_test_case(token, case.latest_zentao_case_id, payload)
            latest_case_id = FunctCaseService._extract_zentao_case_id(sync_response) or case.latest_zentao_case_id
            await FunctTestCaseDao.update_zentao_sync_result(
                case.funct_case_key,
                sync_status=FunctCaseService.SYNC_STATUS_SYNCED,
                sync_error="",
                latest_zentao_case_id=latest_case_id,
                synced_at=datetime.now(),
            )
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "case_content", user_key, case, "success", f"已更新禅道用例 {latest_case_id}",
                    request_json=payload, response_json=sync_response,
                    before_status=before_status, after_status=FunctCaseService.SYNC_STATUS_SYNCED,
                    latest_zentao_case_id=latest_case_id,
                )
            return {"funct_case_key": case.funct_case_key, "sync_status": FunctCaseService.SYNC_STATUS_SYNCED, "message": f"已更新禅道用例 {latest_case_id}", "latest_zentao_case_id": latest_case_id, "result": "success"}
        except Exception as e:
            error_message = str(e)
            await FunctTestCaseDao.update_zentao_sync_result(
                case.funct_case_key,
                sync_status=FunctCaseService.SYNC_STATUS_FAILED,
                sync_error=error_message,
            )
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "case_content", user_key, case, "fail", error_message,
                    request_json=payload, response_json={"error": error_message},
                    before_status=before_status, after_status=FunctCaseService.SYNC_STATUS_FAILED,
                )
            return {"funct_case_key": case.funct_case_key, "sync_status": FunctCaseService.SYNC_STATUS_FAILED, "message": error_message, "result": "fail"}

    @staticmethod
    async def _sync_cases_to_zentao(case_keys: List[str], user_key: str, trigger_source: str = "page", trigger_action: str = None, sync_scope: str = "manual_cases"):
        case_keys = [case_key for case_key in case_keys if case_key]
        if not case_keys:
            return None
        cases = []
        for case_key in case_keys:
            case = await FunctTestCaseDao.get_funct_case_by_key(case_key)
            if case:
                cases.append(case)
        if not cases:
            return None

        sync_log = StrFunctCaseSyncLog(
            funct_project_key=cases[0].funct_project_key,
            funct_branch_key=cases[0].funct_branch_key,
            funct_folder_key=cases[0].funct_folder_key if sync_scope != "branch" else None,
            sync_type="case_content",
            sync_scope=sync_scope,
            trigger_source=trigger_source,
            trigger_action=trigger_action,
            total_count=len(case_keys),
            created_by=user_key,
        )
        await FunctCaseSyncLogDao.create_sync_log(sync_log)
        results = []
        for case in cases:
            results.append(await FunctCaseService._sync_single_case_to_zentao(case, user_key, sync_log.sync_log_key))
        success_count = len([item for item in results if item.get("result") == "success"])
        fail_count = len([item for item in results if item.get("result") == "fail"])
        skip_count = len([item for item in results if item.get("result") == "skip"])
        await FunctCaseSyncLogDao.finish_sync_log(
            sync_log.sync_log_key,
            success_count=success_count,
            fail_count=fail_count,
            skip_count=skip_count,
            message=f"共 {len(case_keys)} 条, 成功 {success_count} 条, 失败 {fail_count} 条, 跳过 {skip_count} 条",
        )
        has_failure = fail_count > 0
        return {
            "sync_log_key": sync_log.sync_log_key,
            "sync_status": FunctCaseService.SYNC_STATUS_FAILED if has_failure else FunctCaseService.SYNC_STATUS_SYNCED,
            "results": results,
        }

    @staticmethod
    def _parse_result_datetime(value: str):
        if not value:
            return datetime.min
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, fmt)
            except Exception:
                continue
        return datetime.min

    @staticmethod
    def _map_zentao_case_result(case_result: str) -> str:
        result_map = {
            "pass": FunctCaseService.EXECUTION_STATUS_PASS,
            "fail": FunctCaseService.EXECUTION_STATUS_FAIL,
            "block": FunctCaseService.EXECUTION_STATUS_BLOCK,
            "skip": FunctCaseService.EXECUTION_STATUS_NOT_RUN,
            "n/a": FunctCaseService.EXECUTION_STATUS_NOT_RUN,
            "wait": FunctCaseService.EXECUTION_STATUS_NOT_RUN,
        }
        return result_map.get(str(case_result or "").lower(), FunctCaseService.EXECUTION_STATUS_NOT_RUN)

    @staticmethod
    async def _sync_single_case_execution_status(case, user_key: str, sync_log_key: str = None) -> dict:
        if not case:
            return {"funct_case_key": None, "result": "fail", "message": "未找到功能用例"}
        before_status = case.zentao_execution_status or FunctCaseService.EXECUTION_STATUS_UNKNOWN
        if (case.zentao_sync_status != FunctCaseService.SYNC_STATUS_SYNCED
                or not case.latest_zentao_case_id or case.funct_case_status in ("失效", "废弃")):
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "execution_status", user_key, case, "skip", "当前用例不满足执行结果同步条件",
                    before_status=before_status, after_status=before_status,
                    latest_zentao_case_id=case.latest_zentao_case_id,
                )
            return {"funct_case_key": case.funct_case_key, "result": "skip", "message": "当前用例不满足执行结果同步条件"}

        zentao_user = await ZentaoUserDao.get_zentao_one_user(user_key)
        if not zentao_user:
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "execution_status", user_key, case, "fail", "当前用户未绑定禅道账号",
                    before_status=before_status, after_status=before_status,
                    latest_zentao_case_id=case.latest_zentao_case_id,
                )
            return {"funct_case_key": case.funct_case_key, "result": "fail", "message": "当前用户未绑定禅道账号"}

        z_client = ZentaoClient(zentao_user[0].get("zentao_username"), zentao_user[0].get("zentao_password"))
        token = await z_client.get_token()
        if not token:
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "execution_status", user_key, case, "fail", "获取禅道 token 失败",
                    before_status=before_status, after_status=before_status,
                    latest_zentao_case_id=case.latest_zentao_case_id,
                )
            return {"funct_case_key": case.funct_case_key, "result": "fail", "message": "获取禅道 token 失败"}

        response = await z_client.get_test_case_results(token, case.latest_zentao_case_id)
        if response.get("status") == "error":
            if sync_log_key:
                await FunctCaseService._write_sync_detail(
                    sync_log_key, "execution_status", user_key, case, "fail", response.get("message") or "获取用例执行结果失败",
                    request_json={"case_id": case.latest_zentao_case_id},
                    response_json=response,
                    before_status=before_status,
                    after_status=before_status,
                    latest_zentao_case_id=case.latest_zentao_case_id,
                )
            return {"funct_case_key": case.funct_case_key, "result": "fail", "message": response.get("message") or "获取用例执行结果失败"}
        results = response.get("results") or []
        latest_result = None
        if results:
            latest_result = sorted(results, key=lambda item: FunctCaseService._parse_result_datetime(item.get("date", "")), reverse=True)[0]
            after_status = FunctCaseService._map_zentao_case_result(latest_result.get("caseResult"))
        else:
            after_status = FunctCaseService.EXECUTION_STATUS_NOT_RUN

        await FunctTestCaseDao.update_execution_sync_result(
            case.funct_case_key,
            execution_status=after_status,
            execution_raw_json=FunctCaseService._json_dump(response),
            execution_synced_at=datetime.now(),
        )
        if sync_log_key:
            await FunctCaseService._write_sync_detail(
                sync_log_key, "execution_status", user_key, case, "success", f"已同步执行结果: {after_status}",
                request_json={"case_id": case.latest_zentao_case_id},
                response_json=response,
                before_status=before_status,
                after_status=after_status,
                latest_zentao_case_id=case.latest_zentao_case_id,
            )
        return {
            "funct_case_key": case.funct_case_key,
            "latest_zentao_case_id": case.latest_zentao_case_id,
            "result": "success",
            "message": f"已同步执行结果: {after_status}",
            "zentao_execution_status": after_status,
            "latest_execution_date": latest_result.get("date") if latest_result else None,
        }

    @staticmethod
    async def sync_zentao_execution_status(funct_project_key: str, funct_branch_key: str, user_key: str):
        cases = await FunctTestCaseDao.get_branch_cases_for_execution_sync(funct_project_key, funct_branch_key)
        sync_log = StrFunctCaseSyncLog(
            funct_project_key=funct_project_key,
            funct_branch_key=funct_branch_key,
            funct_folder_key=None,
            sync_type="execution_status",
            sync_scope="branch",
            trigger_source="page",
            trigger_action="manual_sync",
            total_count=len(cases),
            created_by=user_key,
        )
        await FunctCaseSyncLogDao.create_sync_log(sync_log)
        results = []
        for case in cases:
            results.append(await FunctCaseService._sync_single_case_execution_status(case, user_key, sync_log.sync_log_key))
        success_count = len([item for item in results if item.get("result") == "success"])
        fail_count = len([item for item in results if item.get("result") == "fail"])
        skip_count = len([item for item in results if item.get("result") == "skip"])
        await FunctCaseSyncLogDao.finish_sync_log(
            sync_log.sync_log_key,
            success_count=success_count,
            fail_count=fail_count,
            skip_count=skip_count,
            message=f"共 {len(cases)} 条, 成功 {success_count} 条, 失败 {fail_count} 条, 跳过 {skip_count} 条",
        )
        return {
            "sync_log_key": sync_log.sync_log_key,
            "total_count": len(cases),
            "success_count": success_count,
            "fail_count": fail_count,
            "skip_count": skip_count,
            "results": results,
        }

    @staticmethod
    async def get_sync_logs(funct_project_key: str, funct_branch_key: str):
        logs = await FunctCaseSyncLogDao.get_sync_logs(funct_project_key, funct_branch_key)
        return {"sync_logs": logs}


    @staticmethod
    async def get_zentao_products(user_key: str):
        zentao_user = await ZentaoUserDao.get_zentao_one_user(user_key)
        z_client = ZentaoClient(zentao_user[0].get("zentao_username"), zentao_user[0].get("zentao_password"))
        token = await z_client.get_token()
        products = await z_client.get_products(token)
        return {"products": products.get("products")}

    @staticmethod
    def _extract_story_product_id(story: dict):
        for key in ("product_id", "productId", "productID", "product"):
            value = story.get(key)
            if isinstance(value, dict):
                value = value.get("id") or value.get("product_id") or value.get("productId")
            if value not in (None, ""):
                return str(value)
        return None

    @staticmethod
    async def get_zentao_stories(user_key: str, funct_project_key: str):
        try:
            project = await FunctTestCaseDao.get_funct_case_project_by_key(funct_project_key)
            if not project:
                return {"requirements": [], "msg": "功能项目不存在"}
            if not project.zentao_product_id:
                return {"requirements": [], "msg": "当前功能项目未绑定禅道产品"}
            zentao_user = await ZentaoUserDao.get_zentao_one_user(user_key)
            z_client = ZentaoClient(zentao_user[0].get("zentao_username"), zentao_user[0].get("zentao_password"))
            token = await z_client.get_token()
            stories = await z_client.get_stories(token)
            requirements = [
                story for story in stories
                if isinstance(story, dict)
                and FunctCaseService._extract_story_product_id(story) == str(project.zentao_product_id)
            ]
            return {"requirements": requirements}
        except Exception as e:
            print("❌ 禅道获取需求列表异常:", e)
            return {"requirements": []}
