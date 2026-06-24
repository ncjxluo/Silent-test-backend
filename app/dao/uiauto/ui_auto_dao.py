# -*- coding: utf-8 -*-

import json
from typing import List, Optional

from sqlalchemy import func
from sqlmodel import and_, select

from app.core.db import async_session
from app.models.str_test_plan import StrTestPlan
from app.models.str_test_suite import StrTestSuite
from app.models.str_ui_account import StrUiAccount
from app.models.str_ui_case import StrUiCase
from app.models.str_ui_env import StrUiEnv


class UiAutoDao:
    @staticmethod
    async def upsert_env(env: StrUiEnv) -> dict:
        async with async_session() as session:
            result = await session.execute(select(StrUiEnv).where(StrUiEnv.env_key == env.env_key))
            old_env = result.scalars().first()
            if old_env:
                old_env.env_name = env.env_name
                old_env.base_url = env.base_url
                old_env.enabled = env.enabled
                session.add(old_env)
            else:
                session.add(env)
            await session.commit()
        return {"msg": "保存成功"}

    @staticmethod
    async def get_envs(env_name: Optional[str], current_page: int, current_count: int):
        async with async_session() as session:
            query = select(StrUiEnv)
            count_query = select(func.count(StrUiEnv.env_key))
            if env_name:
                query = query.where(StrUiEnv.env_name.ilike(f"%{env_name}%"))
                count_query = count_query.where(StrUiEnv.env_name.ilike(f"%{env_name}%"))
            query = query.order_by(StrUiEnv.created_at).offset((current_page - 1) * current_count).limit(current_count)
            result = await session.execute(query)
            count_result = await session.execute(count_query)
        return result.scalars().all(), count_result.one()[0]

    @staticmethod
    async def get_env(env_key: str):
        async with async_session() as session:
            result = await session.execute(select(StrUiEnv).where(StrUiEnv.env_key == env_key))
            return result.scalars().first()

    @staticmethod
    async def upsert_account(account: StrUiAccount) -> dict:
        async with async_session() as session:
            env_result = await session.execute(select(StrUiEnv).where(StrUiEnv.env_key == account.env_key))
            if not env_result.scalars().first():
                return {"msg": "环境不存在"}
            result = await session.execute(
                select(StrUiAccount).where(StrUiAccount.account_key == account.account_key)
            )
            old_account = result.scalars().first()
            if old_account:
                old_account.env_key = account.env_key
                old_account.account_name = account.account_name
                old_account.account_role = account.account_role
                old_account.username_env = account.username_env
                old_account.password_env = account.password_env
                old_account.enabled = account.enabled
                session.add(old_account)
            else:
                session.add(account)
            await session.commit()
        return {"msg": "保存成功"}

    @staticmethod
    async def get_accounts(env_key: Optional[str], account_name: Optional[str], current_page: int, current_count: int):
        async with async_session() as session:
            query = select(
                StrUiAccount,
                StrUiEnv.env_name
            ).join(
                StrUiEnv,
                StrUiAccount.env_key == StrUiEnv.env_key,
                isouter=True
            )
            count_query = select(func.count(StrUiAccount.account_key))
            conditions = []
            if env_key:
                conditions.append(StrUiAccount.env_key == env_key)
            if account_name:
                conditions.append(StrUiAccount.account_name.ilike(f"%{account_name}%"))
            if conditions:
                query = query.where(and_(*conditions))
                count_query = count_query.where(and_(*conditions))
            query = query.order_by(StrUiAccount.created_at).offset((current_page - 1) * current_count).limit(current_count)
            result = await session.execute(query)
            count_result = await session.execute(count_query)
            return result.all(), count_result.one()[0]

    @staticmethod
    async def get_account(account_key: str):
        async with async_session() as session:
            result = await session.execute(select(StrUiAccount).where(StrUiAccount.account_key == account_key))
            return result.scalars().first()

    @staticmethod
    async def get_account_for_env(account_key: str, env_key: str):
        async with async_session() as session:
            result = await session.execute(select(StrUiAccount).where(and_(
                StrUiAccount.account_key == account_key,
                StrUiAccount.env_key == env_key
            )))
            return result.scalars().first()

    @staticmethod
    async def sync_cases(cases: List[StrUiCase]) -> dict:
        async with async_session() as session:
            for case_item in cases:
                result = await session.execute(select(StrUiCase).where(StrUiCase.case_key == case_item.case_key))
                old_case = result.scalars().first()
                if old_case:
                    old_case.case_name = case_item.case_name
                    old_case.file_path = case_item.file_path
                    old_case.grep = case_item.grep
                    old_case.tags_json = case_item.tags_json
                    old_case.enabled = case_item.enabled
                    session.add(old_case)
                else:
                    session.add(case_item)
            await session.commit()
        return {"msg": "同步成功", "count": len(cases)}

    @staticmethod
    async def get_cases(case_name: Optional[str], tag: Optional[str], current_page: int, current_count: int):
        async with async_session() as session:
            query = select(StrUiCase)
            count_query = select(func.count(StrUiCase.case_key))
            if case_name:
                query = query.where(StrUiCase.case_name.ilike(f"%{case_name}%"))
                count_query = count_query.where(StrUiCase.case_name.ilike(f"%{case_name}%"))
            if tag:
                query = query.where(StrUiCase.tags_json.ilike(f"%{tag}%"))
                count_query = count_query.where(StrUiCase.tags_json.ilike(f"%{tag}%"))
            query = query.order_by(StrUiCase.created_at).offset((current_page - 1) * current_count).limit(current_count)
            result = await session.execute(query)
            count_result = await session.execute(count_query)
        return result.scalars().all(), count_result.one()[0]

    @staticmethod
    async def assign_task(suite: StrTestSuite, plan: StrTestPlan) -> dict:
        try:
            async with async_session() as session:
                session.add(suite)
                session.add(plan)
                await session.commit()
            return {"msg": "任务下发成功", "task_key": suite.suite_key}
        except Exception as e:
            print(e)
            return {"msg": "任务下发失败"}
