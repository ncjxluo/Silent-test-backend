# -*- coding: utf-8 -*-
# @Time    : 2026/7/6
# @Author  : codex
# @File    : api_record_runtime.py
# @Description : 接口录制运行时，负责拉起 Playwright 浏览器并采集请求

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from app.dao.ifaceauto.api_record_dao import ApiRecordDao

try:
    from playwright.async_api import (
        Browser,
        BrowserContext,
        Page,
        Playwright,
        Response,
        async_playwright,
    )
except Exception:  # pragma: no cover - 运行环境未安装 Playwright 时兜底
    Browser = Any  # type: ignore
    BrowserContext = Any  # type: ignore
    Page = Any  # type: ignore
    Playwright = Any  # type: ignore
    Response = Any  # type: ignore
    async_playwright = None  # type: ignore


@dataclass
class RecordRuntimeSession:
    session_key: str
    task: asyncio.Task
    stop_event: asyncio.Event


class ApiRecordRuntime:
    BUILTIN_IGNORED_PATHS = {
        "/api/v1/config/synctimes/sync",
    }
    _sessions: Dict[str, RecordRuntimeSession] = {}
    _lock = asyncio.Lock()

    @classmethod
    async def start_session(
        cls,
        session_key: str,
        api_project_key: str,
        api_branch_key: str,
        env_url: Optional[str],
        whitelist_hosts: List[str],
    ) -> Dict[str, Any]:
        async with cls._lock:
            existed = cls._sessions.get(session_key)
            if existed and not existed.task.done():
                return {"msg": "录制浏览器已启动", "runtime_status": "running"}

            if async_playwright is None:
                await ApiRecordDao.update_record_session_status(
                    session_key=session_key,
                    status="error",
                    error_message="当前后端环境未安装 Playwright，无法启动录制浏览器",
                )
                return {"msg": "Playwright 未安装", "runtime_status": "error"}

            stop_event = asyncio.Event()
            task = asyncio.create_task(
                cls._run_session(
                    session_key=session_key,
                    api_project_key=api_project_key,
                    api_branch_key=api_branch_key,
                    env_url=env_url,
                    whitelist_hosts=whitelist_hosts,
                    stop_event=stop_event,
                )
            )
            cls._sessions[session_key] = RecordRuntimeSession(
                session_key=session_key,
                task=task,
                stop_event=stop_event,
            )
            return {"msg": "录制浏览器启动中", "runtime_status": "starting"}

    @classmethod
    async def stop_session(cls, session_key: str) -> Dict[str, Any]:
        async with cls._lock:
            runtime = cls._sessions.get(session_key)
            if runtime is None:
                return {"msg": "录制浏览器未运行", "runtime_status": "stopped"}
            runtime.stop_event.set()
            task = runtime.task

        try:
            await asyncio.wait_for(task, timeout=10)
        except asyncio.TimeoutError:
            task.cancel()
        finally:
            async with cls._lock:
                cls._sessions.pop(session_key, None)

        return {"msg": "录制浏览器已关闭", "runtime_status": "stopped"}

    @classmethod
    async def _run_session(
        cls,
        session_key: str,
        api_project_key: str,
        api_branch_key: str,
        env_url: Optional[str],
        whitelist_hosts: List[str],
        stop_event: asyncio.Event,
    ) -> None:
        playwright: Optional[Playwright] = None
        browser: Optional[Browser] = None
        context: Optional[BrowserContext] = None
        seen_requests: set[str] = set()
        request_counter = await ApiRecordDao.get_record_request_count(session_key)
        append_lock = asyncio.Lock()

        try:
            docs = await ApiRecordDao.get_api_docs_for_branch(api_project_key, api_branch_key)
            normalized_whitelist = cls._normalize_whitelist(whitelist_hosts, env_url)
            playwright = await async_playwright().start()
            browser = await playwright.chromium.launch(
                headless=False,
                args=["--ignore-certificate-errors"],
            )
            context = await browser.new_context(ignore_https_errors=True)
            await ApiRecordDao.update_record_session_status(
                session_key=session_key,
                status="recording",
                error_message=None,
            )

            async def on_response(response: Response):
                nonlocal request_counter
                request_data = await cls._build_request_payload(
                    response=response,
                    docs=docs,
                    whitelist_hosts=normalized_whitelist,
                    seen_requests=seen_requests,
                )
                if request_data is None:
                    return
                async with append_lock:
                    request_counter += 1
                    request_data["request_order"] = request_counter
                    await ApiRecordDao.append_record_request(session_key, request_data)

            def attach_page(page: Page):
                page.on("response", lambda response: asyncio.create_task(on_response(response)))

            context.on("page", attach_page)
            first_page = await context.new_page()

            target_url = (env_url or "").strip() or "about:blank"
            if target_url != "about:blank":
                await first_page.goto(target_url, wait_until="domcontentloaded")
            else:
                await first_page.goto("about:blank")

            await stop_event.wait()
        except Exception as exc:
            await ApiRecordDao.update_record_session_status(
                session_key=session_key,
                status="error",
                error_message=str(exc),
            )
        finally:
            if context is not None:
                await context.close()
            if browser is not None:
                await browser.close()
            if playwright is not None:
                await playwright.stop()
            async with cls._lock:
                cls._sessions.pop(session_key, None)

    @classmethod
    async def _build_request_payload(
        cls,
        response: Response,
        docs: List[Dict[str, Any]],
        whitelist_hosts: List[str],
        seen_requests: set[str],
    ) -> Optional[Dict[str, Any]]:
        request = response.request
        if request.resource_type not in {"xhr", "fetch"}:
            return None

        url = request.url or ""
        if not cls._matches_whitelist(url, whitelist_hosts):
            return None

        method = (request.method or "GET").upper()
        parsed_url = urlparse(url)
        path = cls._normalize_path(parsed_url.path or "/")
        if not path.startswith("/api/"):
            return None
        if path in cls.BUILTIN_IGNORED_PATHS:
            return None
        request_params = cls._parse_request_payload(
            request.post_data or "",
            request.headers.get("content-type", ""),
        )
        query_params = cls._simplify_query_dict(parse_qs(parsed_url.query, keep_blank_values=True))
        response_body = await cls._parse_response_body(response)

        dedupe_key = json.dumps(
            {
                "method": method,
                "path": path,
                "query": query_params,
                "body": request_params,
                "status": response.status,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        if dedupe_key in seen_requests:
            return None
        seen_requests.add(dedupe_key)

        matched_doc = cls._match_doc(docs, method, path)
        return {
            "method": method,
            "url": url,
            "path": path,
            "query_params_json": query_params,
            "request_params_json": request_params,
            "response_body_json": response_body,
            "response_status": response.status,
            "matched_doc_key": matched_doc.get("doc_key") if matched_doc else None,
            "matched_doc_operationId": matched_doc.get("doc_operationId") if matched_doc else None,
            "matched_doc_name": matched_doc.get("doc_name") if matched_doc else None,
            "matched_env_key": None,
        }

    @staticmethod
    async def _parse_response_body(response: Response) -> Optional[Any]:
        content_type = (response.headers or {}).get("content-type", "")
        if "application/json" in content_type.lower():
            try:
                return await response.json()
            except Exception:
                return None
        try:
            text = await response.text()
        except Exception:
            return None
        text = (text or "").strip()
        if not text:
            return None
        try:
            return json.loads(text)
        except Exception:
            return None

    @staticmethod
    def _parse_request_payload(raw_body: str, content_type: str) -> Any:
        body = (raw_body or "").strip()
        if not body:
            return {}
        content_type_lower = (content_type or "").lower()
        if "application/json" in content_type_lower:
            try:
                return json.loads(body)
            except Exception:
                return body
        if "application/x-www-form-urlencoded" in content_type_lower:
            return ApiRecordRuntime._simplify_query_dict(parse_qs(body, keep_blank_values=True))
        return body

    @staticmethod
    def _simplify_query_dict(data: Dict[str, List[str]]) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        for key, values in data.items():
            if len(values) == 1:
                result[key] = values[0]
            else:
                result[key] = values
        return result

    @staticmethod
    def _normalize_whitelist(whitelist_hosts: List[str], env_url: Optional[str]) -> List[str]:
        values = [item.strip() for item in (whitelist_hosts or []) if item and item.strip()]
        if not values and env_url:
            values.append(env_url.strip())
        return values

    @staticmethod
    def _matches_whitelist(url: str, whitelist_hosts: List[str]) -> bool:
        if not whitelist_hosts:
            return True

        parsed_url = urlparse(url)
        full_url = url
        netloc = parsed_url.netloc.lower()
        path = parsed_url.path or "/"

        for raw_item in whitelist_hosts:
            token = raw_item.strip().lower()
            if not token:
                continue
            if token.startswith("http://") or token.startswith("https://"):
                if full_url.lower().startswith(token):
                    return True
                continue
            if token.startswith("/"):
                if path.startswith(token):
                    return True
                continue
            if token in netloc:
                return True
        return False

    @staticmethod
    def _match_doc(docs: List[Dict[str, Any]], method: str, path: str) -> Optional[Dict[str, Any]]:
        normalized_path = ApiRecordRuntime._normalize_path(path)
        exact_candidates = []
        fuzzy_candidates = []
        for doc in docs:
            if (doc.get("doc_method") or "").upper() != method:
                continue
            doc_path = ApiRecordRuntime._normalize_path(doc.get("doc_path") or "/")
            if doc_path == normalized_path:
                exact_candidates.append(doc)
                continue
            if ApiRecordRuntime._path_matches_template(doc_path, normalized_path):
                fuzzy_candidates.append(doc)
        if exact_candidates:
            return exact_candidates[0]
        if fuzzy_candidates:
            return fuzzy_candidates[0]
        return None

    @staticmethod
    def _path_matches_template(template_path: str, real_path: str) -> bool:
        template_segments = [item for item in ApiRecordRuntime._normalize_path(template_path).split("/") if item]
        real_segments = [item for item in ApiRecordRuntime._normalize_path(real_path).split("/") if item]
        if len(template_segments) != len(real_segments):
            return False
        for template_segment, real_segment in zip(template_segments, real_segments):
            if template_segment.startswith("{") and template_segment.endswith("}"):
                continue
            if template_segment != real_segment:
                return False
        return True

    @staticmethod
    def _normalize_path(path: str) -> str:
        normalized = (path or "").strip() or "/"
        if not normalized.startswith("/"):
            normalized = f"/{normalized}"
        if len(normalized) > 1 and normalized.endswith("/"):
            normalized = normalized.rstrip("/")
        return normalized
