# -*- coding: utf-8 -*-
# @Time    : 2026/7/14
# @Author  : Codex
# @File    : ui_auto_service.py
# @Description : UI 自动化/语义任务 service

import asyncio
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright

from app.dao.uiauto.ui_auto_dao import UiAutoDao


class UiAutoService:
    _running_jobs: set[str] = set()
    _script_cache: dict[str, str] = {}

    @staticmethod
    def _json_load(text: str, default):
        if not text:
            return default
        try:
            return json.loads(text)
        except Exception:
            return default

    @staticmethod
    def _normalize_snapshot(item: dict) -> dict:
        next_item = dict(item)
        next_item["is_latest"] = bool(next_item.get("is_latest"))
        next_item["semantic_tree_json"] = UiAutoService._json_load(next_item.get("semantic_tree_json") or "{}", {})
        next_item["accessibility_tree_json"] = UiAutoService._json_load(next_item.get("accessibility_tree_json") or "{}", {})
        next_item["raw_snapshot_json"] = UiAutoService._json_load(next_item.get("raw_snapshot_json") or "{}", {})
        return next_item

    @staticmethod
    def _build_page_url(base_url: str, template: str, route: str) -> str:
        normalized_base = (base_url or "").rstrip("/")
        normalized_route = quote((route or "").lstrip("/"), safe="/#?=&")
        return template.format(base_url=normalized_base, route=normalized_route)

    @staticmethod
    def _has_keywords(text: str, keywords: list[str]) -> bool:
        source = text or ""
        return any(keyword in source for keyword in keywords)

    @staticmethod
    def _container_text(container: dict) -> str:
        parts: list[str] = []
        parts.append(str(container.get("container_name") or ""))
        parts.extend([str(item.get("tab_name") or "") for item in container.get("tabs") or []])
        parts.extend([str(item or "") for item in container.get("table_columns") or []])
        for element in container.get("elements") or []:
            parts.append(str(element.get("semantic_name") or ""))
            parts.append(str(element.get("text") or ""))
        return " ".join(part for part in parts if part).strip()

    @staticmethod
    def _make_structured_container(container: dict, container_name: str, container_role: str = "") -> dict:
        return {
            "container_name": container_name,
            "container_type": container.get("container_type") or "",
            "container_role": container_role,
            "tabs": [item.get("tab_name") or "" for item in container.get("tabs") or [] if item.get("tab_name")],
            "table_columns": [item for item in container.get("table_columns") or [] if item],
            "elements": [
                {
                    "element_name": element.get("semantic_name") or element.get("text") or element.get("element_id") or "",
                    "element_type": element.get("element_type") or "",
                    "test_id": element.get("test_id") or "",
                    "text": element.get("text") or "",
                }
                for element in container.get("elements") or []
            ],
        }

    @staticmethod
    def _make_structured_section(
        name: str,
        section_type: str,
        section_role: str,
        containers: list[dict],
    ) -> dict:
        return {
            "section_name": name,
            "section_type": section_type,
            "section_role": section_role,
            "containers": containers,
        }

    @staticmethod
    def _enhance_semantic_tree(semantic_tree: dict, page_name: str, page_route: str) -> dict:
        raw_sections = semantic_tree.get("sections") or []
        if not isinstance(raw_sections, list):
            return semantic_tree

        indexed_sections: list[tuple[int, dict, str]] = []
        for index, container in enumerate(raw_sections):
            if not isinstance(container, dict):
                continue
            indexed_sections.append((index, container, UiAutoService._container_text(container)))

        if not indexed_sections:
            semantic_tree["structured"] = {
                "page_name": page_name,
                "page_route": page_route,
                "layout_type": "mixed-layout",
                "page_purpose": "",
                "sections": [],
                "summary": {"section_count": 0},
            }
            return semantic_tree

        permission_group_indexes = [
            index
            for index, container, text in indexed_sections
            if container.get("container_type") == "tab-group"
            and UiAutoService._has_keywords(text, ["对象权限", "角色权限", "系统权限", "Schema权限", "其他扩展", "限额"])
        ]
        execution_form_index = next(
            (
                index
                for index, container, text in indexed_sections
                if container.get("container_type") == "form"
                and UiAutoService._has_keywords(text, ["执行/提交方式", "执行策略", "申请原因", "上传附件", "抄送", "提交"])
            ),
            None,
        )

        first_permission_index = permission_group_indexes[0] if permission_group_indexes else len(indexed_sections)
        pre_permission_sections = [
            (index, container, text)
            for index, container, text in indexed_sections
            if index < first_permission_index
        ]

        structured_sections: list[dict] = []
        used_indexes: set[int] = set()

        pre_forms = [item for item in pre_permission_sections if item[1].get("container_type") == "form"]
        pre_tables = [item for item in pre_permission_sections if item[1].get("container_type") == "table"]
        if len(pre_tables) >= 2:
            source_containers: list[dict] = []
            if pre_forms:
                used_indexes.add(pre_forms[0][0])
                source_containers.append(
                    UiAutoService._make_structured_container(pre_forms[0][1], "筛选区", "filter-form")
                )
            used_indexes.add(pre_tables[0][0])
            source_containers.append(
                UiAutoService._make_structured_container(pre_tables[0][1], "待选择列表", "candidate-list")
            )
            structured_sections.append(
                UiAutoService._make_structured_section("待选择区", "source-panel", "source", source_containers)
            )

            used_indexes.add(pre_tables[1][0])
            structured_sections.append(
                UiAutoService._make_structured_section(
                    "已选择区",
                    "target-panel",
                    "target",
                    [UiAutoService._make_structured_container(pre_tables[1][1], "已选择列表", "selected-list")],
                )
            )
        elif pre_forms or pre_tables:
            generic_containers: list[dict] = []
            for index, container, _ in pre_forms + pre_tables:
                used_indexes.add(index)
                generic_containers.append(
                    UiAutoService._make_structured_container(container, container.get("container_name") or "业务区", "generic")
                )
            structured_sections.append(
                UiAutoService._make_structured_section("业务查询区", "query-table-layout", "search", generic_containers)
            )

        for position, permission_index in enumerate(permission_group_indexes):
            start = permission_index
            next_permission = permission_group_indexes[position + 1] if position + 1 < len(permission_group_indexes) else None
            end = next_permission if next_permission is not None else (execution_form_index if execution_form_index is not None else len(indexed_sections))
            related = [
                (index, container, text)
                for index, container, text in indexed_sections
                if start <= index < (end or len(indexed_sections))
            ]
            if not related:
                continue

            section_name = "授予权限区" if position == 0 else "回收权限区"
            section_role = "grant" if position == 0 else "revoke"
            containers: list[dict] = []
            for inner_index, container, text in related:
                used_indexes.add(inner_index)
                container_name = container.get("container_name") or ""
                if container.get("container_type") == "tab-group":
                    container_name = "权限标签组"
                elif container.get("container_type") == "table":
                    if UiAutoService._has_keywords(text, ["Schema"]):
                        container_name = "Schema权限列表"
                    elif UiAutoService._has_keywords(text, ["对象名"]):
                        container_name = "对象权限列表"
                    elif UiAutoService._has_keywords(text, ["角色", "角色名称"]):
                        container_name = "角色权限列表"
                    elif UiAutoService._has_keywords(text, ["系统权限"]):
                        container_name = "系统权限列表"
                containers.append(
                    UiAutoService._make_structured_container(container, container_name or "权限容器", "permission-container")
                )
            structured_sections.append(
                UiAutoService._make_structured_section(section_name, "permission-group", section_role, containers)
            )

        if execution_form_index is not None:
            for index, container, _ in indexed_sections:
                if index >= execution_form_index:
                    used_indexes.add(index)
            execution_related = [
                UiAutoService._make_structured_container(container, "执行信息表单", "submit-form")
                for index, container, _ in indexed_sections
                if index >= execution_form_index
            ]
            structured_sections.append(
                UiAutoService._make_structured_section("执行信息区", "form-submit-layout", "submit", execution_related)
            )

        for index, container, _ in indexed_sections:
            if index in used_indexes:
                continue
            structured_sections.append(
                UiAutoService._make_structured_section(
                    container.get("container_name") or f"业务区-{index + 1}",
                    "unknown-section",
                    "generic",
                    [UiAutoService._make_structured_container(container, container.get("container_name") or "未命名容器", "generic")],
                )
            )

        if permission_group_indexes and len(pre_tables) >= 2:
            layout_type = "transfer-layout"
            page_purpose = "从候选资源中选择账号并配置授予/回收权限后提交申请"
        elif permission_group_indexes:
            layout_type = "dual-group-layout"
            page_purpose = "在多个权限分组中配置页面业务信息"
        else:
            layout_type = "mixed-layout"
            page_purpose = ""

        semantic_tree["structured"] = {
            "page_name": page_name,
            "page_route": page_route,
            "layout_type": layout_type,
            "page_purpose": page_purpose,
            "sections": structured_sections,
            "summary": {
                "section_count": len(structured_sections),
            },
        }
        return semantic_tree

    @staticmethod
    def _load_script(script_name: str) -> str:
        """加载浏览器上下文执行的 JS 辅助脚本。

        这些脚本必须通过 Playwright 的 `page.evaluate(...)` 执行，
        因为它们依赖浏览器环境里的 `document`、`window`、
        `getComputedStyle` 以及实时 DOM 布局信息。
        """
        if script_name in UiAutoService._script_cache:
            return UiAutoService._script_cache[script_name]

        script_path = Path(__file__).with_name("scripts") / script_name
        script_text = script_path.read_text(encoding="utf-8")
        UiAutoService._script_cache[script_name] = script_text
        return script_text

    @staticmethod
    def _extract_script() -> str:
        """加载页面原始结构提取脚本。"""
        return UiAutoService._load_script("extract_semantic.js")

    @staticmethod
    def _scan_scope_script() -> str:
        """加载扫描根定位脚本。"""
        return UiAutoService._load_script("resolve_scan_root.js")

    @staticmethod
    def _accessibility_fallback_script() -> str:
        """加载辅助树降级提取脚本。"""
        return UiAutoService._load_script("extract_accessibility_fallback.js")

    @staticmethod
    def _interaction_candidates_script() -> str:
        """加载交互候选提取脚本。"""
        return UiAutoService._load_script("extract_interaction_candidates.js")

    @staticmethod
    def _interaction_effects_script() -> str:
        """加载交互结果捕获脚本。"""
        return UiAutoService._load_script("capture_interaction_effects.js")

    @staticmethod
    async def _capture_accessibility_tree(page, root_selector: str = "body") -> dict:
        """提取辅助树信息，供后续调试和自愈分析使用。

        优先使用 Playwright 原生的 accessibility 输出；如果当前运行环境
        不支持，就退化到浏览器上下文里的 JS，遍历扫描根下的可见 DOM 子树。
        """
        accessibility = getattr(page, "accessibility", None)
        if accessibility and hasattr(accessibility, "snapshot"):
            snapshot = await accessibility.snapshot(interesting_only=False)
            return {
                "source": "native_accessibility",
                "tree": snapshot or {},
            }

        try:
            root_locator = page.locator(root_selector).first
            if hasattr(root_locator, "aria_snapshot"):
                snapshot_text = await root_locator.aria_snapshot()
                return {"source": "locator.aria_snapshot", "content": snapshot_text or ""}
        except Exception:
            pass

        fallback_tree = await page.evaluate(UiAutoService._accessibility_fallback_script(), root_selector)
        return {"source": "dom_fallback", "tree": fallback_tree or {}}

    @staticmethod
    async def _resolve_scan_root(page, selector: str, relation: str) -> dict:
        """根据“锚点 + 相对关系”解析真正的业务扫描区域。

        任务表单里只保存轻量的“锚点 + 关系”配置；这里把它翻译成页面里的
        具体扫描根选择器，保证后续 DOM 提取聚焦在主业务区域，而不是整页壳子。
        """
        marker = f"scan-root-{datetime.now().timestamp()}"
        result = await page.evaluate(
            UiAutoService._scan_scope_script(),
            {
                "selector": selector or "router-outlet",
                "relation": relation or "sibling",
                "marker": marker,
            },
        )
        if not result or not result.get("found"):
            return {
                "root_selector": "body",
                "meta": result or {"found": False, "reason": "resolve_failed"},
            }
        return {
            "root_selector": f'[data-ui-scan-root-id="{marker}"]',
            "meta": result,
        }

    @staticmethod
    async def _extract_interaction_candidates(page, root_selector: str) -> list[dict]:
        """识别页面中的安全交互候选。"""
        result = await page.evaluate(UiAutoService._interaction_candidates_script(), root_selector)
        return result if isinstance(result, list) else []

    @staticmethod
    async def _capture_interaction_effects(page, root_selector: str) -> dict:
        """记录一次点击后出现的浮层、提示和 tab 变化。"""
        result = await page.evaluate(UiAutoService._interaction_effects_script(), root_selector)
        return result if isinstance(result, dict) else {}

    @staticmethod
    async def _click_interaction_candidate(page, candidate_id: str) -> bool:
        """点击单个候选交互入口。"""
        locator = page.locator(f'[data-ui-scan-candidate-id="{candidate_id}"]').first
        if await locator.count() == 0:
            return False
        try:
            await locator.click(timeout=3000)
            try:
                await page.wait_for_load_state("networkidle", timeout=2000)
            except PlaywrightTimeoutError:
                pass
            return True
        except Exception:
            return False

    @staticmethod
    async def _explore_interactions(page, root_selector: str, candidates: list[dict]) -> dict:
        """按安全策略执行第一版交互探索。

        当前仅点击：
        - tab 切换
        - 详情/查看类入口
        - 新增 / 编辑
        - 删除入口（只点第一步，不点确认）
        """
        priority = {
            "switch_tab": 1,
            "open_detail": 2,
            "open_create": 3,
            "open_edit": 4,
            "open_delete_confirm": 5,
        }
        allowed = [item for item in candidates if item.get("click_allowed") and item.get("action_type") in priority]
        allowed.sort(key=lambda item: priority.get(item.get("action_type") or "", 99))
        allowed = allowed[:8]

        interaction_results: list[dict] = []
        discovered_overlays: list[dict] = []
        feedback_events: list[dict] = []

        for candidate in allowed:
            clicked = await UiAutoService._click_interaction_candidate(page, candidate.get("candidate_id") or "")
            if not clicked:
                interaction_results.append(
                    {
                        "action_name": candidate.get("action_name") or "",
                        "action_type": candidate.get("action_type") or "",
                        "clicked": False,
                    }
                )
                continue

            effects = await UiAutoService._capture_interaction_effects(page, root_selector)
            interaction_results.append(
                {
                    "action_name": candidate.get("action_name") or "",
                    "action_type": candidate.get("action_type") or "",
                    "clicked": True,
                    "effects": effects,
                    "children": {
                        "overlays": effects.get("overlays") or [],
                        "feedback_events": effects.get("feedback_events") or [],
                        "active_tab_name": effects.get("active_tab_name") or "",
                    },
                }
            )
            discovered_overlays.extend(effects.get("overlays") or [])
            feedback_events.extend(effects.get("feedback_events") or [])

        return {
            "interaction_candidates": candidates,
            "interaction_results": interaction_results,
            "discovered_overlays": discovered_overlays,
            "feedback_events": feedback_events,
        }

    @staticmethod
    async def _capture_page_identity(page) -> dict:
        """提取页面身份信息，用于辅助修正页面名称。"""
        script = """
        () => {
          const normalizeText = (text) => (text || '').replace(/\\s+/g, ' ').trim();
          const breadcrumbActive = document.querySelector('app-bread-crumb .active, .app-bread-crumb .active, .ant-breadcrumb .active');
          const activeTab = document.querySelector('[role="tab"][aria-selected="true"] .title, [role="tab"][aria-selected="true"] .cp-ellipsis, .ant-tabs-tab-active .title, .ant-tabs-tab-active .cp-ellipsis');
          return {
            breadcrumb_name: normalizeText(breadcrumbActive?.textContent || ''),
            active_tab_name: normalizeText(activeTab?.textContent || ''),
            document_title: document.title || '',
          };
        }
        """
        return await page.evaluate(script)

    @staticmethod
    async def _try_login(page, username: str, password: str) -> bool:
        if not username and not password:
            return False

        username_selectors = [
            'input[name="username"]',
            'input[name="userName"]',
            'input[type="text"]',
            'input[placeholder*="账号"]',
            'input[placeholder*="用户"]',
            'input[placeholder*="username" i]',
        ]
        password_selectors = [
            'input[name="password"]',
            'input[type="password"]',
            'input[placeholder*="密码"]',
            'input[placeholder*="password" i]',
        ]
        submit_selectors = [
            'button[type="submit"]',
            'button:has-text("登录")',
            'button:has-text("Login")',
            '.el-button--primary',
            'input[type="submit"]',
        ]

        username_filled = False
        password_filled = False

        for selector in username_selectors:
            locator = page.locator(selector).first
            if await locator.count() > 0:
                try:
                    await locator.fill(username)
                    username_filled = True
                    break
                except Exception:
                    continue

        for selector in password_selectors:
            locator = page.locator(selector).first
            if await locator.count() > 0:
                try:
                    await locator.fill(password)
                    password_filled = True
                    break
                except Exception:
                    continue

        if not username_filled and not password_filled:
            return False

        for selector in submit_selectors:
            locator = page.locator(selector).first
            if await locator.count() > 0:
                try:
                    await locator.click()
                    await page.wait_for_load_state("domcontentloaded")
                    return True
                except Exception:
                    continue

        return False

    @staticmethod
    async def _run_semantic_task(semantic_task_key: str):
        if semantic_task_key in UiAutoService._running_jobs:
            return

        UiAutoService._running_jobs.add(semantic_task_key)
        success_count = 0
        failed_count = 0
        try:
            detail = await UiAutoDao.get_semantic_task_detail(semantic_task_key)
            if not detail or not detail.get("task"):
                return

            task = detail["task"]
            routes = detail.get("route_catalog_json") or []
            await UiAutoDao.update_semantic_task(
                semantic_task_key,
                {
                    "status": "running",
                    "current_stage": "login_start",
                    "started_at": datetime.now(),
                },
            )
            await UiAutoDao.add_semantic_task_log(
                semantic_task_key,
                stage="login_start",
                message="开始初始化浏览器并尝试登录",
            )

            screenshot_root = Path(__file__).resolve().parents[2] / "static" / "uiauto" / "screenshots" / semantic_task_key
            screenshot_root.mkdir(parents=True, exist_ok=True)

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=bool(task.get("headless", 1)))
                context = await browser.new_context(viewport={"width": 1440, "height": 960})
                page = await context.new_page()

                try:
                    await page.goto(task["login_url"], wait_until="domcontentloaded")
                    await page.wait_for_load_state("networkidle", timeout=5000)
                except PlaywrightTimeoutError:
                    pass

                logged_in = await UiAutoService._try_login(
                    page,
                    task.get("username") or "",
                    task.get("password") or "",
                )
                await UiAutoDao.add_semantic_task_log(
                    semantic_task_key,
                    stage="login_success" if logged_in else "login_skip",
                    message="登录流程已处理" if logged_in else "未识别到标准登录表单，继续执行页面采集",
                )

                for index, route in enumerate(routes, start=1):
                    page_name = route.get("page_name") or ""
                    page_route = route.get("page_route") or ""
                    page_url = UiAutoService._build_page_url(
                        task["base_url"],
                        task["page_url_template"],
                        page_route,
                    )

                    await UiAutoDao.update_semantic_task(
                        semantic_task_key,
                        {
                            "current_stage": "page_scanning",
                            "current_page_route": page_route,
                        },
                    )
                    await UiAutoDao.add_semantic_task_log(
                        semantic_task_key,
                        stage="page_scanning",
                        message=f"开始扫描页面：{page_name or page_route}",
                        page_name=page_name,
                        page_route=page_route,
                    )

                    try:
                        await page.goto(page_url, wait_until="domcontentloaded")
                        try:
                            await page.wait_for_load_state("networkidle", timeout=5000)
                        except PlaywrightTimeoutError:
                            pass

                        page_title = await page.title()
                        scan_scope = await UiAutoService._resolve_scan_root(
                            page,
                            task.get("scan_anchor_selector") or "router-outlet",
                            task.get("scan_anchor_relation") or "sibling",
                        )
                        root_selector = scan_scope["root_selector"]
                        scan_scope_meta = scan_scope["meta"]
                        await UiAutoDao.add_semantic_task_log(
                            semantic_task_key,
                            stage="scan_scope",
                            message=f"扫描区域已确定：{root_selector}",
                            page_name=page_name,
                            page_route=page_route,
                            detail_json=scan_scope_meta,
                        )
                        screenshot_name = f"{index:03d}_{(page_name or 'page').replace('/', '_').replace(' ', '_')}.png"
                        screenshot_path = screenshot_root / screenshot_name
                        await page.screenshot(path=str(screenshot_path), full_page=True)

                        semantic_tree = await page.evaluate(UiAutoService._extract_script(), root_selector)
                        page_identity = await UiAutoService._capture_page_identity(page)
                        semantic_tree["page"] = {
                            **(semantic_tree.get("page") or {}),
                            "page_name": page_name or page_identity.get("breadcrumb_name") or page_identity.get("active_tab_name") or "",
                            "page_title": page_identity.get("document_title") or page_title,
                        }
                        semantic_tree = UiAutoService._enhance_semantic_tree(semantic_tree, page_name, page_route)
                        interaction_payload = {
                            "interaction_candidates": [],
                            "interaction_results": [],
                            "discovered_overlays": [],
                            "feedback_events": [],
                        }
                        interaction_candidates = await UiAutoService._extract_interaction_candidates(page, root_selector)
                        await UiAutoDao.add_semantic_task_log(
                            semantic_task_key,
                            stage="interaction_candidates",
                            message=f"识别到 {len(interaction_candidates)} 个交互候选",
                            page_name=page_name,
                            page_route=page_route,
                            detail_json={"count": len(interaction_candidates), "candidates": interaction_candidates[:10]},
                        )
                        if interaction_candidates:
                            interaction_payload = await UiAutoService._explore_interactions(page, root_selector, interaction_candidates)
                            for item in interaction_payload.get("interaction_results") or []:
                                await UiAutoDao.add_semantic_task_log(
                                    semantic_task_key,
                                    stage="interaction_click",
                                    message=f"交互探索：{item.get('action_name') or '-'} / {item.get('action_type') or '-'} / {'成功' if item.get('clicked') else '失败'}",
                                    page_name=page_name,
                                    page_route=page_route,
                                    detail_json=item,
                                )
                            if interaction_payload.get("feedback_events"):
                                await UiAutoDao.add_semantic_task_log(
                                    semantic_task_key,
                                    stage="interaction_feedback",
                                    message=f"捕获到 {len(interaction_payload.get('feedback_events') or [])} 条反馈提示",
                                    page_name=page_name,
                                    page_route=page_route,
                                    detail_json=interaction_payload.get("feedback_events") or [],
                                )
                            if interaction_payload.get("discovered_overlays"):
                                await UiAutoDao.add_semantic_task_log(
                                    semantic_task_key,
                                    stage="interaction_overlay",
                                    message=f"捕获到 {len(interaction_payload.get('discovered_overlays') or [])} 个浮层",
                                    page_name=page_name,
                                    page_route=page_route,
                                    detail_json=interaction_payload.get("discovered_overlays") or [],
                                )
                        semantic_tree["interaction_candidates"] = interaction_payload.get("interaction_candidates") or []
                        semantic_tree["interaction_results"] = interaction_payload.get("interaction_results") or []
                        semantic_tree["discovered_overlays"] = interaction_payload.get("discovered_overlays") or []
                        semantic_tree["feedback_events"] = interaction_payload.get("feedback_events") or []
                        accessibility_tree = await UiAutoService._capture_accessibility_tree(page, root_selector)
                        await UiAutoDao.add_semantic_task_log(
                            semantic_task_key,
                            stage="accessibility_capture",
                            message=f"辅助树提取完成：{accessibility_tree.get('source') or 'unknown'}",
                            page_name=page_name,
                            page_route=page_route,
                            detail_json={
                                "root_selector": root_selector,
                                "source": accessibility_tree.get("source") or "unknown",
                            },
                        )
                        raw_snapshot = {
                            "page_name": page_name,
                            "page_route": page_route,
                            "page_url": page_url,
                            "page_title": page_title,
                            "page_identity": page_identity,
                            "interaction_summary": {
                                "candidate_count": len(interaction_payload.get("interaction_candidates") or []),
                                "executed_count": len([item for item in interaction_payload.get("interaction_results") or [] if item.get("clicked")]),
                                "overlay_count": len(interaction_payload.get("discovered_overlays") or []),
                                "feedback_count": len(interaction_payload.get("feedback_events") or []),
                            },
                            "scan_scope": {
                                "anchor_selector": task.get("scan_anchor_selector") or "router-outlet",
                                "anchor_relation": task.get("scan_anchor_relation") or "sibling",
                                "root_selector": root_selector,
                                "resolve_meta": scan_scope_meta,
                            },
                        }

                        await UiAutoDao.add_semantic_snapshot(
                            {
                                "semantic_task_key": semantic_task_key,
                                "funct_project_key": task["funct_project_key"],
                                "funct_branch_key": task["funct_branch_key"],
                                "page_name": page_name,
                                "page_route": page_route,
                                "page_url": page_url,
                                "page_title": page_title,
                                "screenshot_path": f"/static/uiauto/screenshots/{semantic_task_key}/{screenshot_name}",
                                "semantic_tree_json": semantic_tree,
                                "accessibility_tree_json": accessibility_tree or {},
                                "raw_snapshot_json": raw_snapshot,
                                "created_by": task["created_by"],
                            }
                        )

                        success_count += 1
                        await UiAutoDao.add_semantic_task_log(
                            semantic_task_key,
                            stage="page_scanned",
                            message=f"页面扫描完成：{page_name or page_route}",
                            page_name=page_name,
                            page_route=page_route,
                        )
                    except Exception as exc:
                        failed_count += 1
                        await UiAutoDao.add_semantic_task_log(
                            semantic_task_key,
                            stage="page_failed",
                            message=f"页面扫描失败：{exc}",
                            log_level="error",
                            page_name=page_name,
                            page_route=page_route,
                        )
                    finally:
                        finished_pages = success_count + failed_count
                        await UiAutoDao.update_semantic_task(
                            semantic_task_key,
                            {
                                "finished_pages": finished_pages,
                                "success_pages": success_count,
                                "failed_pages": failed_count,
                            },
                        )

                await browser.close()

            final_status = "succeeded" if failed_count == 0 else ("partial_success" if success_count > 0 else "failed")
            await UiAutoDao.update_semantic_task(
                semantic_task_key,
                {
                    "status": final_status,
                    "current_stage": "finished",
                    "current_page_route": "",
                    "finished_at": datetime.now(),
                },
            )
            await UiAutoDao.add_semantic_task_log(
                semantic_task_key,
                stage="finished",
                message=f"扫描完成，成功 {success_count} 页，失败 {failed_count} 页",
                log_level="success" if final_status == "succeeded" else "warning",
            )
        except Exception as exc:
            await UiAutoDao.update_semantic_task(
                semantic_task_key,
                {
                    "status": "failed",
                    "current_stage": "failed",
                    "error_message": str(exc),
                    "finished_at": datetime.now(),
                },
            )
            await UiAutoDao.add_semantic_task_log(
                semantic_task_key,
                stage="failed",
                message=f"任务执行失败：{exc}",
                log_level="error",
            )
        finally:
            UiAutoService._running_jobs.discard(semantic_task_key)

    @staticmethod
    async def create_semantic_task(payload: dict, user_key: str) -> dict:
        has_active_task = await UiAutoDao.has_active_semantic_task()
        if has_active_task:
            return {
                "msg": "当前已有进行中的扫描任务，请等待任务完成后再发起新的扫描",
                "semantic_task_key": "",
            }
        task = await UiAutoDao.create_semantic_task(payload, user_key)
        asyncio.create_task(UiAutoService._run_semantic_task(task.semantic_task_key))
        return {"msg": "新增成功", "semantic_task_key": task.semantic_task_key}

    @staticmethod
    async def get_semantic_tasks() -> dict:
        tasks = await UiAutoDao.get_semantic_tasks()
        return {"tasks": tasks}

    @staticmethod
    async def get_semantic_task_detail(semantic_task_key: str) -> dict:
        detail = await UiAutoDao.get_semantic_task_detail(semantic_task_key)
        if not detail:
            return {"task": None, "route_catalog_json": [], "snapshots": []}
        detail["snapshots"] = [UiAutoService._normalize_snapshot(item) for item in detail.get("snapshots", [])]
        return detail

    @staticmethod
    async def get_semantic_task_logs(semantic_task_key: str) -> dict:
        logs = await UiAutoDao.get_semantic_task_logs(semantic_task_key)
        return {"logs": logs}

    @staticmethod
    async def delete_semantic_task(semantic_task_key: str, user_key: str) -> dict:
        ok = await UiAutoDao.delete_semantic_task(semantic_task_key, user_key)
        return {"msg": "删除成功" if ok else "任务不存在"}

    @staticmethod
    async def get_semantic_snapshots() -> dict:
        snapshots = await UiAutoDao.get_semantic_snapshots()
        return {"snapshots": [UiAutoService._normalize_snapshot(item) for item in snapshots]}

    @staticmethod
    async def get_semantic_snapshot_detail(semantic_snapshot_key: str) -> dict:
        snapshot = await UiAutoDao.get_semantic_snapshot_detail(semantic_snapshot_key)
        if not snapshot:
            return {"snapshot": None}
        return {"snapshot": UiAutoService._normalize_snapshot(snapshot)}

    @staticmethod
    async def get_semantic_snapshot_history(semantic_snapshot_key: str) -> dict:
        snapshots = await UiAutoDao.get_semantic_snapshot_history(semantic_snapshot_key)
        return {"snapshots": [UiAutoService._normalize_snapshot(item) for item in snapshots]}
