# -*- coding: utf-8 -*-
# @Description : Agent Token DAO

from datetime import datetime
from typing import Optional

from sqlalchemy import update
from sqlmodel import select

from app.core.db import async_session
from app.models.str_agent_token import StrAgentToken
from app.models.str_sys_user import StrSysUser


class AgentTokenDao:
    @staticmethod
    async def create_token(token: StrAgentToken) -> StrAgentToken:
        async with async_session() as session:
            session.add(token)
            await session.commit()
            await session.refresh(token)
            return token

    @staticmethod
    async def list_tokens(user_key: str):
        async with async_session() as session:
            query = (
                select(StrAgentToken)
                .where(StrAgentToken.user_key == user_key)
                .order_by(StrAgentToken.created_at.desc())
            )
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def revoke_token(user_key: str, token_key: str) -> bool:
        async with async_session() as session:
            result = await session.execute(
                update(StrAgentToken)
                .where(
                    StrAgentToken.user_key == user_key,
                    StrAgentToken.token_key == token_key,
                )
                .values(enabled=0, updated_at=datetime.now())
            )
            await session.commit()
            return (result.rowcount or 0) > 0

    @staticmethod
    async def get_by_hash(token_hash: str) -> Optional[StrAgentToken]:
        async with async_session() as session:
            result = await session.execute(
                select(StrAgentToken).where(StrAgentToken.token_hash == token_hash)
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def touch_token(token_key: str) -> None:
        async with async_session() as session:
            await session.execute(
                update(StrAgentToken)
                .where(StrAgentToken.token_key == token_key)
                .values(last_used_at=datetime.now(), updated_at=datetime.now())
            )
            await session.commit()

    @staticmethod
    async def get_user(user_key: str) -> Optional[StrSysUser]:
        async with async_session() as session:
            result = await session.execute(select(StrSysUser).where(StrSysUser.user_key == user_key))
            return result.scalar_one_or_none()
