# -*- coding: utf-8 -*-
# @Time    : 2026/6/24
# @Author  : lwc
# @File    : api_scan_service.py
# @Description : 接口扫描service

import asyncio
import json
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
try:
    from pydantic.alias_generators import to_snake as pydantic_to_snake
except Exception:  # pragma: no cover
    pydantic_to_snake = None

from app.dao.ifaceauto.api_scan_dao import ApiScanDao


class ApiScanService:
    RISK_ORDER = {"low": 1, "medium": 2, "high": 3}
    HTTP_METHODS = {"get", "post", "put", "delete", "patch", "head", "options"}
    BUILTIN_AUTH_PATH = "/api/test/system/users/getauth"
    BUILTIN_AUTH_TAG = "公共模块"
    PRESERVED_PARAM_NAMES = {"Auth", "Authorization"}

    @staticmethod
    async def start_api_scan_task(task_name: str, api_project_key: str, api_branch_key: str,
                                  scan_url: str, current_user_key: str):
        task_key = str(uuid.uuid4())
        data = await ApiScanDao.create_scan_task(
            task_key, task_name or "接口扫描任务", api_project_key, api_branch_key, scan_url, current_user_key
        )
        if data.get("msg") == "任务创建成功":
            asyncio.create_task(
                ApiScanService.run_scan_task(task_key, api_project_key, api_branch_key, scan_url)
            )
        return {"msg": data.get("msg"), "task_key": task_key}

    @staticmethod
    async def run_scan_task(task_key: str, api_project_key: str, api_branch_key: str, scan_url: str):
        try:
            await ApiScanDao.update_scan_task_status(
                task_key,
                status='running',
                progress=1,
                started_at=datetime.now()
            )
            await ApiScanService._write_task_log(task_key, f"开始扫描任务，扫描地址: {scan_url}")
            await ApiScanService._write_task_log(task_key, "开始拉取远端接口文档")

            openapi_data = await ApiScanService._pull_remote_openapi(scan_url)
            ApiScanService._inject_builtin_openapi_paths(openapi_data)
            await ApiScanDao.update_scan_task_status(task_key, status='running', progress=10)
            await ApiScanService._write_task_log(
                task_key, f"拉取成功，检测到 OpenAPI 版本 {openapi_data.get('openapi', 'unknown')}"
            )

            await ApiScanService._write_task_log(task_key, "开始解析远端接口")
            remote_docs = ApiScanService._parse_openapi_to_docs(openapi_data)
            await ApiScanDao.update_scan_task_status(task_key, status='running', progress=35)
            await ApiScanService._write_task_log(task_key, f"获取到 {len(remote_docs)} 个接口")

            await ApiScanService._write_task_log(task_key, "开始加载本地接口文档")
            local_raw_docs = await ApiScanDao.get_local_api_docs(api_project_key, api_branch_key)
            local_docs = [ApiScanService._normalize_local_doc(item) for item in local_raw_docs]
            await ApiScanDao.update_scan_task_status(task_key, status='running', progress=50)
            await ApiScanService._write_task_log(task_key, f"当前分支已有 {len(local_docs)} 个接口")

            await ApiScanService._write_task_log(task_key, "开始 Diff 分析")
            changes, details, summary = ApiScanService._diff_docs(
                task_key, api_project_key, api_branch_key, local_docs, remote_docs
            )
            await ApiScanDao.update_scan_task_status(task_key, status='running', progress=75)
            await ApiScanService._write_task_log(
                task_key,
                f"Diff 完成，新增 {summary['added_count']} 个，删除 {summary['removed_count']} 个，变更 {summary['changed_count']} 个，未变更 {summary['unchanged_count']} 个"
            )

            await ApiScanService._write_task_log(task_key, "开始影响用例分析")
            total_affected_case_count = await ApiScanService._fill_case_impact_counts(
                api_project_key, api_branch_key, changes
            )
            await ApiScanDao.update_scan_task_status(task_key, status='running', progress=90)
            await ApiScanService._write_task_log(task_key, f"影响分析完成，共影响 {total_affected_case_count} 条用例")

            await ApiScanDao.batch_save_scan_result(changes, details)
            await ApiScanDao.finish_scan_task(
                task_key=task_key,
                total_api_count=len(remote_docs),
                matched_api_count=summary["matched_count"],
                added_count=summary["added_count"],
                removed_count=summary["removed_count"],
                changed_count=summary["changed_count"],
                affected_case_count=total_affected_case_count
            )
            await ApiScanService._write_task_log(task_key, "扫描任务完成")
        except Exception as e:
            print(e)
            await ApiScanDao.update_scan_task_status(
                task_key,
                status='failed',
                progress=100,
                error_message=str(e),
                finished_at=datetime.now()
            )
            await ApiScanService._write_task_log(task_key, f"扫描任务失败: {e}", log_level='error')

    @staticmethod
    async def get_api_scan_tasks(api_project_key: str = None, api_branch_key: str = None):
        return await ApiScanDao.get_scan_tasks(api_project_key, api_branch_key)

    @staticmethod
    async def get_api_scan_logs(task_key: str):
        logs = await ApiScanDao.get_scan_logs(task_key)
        return [
            {
                "time": item.created_at.strftime("%H:%M:%S"),
                "content": item.content,
                "log_level": item.log_level
            }
            for item in logs
        ]

    @staticmethod
    async def get_api_scan_changes(task_key: str):
        changes = await ApiScanDao.get_scan_changes(task_key)
        doc_group_map = await ApiScanDao.get_doc_group_map([
            item.doc_key for item in changes if getattr(item, "doc_key", None)
        ])
        return [ApiScanService._serialize_scan_change(item, doc_group_map) for item in changes]

    @staticmethod
    async def get_api_scan_change_detail(change_key: str):
        change = await ApiScanDao.get_scan_change(change_key)
        details = await ApiScanDao.get_scan_change_details(change_key)

        impact_cases = []
        target_operation_ids = []
        if change:
            if change.operation_id_old:
                target_operation_ids.append(change.operation_id_old)
            elif change.operation_id_new and change.change_type != 'added':
                target_operation_ids.append(change.operation_id_new)

            case_refs = await ApiScanDao.get_case_refs_by_operation_ids(
                change.api_project_key, change.api_branch_key, list(set(target_operation_ids))
            )
            impact_cases = [
                {
                    "case_key": item["case_key"],
                    "case_name": item["case_name"],
                    "case_branch_key": item["case_branch_key"],
                    "node_id": item["node_id"],
                    "sampler_name": item["sampler_name"],
                    "level": change.risk_level,
                    "reason": ApiScanService._build_impact_reason(change.change_type, change.label)
                }
                for item in case_refs
            ]

        return {
            "change_key": change.change_key if change else "",
            "label": change.label if change else "",
            "change_type": change.change_type if change else "",
            "status": change.status if change else "",
            "risk_level": change.risk_level if change else "low",
            "match_type": change.match_type if change else "",
            "old_snapshot": change.old_snapshot if change and change.old_snapshot else "{}",
            "new_snapshot": change.new_snapshot if change and change.new_snapshot else "{}",
            "change_details": [
                {
                    "label": item.label,
                    "value": item.reason,
                    "risk_level": item.risk_level,
                    "section": item.section,
                    "detail_type": item.detail_type,
                    "field_path": item.field_path
                }
                for item in details
            ],
            "impact_cases": impact_cases
        }

    @staticmethod
    def _serialize_scan_change(change, doc_group_map: Optional[Dict[str, Dict[str, Optional[str]]]] = None) -> dict:
        data = change.model_dump()
        group_key, group_name = ApiScanService._resolve_change_group(data, doc_group_map or {})
        data["group_key"] = group_key
        data["group_name"] = group_name
        return data

    @staticmethod
    async def update_api_scan_change_status(change_key: str, status: str):
        return await ApiScanDao.update_scan_change_status(change_key, status)

    @staticmethod
    async def _pull_remote_openapi(scan_url: str) -> dict:
        async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
            response = await client.get(scan_url)
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, dict) or "paths" not in data:
            raise ValueError("远端返回的数据不是合法的 OpenAPI JSON")
        return data

    @staticmethod
    async def _write_task_log(task_key: str, content: str, log_level: str = 'info'):
        await ApiScanDao.add_scan_log(task_key, content, log_level)

    @staticmethod
    def _inject_builtin_openapi_paths(openapi_data: dict):
        if not isinstance(openapi_data, dict):
            return

        paths = openapi_data.setdefault("paths", {})
        if not isinstance(paths, dict):
            openapi_data["paths"] = {}
            paths = openapi_data["paths"]

        path_item = paths.get(ApiScanService.BUILTIN_AUTH_PATH)
        if not isinstance(path_item, dict):
            path_item = {}
            paths[ApiScanService.BUILTIN_AUTH_PATH] = path_item

        path_item["get"] = {
            "tags": [ApiScanService.BUILTIN_AUTH_TAG],
            "summary": "获取数据权限",
            "operationId": "getauth",
            "parameters": [
                {
                    "name": "offset",
                    "in": "query",
                    "required": False,
                    "schema": {"type": "integer", "default": 0}
                },
                {
                    "name": "limit",
                    "in": "query",
                    "required": False,
                    "schema": {"type": "integer", "default": 10}
                },
                {
                    "name": "sk",
                    "in": "query",
                    "required": False,
                    "schema": {"type": "string", "default": "000111222333222111000"}
                },
                {
                    "name": "username",
                    "in": "query",
                    "required": False,
                    "schema": {"type": "string", "default": "${username}"}
                }
            ],
            "responses": {
                "200": {
                    "description": "成功",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "status": {"type": "integer"},
                                    "message": {"type": "string"},
                                    "data": {
                                        "type": "array",
                                        "items": {"type": "object"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

    @staticmethod
    def _parse_openapi_to_docs(openapi_data: dict) -> List[dict]:
        docs = []
        components = openapi_data.get("components", {})
        paths = openapi_data.get("paths", {})
        for path, path_item in paths.items():
            common_parameters = path_item.get("parameters", []) if isinstance(path_item, dict) else []
            for method, operation in path_item.items():
                if method.lower() not in ApiScanService.HTTP_METHODS:
                    continue
                docs.append(
                    ApiScanService._normalize_remote_doc(
                        path, method, operation, components, common_parameters
                    )
                )
        return docs

    @staticmethod
    def _normalize_remote_doc(path: str, method: str, operation: dict, components: dict,
                              common_parameters: Optional[List[dict]] = None) -> dict:
        all_parameters = []
        if common_parameters:
            all_parameters.extend(common_parameters)
        all_parameters.extend(operation.get("parameters", []))

        req_params = []
        req_required = []
        if all_parameters:
            req_params, req_required = ApiScanService._parse_operation_parameters(all_parameters, components)

        request_body = operation.get("requestBody", {})
        req_content_type = ""
        if request_body:
            body_content = request_body.get("content", {})
            req_content_type, body_schema = ApiScanService._pick_content_schema(body_content)
            if body_schema:
                req_params = ApiScanService._schema_to_param_tree(body_schema, components)
                req_required = [
                    item["name"] for item in req_params if item.get("required") is True
                ]

        responses = operation.get("responses", {})
        doc_res_status, response_info = ApiScanService._pick_response(responses)
        doc_res_content_type = "*/*"
        doc_res_params = []
        if response_info:
            res_content = response_info.get("content", {})
            doc_res_content_type, response_schema = ApiScanService._pick_content_schema(res_content)
            if response_schema:
                doc_res_params = ApiScanService._schema_to_param_tree(response_schema, components)

        doc_name = (
            operation.get("summary")
            or operation.get("description")
            or operation.get("operationId")
            or f"{method.upper()} {path}"
        )
        doc_desc = operation.get("description") or ""
        operation_id = operation.get("operationId") or doc_name

        return {
            "doc_key": None,
            "project_key": None,
            "branch_key": None,
            "folder_key": None,
            "folder_name": None,
            "doc_name": doc_name,
            "doc_path": ApiScanService._normalize_path(path),
            "doc_method": method.upper(),
            "doc_operationId": operation_id,
            "doc_tags": operation.get("tags", []) or [],
            "doc_req_content_type": req_content_type,
            "doc_req_params": req_params,
            "doc_req_required": req_required,
            "doc_res_status": doc_res_status,
            "doc_res_content_type": doc_res_content_type or "*/*",
            "doc_res_params": doc_res_params,
            "doc_res_required": [],
            "doc_desc": doc_desc,
            "match_key": ApiScanService._build_match_key(method.upper(), path)
        }

    @staticmethod
    def _normalize_local_doc(item: dict) -> dict:
        method = (item.get("doc_method") or "").upper()
        path = item.get("doc_path") or ""
        return {
            "doc_key": item.get("doc_key"),
            "project_key": item.get("project_key"),
            "folder_key": item.get("folder_key"),
            "folder_name": item.get("folder_name"),
            "branch_key": item.get("branch_key"),
            "doc_name": item.get("doc_name") or "",
            "doc_path": ApiScanService._normalize_path(path),
            "doc_method": method,
            "doc_operationId": item.get("doc_operationId") or "",
            "doc_tags": [],
            "doc_req_content_type": item.get("doc_req_content_type") or "",
            "doc_req_params": ApiScanService._safe_json_loads(item.get("doc_req_params"), []),
            "doc_req_required": ApiScanService._safe_json_loads(item.get("doc_req_required"), []),
            "doc_res_status": item.get("doc_res_status") or "200",
            "doc_res_content_type": item.get("doc_res_content_type") or "*/*",
            "doc_res_params": ApiScanService._safe_json_loads(item.get("doc_res_params"), []),
            "doc_res_required": ApiScanService._safe_json_loads(item.get("doc_res_required"), []),
            "doc_desc": item.get("doc_desc") or "",
            "match_key": ApiScanService._build_match_key(method, path)
        }

    @staticmethod
    def _safe_json_loads(value: Any, default: Any):
        if value in [None, ""]:
            return default
        if isinstance(value, (list, dict)):
            return value
        try:
            return json.loads(value)
        except Exception:
            return default

    @staticmethod
    def _resolve_change_group(change: Dict[str, Any],
                              doc_group_map: Dict[str, Dict[str, Optional[str]]]) -> Tuple[Optional[str], str]:
        snapshots: List[dict] = []
        old_snapshot = ApiScanService._safe_json_loads(change.get("old_snapshot"), None)
        new_snapshot = ApiScanService._safe_json_loads(change.get("new_snapshot"), None)
        if isinstance(old_snapshot, dict):
            snapshots.append(old_snapshot)
        if isinstance(new_snapshot, dict):
            snapshots.append(new_snapshot)

        for snapshot in snapshots:
            doc_tags = snapshot.get("doc_tags")
            if isinstance(doc_tags, list) and doc_tags:
                first_tag = str(doc_tags[0]).strip()
                if first_tag:
                    return None, first_tag
            if isinstance(doc_tags, str) and doc_tags.strip():
                return None, doc_tags.strip()

        for snapshot in snapshots:
            folder_name = (snapshot.get("folder_name") or "").strip()
            if folder_name:
                return snapshot.get("folder_key"), folder_name

        doc_key = change.get("doc_key")
        if doc_key and doc_key in doc_group_map:
            folder_name = (doc_group_map[doc_key].get("folder_name") or "").strip()
            if folder_name:
                return doc_group_map[doc_key].get("folder_key"), folder_name

        for snapshot in snapshots:
            path_group = ApiScanService._build_path_group(snapshot.get("doc_path") or "")
            if path_group:
                return None, path_group

        return None, "未分类"

    @staticmethod
    def _build_path_group(path: str) -> Optional[str]:
        normalized_path = ApiScanService._normalize_path(path)
        segments = [segment for segment in normalized_path.split("/") if segment]
        if not segments:
            return None

        ignored_prefixes = {"api", "v1", "v2", "v3", "openapi"}
        for segment in segments:
            if segment.lower() in ignored_prefixes:
                continue
            return segment
        return segments[0]

    @staticmethod
    def _build_match_key(method: str, path: str) -> str:
        return f"{method.upper()} {ApiScanService._normalize_path(path)}"

    @staticmethod
    def _normalize_path(path: str) -> str:
        path = (path or "").strip()
        if not path:
            return "/"
        if not path.startswith("/"):
            path = f"/{path}"
        if len(path) > 1 and path.endswith("/"):
            path = path.rstrip("/")
        return path

    @staticmethod
    def _pick_content_schema(content: dict) -> Tuple[str, Optional[dict]]:
        if not isinstance(content, dict) or not content:
            return "", None
        for content_type, content_item in content.items():
            schema = content_item.get("schema")
            if schema:
                return ApiScanService._normalize_content_type(content_type), schema
        return "", None

    @staticmethod
    def _normalize_content_type(content_type: Optional[str], default: str = "") -> str:
        normalized = (content_type or "").strip().lower()
        if not normalized or normalized == "*/*":
            return default
        media_type = normalized.split(";", 1)[0].strip()
        if media_type == "json" or media_type == "application/json" or media_type.endswith("+json"):
            return "json"
        if media_type == "form_data" or media_type == "multipart/form-data":
            return "form_data"
        if media_type == "text" or media_type == "text/plain":
            return "text"
        if media_type == "binary" or media_type == "application/octet-stream":
            return "binary"
        return media_type

    @staticmethod
    def _pick_response(responses: dict) -> Tuple[str, dict]:
        if not isinstance(responses, dict) or not responses:
            return "200", {}
        if "200" in responses:
            return "200", responses["200"]
        for code in responses:
            if str(code).startswith("2"):
                return str(code), responses[code]
        first_key = next(iter(responses))
        return str(first_key), responses[first_key]

    @staticmethod
    def _parse_operation_parameters(parameters: List[dict], components: dict) -> Tuple[List[dict], List[str]]:
        req_params = []
        req_required = []
        for param in parameters:
            schema = ApiScanService._resolve_schema(param.get("schema", {}), components)
            param_items = ApiScanService._expand_operation_parameter(param, schema, components)
            req_params.extend(param_items)
            req_required.extend([
                item["name"] for item in param_items
                if item.get("required") and item.get("name")
            ])
        return req_params, req_required

    @staticmethod
    def _expand_operation_parameter(param: dict, schema: dict, components: dict) -> List[dict]:
        param_in = (param.get("in") or "").lower()
        schema_type = ApiScanService._get_schema_type(schema)

        # OpenAPI 有时会把 query 参数包装成 arg0/object，这里需要去掉包装层，只保留真实字段。
        if param_in == "query" and schema_type == "object":
            properties = schema.get("properties", {}) or {}
            required_set = set(schema.get("required", []) or [])
            if properties:
                return [
                    ApiScanService._build_shallow_param_item(
                        name,
                        prop_schema,
                        name in required_set,
                        components=components
                    )
                    for name, prop_schema in properties.items()
                ]

        return [ApiScanService._build_shallow_param_item(
            param.get("name", ""),
            schema,
            bool(param.get("required", False)),
            param.get("description", ""),
            components
        )]

    @staticmethod
    def _build_shallow_param_item(name: str, schema: dict, required: bool,
                                  desc_override: Optional[str] = None,
                                  components: Optional[dict] = None) -> dict:
        resolved_schema = ApiScanService._resolve_schema(schema, components or {})
        desc = resolved_schema.get("description", "")
        if desc_override:
            desc = desc_override
        normalized_name = ApiScanService._normalize_param_name(name)
        return {
            "name": normalized_name,
            "type": ApiScanService._get_schema_type(resolved_schema),
            "desc": desc,
            "required": required
        }

    @staticmethod
    def _resolve_schema(schema: Optional[dict], components: dict, visited: Optional[Set[str]] = None) -> dict:
        if not schema:
            return {}
        if visited is None:
            visited = set()

        if "$ref" in schema:
            ref_name = schema["$ref"].split("/")[-1]
            if ref_name in visited:
                return {}
            target_schema = components.get("schemas", {}).get(ref_name, {})
            merged = dict(target_schema)
            overlay = {k: v for k, v in schema.items() if k != "$ref"}
            merged.update(overlay)
            return ApiScanService._resolve_schema(merged, components, visited | {ref_name})

        if "allOf" in schema:
            merged_schema: Dict[str, Any] = {
                "type": "object",
                "properties": {},
                "required": []
            }
            for sub_schema in schema.get("allOf", []):
                resolved = ApiScanService._resolve_schema(sub_schema, components, visited)
                merged_schema["properties"].update(resolved.get("properties", {}))
                merged_schema["required"].extend(resolved.get("required", []))
                if resolved.get("description") and not merged_schema.get("description"):
                    merged_schema["description"] = resolved.get("description")
                if resolved.get("type") and resolved.get("type") != "object":
                    merged_schema["type"] = resolved.get("type")
                    if resolved.get("items"):
                        merged_schema["items"] = resolved.get("items")
            return merged_schema

        resolved_schema = dict(schema)
        if "items" in resolved_schema and isinstance(resolved_schema["items"], dict):
            resolved_schema["items"] = ApiScanService._resolve_schema(
                resolved_schema["items"], components, visited
            )
        return resolved_schema

    @staticmethod
    def _get_schema_type(schema: dict) -> str:
        if not schema:
            return "string"
        if schema.get("type"):
            return schema.get("type")
        if schema.get("properties"):
            return "object"
        if schema.get("items"):
            return "array"
        return "string"

    @staticmethod
    def _schema_to_param_tree(schema: dict, components: dict) -> List[dict]:
        resolved_schema = ApiScanService._resolve_schema(schema, components)
        # ref_stack 只记录当前展开分支，不能做成全局去重；同一 DTO 出现在兄弟字段中时仍应完整展示。
        ref_stack = ApiScanService._get_outer_schema_ref_names(schema)
        return ApiScanService._build_schema_children(
            resolved_schema, schema, components, ref_stack
        )

    @staticmethod
    def _get_outer_schema_ref_names(schema: Optional[dict]) -> Set[str]:
        """提取当前 schema 声明层的引用，不深入 properties/items，避免误判普通子字段。"""
        if not isinstance(schema, dict):
            return set()

        ref_names = set()
        ref = schema.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            ref_names.add(ref.rsplit("/", 1)[-1])

        # 现有解析器支持 allOf；这里同步识别组合声明中的引用链。
        for sub_schema in schema.get("allOf", []) or []:
            ref_names.update(ApiScanService._get_outer_schema_ref_names(sub_schema))
        return ref_names

    @staticmethod
    def _build_schema_children(resolved_schema: dict, raw_schema: Optional[dict], components: dict,
                               ref_stack: Set[str]) -> List[dict]:
        """根据已解析 schema 展开字段，同时保留原始 schema 中的 $ref 路径信息。"""
        schema_type = ApiScanService._get_schema_type(resolved_schema)
        if schema_type == "object":
            return ApiScanService._build_object_children(resolved_schema, components, ref_stack)
        if schema_type != "array":
            return []

        raw_items_schema = (raw_schema or {}).get("items", {})
        item_ref_names = ApiScanService._get_outer_schema_ref_names(raw_items_schema)
        # 例如 Node.children.items 再次引用 Node：字段本身保留，但不再无限展开下一层。
        if ref_stack.intersection(item_ref_names):
            return []

        resolved_items_schema = resolved_schema.get("items", {})
        item_ref_stack = ref_stack | item_ref_names
        return ApiScanService._build_schema_children(
            resolved_items_schema, raw_items_schema, components, item_ref_stack
        )

    @staticmethod
    def _build_object_children(schema: dict, components: dict, ref_stack: Optional[Set[str]] = None) -> List[dict]:
        ref_stack = ref_stack or set()
        properties = schema.get("properties", {}) or {}
        required_set = set(schema.get("required", []) or [])
        children = []
        for name, prop_schema in properties.items():
            children.append(
                ApiScanService._build_param_node(
                    name, prop_schema, components, name in required_set, ref_stack
                )
            )
        return children

    @staticmethod
    def _build_param_node(name: str, schema: dict, components: dict, required: bool,
                          ref_stack: Optional[Set[str]] = None) -> dict:
        ref_stack = ref_stack or set()
        schema_ref_names = ApiScanService._get_outer_schema_ref_names(schema)
        resolved_schema = ApiScanService._resolve_schema(schema, components)
        schema_type = ApiScanService._get_schema_type(resolved_schema)
        node = {
            "name": ApiScanService._normalize_param_name(name),
            "type": schema_type,
            "desc": resolved_schema.get("description", ""),
            "required": required
        }

        # 已在当前分支出现的引用说明形成了直接或间接循环；保留当前字段，终止其子树。
        if ref_stack.intersection(schema_ref_names):
            if schema_type == "array":
                node["children"] = []
            return node

        next_ref_stack = ref_stack | schema_ref_names
        if schema_type == "object":
            node["children"] = ApiScanService._build_schema_children(
                resolved_schema, schema, components, next_ref_stack
            )
        elif schema_type == "array":
            node["children"] = ApiScanService._build_schema_children(
                resolved_schema, schema, components, next_ref_stack
            )
        return node

    @staticmethod
    def _normalize_param_name(name: Any) -> str:
        raw_name = str(name or "").strip()
        if not raw_name:
            return ""
        if raw_name in ApiScanService.PRESERVED_PARAM_NAMES:
            return raw_name
        # 已经是 snake_case、全小写，或者只有首字母大写的名称先保持不动。
        # 这里只重点处理 userSuperior / organizationId / createMode 这种 lowerCamel 字段。
        if "_" in raw_name or not any(ch.isupper() for ch in raw_name[1:]):
            return raw_name
        if pydantic_to_snake is not None:
            return pydantic_to_snake(raw_name)
        first_pass = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", raw_name)
        second_pass = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", first_pass)
        return second_pass.lower()

    @staticmethod
    def _diff_docs(task_key: str, api_project_key: str, api_branch_key: str, local_docs: List[dict],
                   remote_docs: List[dict]) -> Tuple[List[dict], List[dict], dict]:
        local_by_match_key = {}
        local_by_operation_id = {}
        for doc in local_docs:
            local_by_match_key[doc["match_key"]] = doc
            if doc.get("doc_operationId") and doc["doc_operationId"] not in local_by_operation_id:
                local_by_operation_id[doc["doc_operationId"]] = doc

        matched_local_doc_keys = set()
        changes = []
        details = []
        matched_count = 0
        added_count = 0
        removed_count = 0
        changed_count = 0
        unchanged_count = 0

        for remote_doc in remote_docs:
            local_doc = None
            match_type = "new_only"

            match_doc = local_by_match_key.get(remote_doc["match_key"])
            if match_doc and match_doc["doc_key"] not in matched_local_doc_keys:
                local_doc = match_doc
                match_type = "method_path"
            else:
                operation_id = remote_doc.get("doc_operationId")
                match_doc = local_by_operation_id.get(operation_id)
                if match_doc and match_doc["doc_key"] not in matched_local_doc_keys:
                    local_doc = match_doc
                    match_type = "operation_id"

            if local_doc is None:
                added_count += 1
                change_item, detail_items = ApiScanService._build_change_records(
                    task_key, api_project_key, api_branch_key, None, remote_doc, "added", "new_only"
                )
                changes.append(change_item)
                details.extend(detail_items)
                continue

            matched_local_doc_keys.add(local_doc["doc_key"])
            matched_count += 1
            diff_result = ApiScanService._build_diff_result(local_doc, remote_doc, match_type)
            if diff_result["has_change"]:
                changed_count += 1
                change_item, detail_items = ApiScanService._build_change_records(
                    task_key, api_project_key, api_branch_key, local_doc, remote_doc, "modified", match_type, diff_result
                )
                changes.append(change_item)
                details.extend(detail_items)
            else:
                unchanged_count += 1
                change_item, detail_items = ApiScanService._build_change_records(
                    task_key, api_project_key, api_branch_key, local_doc, remote_doc, "unchanged", match_type,
                    ApiScanService._build_unchanged_change_details(local_doc, remote_doc)
                )
                changes.append(change_item)
                details.extend(detail_items)

        for local_doc in local_docs:
            if local_doc["doc_key"] in matched_local_doc_keys:
                continue
            removed_count += 1
            change_item, detail_items = ApiScanService._build_change_records(
                task_key, api_project_key, api_branch_key, local_doc, None, "removed", "old_only"
            )
            changes.append(change_item)
            details.extend(detail_items)

        return changes, details, {
            "matched_count": matched_count,
            "added_count": added_count,
            "removed_count": removed_count,
            "changed_count": changed_count,
            "unchanged_count": unchanged_count
        }

    @staticmethod
    def _build_change_records(task_key: str, api_project_key: str, api_branch_key: str,
                              old_doc: Optional[dict], new_doc: Optional[dict],
                              change_type: str, match_type: str,
                              diff_result: Optional[dict] = None) -> Tuple[dict, List[dict]]:
        change_key = str(uuid.uuid4())
        label_method = (new_doc or old_doc).get("doc_method", "")
        label_path = (new_doc or old_doc).get("doc_path", "")
        label = f"{label_method} {label_path}".strip()

        if diff_result is None:
            diff_result = ApiScanService._build_default_change_details(old_doc, new_doc, change_type)

        old_snapshot_doc = ApiScanService._normalize_doc_for_diff(old_doc) if old_doc else None
        new_snapshot_doc = ApiScanService._normalize_doc_for_diff(new_doc) if new_doc else None
        old_snapshot = json.dumps(old_snapshot_doc, ensure_ascii=False, indent=2) if old_snapshot_doc else "{}"
        new_snapshot = json.dumps(new_snapshot_doc, ensure_ascii=False, indent=2) if new_snapshot_doc else "{}"

        change_item = {
            "change_key": change_key,
            "task_key": task_key,
            "api_project_key": api_project_key,
            "api_branch_key": api_branch_key,
            "doc_key": old_doc.get("doc_key") if old_doc else None,
            "label": label,
            "change_type": change_type,
            "status": ApiScanService._default_change_status(change_type),
            "risk_level": diff_result["risk_level"],
            "match_type": match_type,
            "doc_name_old": old_doc.get("doc_name") if old_doc else None,
            "doc_name_new": new_doc.get("doc_name") if new_doc else None,
            "doc_path_old": old_doc.get("doc_path") if old_doc else None,
            "doc_path_new": new_doc.get("doc_path") if new_doc else None,
            "doc_method_old": old_doc.get("doc_method") if old_doc else None,
            "doc_method_new": new_doc.get("doc_method") if new_doc else None,
            "operation_id_old": old_doc.get("doc_operationId") if old_doc else None,
            "operation_id_new": new_doc.get("doc_operationId") if new_doc else None,
            "old_snapshot": old_snapshot,
            "new_snapshot": new_snapshot,
            "affected_case_count": 0,
            "change_summary": diff_result["summary"]
        }

        detail_items = []
        for idx, item in enumerate(diff_result["details"], start=1):
            detail_items.append({
                "task_key": task_key,
                "change_key": change_key,
                "section": item["section"],
                "detail_type": item["detail_type"],
                "label": item["label"],
                "field_path": item.get("field_path"),
                "old_value": item.get("old_value"),
                "new_value": item.get("new_value"),
                "reason": item["reason"],
                "risk_level": item["risk_level"],
                "sort_no": idx
            })
        return change_item, detail_items

    @staticmethod
    def _default_change_status(change_type: str) -> str:
        if change_type == "unchanged":
            return "stable"
        return "pending"

    @staticmethod
    def _build_default_change_details(old_doc: Optional[dict], new_doc: Optional[dict], change_type: str) -> dict:
        if change_type == "added":
            reason = f"新增接口: {new_doc.get('doc_method')} {new_doc.get('doc_path')}"
            return {
                "risk_level": "medium",
                "summary": reason,
                "details": [{
                    "section": "base",
                    "detail_type": "interface_added",
                    "label": "新增接口",
                    "field_path": None,
                    "old_value": None,
                    "new_value": new_doc.get("doc_operationId"),
                    "reason": reason,
                    "risk_level": "medium"
                }]
            }
        reason = f"删除接口: {old_doc.get('doc_method')} {old_doc.get('doc_path')}"
        return {
            "risk_level": "high",
            "summary": reason,
            "details": [{
                "section": "base",
                "detail_type": "interface_removed",
                "label": "删除接口",
                "field_path": None,
                "old_value": old_doc.get("doc_operationId"),
                "new_value": None,
                "reason": reason,
                "risk_level": "high"
            }]
        }

    @staticmethod
    def _build_unchanged_change_details(old_doc: Optional[dict], new_doc: Optional[dict]) -> dict:
        label_method = (new_doc or old_doc).get("doc_method", "")
        label_path = (new_doc or old_doc).get("doc_path", "")
        reason = f"接口无变化: {label_method} {label_path}".strip()
        return {
            "risk_level": "low",
            "summary": reason,
            "details": [{
                "section": "base",
                "detail_type": "interface_unchanged",
                "label": "无变化",
                "field_path": None,
                "old_value": None,
                "new_value": None,
                "reason": reason,
                "risk_level": "low"
            }]
        }

    @staticmethod
    def _build_diff_result(old_doc: dict, new_doc: dict, match_type: str = "") -> dict:
        old_doc = ApiScanService._normalize_doc_for_diff(old_doc)
        new_doc = ApiScanService._normalize_doc_for_diff(new_doc)
        detail_list = []
        max_risk = "low"

        def add_detail(section: str, detail_type: str, label: str, reason: str,
                       old_value: Any = None, new_value: Any = None,
                       field_path: Optional[str] = None, risk_level: str = "low"):
            nonlocal max_risk
            detail_list.append({
                "section": section,
                "detail_type": detail_type,
                "label": label,
                "field_path": field_path,
                "old_value": ApiScanService._dump_simple_value(old_value),
                "new_value": ApiScanService._dump_simple_value(new_value),
                "reason": reason,
                "risk_level": risk_level
            })
            max_risk = ApiScanService._merge_risk(max_risk, risk_level)

        base_fields = [
            ("doc_name", "接口名称", "name_changed", "low"),
            ("doc_desc", "接口描述", "desc_changed", "low"),
            ("doc_operationId", "operationId", "operation_id_changed", "medium"),
            ("doc_req_content_type", "请求类型", "request_content_type_changed", "medium"),
            ("doc_res_content_type", "响应类型", "response_content_type_changed", "medium"),
        ]
        for field_name, label, detail_type, risk in base_fields:
            if field_name == "doc_operationId" and ApiScanService._should_ignore_operation_id_diff(
                old_doc, new_doc, match_type
            ):
                continue
            if (old_doc.get(field_name) or "") != (new_doc.get(field_name) or ""):
                add_detail(
                    "base",
                    detail_type,
                    label,
                    f"{label}发生变化: {old_doc.get(field_name, '')} -> {new_doc.get(field_name, '')}",
                    old_doc.get(field_name),
                    new_doc.get(field_name),
                    field_name,
                    risk
                )

        old_request_map = ApiScanService._flatten_params(old_doc.get("doc_req_params", []))
        new_request_map = ApiScanService._flatten_params(new_doc.get("doc_req_params", []))
        ApiScanService._compare_param_maps(old_request_map, new_request_map, "request", add_detail)

        old_response_map = ApiScanService._flatten_params(old_doc.get("doc_res_params", []))
        new_response_map = ApiScanService._flatten_params(new_doc.get("doc_res_params", []))
        ApiScanService._compare_param_maps(old_response_map, new_response_map, "response", add_detail)

        summary = "；".join(item["reason"] for item in detail_list[:5]) if detail_list else "无变化"
        return {
            "has_change": bool(detail_list),
            "risk_level": max_risk,
            "summary": summary,
            "details": detail_list
        }

    @staticmethod
    def _should_ignore_operation_id_diff(old_doc: dict, new_doc: dict, match_type: str) -> bool:
        if match_type != "method_path":
            return False

        old_operation_id = (old_doc.get("doc_operationId") or "").strip()
        new_operation_id = (new_doc.get("doc_operationId") or "").strip()
        old_doc_name = (old_doc.get("doc_name") or "").strip()

        if not old_operation_id or not new_operation_id:
            return False
        if old_operation_id == new_operation_id:
            return False

        # 兼容历史手工录入数据：旧文档没有独立 operationId 时，通常直接回填成 doc_name。
        return old_operation_id == old_doc_name

    @staticmethod
    def _flatten_params(params: List[dict], parent_path: str = "") -> Dict[str, dict]:
        result = {}
        for item in params or []:
            name = item.get("name", "")
            if not name:
                continue
            node_type = item.get("type", "string")
            current_path = name if not parent_path else f"{parent_path}.{name}"
            if node_type == "array":
                current_path = f"{current_path}[]"
            result[current_path] = {
                "type": node_type,
                "desc": item.get("desc", ""),
                "required": bool(item.get("required", False))
            }
            children = item.get("children", [])
            if children:
                result.update(ApiScanService._flatten_params(children, current_path))
        return result

    @staticmethod
    def _normalize_doc_for_diff(doc: dict) -> dict:
        # 扫描来源和前端树控件会混入展示字段；diff 只保留接口契约本身。
        ignored_keys = {"folder_name", "match_key"}
        normalized = {
            key: value for key, value in (doc or {}).items()
            if key not in ignored_keys
        }
        normalized["doc_req_content_type"] = ApiScanService._normalize_content_type(
            normalized.get("doc_req_content_type"), "json"
        )
        normalized["doc_res_content_type"] = ApiScanService._normalize_content_type(
            normalized.get("doc_res_content_type"), "json"
        )
        normalized["doc_req_params"] = ApiScanService._normalize_param_tree(
            normalized.get("doc_req_params", [])
        )
        normalized["doc_res_params"] = ApiScanService._normalize_param_tree(
            normalized.get("doc_res_params", [])
        )
        return normalized

    @staticmethod
    def _normalize_param_tree(params: List[dict]) -> List[dict]:
        result = []
        for item in params or []:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            node = {
                "name": item.get("name", ""),
                "type": item.get("type") or "string",
                "desc": item.get("desc") or "",
                "required": bool(item.get("required", item.get("status", False)))
            }
            children = ApiScanService._normalize_param_tree(item.get("children", []))
            if children:
                node["children"] = children
            result.append(node)
        return result

    @staticmethod
    def _compare_param_maps(old_map: Dict[str, dict], new_map: Dict[str, dict], section: str, add_detail):
        old_keys = set(old_map.keys())
        new_keys = set(new_map.keys())
        added_keys = new_keys - old_keys
        removed_keys = old_keys - new_keys
        common_keys = old_keys & new_keys

        for key in sorted(added_keys):
            meta = new_map[key]
            if section == "request":
                risk = "medium" if meta.get("required") else "low"
                label = "新增字段"
                detail_type = "request_param_added"
            else:
                risk = "low"
                label = "新增返回字段"
                detail_type = "response_field_added"
            add_detail(
                section,
                detail_type,
                label,
                f"{key} 新增",
                None,
                meta.get("type"),
                key,
                risk
            )

        for key in sorted(removed_keys):
            meta = old_map[key]
            if section == "request":
                risk = "high"
                label = "删除字段"
                detail_type = "request_param_removed"
            else:
                risk = "high"
                label = "删除返回字段"
                detail_type = "response_field_removed"
            add_detail(
                section,
                detail_type,
                label,
                f"{key} 删除",
                meta.get("type"),
                None,
                key,
                risk
            )

        for key in sorted(common_keys):
            old_meta = old_map[key]
            new_meta = new_map[key]
            if old_meta.get("type") != new_meta.get("type"):
                add_detail(
                    section,
                    "request_param_type_changed" if section == "request" else "response_field_type_changed",
                    "字段类型变更" if section == "request" else "返回字段类型变更",
                    f"{key}: {old_meta.get('type')} -> {new_meta.get('type')}",
                    old_meta.get("type"),
                    new_meta.get("type"),
                    key,
                    "high"
                )
            if section == "request" and old_meta.get("required") != new_meta.get("required"):
                add_detail(
                    section,
                    "request_param_required_changed",
                    "必填变更",
                    f"{key} 必填状态发生变化",
                    old_meta.get("required"),
                    new_meta.get("required"),
                    key,
                    "high"
                )
            if (old_meta.get("desc") or "") != (new_meta.get("desc") or ""):
                add_detail(
                    section,
                    "field_desc_changed",
                    "字段说明变更" if section == "request" else "返回字段说明变更",
                    f"{key} 描述发生变化",
                    old_meta.get("desc"),
                    new_meta.get("desc"),
                    key,
                    "low"
                )

    @staticmethod
    async def _fill_case_impact_counts(api_project_key: str, api_branch_key: str, changes: List[dict]) -> int:
        target_operation_ids = []
        for change in changes:
            if change["change_type"] not in ["modified", "removed"]:
                continue
            operation_id = change.get("operation_id_old") or change.get("operation_id_new")
            if not operation_id:
                continue
            target_operation_ids.append(operation_id)

        case_refs = await ApiScanDao.get_case_refs_by_operation_ids(
            api_project_key, api_branch_key, list(set(target_operation_ids))
        )
        case_count_map = {}
        unique_case_keys = set()
        for item in case_refs:
            operation_id = item["operation_id"]
            case_count_map.setdefault(operation_id, set()).add(item["case_key"])
            unique_case_keys.add(item["case_key"])

        for change in changes:
            operation_id = change.get("operation_id_old") or change.get("operation_id_new")
            if not operation_id:
                change["affected_case_count"] = 0
                continue
            affected_count = len(case_count_map.get(operation_id, set()))
            change["affected_case_count"] = affected_count
        return len(unique_case_keys)

    @staticmethod
    def _build_impact_reason(change_type: str, label: str) -> str:
        if change_type == "removed":
            return f"{label} 已删除"
        if change_type == "modified":
            return f"{label} 发生变更"
        return f"{label} 需要关注"

    @staticmethod
    def _dump_simple_value(value: Any) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, (dict, list, bool)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    @staticmethod
    def _merge_risk(old_risk: str, new_risk: str) -> str:
        if ApiScanService.RISK_ORDER.get(new_risk, 1) > ApiScanService.RISK_ORDER.get(old_risk, 1):
            return new_risk
        return old_risk
