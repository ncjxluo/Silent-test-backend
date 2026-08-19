# -*- coding: utf-8 -*-
"""供外部 Agent 使用的功能用例需求、历史和模块上下文服务。"""

import hashlib
import json
import uuid
import base64
import binascii
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.dao.systems.zentaousers_dao import ZentaoUserDao
from app.dao.test_resource.funct_case_set_dao import FunctCaseSetDao
from app.dao.test_resource.funct_testcase_dao import FunctTestCaseDao
from app.models.str_funct_case_set import StrFunctCaseSet
from app.models.str_funct_case_set_version import StrFunctCaseSetVersion
from app.models.str_requirement_attachment import StrRequirementAttachment
from app.services.systems.agent_token_service import AgentTokenService
from app.services.test_resource.funct_testcase_services import FunctCaseService
from app.utils.zentao_client import ZentaoClient


class FunctCaseAgentService:
    """将 STR 中的需求快照、模块和历史用例整理为 Agent 可消费的上下文。"""

    MAX_FUNCT_CASE_TITLE_LENGTH = 500

    @staticmethod
    def _dump(model):
        if hasattr(model, "model_dump"):
            return model.model_dump()
        if hasattr(model, "dict"):
            return model.dict()
        return dict(model)

    @staticmethod
    async def _resolve_user(agent_token: str):
        identity = await AgentTokenService.resolve_token(agent_token)
        if not identity.get("valid"):
            return None, {"status": "unauthorized", "message": identity.get("message", "Agent Token 无效")}
        return identity.get("user_key"), None

    @staticmethod
    def _story_payload(raw_story):
        if not isinstance(raw_story, dict):
            return {}
        for key in ("story", "data"):
            nested = raw_story.get(key)
            if isinstance(nested, dict):
                return nested
        return raw_story

    @staticmethod
    def _first_value(payload: dict, *keys):
        for key in keys:
            value = payload.get(key)
            if value not in (None, ""):
                return str(value)
        return None

    @classmethod
    def _product_id_from_story(cls, raw_story: dict):
        story = cls._story_payload(raw_story)
        product = story.get("product")
        if isinstance(product, dict):
            product = cls._first_value(product, "id", "product_id", "productId")
        return cls._first_value(story, "product_id", "productId", "productID") or (
            str(product) if product not in (None, "") else None
        )

    @classmethod
    def _requirement_from_story(cls, story_id: str, raw_story: dict):
        """提取 Agent 和需求快照允许使用的最小需求正文。"""
        story = cls._story_payload(raw_story)
        content_html = story.get("spec") or story.get("content") or story.get("description") or ""
        return {
            "id": str(story.get("id") or story_id),
            "title": str(story.get("title") or story.get("name") or f"需求 {story_id}"),
            "spec": str(content_html),
        }

    @classmethod
    def _snapshot_from_story(cls, story_id: str, raw_story: dict, user_key: str):
        """生成用例定稿依据的需求锁定版，只保存 id、title、spec。"""
        requirement = cls._requirement_from_story(story_id, raw_story)
        digest_source = json.dumps({
            "title": requirement["title"],
            "content": requirement["spec"],
        }, ensure_ascii=False, sort_keys=True, default=str)
        return {
            "source_type": "zentao",
            "source_id": requirement["id"],
            "source_url": None,
            "product_id": None,
            "title": requirement["title"],
            "content_html": requirement["spec"],
            "content_text": None,
            "source_raw_json": None,
            "snapshot_hash": hashlib.sha256(digest_source.encode("utf-8")).hexdigest(),
            "snapshot_at": datetime.now(),
            "created_by": user_key,
        }

    @classmethod
    def _requirement_snapshot_view(cls, snapshot):
        """向 Agent 返回与实时需求一致的最小快照视图。"""
        return {
            "id": str(snapshot.source_id),
            "title": snapshot.title,
            "spec": snapshot.content_html or "",
        }

    @classmethod
    async def _fetch_live_story(cls, user_key: str, story_id: str):
        """使用 Agent 所属用户的禅道账号读取需求，供分析和发布共用。"""
        try:
            zentao_users = await ZentaoUserDao.get_zentao_one_user(user_key)
            if not zentao_users:
                return None, "当前用户未绑定禅道账号"
            client = ZentaoClient(zentao_users[0].get("zentao_username"), zentao_users[0].get("zentao_password"))
            token = await client.get_token()
            if not token:
                return None, "获取禅道 token 失败"
            response = await client.get_story_detail(token, story_id)
            story_payload = cls._story_payload(response)
            if not story_payload or (isinstance(response, dict) and response.get("status") == "error"):
                message = response.get("message", "未找到禅道需求") if isinstance(response, dict) else "未找到禅道需求"
                return None, message
            return response, None
        except Exception as exc:
            return None, str(exc)

    @classmethod
    async def _fetch_live_requirement_snapshot(cls, user_key: str, story_id: str):
        """发布前从禅道取得需求原文，避免 Agent payload 覆盖需求快照。"""
        live_story, live_error = await cls._fetch_live_story(user_key, story_id)
        if not live_story:
            return None, {
                "status": "requirement_fetch_failed",
                "message": "无法从禅道获取需求详情，未保存用例集或用例。",
                "error_code": "ZENTAO_STORY_FETCH_FAILED",
                "reason": live_error,
            }
        return cls._snapshot_from_story(story_id, live_story, user_key), None

    @staticmethod
    def _folder_paths(folders):
        folder_map = {str(folder.funct_folder_key): folder for folder in folders}
        cache = {}

        def build(folder_key: Optional[str], visiting=None):
            if not folder_key:
                return "未归类"
            key = str(folder_key)
            if key in cache:
                return cache[key]
            folder = folder_map.get(key)
            if not folder:
                return "未归类"
            visiting = visiting or set()
            if key in visiting:
                return folder.funct_folder_name
            parent_key = str(folder.funct_folder_parent_key or "0")
            parent_path = "" if parent_key in {"0", "None", ""} else build(parent_key, visiting | {key})
            cache[key] = f"{parent_path} / {folder.funct_folder_name}".strip(" / ")
            return cache[key]

        return {key: build(key) for key in folder_map}

    @classmethod
    async def _resolve_master_target(cls, funct_project_key: str, required_folder_keys=None):
        """为 Agent 写入统一解析项目的有效 master 与其模块，不信任调用方提供的分支。"""
        project = await FunctTestCaseDao.get_funct_case_project_by_key(funct_project_key)
        if not project:
            return None, {
                "status": "project_not_found",
                "message": "功能项目不存在或已删除，无法通过 Agent 推送用例。",
            }
        master_branches = await FunctTestCaseDao.get_active_master_branches(funct_project_key)
        if not master_branches:
            return None, {
                "status": "master_branch_not_found",
                "message": "该项目未创建 master 分支，无法通过 Agent 推送用例。请先在 STR 功能用例中心手工创建 master 分支及目标模块。",
            }
        if len(master_branches) != 1:
            return None, {
                "status": "master_branch_ambiguous",
                "message": "该项目存在多个有效 master 分支，无法确定 Agent 推送落点。请先在 STR 中保留唯一 master 分支。",
            }
        master_branch = dict(master_branches[0])
        folders = await FunctTestCaseDao.get_funct_case_folder(
            funct_project_key,
            master_branch["funct_branch_key"],
        )
        folder_map = {str(folder.funct_folder_key): folder for folder in folders}
        invalid_folder_keys = [
            str(folder_key) for folder_key in (required_folder_keys or [])
            if not isinstance(folder_key, str) or not folder_key.strip() or str(folder_key) not in folder_map
        ]
        if invalid_folder_keys:
            return None, {
                "status": "target_invalid",
                "message": "目标模块不属于该项目的 master 分支，未保存任何需求、方案或用例。",
                "invalid_funct_folder_keys": invalid_folder_keys,
            }
        return {
            "funct_project_key": funct_project_key,
            "funct_branch_key": master_branch["funct_branch_key"],
            "funct_branch_name": master_branch["funct_branch_name"],
            "folders": folders,
            "folder_map": folder_map,
        }, None

    @classmethod
    async def _space_metadata(cls, records):
        """为用例集/用例补充分支名称和模块完整路径。"""
        pairs = {(item.funct_project_key, item.funct_branch_key) for item in records if item.funct_project_key and item.funct_branch_key}
        metadata = {}
        for project_key, branch_key in pairs:
            branches = await FunctTestCaseDao.get_funct_case_branch(project_key)
            branch_names = {str(row.get("funct_branch_key")): row.get("funct_branch_name") for row in branches}
            folders = await FunctTestCaseDao.get_funct_case_folder(project_key, branch_key)
            paths = cls._folder_paths(folders)
            metadata[(project_key, branch_key)] = {
                "branch_name": branch_names.get(str(branch_key), str(branch_key)),
                "folder_paths": paths,
            }
        return metadata

    @classmethod
    async def _history(cls, story_id: str, project_keys=None, include_versions: bool = False):
        case_sets = await FunctCaseSetDao.get_case_sets_by_story(story_id, project_keys)
        cases = await FunctCaseSetDao.get_cases_by_story(story_id, project_keys)
        metadata = await cls._space_metadata([*case_sets, *cases])
        set_by_key = {item.case_set_key: item for item in case_sets}
        summaries = []
        for item in case_sets:
            space = metadata.get((item.funct_project_key, item.funct_branch_key), {})
            summaries.append({
                "case_set_key": item.case_set_key,
                "title": item.case_set_title,
                "case_set_type": item.case_set_type,
                "case_set_status": item.case_set_status,
                "created_source": item.created_source,
                "agent_provider": item.agent_provider,
                "funct_project_key": item.funct_project_key,
                "funct_branch_key": item.funct_branch_key,
                "branch_name": space.get("branch_name"),
                "funct_folder_key": item.funct_folder_key,
                "module_path": space.get("folder_paths", {}).get(str(item.funct_folder_key), "未归类"),
                "test_plan_available": bool(item.test_plan_markdown),
                "updated_at": item.updated_at,
            })

        case_summaries = []
        for item in cases:
            space = metadata.get((item.funct_project_key, item.funct_branch_key), {})
            parent_set = set_by_key.get(item.case_set_key)
            case_summaries.append({
                "funct_case_key": item.funct_case_key,
                "case_set_key": item.case_set_key,
                "title": item.funct_case_name,
                "status": item.funct_case_status,
                "zentao_sync_status": item.zentao_sync_status,
                "funct_project_key": item.funct_project_key,
                "funct_branch_key": item.funct_branch_key,
                "branch_name": space.get("branch_name"),
                "funct_folder_key": item.funct_folder_key,
                "module_path": space.get("folder_paths", {}).get(str(item.funct_folder_key), "未归类"),
                "created_source": parent_set.created_source if parent_set else "legacy_unknown",
                "agent_provider": parent_set.agent_provider if parent_set else None,
                "updated_at": item.updated_at,
            })
        result = {"case_sets": summaries, "cases": case_summaries}
        if include_versions:
            versions = await FunctCaseSetDao.get_case_versions([item.funct_case_key for item in cases])
            result["versions"] = [cls._dump(item) for item in versions]
        return result

    @classmethod
    async def list_funct_case_targets_by_agent(cls, agent_token: str):
        _, error = await cls._resolve_user(agent_token)
        if error:
            return error
        projects = await FunctTestCaseDao.get_funct_case_project()
        result = []
        for project in projects:
            project_data = dict(project)
            target, target_error = await cls._resolve_master_target(project_data["funct_project_key"])
            if target_error:
                result.append({
                    **project_data,
                    "target_status": target_error["status"],
                    "target_message": target_error["message"],
                    "master_branch": None,
                })
                continue
            paths = cls._folder_paths(target["folders"])
            result.append({
                **project_data,
                "target_status": "ready",
                "master_branch": {
                    "funct_branch_key": target["funct_branch_key"],
                    "funct_branch_name": target["funct_branch_name"],
                    "modules": [
                        {
                            "funct_folder_key": folder.funct_folder_key,
                            "funct_folder_parent_key": folder.funct_folder_parent_key,
                            "funct_folder_name": folder.funct_folder_name,
                            "module_path": paths.get(str(folder.funct_folder_key), folder.funct_folder_name),
                        }
                        for folder in target["folders"]
                    ],
                },
            })
        return {"status": "success", "projects": result}

    @classmethod
    async def get_requirement_context_by_agent(cls, agent_token: str, story_id: str):
        user_key, error = await cls._resolve_user(agent_token)
        if error:
            return error

        snapshots = await FunctCaseSetDao.get_requirement_assets(story_id)
        live_story, live_error = await cls._fetch_live_story(user_key, story_id)

        product_id = None
        if live_story:
            product_id = cls._product_id_from_story(live_story)
        if not product_id and snapshots:
            product_id = snapshots[0].product_id
        projects = await FunctTestCaseDao.get_funct_case_project()
        project_candidates = [
            dict(project) for project in projects
            if product_id and str(project.get("zentao_product_id")) == str(product_id)
        ]
        history = await cls._history(story_id, [item["funct_project_key"] for item in project_candidates] or None)
        attachments = await FunctCaseSetDao.get_attachments(
            requirement_asset_keys=[item.requirement_asset_key for item in snapshots],
            case_set_keys=[item["case_set_key"] for item in history["case_sets"]],
        )
        return {
            "status": "success",
            "story_id": str(story_id),
            "live_requirement": cls._requirement_from_story(story_id, live_story) if live_story else None,
            "live_requirement_error": live_error,
            "requirement_history": [cls._requirement_snapshot_view(item) for item in snapshots],
            "project_candidates": project_candidates,
            "history": history,
            "attachments": [cls._dump(item) for item in attachments],
        }

    @classmethod
    async def search_functional_case_history_by_agent(
            cls,
            agent_token: str,
            story_id: Optional[str] = None,
            keyword: Optional[str] = None,
            funct_project_key: Optional[str] = None,
            include_versions: bool = False,
            limit: int = 20,
    ):
        _, error = await cls._resolve_user(agent_token)
        if error:
            return error
        if story_id:
            return {
                "status": "success",
                "story_id": str(story_id),
                "history": await cls._history(story_id, [funct_project_key] if funct_project_key else None, include_versions),
            }
        if not keyword:
            return {"status": "invalid_request", "message": "story_id 或 keyword 至少提供一个"}
        cases = await FunctCaseSetDao.search_cases(keyword, funct_project_key, max(1, min(limit, 100)))
        metadata = await cls._space_metadata(cases)
        return {
            "status": "success",
            "keyword": keyword,
            "cases": [
                {
                    "funct_case_key": item.funct_case_key,
                    "case_set_key": item.case_set_key,
                    "title": item.funct_case_name,
                    "story_id": item.funct_case_belong_to_story,
                    "funct_project_key": item.funct_project_key,
                    "funct_branch_key": item.funct_branch_key,
                    "module_path": metadata.get((item.funct_project_key, item.funct_branch_key), {}).get("folder_paths", {}).get(str(item.funct_folder_key), "未归类"),
                    "updated_at": item.updated_at,
                }
                for item in cases
            ],
        }

    @classmethod
    async def recommend_funct_modules_by_agent(
            cls,
            agent_token: str,
            story_id: str,
            funct_project_key: str,
    ):
        _, error = await cls._resolve_user(agent_token)
        if error:
            return error
        target, target_error = await cls._resolve_master_target(funct_project_key)
        if target_error:
            return target_error
        history = await cls._history(story_id, [funct_project_key])
        candidates = [
            item for item in [*history["case_sets"], *history["cases"]]
            if item.get("funct_branch_key") == target["funct_branch_key"] and item.get("funct_folder_key")
        ]
        counts = Counter(item["funct_folder_key"] for item in candidates)
        if candidates:
            sample_by_folder = {}
            for item in candidates:
                sample_by_folder.setdefault(item["funct_folder_key"], item)
            return {
                "status": "success",
                "master_branch": {
                    "funct_branch_key": target["funct_branch_key"],
                    "funct_branch_name": target["funct_branch_name"],
                },
                "recommendation_source": "same_story_history",
                "candidates": [
                    {
                        "funct_folder_key": folder_key,
                        "module_path": sample_by_folder[folder_key].get("module_path", "未归类"),
                        "history_count": count,
                        "confidence": "high",
                        "reason": f"需求 {story_id} 的历史用例位于该模块",
                    }
                    for folder_key, count in counts.most_common()
                ],
                "suggested_action": "请在确认推送前选择模块；系统不会自动落库。",
            }
        return {
            "status": "not_found",
            "master_branch": {
                "funct_branch_key": target["funct_branch_key"],
                "funct_branch_name": target["funct_branch_name"],
            },
            "recommendation_source": "none",
            "candidates": [],
            "suggested_action": "未找到同需求历史模块。请根据模块目录和方案选择现有模块；如需新建模块，必须先获得用户确认。",
        }

    @classmethod
    async def create_funct_module_by_agent(
            cls,
            agent_token: str,
            funct_project_key: str,
            funct_folder_name: str,
            funct_folder_parent_key: str = "0",
    ):
        """只提供创建能力；是否创建由 Skill 在调用本工具前向用户确认。"""
        _, error = await cls._resolve_user(agent_token)
        if error:
            return error
        if not all(isinstance(value, str) and value.strip() for value in (
            funct_project_key, funct_folder_name, funct_folder_parent_key,
        )):
            return {"status": "invalid_request", "message": "项目、父模块和模块名称必须为非空字符串"}
        target, target_error = await cls._resolve_master_target(funct_project_key)
        if target_error:
            return target_error
        if funct_folder_parent_key != "0" and funct_folder_parent_key not in target["folder_map"]:
            return {
                "status": "target_invalid",
                "message": "父模块不属于该项目的 master 分支，未创建模块。",
            }
        folder_key = str(uuid.uuid4())
        result = await FunctCaseService.add_funct_case_folder(
            funct_project_key,
            target["funct_branch_key"],
            folder_key,
            funct_folder_parent_key,
            funct_folder_name.strip(),
        )
        if result.get("msg") != "新增成功":
            return {"status": "failed", "message": result.get("msg") or "创建模块失败"}
        return {
            "status": "success",
            "funct_folder_key": folder_key,
            "funct_branch_key": target["funct_branch_key"],
            "funct_branch_name": target["funct_branch_name"],
            "funct_folder_parent_key": funct_folder_parent_key,
            "funct_folder_name": funct_folder_name.strip(),
        }

    @staticmethod
    def _validation_error(errors, path: str, message: str):
        errors.append({"path": path, "message": message})

    @classmethod
    def _build_agent_case_title(cls, requirement_title: str, case_subject: str):
        """以禅道正式需求标题统一生成 Agent 用例的最终标题。"""
        subject = case_subject.strip()
        if subject.startswith("【"):
            return None, "用例主题不得包含需求标题前缀，请仅填写测试场景"
        if subject.startswith(requirement_title):
            return None, "用例主题不得重复禅道需求标题，请仅填写测试场景"
        title = f"【{requirement_title}】{subject}"
        if len(title) > cls.MAX_FUNCT_CASE_TITLE_LENGTH:
            return None, f"按禅道需求标题补齐后的用例标题不能超过 {cls.MAX_FUNCT_CASE_TITLE_LENGTH} 个字符"
        return title, None

    @classmethod
    async def upload_case_set_attachment_by_agent(
            cls,
            agent_token: str,
            file_name: str,
            mime_type: str,
            content_base64: str,
    ):
        """保存 Agent 提供的图片/XMind 二进制内容，供发布用例集时引用。"""
        _, error = await cls._resolve_user(agent_token)
        if error:
            return error
        if not all(isinstance(value, str) and value.strip() for value in (file_name, mime_type, content_base64)):
            return {"status": "invalid_request", "message": "file_name、mime_type、content_base64 必须是非空字符串"}
        try:
            normalized_content = content_base64.split(",", 1)[-1]
            content = base64.b64decode(normalized_content, validate=True)
        except (ValueError, binascii.Error):
            return {"status": "invalid_request", "message": "content_base64 不是合法 Base64 数据"}
        if not content:
            return {"status": "invalid_request", "message": "附件内容不能为空"}
        if len(content) > 10 * 1024 * 1024:
            return {"status": "invalid_request", "message": "附件不能超过 10MB"}
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(file_name).name).strip("._") or "attachment"
        content_hash = hashlib.sha256(content).hexdigest()
        stored_name = f"{content_hash[:16]}-{safe_name}"
        asset_dir = Path(__file__).resolve().parents[2] / "static" / "funct_case_assets"
        asset_dir.mkdir(parents=True, exist_ok=True)
        target = asset_dir / stored_name
        if not target.exists():
            target.write_bytes(content)
        return {
            "status": "success",
            "file_name": safe_name,
            "mime_type": mime_type,
            "content_hash": content_hash,
            "storage_url": f"/static/funct_case_assets/{stored_name}",
        }

    @classmethod
    def _validate_publish_payload(cls, payload: dict):
        """仅校验 MCP payload 的结构、必填项、类型和步骤格式，不做业务预校验。"""
        errors = []
        if not isinstance(payload, dict):
            return [{"path": "$", "message": "payload 必须是对象"}]
        target = payload.get("target")
        if not isinstance(target, dict):
            cls._validation_error(errors, "target", "必须是对象")
        else:
            for key in ("funct_project_key", "funct_folder_key"):
                if not isinstance(target.get(key), str) or not target.get(key).strip():
                    cls._validation_error(errors, f"target.{key}", "必填且必须是非空字符串")
            if "funct_branch_key" in target:
                cls._validation_error(errors, "target.funct_branch_key", "Agent 推送不允许指定分支，STR 会固定使用项目的 master 分支")
        requirement = payload.get("requirement")
        if not isinstance(requirement, dict):
            cls._validation_error(errors, "requirement", "必须是对象")
        else:
            for key in ("source_id",):
                if not isinstance(requirement.get(key), str) or not requirement.get(key).strip():
                    cls._validation_error(errors, f"requirement.{key}", "必填且必须是非空字符串")
            for key in ("source_type", "content_html", "content_text", "source_url"):
                if key in requirement and requirement[key] is not None and not isinstance(requirement[key], str):
                    cls._validation_error(errors, f"requirement.{key}", "必须是字符串")
        if "test_plan_markdown" in payload and payload["test_plan_markdown"] is not None and not isinstance(payload["test_plan_markdown"], str):
            cls._validation_error(errors, "test_plan_markdown", "必须是字符串")
        attachments = payload.get("attachments", [])
        if not isinstance(attachments, list):
            cls._validation_error(errors, "attachments", "必须是数组")
        else:
            for index, attachment in enumerate(attachments):
                if not isinstance(attachment, dict):
                    cls._validation_error(errors, f"attachments[{index}]", "必须是对象")
                    continue
                for key in ("attachment_type", "storage_url"):
                    if not isinstance(attachment.get(key), str) or not attachment.get(key).strip():
                        cls._validation_error(errors, f"attachments[{index}].{key}", "必填且必须是非空字符串")
        cases = payload.get("cases")
        if not isinstance(cases, list) or not cases:
            cls._validation_error(errors, "cases", "必须是非空数组")
            return errors
        client_case_ids = set()
        for index, case in enumerate(cases):
            prefix = f"cases[{index}]"
            if not isinstance(case, dict):
                cls._validation_error(errors, prefix, "必须是对象")
                continue
            case_id = case.get("client_case_id")
            if not isinstance(case_id, str) or not case_id.strip():
                cls._validation_error(errors, f"{prefix}.client_case_id", "必填且必须是非空字符串")
            elif case_id in client_case_ids:
                cls._validation_error(errors, f"{prefix}.client_case_id", "同一批次内必须唯一")
            else:
                client_case_ids.add(case_id)
            if not isinstance(case.get("funct_case_name"), str) or not case["funct_case_name"].strip():
                cls._validation_error(errors, f"{prefix}.funct_case_name", "必填且必须是非空字符串")
            if "funct_case_priority" in case and (isinstance(case["funct_case_priority"], bool) or not isinstance(case["funct_case_priority"], int)):
                cls._validation_error(errors, f"{prefix}.funct_case_priority", "必须是整数")
            for key in ("funct_case_precondition", "funct_case_belong_to_story"):
                if key in case and case[key] is not None and not isinstance(case[key], str):
                    cls._validation_error(errors, f"{prefix}.{key}", "必须是字符串")
            steps = case.get("funct_case_step")
            if not isinstance(steps, list) or not steps:
                cls._validation_error(errors, f"{prefix}.funct_case_step", "必须是非空数组")
                continue
            for step_index, step in enumerate(steps):
                step_prefix = f"{prefix}.funct_case_step[{step_index}]"
                if not isinstance(step, dict):
                    cls._validation_error(errors, step_prefix, "必须是对象")
                    continue
                for key in ("desc", "expect"):
                    if not isinstance(step.get(key), str) or not step[key].strip():
                        cls._validation_error(errors, f"{step_prefix}.{key}", "必填且必须是非空字符串")
        return errors

    @classmethod
    async def _save_publish_context(cls, payload: dict, user_key: str, target: dict, requirement_snapshot: dict):
        """保存由 STR 从禅道实时获取的需求快照及其用例集上下文。"""
        asset, _ = await FunctCaseSetDao.save_requirement_snapshot(requirement_snapshot)
        provider = payload.get("agent_provider") or "codex"
        case_set = await FunctCaseSetDao.create_case_set(StrFunctCaseSet(
            funct_project_key=target["funct_project_key"],
            funct_branch_key=target["funct_branch_key"],
            funct_folder_key=target["funct_folder_key"],
            case_set_type="requirement",
            requirement_asset_key=asset.requirement_asset_key,
            story_id=str(requirement_snapshot["source_id"]),
            case_set_title=(
                payload.get("case_set_title")
                or f"需求[{requirement_snapshot['source_id']}] {requirement_snapshot['title']}"
            ),
            case_set_status="finalized",
            created_source="agent",
            agent_provider=provider,
            agent_run_id=payload.get("agent_run_id"),
            agent_conversation_id=payload.get("agent_conversation_id"),
            generation_mode="single_requirement",
            relation_context_json=json.dumps(payload.get("relation_context") or {}, ensure_ascii=False),
            test_plan_markdown=payload.get("test_plan_markdown") or "",
            created_by=user_key,
            updated_by=user_key,
        ))
        attachments = []
        for item in payload.get("attachments") or []:
            attachments.append(StrRequirementAttachment(
                owner_type="case_set",
                owner_key=case_set.case_set_key,
                requirement_asset_key=asset.requirement_asset_key,
                case_set_key=case_set.case_set_key,
                attachment_type=item["attachment_type"],
                file_name=item.get("file_name"),
                mime_type=item.get("mime_type"),
                storage_url=item["storage_url"],
                original_url=item.get("original_url"),
                content_hash=item.get("content_hash"),
                parsed_text_json=(
                    item.get("parsed_text_json") if isinstance(item.get("parsed_text_json"), str)
                    else json.dumps(item.get("parsed_text_json"), ensure_ascii=False)
                    if item.get("parsed_text_json") is not None else None
                ),
                created_by=user_key,
            ))
        await FunctCaseSetDao.add_attachments(attachments)
        await FunctCaseSetDao.create_case_set_version(StrFunctCaseSetVersion(
            case_set_key=case_set.case_set_key,
            version_no=1,
            test_plan_markdown=case_set.test_plan_markdown,
            relation_context_json=case_set.relation_context_json,
            attachment_snapshot_json=json.dumps([
                {
                    "attachment_key": item.attachment_key,
                    "file_name": item.file_name,
                    "attachment_type": item.attachment_type,
                    "storage_url": item.storage_url,
                    "content_hash": item.content_hash,
                }
                for item in attachments
            ], ensure_ascii=False),
            change_reason="Agent 确认发布定稿",
            created_source="agent",
            agent_provider=provider,
            created_by=user_key,
        ))
        return case_set, asset

    @classmethod
    async def publish_requirement_case_set_by_agent(cls, agent_token: str, payload: dict):
        user_key, error = await cls._resolve_user(agent_token)
        if error:
            return error
        validation_errors = cls._validate_publish_payload(payload)
        if validation_errors:
            return {"status": "validation_failed", "errors": validation_errors}

        folder_keys = [payload["target"]["funct_folder_key"]]
        folder_keys.extend(
            item.get("funct_folder_key") for item in payload["cases"]
            if isinstance(item, dict) and item.get("funct_folder_key") is not None
        )
        target, target_error = await cls._resolve_master_target(
            payload["target"]["funct_project_key"],
            folder_keys,
        )
        if target_error:
            return target_error
        target = {
            **target,
            "funct_folder_key": payload["target"]["funct_folder_key"],
        }

        requirement_snapshot, requirement_error = await cls._fetch_live_requirement_snapshot(
            user_key,
            payload["requirement"]["source_id"],
        )
        if requirement_error:
            return requirement_error

        final_case_titles = []
        title_errors = []
        for index, draft_case in enumerate(payload["cases"]):
            final_title, title_error = cls._build_agent_case_title(
                requirement_snapshot["title"],
                draft_case["funct_case_name"],
            )
            if title_error:
                cls._validation_error(title_errors, f"cases[{index}].funct_case_name", title_error)
            final_case_titles.append(final_title)
        if title_errors:
            return {"status": "validation_failed", "errors": title_errors}

        try:
            case_set, requirement_asset = await cls._save_publish_context(
                payload,
                user_key,
                target,
                requirement_snapshot,
            )
        except Exception as exc:
            return {
                "status": "publish_context_failed",
                "message": "需求、方案或附件保存失败，未调用任何用例定稿操作",
                "error_code": "PUBLISH_CONTEXT_ERROR",
                "error_message": str(exc),
            }

        successful_count = 0
        failed_cases = []
        agent_context = {
            "provider": payload.get("agent_provider") or "codex",
            "agent_run_id": payload.get("agent_run_id"),
            "agent_conversation_id": payload.get("agent_conversation_id"),
        }
        source_snapshot = {
            "requirement_asset_key": requirement_asset.requirement_asset_key,
            "story_id": str(payload["requirement"]["source_id"]),
            "case_set_key": case_set.case_set_key,
        }
        for draft_case, final_case_title in zip(payload["cases"], final_case_titles):
            case_payload = {
                "funct_case_key": str(uuid.uuid4()),
                "case_set_key": case_set.case_set_key,
                "funct_project_key": target["funct_project_key"],
                "funct_branch_key": target["funct_branch_key"],
                "funct_folder_key": draft_case.get("funct_folder_key") or payload["target"]["funct_folder_key"],
                "funct_case_name": final_case_title,
                "funct_case_priority": draft_case.get("funct_case_priority", 3),
                "funct_case_precondition": draft_case.get("funct_case_precondition") or "",
                "funct_case_step": draft_case["funct_case_step"],
                "funct_case_status": "定稿",
                "funct_case_belong_to_story": draft_case.get("funct_case_belong_to_story") or str(payload["requirement"]["source_id"]),
                "version_type": "agent_create",
                "change_reason": "Agent 确认发布定稿",
                "agent_context_json": agent_context,
                "source_snapshot_json": source_snapshot,
            }
            result = await FunctCaseService.add_funct_case([case_payload], user_key)
            if result.get("msg") != "新增成功":
                failed_cases.append({
                    "client_case_id": draft_case["client_case_id"],
                    "funct_case_key": case_payload["funct_case_key"],
                    "title": final_case_title,
                    "stage": "save_final",
                    "message": result.get("error_message") or result.get("msg") or "STR 保存定稿失败",
                    "retry_mode": "save_again",
                    "retry_case": case_payload,
                })
                continue
            sync_result = (result.get("zentao_sync_result") or {}).get("results") or []
            sync_item = sync_result[0] if sync_result else None
            if not sync_item or sync_item.get("result") != "success":
                failed_cases.append({
                    "client_case_id": draft_case["client_case_id"],
                    "funct_case_key": case_payload["funct_case_key"],
                    "title": final_case_title,
                    "stage": "zentao_sync",
                    "message": (sync_item or {}).get("message") or "禅道同步失败",
                    "retry_mode": "resync_existing",
                })
                continue
            successful_count += 1

        if not failed_cases:
            return {
                "status": "success",
                "case_set_key": case_set.case_set_key,
                "total_count": len(payload["cases"]),
                "successful_count": successful_count,
                "failed_count": 0,
                "master_branch_key": target["funct_branch_key"],
                "requirement_asset_key": requirement_asset.requirement_asset_key,
                "requirement_snapshot_version": requirement_asset.snapshot_version,
                "requirement_snapshot_source": "zentao_live",
            }
        return {
            "status": "partial_failed",
            "case_set_key": case_set.case_set_key,
            "total_count": len(payload["cases"]),
            "successful_count": successful_count,
            "failed_count": len(failed_cases),
            "master_branch_key": target["funct_branch_key"],
            "requirement_asset_key": requirement_asset.requirement_asset_key,
            "requirement_snapshot_version": requirement_asset.snapshot_version,
            "requirement_snapshot_source": "zentao_live",
            "failed_cases": failed_cases,
        }

    @classmethod
    async def retry_failed_functional_cases_by_agent(cls, agent_token: str, failed_cases: list[dict]):
        user_key, error = await cls._resolve_user(agent_token)
        if error:
            return error
        if not isinstance(failed_cases, list) or not failed_cases:
            return {"status": "invalid_request", "message": "failed_cases 必须是非空数组"}
        still_failed = []
        success_count = 0
        for item in failed_cases:
            retry_mode = item.get("retry_mode") if isinstance(item, dict) else None
            if retry_mode == "save_again" and isinstance(item.get("retry_case"), dict):
                retry_case = item["retry_case"]
                target, target_error = await cls._resolve_master_target(
                    retry_case.get("funct_project_key", ""),
                    [retry_case.get("funct_folder_key")],
                )
                if target_error:
                    still_failed.append({**item, "message": target_error["message"]})
                    continue
                retry_case = {**retry_case, "funct_branch_key": target["funct_branch_key"]}
                result = await FunctCaseService.add_funct_case([retry_case], user_key)
                sync_items = (result.get("zentao_sync_result") or {}).get("results") or []
                sync_item = sync_items[0] if sync_items else None
                if result.get("msg") == "新增成功" and sync_item and sync_item.get("result") == "success":
                    success_count += 1
                    continue
                still_failed.append({**item, "message": (sync_item or {}).get("message") or result.get("error_message") or result.get("msg")})
                continue
            if retry_mode == "resync_existing" and item.get("funct_case_key"):
                case = await FunctTestCaseDao.get_funct_case_by_key(item["funct_case_key"])
                if not case:
                    still_failed.append({**item, "message": "待重试的功能用例不存在或已删除"})
                    continue
                target, target_error = await cls._resolve_master_target(case.funct_project_key)
                if target_error:
                    still_failed.append({**item, "message": target_error["message"]})
                    continue
                if case.funct_branch_key != target["funct_branch_key"]:
                    still_failed.append({**item, "message": "待重试用例不属于项目 master 分支，未执行重推"})
                    continue
                sync_result = await FunctCaseService._sync_cases_to_zentao(
                    [item["funct_case_key"]], user_key,
                    trigger_source="agent", trigger_action="retry_failed", sync_scope="single_case",
                )
                sync_item = ((sync_result or {}).get("results") or [{}])[0]
                if sync_item.get("result") == "success":
                    success_count += 1
                    continue
                still_failed.append({**item, "message": sync_item.get("message") or "禅道同步失败"})
                continue
            still_failed.append({**item, "message": "失败项重试参数不完整"})
        return {
            "status": "success" if not still_failed else "partial_failed",
            "total_count": len(failed_cases),
            "successful_count": success_count,
            "failed_count": len(still_failed),
            "failed_cases": still_failed,
        }
