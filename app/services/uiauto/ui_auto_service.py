# -*- coding: utf-8 -*-

import json
import uuid
from typing import List, Optional

from app.dao.uiauto.ui_auto_dao import UiAutoDao
from app.models.str_test_plan import StrTestPlan
from app.models.str_test_suite import StrTestSuite
from app.models.str_ui_account import StrUiAccount
from app.models.str_ui_case import StrUiCase
from app.models.str_ui_env import StrUiEnv
from app.schemas.uiauto.ui_auto_schema import UiCaseManifestItem, UiTaskCase


class UiAutoService:
    @staticmethod
    async def save_env(env_key: Optional[str], env_name: str, base_url: str, enabled: int):
        env = StrUiEnv(
            env_key=env_key or str(uuid.uuid4()),
            env_name=env_name,
            base_url=base_url,
            enabled=enabled
        )
        return await UiAutoDao.upsert_env(env)

    @staticmethod
    async def get_envs(env_name: Optional[str], current_page: int, current_count: int):
        envs, total_count = await UiAutoDao.get_envs(env_name, current_page, current_count)
        return {"total_count": total_count, "envs": envs}

    @staticmethod
    async def save_account(account_key: Optional[str], env_key: str, account_name: str, account_role: Optional[str],
                           username_env: str, password_env: str, enabled: int):
        account = StrUiAccount(
            account_key=account_key or str(uuid.uuid4()),
            env_key=env_key,
            account_name=account_name,
            account_role=account_role,
            username_env=username_env,
            password_env=password_env,
            enabled=enabled
        )
        return await UiAutoDao.upsert_account(account)

    @staticmethod
    async def get_accounts(env_key: Optional[str], account_name: Optional[str], current_page: int, current_count: int):
        accounts, total_count = await UiAutoDao.get_accounts(env_key, account_name, current_page, current_count)
        data = []
        for account, env_name in accounts:
            data.append({
                "account_key": account.account_key,
                "env_key": account.env_key,
                "env_name": env_name,
                "account_name": account.account_name,
                "account_role": account.account_role,
                "username_env": account.username_env,
                "password_env": account.password_env,
                "enabled": account.enabled,
                "created_at": account.created_at,
                "updated_at": account.updated_at
            })
        return {"total_count": total_count, "accounts": data}

    @staticmethod
    async def sync_cases(cases: List[UiCaseManifestItem]):
        case_models = [
            StrUiCase(
                case_key=item.case_key,
                case_name=item.case_name,
                file_path=item.file_path,
                grep=item.grep,
                tags_json=json.dumps(item.tags, ensure_ascii=False),
                enabled=item.enabled
            )
            for item in cases
        ]
        return await UiAutoDao.sync_cases(case_models)

    @staticmethod
    async def get_cases(case_name: Optional[str], tag: Optional[str], current_page: int, current_count: int):
        cases, total_count = await UiAutoDao.get_cases(case_name, tag, current_page, current_count)
        data = []
        for item in cases:
            data.append({
                "case_key": item.case_key,
                "case_name": item.case_name,
                "file_path": item.file_path,
                "grep": item.grep,
                "tags": json.loads(item.tags_json or "[]"),
                "enabled": item.enabled,
                "created_at": item.created_at,
                "updated_at": item.updated_at
            })
        return {"total_count": total_count, "cases": data}

    @staticmethod
    async def send_task(agent_key: str, task_name: str, env_key: str, account_key: str,
                        browser: str, task_cases: List[UiTaskCase], current_user_key: str):
        env = await UiAutoDao.get_env(env_key)
        if not env:
            return {"msg": "环境不存在"}
        account = await UiAutoDao.get_account_for_env(account_key, env_key)
        if not account:
            return {"msg": "账号档案不存在或不属于当前环境"}
        if account.enabled != 1:
            return {"msg": "账号档案已停用"}
        if browser != "chromium":
            return {"msg": "当前仅支持chromium"}
        suite_key = str(uuid.uuid4())
        plan_key = str(uuid.uuid4())
        task_payload = {
            "env": {
                "env_key": env.env_key,
                "env_name": env.env_name,
                "base_url": env.base_url
            },
            "account": {
                "account_key": account.account_key,
                "account_name": account.account_name,
                "account_role": account.account_role,
                "username_env": account.username_env,
                "password_env": account.password_env
            },
            "browser": browser,
            "cases": [item.model_dump() for item in task_cases]
        }
        suite = StrTestSuite(
            user_key=current_user_key,
            suite_key=suite_key,
            suite_name=task_name,
            suite_agent_key=agent_key,
            status="ready",
            type="ui"
        )
        plan = StrTestPlan(
            suite_key=suite_key,
            plan_key=plan_key,
            plan_name=task_name,
            case_content=json.dumps(task_payload, ensure_ascii=False),
            doc_content=json.dumps({"runner": "playwright", "version": 1}, ensure_ascii=False),
            plan_task_sum=str(len(task_cases)),
            status="ready"
        )
        res = await UiAutoDao.assign_task(suite, plan)
        res["plan_key"] = plan_key
        return res
