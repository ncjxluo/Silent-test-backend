# -*- coding: utf-8 -*-
# @Description : Agent Token service

from datetime import datetime, timedelta
import hashlib
import secrets
from typing import Optional

from app.dao.systems.agent_token_dao import AgentTokenDao
from app.models.str_agent_token import StrAgentToken


class AgentTokenService:
    TOKEN_PREFIX = "str_agent_"

    @staticmethod
    def _hash_token(agent_token: str) -> str:
        return hashlib.sha256(agent_token.encode("utf-8")).hexdigest()

    @staticmethod
    def _mask_token(agent_token: str) -> str:
        if len(agent_token) <= 18:
            return agent_token[:8] + "****"
        return agent_token[:16] + "****" + agent_token[-6:]

    @staticmethod
    def _parse_expires_at(expires_in: str) -> Optional[datetime]:
        value = (expires_in or "30d").strip().lower()
        if value in {"never", "permanent", "forever", "永久"}:
            return None
        now = datetime.now()
        if value == "24h":
            return now + timedelta(hours=24)
        if value == "7d":
            return now + timedelta(days=7)
        if value == "30d":
            return now + timedelta(days=30)
        return now + timedelta(days=30)

    @staticmethod
    async def create_token(user_key: str, token_name: str = "Codex Agent", expires_in: str = "30d") -> dict:
        random_part = secrets.token_urlsafe(32).replace("-", "").replace("_", "")
        agent_token = AgentTokenService.TOKEN_PREFIX + random_part
        token = StrAgentToken(
            user_key=user_key,
            token_name=token_name or "Codex Agent",
            token_prefix=agent_token[:16],
            token_suffix=agent_token[-6:],
            token_hash=AgentTokenService._hash_token(agent_token),
            expires_at=AgentTokenService._parse_expires_at(expires_in),
        )
        token = await AgentTokenDao.create_token(token)
        return {
            "token_key": token.token_key,
            "agent_token": agent_token,
            "token_masked": AgentTokenService._mask_token(agent_token),
            "expires_at": token.expires_at,
            "message": "Token 仅展示一次，请立即保存",
        }

    @staticmethod
    async def list_tokens(user_key: str) -> dict:
        tokens = await AgentTokenDao.list_tokens(user_key)
        return {
            "tokens": [
                {
                    "token_key": item.token_key,
                    "token_name": item.token_name,
                    "token_masked": f"{item.token_prefix}****{item.token_suffix}",
                    "expires_at": item.expires_at,
                    "enabled": item.enabled,
                    "last_used_at": item.last_used_at,
                    "created_at": item.created_at,
                }
                for item in tokens
            ]
        }

    @staticmethod
    async def revoke_token(user_key: str, token_key: str) -> dict:
        ok = await AgentTokenDao.revoke_token(user_key, token_key)
        return {"msg": "撤销成功" if ok else "Token 不存在或无权限"}

    @staticmethod
    async def resolve_token(agent_token: str) -> dict:
        if not agent_token:
            return {"valid": False, "message": "Token 不能为空"}
        token = await AgentTokenDao.get_by_hash(AgentTokenService._hash_token(agent_token))
        if not token:
            return {"valid": False, "message": "Token 无效"}
        if token.enabled != 1:
            return {"valid": False, "message": "Token 已撤销"}
        if token.expires_at and token.expires_at < datetime.now():
            return {"valid": False, "message": "Token 已过期"}
        user = await AgentTokenDao.get_user(token.user_key)
        if not user:
            return {"valid": False, "message": "用户不存在"}
        await AgentTokenDao.touch_token(token.token_key)
        return {
            "valid": True,
            "user_key": user.user_key,
            "nickname": user.nickname,
            "username": user.username,
        }
