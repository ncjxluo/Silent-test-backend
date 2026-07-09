# -*- coding: utf-8 -*-
# @Time    : 2026/7/6
# @Author  : codex
# @File    : api_record_service.py
# @Description : 接口录制相关服务

import json
from typing import Any, Dict, List

from app.dao.ifaceauto.api_record_dao import ApiRecordDao
from app.services.ifaceauto.api_record_runtime import ApiRecordRuntime


class ApiRecordService:
    @staticmethod
    def _collect_writeback_updates(
        requests: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        updates_by_doc: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
        variable_placeholders: List[Dict[str, Any]] = []
        selected_requests: List[Dict[str, Any]] = []

        for request in requests:
            if request.get("include_in_steps"):
                selected_requests.append(
                    {
                        "request_key": request.get("request_key"),
                        "request_order": request.get("request_order"),
                        "method": request.get("method"),
                        "url": request.get("url"),
                        "matched_doc_key": request.get("matched_doc_key"),
                        "matched_doc_operationId": request.get("matched_doc_operationId"),
                        "matched_doc_name": request.get("matched_doc_name"),
                        "response_extracts": [
                            item for item in request.get("response_extracts", []) if item.get("selected")
                        ],
                    }
                )

            for param_item in request.get("param_writes", []):
                action = param_item.get("action")
                if action not in {"write_recorded", "write_variable"}:
                    continue

                doc_key = param_item.get("doc_key")
                scope = param_item.get("param_scope") or "req"
                if not doc_key or not param_item.get("param_node_id"):
                    continue

                target_value = (
                    f"${{{param_item.get('variable_name')}}}"
                    if action == "write_variable"
                    else (param_item.get("recorded_value") or "")
                )
                updates_by_doc.setdefault(doc_key, {}).setdefault(scope, []).append(
                    {
                        "param_node_id": param_item.get("param_node_id"),
                        "param_name": param_item.get("param_name") or "",
                        "param_path": param_item.get("param_path"),
                        "write_type": "variable_expr" if action == "write_variable" else "recorded_value",
                        "record_value": param_item.get("recorded_value"),
                        "variable_name": param_item.get("variable_name"),
                        "target_value": target_value,
                    }
                )

                if action == "write_variable" and param_item.get("variable_name"):
                    variable_placeholders.append(
                        {
                            "name": param_item.get("variable_name"),
                            "value": "",
                            "source_request_key": request.get("request_key"),
                            "param_name": param_item.get("param_name"),
                        }
                    )

        return {
            "updates_by_doc": updates_by_doc,
            "variable_placeholders": variable_placeholders,
            "selected_requests": selected_requests,
        }

    @staticmethod
    async def start_record_session(
        case_project_key: str,
        case_branch_key: str,
        api_project_key: str,
        api_branch_key: str,
        env_key: str,
        env_url: str,
        whitelist_hosts: List[str],
        current_user_key: str,
    ) -> Dict[str, Any]:
        session_data = await ApiRecordDao.create_record_session(
            case_project_key,
            case_branch_key,
            api_project_key,
            api_branch_key,
            env_key,
            env_url,
            whitelist_hosts,
            current_user_key,
        )
        return session_data

    @staticmethod
    async def save_record_requests(session_key: str, requests: List[Dict[str, Any]]) -> Dict[str, Any]:
        return await ApiRecordDao.save_record_requests(session_key, requests)

    @staticmethod
    async def finish_record_session(session_key: str, current_user_key: str) -> Dict[str, Any]:
        session_item = await ApiRecordDao.get_record_session(session_key)
        if session_item is None:
            return {"msg": "录制会话不存在"}
        if session_item.creator != current_user_key:
            return {"msg": "无权操作该录制会话"}
        await ApiRecordRuntime.stop_session(session_key)
        return await ApiRecordDao.finish_record_session(session_key)

    @staticmethod
    async def get_record_session_detail(session_key: str, current_user_key: str) -> Dict[str, Any]:
        session_item, request_items = await ApiRecordDao.get_record_session_detail(session_key)
        if session_item is None:
            return {"msg": "录制会话不存在", "detail": None}
        if session_item.creator != current_user_key:
            return {"msg": "无权查看该录制会话", "detail": None}

        return {
            "msg": "查询成功",
            "detail": {
                "session": {
                    "session_key": session_item.session_key,
                    "capture_token": session_item.capture_token,
                    "case_project_key": session_item.case_project_key,
                    "case_branch_key": session_item.case_branch_key,
                    "api_project_key": session_item.api_project_key,
                    "api_branch_key": session_item.api_branch_key,
                    "env_key": session_item.env_key,
                    "env_url": session_item.env_url,
                    "whitelist_hosts": json.loads(session_item.whitelist_hosts or "[]"),
                    "status": session_item.status,
                    "result_json": session_item.result_json,
                    "error_message": session_item.error_message,
                    "creator": session_item.creator,
                    "started_at": session_item.started_at,
                    "finished_at": session_item.finished_at,
                    "created_at": session_item.created_at,
                    "updated_at": session_item.updated_at,
                },
                "requests": [
                    {
                        "request_key": item.request_key,
                        "request_order": item.request_order,
                        "method": item.method,
                        "url": item.url,
                        "path": item.path,
                        "query_params_json": item.query_params_json,
                        "request_params_json": item.request_params_json,
                        "response_body_json": item.response_body_json,
                        "response_status": item.response_status,
                        "matched_doc_key": item.matched_doc_key,
                        "matched_doc_operationId": item.matched_doc_operationId,
                        "matched_doc_name": item.matched_doc_name,
                        "matched_env_key": item.matched_env_key,
                    }
                    for item in request_items
                ],
            },
        }

    @staticmethod
    async def apply_record_session(
        session_key: str,
        requests: List[Dict[str, Any]],
        current_user_key: str,
    ) -> Dict[str, Any]:
        session_item = await ApiRecordDao.get_record_session(session_key)
        if session_item is None:
            return {"msg": "录制会话不存在"}
        if session_item.creator != current_user_key:
            return {"msg": "无权操作该录制会话"}
        writeback_payload = ApiRecordService._collect_writeback_updates(requests)

        draft_summary = {
            "thread_group": {
                "include_user_variable_set": True,
                "include_getauth_sampler": True,
            },
            "variable_placeholders": writeback_payload["variable_placeholders"],
            "selected_requests": writeback_payload["selected_requests"],
        }

        await ApiRecordDao.save_apply_result(
            session_key,
            {
                "requests": requests,
                "draft_summary": draft_summary,
                "apply_result": {
                    "updated_doc_count": 0,
                    "created_param_record_count": 0,
                    "conflict_items": [],
                },
            },
        )

        return {
            "session_key": session_key,
            "updated_doc_count": 0,
            "created_param_record_count": 0,
            "conflict_items": [],
            "draft_summary": draft_summary,
        }

    @staticmethod
    async def write_record_request_to_doc(
        session_key: str,
        request: Dict[str, Any],
        current_user_key: str,
    ) -> Dict[str, Any]:
        session_item = await ApiRecordDao.get_record_session(session_key)
        if session_item is None:
            return {"msg": "录制会话不存在"}
        if session_item.creator != current_user_key:
            return {"msg": "无权操作该录制会话"}

        writeback_payload = ApiRecordService._collect_writeback_updates(
            [{**request, "include_in_steps": False, "response_extracts": []}],
        )
        apply_result = await ApiRecordDao.apply_param_writebacks(
            session_key=session_key,
            updates_by_doc=writeback_payload["updates_by_doc"],
            created_by=current_user_key,
        )

        return {
            "session_key": session_key,
            "request_key": request.get("request_key"),
            "updated_doc_count": apply_result["updated_doc_count"],
            "created_param_record_count": apply_result["created_param_record_count"],
            "conflict_items": apply_result["conflict_items"],
        }

    @staticmethod
    async def agent_bind_record_session(capture_token: str) -> Dict[str, Any]:
        session_item = await ApiRecordDao.get_record_session_by_capture_token(capture_token)
        if session_item is None:
            return {"msg": "录制 token 无效"}
        if session_item.status in {"completed", "applied"}:
            return {"msg": "当前录制会话已结束"}

        return {
            "msg": "绑定成功",
            "session_key": session_item.session_key,
            "capture_token": session_item.capture_token,
            "env_url": session_item.env_url,
            "whitelist_hosts": json.loads(session_item.whitelist_hosts or "[]"),
            "status": session_item.status,
        }

    @staticmethod
    async def agent_upload_record_requests(
        capture_token: str,
        requests: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        session_item = await ApiRecordDao.get_record_session_by_capture_token(capture_token)
        if session_item is None:
            return {"msg": "录制 token 无效", "appended_count": 0}
        if session_item.status in {"completed", "applied"}:
            return {"msg": "当前录制会话已结束", "appended_count": 0}

        docs = await ApiRecordDao.get_api_docs_for_branch(session_item.api_project_key, session_item.api_branch_key)
        request_count = await ApiRecordDao.get_record_request_count(session_item.session_key)
        appended_count = 0

        for item in requests:
            url = item.get("url") or ""
            method = str(item.get("method") or "GET").upper()
            path = ApiRecordRuntime._normalize_path(item.get("path") or "")
            if not path.startswith("/api/"):
                continue
            if path in ApiRecordRuntime.BUILTIN_IGNORED_PATHS:
                continue

            matched_doc = ApiRecordRuntime._match_doc(docs, method, path)
            request_count += 1
            await ApiRecordDao.append_record_request(
                session_item.session_key,
                {
                    "request_order": request_count,
                    "method": method,
                    "url": url,
                    "path": path,
                    "query_params_json": item.get("query_params_json"),
                    "request_params_json": item.get("request_params_json"),
                    "response_body_json": item.get("response_body_json"),
                    "response_status": item.get("response_status"),
                    "matched_doc_key": matched_doc.get("doc_key") if matched_doc else None,
                    "matched_doc_operationId": matched_doc.get("doc_operationId") if matched_doc else None,
                    "matched_doc_name": matched_doc.get("doc_name") if matched_doc else None,
                    "matched_env_key": session_item.env_key,
                },
            )
            appended_count += 1

        return {
            "msg": "上传成功",
            "session_key": session_item.session_key,
            "appended_count": appended_count,
        }
