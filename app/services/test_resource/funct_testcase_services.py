# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 13:17
# @Author  : lwc
# @File    : funct_testcase_services.py
# @Description :

from app.dao.message_center.message_dao import MessageDao
from app.dao.test_resource.funct_testcase_dao import FunctTestCaseDao
import uuid
from app.dao.systems.zentaousers_dao import ZentaoUserDao
from app.utils.zentao_client import ZentaoClient
from typing import List
from itertools import groupby
from app.utils.my_util import is_empty
from app.utils.send_message import send_mes


class FunctCaseService:

    @staticmethod
    async def add_funct_case_project(funct_project_name: str, funct_project_desc: str,
                                      is_default: int) -> dict:
        project_key = str(uuid.uuid4())
        data = await FunctTestCaseDao.add_funct_case_project(project_key, funct_project_name, funct_project_desc, is_default)
        return data

    @staticmethod
    async def edit_funct_case_project(funct_project_key: str, funct_project_name: str, funct_project_desc: str,
                                      is_default: int) -> dict:
        data = await FunctTestCaseDao.edit_funct_case_project(funct_project_key, funct_project_name, funct_project_desc,
                                                             is_default)
        return data

    @staticmethod
    async def del_funct_case_project(funct_project_key: str) -> dict:
        data = await FunctTestCaseDao.del_funct_case_project(funct_project_key)
        return data

    @staticmethod
    async def get_funct_case_project() -> dict:
        data = await FunctTestCaseDao.get_funct_case_project()
        return {"funct_case_projects": data}

    @staticmethod
    async def get_funct_case_branch(funct_project_key: str) -> dict:
        data = await FunctTestCaseDao.get_funct_case_branch(funct_project_key)
        return {"funct_case_branchs": data}


    @staticmethod
    async def get_funct_case_folders(funct_project_key: str, funct_branch_key: str) -> dict:
        data = await FunctTestCaseDao.get_funct_case_folder(funct_project_key, funct_branch_key)
        tree_data = FunctCaseService.build_tree(data)
        return {"funct_case_folders": tree_data}

    @staticmethod
    def build_tree(folder_list, parent_key: str = "0") -> list[dict]:
        tree = []
        for folder in folder_list:
            # 找到当前父级下的所有节点
            if folder.funct_folder_parent_key == parent_key:
                # 转成字典
                node = folder.dict()
                # 递归找子节点
                children = FunctCaseService.build_tree(folder_list, folder.funct_folder_key)
                if children:
                    node["children"] = children
                tree.append(node)
        return sorted(tree, key=lambda x: x["id"])

    @staticmethod
    async def add_funct_case_folder(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_folder_parent_key: str, funct_folder_name: str) -> dict:
        data = await FunctTestCaseDao.add_funct_case_folder(funct_project_key, funct_branch_key, funct_folder_key, funct_folder_parent_key, funct_folder_name)
        return data

    @staticmethod
    async def edit_funct_case_folder(funct_project_key: str, funct_branch_key: str, funct_folder_key: str,
                                    funct_folder_parent_key: str, funct_folder_name: str) -> dict:
        data = await FunctTestCaseDao.edit_funct_case_folder(funct_project_key, funct_branch_key, funct_folder_key,
                                                            funct_folder_parent_key, funct_folder_name)
        return data

    @staticmethod
    async def get_funct_cases(funct_project_key:str,funct_branch_key:str, funct_folder_key:str, current_page: int, current_count: int) -> dict:
        data = await FunctTestCaseDao.get_funct_cases(funct_project_key,funct_branch_key, funct_folder_key, current_page, current_count)
        count = await FunctTestCaseDao.get_funct_cases_count(funct_project_key,funct_branch_key, funct_folder_key)
        # tree_data = FunctCaseService.build_tree(data)
        return {"total_count": count[0], "funct_cases": data}

    @staticmethod
    async def get_zentao_products(user_key: str):
        zentao_user = await ZentaoUserDao.get_zentao_one_user(user_key)
        z_client = ZentaoClient(zentao_user[0].get("zentao_username"), zentao_user[0].get("zentao_password"))
        token = await z_client.get_token()
        products = await z_client.get_products(token)
        return {"products": products.get("products")}

    @staticmethod
    async def get_zentao_stories(user_key: str, product_id: int):
        try:
            zentao_user = await ZentaoUserDao.get_zentao_one_user(user_key)
            z_client = ZentaoClient(zentao_user[0].get("zentao_username"), zentao_user[0].get("zentao_password"))
            token = await z_client.get_token()
            stories = await z_client.get_stories(token, product_id)
            print("✅ 禅道原始返回:", stories)
            requirements_list = list(stories.get("requirements").values())[:1]
            return {"requirements": requirements_list}
        except Exception as e:
            print("❌ 禅道获取需求列表异常:", e)
            return {"requirements": []}

