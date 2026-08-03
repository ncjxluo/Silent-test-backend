# -*- coding: utf-8 -*-
# @Time    : 2026/5/14 18:23
# @Author  : lwc
# @File    : llm_dao.py
# @Description :

from app.core.db import async_session
from app.models.str_llm_config import StrLlmConfig
from app.models.str_sys_user import StrSysUser
from sqlmodel import select,delete,update
from sqlalchemy import func


class LlmDao:

    @staticmethod
    async def get_llms(user_key: str = None):
        async with (async_session() as session):
            query = select(
                StrLlmConfig.llm_key, StrLlmConfig.llm_name, StrLlmConfig.llm_info, StrLlmConfig.user_key,
                StrLlmConfig.is_enable, StrLlmConfig.is_default, StrLlmConfig.created_at, StrSysUser.nickname
            ).join(StrSysUser, StrSysUser.user_key == StrLlmConfig.user_key).where(StrLlmConfig.is_delete ==0)
            if user_key:
                query = query.where(StrLlmConfig.user_key == user_key)
            query = query.order_by(StrLlmConfig.created_at)
            result = await session.execute(query)
            llm = result.mappings().all()
        return llm

    @staticmethod
    async def addition_llm(llm_name:str, llm_info:str, user_key:str, is_enable:int, is_default:int):
        try:
            async with async_session() as session:
                if is_default == 1:
                    await session.execute(
                        update(StrLlmConfig)
                        .where(StrLlmConfig.user_key == user_key)
                        .values(is_default=0)
                    )
                dept = StrLlmConfig(
                    llm_name=llm_name,
                    llm_info=llm_info,
                    user_key=user_key,
                    is_enable=is_enable,
                    is_default=is_default
                )
                session.add(dept)
                await session.commit()
            return {"msg":"新增成功"}
        except Exception as e:
            print(e)
            return {"msg":"新增失败"}

    @staticmethod
    async def del_llm(llm_key: str, user_key: str = None):
        try:
            async with async_session() as session:
                query = update(StrLlmConfig).where(StrLlmConfig.llm_key == llm_key)
                if user_key:
                    query = query.where(StrLlmConfig.user_key == user_key)
                await session.execute(query.values(is_delete=1))
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def get_llm(llm_key: str):
        async with async_session() as session:
            result = await session.execute(select(StrLlmConfig).where(StrLlmConfig.llm_key == llm_key))
            # result = await session.execute(query)
            llm = result.scalars().all()
        return llm
