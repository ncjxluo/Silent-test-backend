# -*- coding: utf-8 -*-
# @Time    : 2026/5/14 18:22
# @Author  : lwc
# @File    : llms_services.py
# @Description :
import json
from app.utils.myaes import encrypt_with_password
from app.dao.systems.llm_dao import LlmDao

class LlmService:

    @staticmethod
    async def get_all_llm(user_key: str = None):
        llms = await LlmDao.get_llms(user_key)
        if llms is None:
            return {"llms": []}
        llms_res = []
        for item in llms:
            item = dict(item)
            if item.get("llm_info"):
                llm_info = json.loads(item.get("llm_info"))
                llm_info["api_key"] = "*" * 6
                item["llm_info"] = json.dumps(llm_info)
            llms_res.append(item)
        return {"llms": llms_res}

    @staticmethod
    async def addition_llm(llm_name: str, llm_info: str, user_key: str, is_enable: int, is_default: int):
        llm_info = json.loads(llm_info)
        enc = encrypt_with_password(llm_info.get("api_key"))
        llm_info["api_key"] = enc
        llm_info = json.dumps(llm_info)
        res = await LlmDao.addition_llm(
            llm_name=llm_name,
            llm_info=llm_info,
            user_key=user_key,
            is_enable=is_enable,
            is_default=is_default
        )
        return res

    @staticmethod
    async def del_llm(llm_key:str, user_key: str = None):
        res = await LlmDao.del_llm(llm_key, user_key)
        return res

    @staticmethod
    async def get_llm(llm_key: str):
        res = await LlmDao.get_llm(llm_key)
        return res
