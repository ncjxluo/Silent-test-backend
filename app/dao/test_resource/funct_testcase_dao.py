# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 13:16
# @Author  : lwc
# @File    : funct_testcase.py
# @Description :

import uuid

from app.core.db import async_session
from sqlmodel import select,delete,update,and_,desc,func,or_,literal
from typing import List
from app.utils.my_util import is_empty
from app.models.str_funct_project import StrFunctProject
from app.models.str_funct_branch import StrFunctBranch
from app.models.str_funct_folder import StrFunctFolder
from app.models.str_funct_case import StrFunctCase
from app.models.str_sys_user import StrSysUser


class FunctTestCaseDao:

    @staticmethod
    async def add_funct_case_project(funct_project_key: str, funct_project_name: str, funct_project_desc: str, is_default: int) -> dict:
        try:
            async with async_session() as session:
                funct_project = StrFunctProject(
                    funct_project_key=funct_project_key,
                    funct_project_name=funct_project_name,
                    funct_project_desc=funct_project_desc,
                    is_default=is_default,
                )
                session.add(funct_project)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            return {"msg": "新增失败"}

    @staticmethod
    async def edit_funct_case_project(funct_project_key: str, funct_project_name: str, funct_project_desc: str,
                                     is_default: int) -> dict:
        try:
            async with async_session() as session:
                e_sql = update(StrFunctProject).where(
                    StrFunctProject.funct_project_key == funct_project_key
                ).values(
                    funct_project_name=funct_project_name,
                    funct_project_desc=funct_project_desc,
                    is_default=is_default,
                    is_delete=0
                )
                await session.execute(e_sql)
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            return {"msg": "编辑失败"}

    @staticmethod
    async def del_funct_case_project(funct_project_key: str) -> dict:
        try:
            async with async_session() as session:
                e_sql = update(StrFunctProject).where(
                    StrFunctProject.funct_project_key == funct_project_key
                ).values(
                    is_delete=1
                )
                await session.execute(e_sql)
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def get_funct_case_project() -> dict:
        async with async_session() as session:
            query = select(StrFunctProject.funct_project_key,
                           StrFunctProject.funct_project_name,
                           StrFunctProject.funct_project_desc,
                           StrFunctProject.is_default).where(StrFunctProject.is_delete == 0).order_by(StrFunctProject.id)
            result = await session.execute(query)
            funct_project = result.mappings().all()
        return funct_project

    @staticmethod
    async def get_funct_case_branch(funct_project_key: str) -> dict:
        async with async_session() as session:
            query = select(StrFunctBranch.funct_branch_key,
                           StrFunctBranch.funct_branch_name,
                           StrFunctBranch.is_default).where(StrFunctBranch.funct_project_key == funct_project_key).order_by(
                StrFunctBranch.id)
            result = await session.execute(query)
            funct_project = result.mappings().all()
        return funct_project

    @staticmethod
    async def get_funct_case_folder(funct_project_key: str, funct_branch_key: str) -> dict:
        async with async_session() as session:
            query = select(StrFunctFolder).where(and_(
                StrFunctFolder.funct_project_key == funct_project_key,
                StrFunctFolder.funct_branch_key == funct_branch_key,
                StrFunctFolder.is_delete == 0
            )).order_by(
                StrFunctFolder.id)
            result = await session.execute(query)
            funct_project = result.scalars().all()
        return funct_project

    @staticmethod
    async def add_funct_case_folder(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_folder_parent_key: str, funct_folder_name: str) -> dict:
        try:
            async with async_session() as session:
                funct_project = StrFunctFolder(
                    funct_project_key=funct_project_key,
                    funct_branch_key=funct_branch_key,
                    funct_folder_key=funct_folder_key,
                    funct_folder_parent_key=funct_folder_parent_key,
                    funct_folder_name=funct_folder_name
                )
                session.add(funct_project)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            return {"msg": "新增失败"}

    @staticmethod
    async def edit_funct_case_folder(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_folder_parent_key: str, funct_folder_name: str) -> dict:
        try:
            async with async_session() as session:
                e_sql = update(StrFunctFolder).where(
                    and_(
                        StrFunctFolder.funct_project_key == funct_project_key,
                        StrFunctFolder.funct_branch_key == funct_branch_key,
                        StrFunctFolder.funct_folder_key == funct_folder_key,
                        StrFunctFolder.funct_folder_parent_key == funct_folder_parent_key
                    )
                ).values(
                    funct_folder_name=funct_folder_name
                )
                await session.execute(e_sql)
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            return {"msg": "编辑失败"}

    @staticmethod
    async def add_funct_case(funct_cases_list: List[dict], user_key: str):
        try:
            async with async_session() as session:
                case_list = []
                for item in funct_cases_list:
                    case_temp = StrFunctCase(
                        funct_project_key=item.get("funct_project_key"),
                        funct_branch_key=item.get("funct_branch_key"),
                        funct_folder_key=item.get("funct_folder_key"),
                        funct_case_key=item.get("funct_case_key"),
                        funct_case_name=item.get("funct_case_name"),
                        funct_case_priority=item.get("funct_case_priority"),
                        funct_case_precondition=item.get("funct_case_precondition"),
                        funct_case_step=item.get("funct_case_step"),
                        funct_case_status=item.get("funct_case_status"),
                        funct_case_belong_to_product=item.get("funct_case_belong_to_product"),
                        funct_case_belong_to_story=item.get("funct_case_belong_to_story"),
                        funct_case_source_demand=item.get("funct_case_source_demand"),
                        funct_case_source_ai=item.get("funct_case_source_ai"),
                        funct_case_source_xmind=item.get("funct_case_source_xmind"),
                        funct_case_to_zentao_case=item.get("funct_case_to_zentao_case"),
                        user_key=user_key,
                    )
                    case_list.append(case_temp)
                session.add_all(case_list)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            print(e)
            return {"msg": "新增失败"}

    @staticmethod
    async def del_funct_case(funct_project_key: str, funct_branch_key: str, funct_folder_key: str, funct_case_key: str):
        try:
            async with async_session() as session:
                d_sql = update(
                    StrFunctCase
                ).where(and_(
                    StrFunctCase.funct_project_key == funct_project_key,
                    StrFunctCase.funct_branch_key == funct_branch_key,
                    StrFunctCase.funct_folder_key == funct_folder_key,
                    StrFunctCase.funct_case_key == funct_case_key
                )).values(is_delete=1)
                await session.execute(d_sql)
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def edit_funct_case(funct_case: dict, user_key: str):
        try:
            async with async_session() as session:
                u_sql = update(
                    StrFunctCase
                ).where(
                    and_(
                        StrFunctCase.funct_project_key==funct_case.get("funct_project_key"),
                        StrFunctCase.funct_branch_key==funct_case.get("funct_branch_key"),
                        StrFunctCase.funct_folder_key==funct_case.get("funct_folder_key"),
                        StrFunctCase.funct_case_key==funct_case.get("funct_case_key")
                    )
                ).values(
                    funct_case_priority=funct_case.get("funct_case_priority"),
                    funct_case_precondition=funct_case.get("funct_case_precondition"),
                    funct_case_step=funct_case.get("funct_case_step"),
                    funct_case_status=funct_case.get("funct_case_status"),
                    funct_case_belong_to_product=funct_case.get("funct_case_belong_to_product"),
                    funct_case_belong_to_story=funct_case.get("funct_case_belong_to_story"),
                    funct_case_source_demand=funct_case.get("funct_case_source_demand"),
                    funct_case_source_ai=funct_case.get("funct_case_source_ai"),
                    funct_case_source_xmind=funct_case.get("funct_case_source_xmind"),
                    funct_case_to_zentao_case=funct_case.get("funct_case_to_zentao_case"),
                    user_key=user_key
                )
                # for item in funct_cases_list:
                #     case_temp = StrFunctCase(
                #         funct_project_key=item.get("funct_project_key"),
                #         funct_branch_key=item.get("funct_branch_key"),
                #         funct_folder_key=item.get("funct_folder_key"),
                #         funct_case_key=item.get("funct_case_key"),
                #         funct_case_name=item.get("funct_case_name"),
                #         funct_case_priority=item.get("funct_case_priority"),
                #         funct_case_precondition=item.get("funct_case_precondition"),
                #         funct_case_step=item.get("funct_case_step"),
                #         funct_case_status=item.get("funct_case_status"),
                #         funct_case_belong_to_product=item.get("funct_case_belong_to_product"),
                #         funct_case_belong_to_story=item.get("funct_case_belong_to_story"),
                #         funct_case_source_demand=item.get("funct_case_source_demand"),
                #         funct_case_source_ai=item.get("funct_case_source_ai"),
                #         funct_case_source_xmind=item.get("funct_case_source_xmind"),
                #         funct_case_to_zentao_case=item.get("funct_case_to_zentao_case"),
                #         user_key=user_key,
                #     )
                #     case_list.append(case_temp)
                # session.add_all(case_list)
                await session.execute(u_sql)
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            return {"msg": "编辑失败"}


    @staticmethod
    async def get_funct_cases(funct_project_key:str,funct_branch_key:str, funct_folder_key:str, current_page: int, current_count: int) -> dict:
        async with async_session() as session:
            query = select(StrFunctCase.funct_project_key,StrFunctCase.funct_branch_key,StrFunctCase.funct_folder_key,
                           StrFunctCase.funct_case_key,StrFunctCase.funct_case_name,StrFunctCase.funct_case_priority,
                           StrFunctCase.funct_case_belong_to_story,StrFunctCase.funct_case_precondition,StrFunctCase.funct_case_step,
                           StrFunctCase.funct_case_status,StrFunctCase.funct_case_belong_to_product,StrFunctCase.funct_case_source_demand,
                           StrFunctCase.funct_case_source_ai,StrFunctCase.funct_case_source_xmind,
                           StrFunctCase.funct_case_to_zentao_case,StrFunctCase.user_key, StrSysUser.nickname).join(
                StrSysUser, StrFunctCase.user_key == StrSysUser.user_key
            ).where(and_(
                StrFunctCase.funct_project_key == funct_project_key,
                StrFunctCase.funct_branch_key == funct_branch_key,
                StrFunctCase.funct_folder_key == funct_folder_key,
                StrFunctCase.is_delete == 0
            )).order_by(
                desc(StrFunctCase.created_at))
            query = query.offset(
                (current_page - 1) * current_count).limit(current_count)
            result = await session.execute(query)
            funct_project = result.mappings().all()
        return funct_project

    @staticmethod
    async def get_funct_cases_count(funct_project_key:str,funct_branch_key:str, funct_folder_key:str):
        async with async_session() as session:
            query = select(func.count(StrFunctCase.funct_case_key)).where(and_(
                StrFunctCase.funct_project_key == funct_project_key,
                StrFunctCase.funct_branch_key == funct_branch_key,
                StrFunctCase.funct_folder_key == funct_folder_key,
                StrFunctCase.is_delete == 0
            ))
            result = await session.execute(query)
            cases_count = result.one()
        return cases_count

