# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:38
# @Author  : lwc
# @File    : zentaousers_services.py
# @Description :
import json
from app.utils.myaes import encrypt_with_password
from app.dao.systems.zentaousers_dao import ZentaoUserDao

class ZentaoUserService:

    @staticmethod
    async def get_zentao_user():
        zentao_users = await ZentaoUserDao.get_zentao_user()
        return {"zentao_users": zentao_users}

    @staticmethod
    async def addition_zentao_user(user_key: str, zentao_username: str, zentao_password: str):
        res = await ZentaoUserDao.addition_zentao_user(user_key, zentao_username, zentao_password)
        return res

    @staticmethod
    async def del_zentao_user(user_key: str):
        res = await ZentaoUserDao.del_zentao_user(user_key)
        return res