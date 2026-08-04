# -*- coding: utf-8 -*-
# @Description : AI 写接口用例服务

from datetime import datetime, timedelta
from typing import Any, Optional

from app.dao.ifaceauto.api_case_ai_dao import ApiCaseAiDao
from app.models.str_ai_case_session import StrAiCaseSession
from app.services.systems.agent_token_service import AgentTokenService


class ApiCaseAiService:
    @staticmethod
    def _normalize_path(value: str) -> str:
        text = (value or "").strip()
        if not text:
            return ""
        if not text.startswith("/"):
            text = f"/{text}"
        return text.rstrip("/") or "/"

    @staticmethod
    def _build_doc_score_hint(api_doc: dict, keyword: str, method: str, path: str) -> dict:
        normalized_keyword = (keyword or "").strip().lower()
        normalized_method = (method or "").strip().upper()
        normalized_path = ApiCaseAiService._normalize_path(path)
        doc_method = str(api_doc.get("doc_method") or "").upper()
        doc_path = ApiCaseAiService._normalize_path(str(api_doc.get("doc_path") or ""))
        keyword_fields = [
            api_doc.get("doc_name"),
            api_doc.get("doc_path"),
            api_doc.get("doc_operationId"),
            api_doc.get("doc_desc"),
        ]
        return {
            "keyword_hit": bool(
                normalized_keyword
                and any(normalized_keyword in str(item or "").lower() for item in keyword_fields)
            ),
            "method_hit": bool(normalized_method and normalized_method == doc_method),
            "path_hit": bool(normalized_path and normalized_path == doc_path),
            "path_fuzzy_hit": bool(normalized_path and normalized_path in doc_path),
        }

    @staticmethod
    def _parse_expires_at(expires_in: str) -> Optional[datetime]:
        value = (expires_in or "24h").strip().lower()
        now = datetime.now()
        if value in {"never", "permanent", "forever", "永久"}:
            return None
        if value == "7d":
            return now + timedelta(days=7)
        if value == "30d":
            return now + timedelta(days=30)
        return now + timedelta(hours=24)

    @staticmethod
    def _session_to_dict(session_item: StrAiCaseSession) -> dict:
        return {
            "session_key": session_item.session_key,
            "user_key": session_item.user_key,
            "case_project_key": session_item.case_project_key,
            "case_branch_key": session_item.case_branch_key,
            "case_folder_key": session_item.case_folder_key,
            "api_project_key": session_item.api_project_key,
            "api_branch_key": session_item.api_branch_key,
            "target_name": session_item.target_name,
            "target_description": session_item.target_description,
            "status": session_item.status,
            "skeleton_json": session_item.skeleton_json,
            "validation_result_json": session_item.validation_result_json,
            "applied_case_key": session_item.applied_case_key,
            "expires_at": session_item.expires_at,
            "created_at": session_item.created_at,
        }

    @staticmethod
    def _collect_doc_keys(value: Any) -> set[str]:
        doc_keys: set[str] = set()
        if isinstance(value, dict):
            doc_key = value.get("doc_key")
            if isinstance(doc_key, str) and doc_key.strip():
                doc_keys.add(doc_key.strip())
            for child in value.values():
                doc_keys.update(ApiCaseAiService._collect_doc_keys(child))
        elif isinstance(value, list):
            for child in value:
                doc_keys.update(ApiCaseAiService._collect_doc_keys(child))
        return doc_keys

    @staticmethod
    async def _validate_draft(session_context: dict, draft: dict) -> dict:
        errors = []
        warnings = []
        if not isinstance(draft, dict):
            return {"valid": False, "errors": ["draft 必须是 JSON object"], "warnings": []}

        title = str(draft.get("title") or draft.get("case_name") or "").strip()
        if not title:
            warnings.append("缺少 title/case_name，平台将无法生成友好的用例名称")

        steps = draft.get("steps")
        if not isinstance(steps, list) or not steps:
            errors.append("draft.steps 必须是非空数组")
        else:
            for index, step in enumerate(steps, start=1):
                if not isinstance(step, dict):
                    errors.append(f"第 {index} 步必须是 JSON object")
                    continue
                method = str(step.get("method") or "").strip()
                path = str(step.get("path") or "").strip()
                doc_key = str(step.get("doc_key") or "").strip()
                if not doc_key and not (method and path):
                    errors.append(f"第 {index} 步缺少 doc_key 或 method/path")
                if doc_key and not (method and path):
                    warnings.append(f"第 {index} 步只绑定了 doc_key，缺少 method/path 快照")

        invalid_doc_keys = []
        doc_keys = ApiCaseAiService._collect_doc_keys(draft)
        for doc_key in sorted(doc_keys):
            api_doc = await ApiCaseAiDao.get_api_doc_detail(
                session_context["api_project_key"],
                session_context["api_branch_key"],
                doc_key,
            )
            if not api_doc:
                invalid_doc_keys.append(doc_key)
        if invalid_doc_keys:
            errors.append("存在不属于当前会话接口项目/分支的 doc_key: " + ", ".join(invalid_doc_keys))

        return {
            "valid": not errors,
            "errors": errors,
            "warnings": warnings,
            "doc_key_count": len(doc_keys),
            "step_count": len(steps) if isinstance(steps, list) else 0,
            "checked_at": datetime.now().isoformat(timespec="seconds"),
        }

    @staticmethod
    async def create_session(
        user_key: str,
        case_project_key: str,
        case_branch_key: str,
        case_folder_key: Optional[str],
        target_name: str = "",
        target_description: str = "",
        expires_in: str = "24h",
    ) -> dict:
        case_project = await ApiCaseAiDao.get_case_project(case_project_key)
        if not case_project:
            return {"msg": "用例项目不存在"}
        if case_project.user_key != user_key:
            return {"msg": "无权访问该用例项目"}
        case_branch = await ApiCaseAiDao.get_case_branch(case_project_key, case_branch_key)
        if not case_branch:
            return {"msg": "用例分支不存在"}
        if case_folder_key:
            case_folder = await ApiCaseAiDao.get_case_folder(case_folder_key)
            if (
                not case_folder
                or case_folder.case_project_key != case_project_key
                or case_folder.case_branch_key != case_branch_key
            ):
                return {"msg": "用例目录不存在或不属于当前分支"}
        api_project = await ApiCaseAiDao.get_api_project(case_branch.api_project_key)
        if not api_project:
            return {"msg": "绑定的接口项目不存在"}
        api_branch = await ApiCaseAiDao.get_api_branch(case_branch.api_project_key, case_branch.api_branch_key)
        if not api_branch:
            return {"msg": "绑定的接口分支不存在"}

        session_item = StrAiCaseSession(
            user_key=user_key,
            case_project_key=case_project_key,
            case_branch_key=case_branch_key,
            case_folder_key=case_folder_key,
            api_project_key=case_branch.api_project_key,
            api_branch_key=case_branch.api_branch_key,
            target_name=target_name or "",
            target_description=target_description or "",
            expires_at=ApiCaseAiService._parse_expires_at(expires_in),
        )
        session_item = await ApiCaseAiDao.create_session(session_item)
        return ApiCaseAiService._session_to_dict(session_item)

    @staticmethod
    async def get_session(user_key: str, session_key: str) -> dict:
        session_item = await ApiCaseAiDao.get_session(session_key)
        if not session_item:
            return {"valid": False, "message": "AI 写用例会话不存在"}
        if session_item.user_key != user_key:
            return {"valid": False, "message": "无权访问该 AI 写用例会话"}
        if session_item.expires_at and session_item.expires_at < datetime.now():
            return {"valid": False, "message": "AI 写用例会话已过期"}
        data = ApiCaseAiService._session_to_dict(session_item)
        data["valid"] = True
        return data

    @staticmethod
    async def get_session_by_agent(agent_token: str, session_key: str) -> dict:
        user = await AgentTokenService.resolve_token(agent_token)
        if not user.get("valid"):
            return user
        return await ApiCaseAiService.get_session(user["user_key"], session_key)

    @staticmethod
    async def search_api_docs_by_agent(
        agent_token: str,
        session_key: str,
        keyword: str = "",
        method: str = "",
        path: str = "",
        limit: int = 20,
    ) -> dict:
        session_context = await ApiCaseAiService.get_session_by_agent(agent_token, session_key)
        if not session_context.get("valid"):
            return session_context

        docs = await ApiCaseAiDao.search_api_docs(
            session_context["api_project_key"],
            session_context["api_branch_key"],
            keyword,
            method,
            path,
            limit,
        )
        items = [
            {
                "doc_key": item.get("doc_key"),
                "folder_key": item.get("folder_key"),
                "doc_name": item.get("doc_name"),
                "doc_method": item.get("doc_method"),
                "doc_path": item.get("doc_path"),
                "doc_operationId": item.get("doc_operationId"),
                "doc_desc": item.get("doc_desc"),
                "score_hint": ApiCaseAiService._build_doc_score_hint(item, keyword, method, path),
            }
            for item in docs
        ]
        return {
            "valid": True,
            "session_key": session_context["session_key"],
            "api_project_key": session_context["api_project_key"],
            "api_branch_key": session_context["api_branch_key"],
            "query": {
                "keyword": keyword,
                "method": method,
                "path": path,
                "limit": max(1, min(int(limit or 20), 100)),
            },
            "total": len(items),
            "items": items,
        }

    @staticmethod
    async def get_api_doc_detail_by_agent(agent_token: str, session_key: str, doc_key: str) -> dict:
        session_context = await ApiCaseAiService.get_session_by_agent(agent_token, session_key)
        if not session_context.get("valid"):
            return session_context

        api_doc = await ApiCaseAiDao.get_api_doc_detail(
            session_context["api_project_key"],
            session_context["api_branch_key"],
            doc_key,
        )
        if not api_doc:
            return {"valid": False, "message": "接口文档不存在或不属于当前 AI 写用例会话绑定范围"}

        api_doc["valid"] = True
        api_doc["session_key"] = session_context["session_key"]
        return api_doc

    @staticmethod
    async def submit_ai_case_draft_by_agent(agent_token: str, session_key: str, draft: dict) -> dict:
        session_context = await ApiCaseAiService.get_session_by_agent(agent_token, session_key)
        if not session_context.get("valid"):
            return session_context

        validation_result = await ApiCaseAiService._validate_draft(session_context, draft)
        if not validation_result["valid"]:
            return {
                "valid": False,
                "session_key": session_key,
                "message": "AI 用例骨架校验失败",
                "validation_result": validation_result,
            }

        session_item = await ApiCaseAiDao.update_session_draft(session_key, draft, validation_result)
        if not session_item:
            return {"valid": False, "message": "AI 写用例会话不存在"}
        data = ApiCaseAiService._session_to_dict(session_item)
        data["valid"] = True
        return {
            "valid": True,
            "message": "AI 用例骨架已提交",
            "session": data,
            "validation_result": validation_result,
        }
