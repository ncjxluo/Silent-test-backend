# -*- coding: utf-8 -*-

import json
from collections import defaultdict

from app.dao.uireport.ui_report_dao import UiReportDao
from app.schemas.uireport.ui_report_schema import UiRunnerResult


class UiReportService:
    @staticmethod
    def _artifact_list(artifacts: dict):
        if not artifacts:
            return []
        return [
            {
                "type": key,
                "name": key,
                "url": value
            }
            for key, value in artifacts.items()
            if value
        ]

    @staticmethod
    async def submit_runner_result(result: UiRunnerResult):
        return await UiReportDao.submit_runner_result(result)

    @staticmethod
    async def get_suites():
        return {"suites": await UiReportDao.get_suites()}

    @staticmethod
    async def get_plans(suite_key: str, current_page: int, current_count: int, plan_name: str = None):
        plans, total_count = await UiReportDao.get_plans(suite_key, current_page, current_count, plan_name)
        data = []
        for plan in plans:
            item = dict(plan)
            try:
                payload = json.loads(item.get("case_content") or "{}")
            except json.JSONDecodeError:
                payload = {}
            env = payload.get("env") or {}
            account = payload.get("account") or {}
            item["env_name"] = env.get("env_name")
            item["account_name"] = account.get("account_name")
            item["account_role"] = account.get("account_role")
            item["browser"] = payload.get("browser")
            item["cost_time"] = 0
            item.pop("case_content", None)
            data.append(item)
        return {"total_count": total_count, "plans": data}

    @staticmethod
    async def get_cases(suite_key: str, plan_key: str, current_page: int, current_count: int, status: str = None):
        cases, total_count = await UiReportDao.get_cases(suite_key, plan_key, current_page, current_count, status)
        case_keys = [item.case_key for item in cases]
        steps = await UiReportDao.get_case_steps(suite_key, plan_key, case_keys)
        step_map = defaultdict(list)
        case_meta = {}
        for step in steps:
            step_artifacts = {}
            if step.get("screenshot_url"):
                step_artifacts["screenshot"] = step.get("screenshot_url")
            if step.get("video_url"):
                step_artifacts["video"] = step.get("video_url")
            if step.get("trace_url"):
                step_artifacts["trace"] = step.get("trace_url")
            if step.get("html_report_url"):
                step_artifacts["htmlReport"] = step.get("html_report_url")
            step_map[step.get("case_key")].append({
                "step_id": step.get("step_id"),
                "step_name": step.get("step_name"),
                "status": step.get("status"),
                "duration_ms": step.get("duration_ms"),
                "duration": step.get("duration_ms"),
                "error_message": step.get("error_message"),
                "screenshot_url": step.get("screenshot_url"),
                "video_url": step.get("video_url"),
                "trace_url": step.get("trace_url"),
                "html_report_url": step.get("html_report_url"),
                "artifacts": UiReportService._artifact_list(step_artifacts),
            })
            case_meta[step.get("case_key")] = {
                "case_name": step.get("case_name"),
                "duration_ms": step.get("case_duration_ms"),
                "artifacts": step.get("case_artifacts") or {}
            }
        data = []
        for item in cases:
            meta = case_meta.get(item.case_key, {})
            status = "passed" if item.case_status == 0 else "failed"
            step_items = step_map.get(item.case_key, [])
            data.append({
                "case_key": item.case_key,
                "case_name": meta.get("case_name"),
                "status": status,
                "case_status": item.case_status,
                "remarks": item.remarks,
                "error_message": item.remarks,
                "duration_ms": meta.get("duration_ms"),
                "duration": meta.get("duration_ms"),
                "artifacts": UiReportService._artifact_list(meta.get("artifacts", {})),
                "child_item": step_items,
                "steps": step_items
            })
        return {"total_count": total_count, "cases": data}
