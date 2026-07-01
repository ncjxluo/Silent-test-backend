# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:39
# @Author  : lwc
# @File    : zentaousers_dao.py
# @Description :

from app.core.db import async_session
from app.models.str_zentao_user import StrZentaoUser
from app.models.str_sys_user import StrSysUser
from sqlmodel import select,delete,update
from sqlalchemy import func


class ZentaoUserDao:

    @staticmethod
    async def get_zentao_user():
        async with (async_session() as session):
            query = select(
                StrZentaoUser.user_key, StrZentaoUser.zentao_username, StrZentaoUser.zentao_password, StrZentaoUser.created_at,StrSysUser.username
            ).join(StrSysUser, StrSysUser.user_key == StrZentaoUser.user_key).order_by(StrZentaoUser.created_at)
            result = await session.execute(query)
            zentao_users = result.mappings().all()
        return zentao_users

    @staticmethod
    async def addition_zentao_user(user_key: str, zentao_username: str, zentao_password: str):
        try:
            async with async_session() as session:
                zentao_user = StrZentaoUser(
                    user_key=user_key,
                    zentao_username=zentao_username,
                    zentao_password=zentao_password
                )
                session.add(zentao_user)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            print(e)
            return {"msg": "新增失败"}

    @staticmethod
    async def del_zentao_user(user_key: str):
        try:
            async with async_session() as session:
                await session.execute(delete(StrZentaoUser).where(StrZentaoUser.user_key == user_key))
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def get_zentao_one_user(user_key:str):
        async with (async_session() as session):
            query = select(
                StrZentaoUser.zentao_username, StrZentaoUser.zentao_password
            ).where(StrZentaoUser.user_key == user_key)
            result = await session.execute(query)
            zentao_users = result.mappings().all()
        return zentao_users

    @staticmethod
    async def get_zentao_any_user():
        """取任意一个禅道账号（用于图片代理等不依赖具体用户的场景）"""
        async with (async_session() as session):
            query = select(
                StrZentaoUser.zentao_username, StrZentaoUser.zentao_password
            ).limit(1)
            result = await session.execute(query)
            zentao_users = result.mappings().all()
        return zentao_users