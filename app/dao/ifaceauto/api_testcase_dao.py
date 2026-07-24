# -*- coding: utf-8 -*-
# @Time    : 2026/3/30 16:00
# @Author  : lwc
# @File    : api_testcase_dao.py
# @Description :
import json
import uuid

from sqlalchemy.sql.functions import count
from app.core.db import async_session
from sqlmodel import select,delete,update,and_,desc,func,or_,literal
from typing import List, Optional, Dict, Any
from app.models.str_api_case_project import StrApiCaseProject
from app.models.str_api_case_branch import StrApiCaseBranch
from app.models.str_api_case_folder import StrApiCaseFolder
from app.models.str_api_test_case import StrApiTestCase
from app.models.str_api_component import StrApiComponent
from app.models.str_api_node import StrApiAgent
from app.models.str_api_project import StrApiProject
from app.models.str_api_branch import StrApiBranch
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.str_api_case_ref import StrApiCaseRef
from app.models.str_test_suite import StrTestSuite
from app.dao.ifaceauto.api_case_template_dao import ApiCaseTemplateDao
from app.utils.my_util import is_empty
from app.utils.extract_smeter_element import ExtractSmeterElement

class ApiTestCaserDao:

    @staticmethod
    async def get_debug_log_context(suite_key: str) -> Optional[Dict[str, Any]]:
        async with async_session() as session:
            query = (
                select(
                    StrTestSuite.suite_key,
                    StrTestSuite.suite_agent_key,
                    StrApiAgent.agent_name,
                    StrApiAgent.ssh_host,
                    StrApiAgent.ssh_port,
                    StrApiAgent.ssh_username,
                    StrApiAgent.ssh_password,
                    StrApiAgent.log_dir,
                )
                .join(StrApiAgent, StrTestSuite.suite_agent_key == StrApiAgent.agent_key)
                .where(StrTestSuite.suite_key == suite_key)
            )
            result = await session.execute(query)
            row = result.mappings().first()
        return dict(row) if row else None

    @staticmethod
    async def delete_case_ref(session: AsyncSession, case_project_key:str, case_branch_key:str, case_key: str):
        del_sql = delete(StrApiCaseRef).where(
            and_(
                StrApiCaseRef.case_project_key == case_project_key,
                StrApiCaseRef.case_branch_key == case_branch_key,
                StrApiCaseRef.case_key == case_key
            )
        )
        await session.execute(del_sql)

    @staticmethod
    async def add_api_case_project(case_project_key:str, case_project_name: str, case_project_desc: str, user_key: str) -> dict:
        try:
            async with async_session() as session:
                api_case_project = StrApiCaseProject(
                    case_project_key = case_project_key,
                    case_project_name = case_project_name,
                    case_project_desc = case_project_desc,
                    user_key = user_key
                )
                session.add(api_case_project)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            return {"msg": "新增失败"}

    @staticmethod
    async def edit_api_case_project(case_project_key: str, case_project_name: str, case_project_desc: str) -> dict:
        try:
            async with async_session() as session:
                u_sql = update(StrApiCaseProject).where(
                    StrApiCaseProject.case_project_key == case_project_key
                ).values(
                    case_project_name=case_project_name,
                    case_project_desc=case_project_desc,
                )
                await session.execute(u_sql)
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            return {"msg": "编辑失败"}

    @staticmethod
    async def del_api_case_project(case_project_key:str) -> dict:
        try:
            async with async_session() as session:
                d_project_sql = update(StrApiCaseProject).where(
                    StrApiCaseProject.case_project_key == case_project_key
                ).values(is_delete = 1)
                d_branch_sql = update(StrApiCaseBranch).where(
                    StrApiCaseBranch.case_project_key == case_project_key
                ).values(is_delete=1)
                d_folder_sql = update(StrApiCaseFolder).where(
                    StrApiCaseFolder.case_project_key == case_project_key
                ).values(is_delete=1)
                d_doc_sql = update(StrApiTestCase).where(
                    StrApiTestCase.case_project_key == case_project_key
                ).values(is_delete=1)
                await session.execute(d_project_sql)
                await session.execute(d_branch_sql)
                await session.execute(d_folder_sql)
                await session.execute(d_doc_sql)
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def get_api_case_projects():
        """
        :return:
        """
        async with async_session() as session:
            quary = select(
                StrApiCaseProject
            ).where(StrApiCaseProject.is_delete==0)
            result = await session.execute(quary)
            res_data = result.scalars().all()
        return res_data

    @staticmethod
    async def add_api_case_branch(case_project_key: str, case_branch_key: str, case_branch_name: str, is_default: int, api_project_key: str, api_branch_key: str) -> dict:
        try:
            async with async_session() as session:
                api_case_branch = StrApiCaseBranch(
                    case_project_key=case_project_key,
                    case_branch_key=case_branch_key,
                    case_branch_name=case_branch_name,
                    is_default=is_default,
                    api_project_key=api_project_key,
                    api_branch_key=api_branch_key
                )
                session.add(api_case_branch)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            return {"msg": "新增失败"}

    @staticmethod
    async def add_api_copy_branch(case_project_key: str, case_branch_key: str, case_branch_name: str, source_key: str,
                                  api_project_key: str, api_branch_key: str, current_user_key: str) -> dict:
        try:
            async with async_session() as session:
                api_case_branch = StrApiCaseBranch(
                    case_project_key=case_project_key,
                    case_branch_key=case_branch_key,
                    case_branch_name=case_branch_name,
                    is_default=0,
                    api_project_key=api_project_key,
                    api_branch_key=api_branch_key
                )
                session.add(api_case_branch)
                source_folders = await session.execute(
                    select(StrApiCaseFolder).where(
                        StrApiCaseFolder.case_project_key == case_project_key,
                        StrApiCaseFolder.case_branch_key == source_key,
                        StrApiCaseFolder.is_delete == 0
                    )
                )
                source_folder_list = source_folders.scalars().all()
                if not source_folder_list:
                    await session.commit()
                    return {"msg": "复制分支成功"}
                folder_key_map = {}
                new_folders = []
                for old_folder in source_folder_list:
                    new_folder_key = str(uuid.uuid4())
                    folder_key_map[old_folder.case_folder_key] = new_folder_key
                    new_folder = StrApiCaseFolder(
                        case_folder_key=new_folder_key,
                        case_project_key=case_project_key,
                        case_branch_key=case_branch_key,
                        case_folder_name=old_folder.case_folder_name,
                        case_folder_order=old_folder.case_folder_order,
                        is_delete=old_folder.is_delete
                    )
                    new_folders.append(new_folder)
                session.add_all(new_folders)
                source_apis = await session.execute(
                    select(StrApiTestCase).where(
                        StrApiTestCase.case_project_key == case_project_key,
                        StrApiTestCase.case_branch_key == source_key,
                        StrApiTestCase.is_delete == 0
                    )
                )
                source_api_list = source_apis.scalars().all()
                print(f"源{source_api_list}")
                if source_api_list:
                    new_api_case = []
                    for old_api_case in source_api_list:
                        new_folder_key = folder_key_map.get(old_api_case.case_folder_key, "")
                        case_key = str(uuid.uuid4())
                        new_api_doc = StrApiTestCase(
                            case_project_key=case_project_key,
                            case_folder_key = new_folder_key,
                            case_branch_key = case_branch_key,
                            case_key = case_key,
                            case_name = old_api_case.case_name,
                            case_content=old_api_case.case_content,
                            case_struct_data=old_api_case.case_struct_data,
                            template_key=old_api_case.template_key,
                            template_version=old_api_case.template_version,
                            template_version_key=old_api_case.template_version_key,
                            is_delete=old_api_case.is_delete
                        )
                        new_api_case.append(new_api_doc)
                        ese = ExtractSmeterElement()
                        api_case_ref = ese.parse_http_sampler_refs(json.loads(old_api_case.case_struct_data))
                        await ApiTestCaserDao.rebuild_case_ref(session, case_project_key, case_branch_key,
                                                               case_key, old_api_case.case_name, api_case_ref,
                                                               api_project_key,api_branch_key)
                        await ApiCaseTemplateDao.rebuild_case_template_ref(
                            session=session,
                            case_project_key=case_project_key,
                            case_branch_key=case_branch_key,
                            case_folder_key=new_folder_key,
                            case_key=case_key,
                            case_name=old_api_case.case_name,
                            owner_user_key=current_user_key,
                            template_key=old_api_case.template_key,
                            template_version=old_api_case.template_version,
                            template_version_key=old_api_case.template_version_key,
                        )
                    session.add_all(new_api_case)
                await session.commit()
            return {"msg": "复制分支成功"}
        except Exception as e:
            return {"msg": "复制分支失败"}


    @staticmethod
    async def get_api_case_folders(case_project_key: str, case_branch_key:str):
        """
        :return:
        """
        async with async_session() as session:
            quary = select(
                StrApiCaseFolder.case_project_key,
                StrApiCaseFolder.case_branch_key,
                StrApiCaseFolder.case_folder_key,
                StrApiCaseFolder.case_folder_name,
                StrApiCaseFolder.case_folder_order,
                literal('group').label("type")
            ).where(and_(
                StrApiCaseFolder.is_delete == 0,
                StrApiCaseFolder.case_project_key == case_project_key,
                StrApiCaseFolder.case_branch_key == case_branch_key
            ))
            result = await session.execute(quary)
            res_data = result.mappings().all()
        return res_data

    @staticmethod
    async def get_api_testcase(case_project_key: str, case_branch_key:str):
        """
        :return:
        """
        async with async_session() as session:
            quary = select(
                StrApiTestCase.case_project_key,
                StrApiTestCase.case_branch_key,
                StrApiTestCase.case_folder_key,
                StrApiTestCase.case_key,
                StrApiTestCase.case_name,
                StrApiTestCase.case_content,
                StrApiTestCase.case_struct_data,
                literal('case').label("type")
            ).where(and_(
                StrApiTestCase.is_delete == 0,
                StrApiTestCase.case_project_key == case_project_key,
                StrApiTestCase.case_branch_key == case_branch_key
            ))
            result = await session.execute(quary)
            res_data = result.mappings().all()
        return res_data

    @staticmethod
    async def get_api_testcases_by_keys(case_project_key: str, case_branch_key: str, case_keys: List[str]):
        if not case_keys:
            return []

        async with async_session() as session:
            quary = select(
                StrApiTestCase.case_project_key,
                StrApiTestCase.case_branch_key,
                StrApiTestCase.case_folder_key,
                StrApiTestCase.case_key,
                StrApiTestCase.case_name,
                StrApiTestCase.case_content,
                StrApiTestCase.case_struct_data,
            ).where(and_(
                StrApiTestCase.is_delete == 0,
                StrApiTestCase.case_project_key == case_project_key,
                StrApiTestCase.case_branch_key == case_branch_key,
                StrApiTestCase.case_key.in_(case_keys)
            ))
            result = await session.execute(quary)
            res_data = result.mappings().all()
        return res_data


    @staticmethod
    async def copy_api_case_folder(case_project_key: str, case_branch_key: str, source_case_folder_key: str,
                                  new_case_folder_key: str, case_folder_name: str, case_folder_order: int,
                                  current_user_key: str) -> dict:
        try:
            async with async_session() as session:
                api_case_folder = StrApiCaseFolder(
                    case_project_key=case_project_key,
                    case_branch_key=case_branch_key,
                    case_folder_key=new_case_folder_key,
                    case_folder_name=case_folder_name,
                    case_folder_order=case_folder_order
                )
                session.add(api_case_folder)
                source_apis = await session.execute(
                    select(StrApiTestCase).where(
                        StrApiTestCase.case_project_key == case_project_key,
                        StrApiTestCase.case_branch_key == case_branch_key,
                        StrApiTestCase.case_folder_key == source_case_folder_key,
                        StrApiTestCase.is_delete == 0
                    )
                )
                source_api_list = source_apis.scalars().all()
                if source_api_list:
                    new_api_case = []
                    for source_api_case in source_api_list:
                        case_key = str(uuid.uuid4())
                        new_api_doc = StrApiTestCase(
                            case_project_key=case_project_key,
                            case_branch_key=case_branch_key,
                            case_folder_key=new_case_folder_key,
                            case_key=case_key,
                            case_name=source_api_case.case_name,
                            case_content=source_api_case.case_content,
                            case_struct_data=source_api_case.case_struct_data,
                            template_key=source_api_case.template_key,
                            template_version=source_api_case.template_version,
                            template_version_key=source_api_case.template_version_key,
                            is_delete=source_api_case.is_delete
                        )
                        new_api_case.append(new_api_doc)
                        await ApiCaseTemplateDao.rebuild_case_template_ref(
                            session=session,
                            case_project_key=case_project_key,
                            case_branch_key=case_branch_key,
                            case_folder_key=new_case_folder_key,
                            case_key=case_key,
                            case_name=source_api_case.case_name,
                            owner_user_key=current_user_key,
                            template_key=source_api_case.template_key,
                            template_version=source_api_case.template_version,
                            template_version_key=source_api_case.template_version_key,
                        )
                session.add_all(new_api_case)
                await session.commit()
            return {"msg": "复制目录成功"}
        except Exception as e:
            return {"msg": "复制目录失败"}


    @staticmethod
    async def edit_api_case_branch(case_project_key: str, case_branch_key: str, is_default: int) -> dict:
        try:
            async with async_session() as session:
                # u_sql = update(StrApiCaseBranch).where(
                #     StrApiCaseBranch.case_branch_key == case_branch_key
                # ).values(
                #     branch_name=case_branch_name,
                #     branch_order=case_branch_order,
                # )
                u_sql = update(StrApiCaseBranch).where(
                    and_(
                        StrApiCaseBranch.case_project_key == case_project_key,
                        StrApiCaseBranch.is_default == 1
                    )
                ).values(
                    is_default=0
                )
                await session.execute(u_sql)
                u_sql = update(StrApiCaseBranch).where(
                    and_(
                        StrApiCaseBranch.case_project_key == case_project_key,
                        StrApiCaseBranch.case_branch_key == case_branch_key
                    )
                ).values(
                    is_default=is_default
                )
                await session.execute(u_sql)
                await session.commit()
            return {"msg": "设置成功"}
        except Exception as e:
            return {"msg": "设置失败"}

    @staticmethod
    async def del_api_case_branch(case_branch_key: str) -> dict:
        try:
            async with async_session() as session:
                d_branch_sql = update(StrApiCaseBranch).where(
                    StrApiCaseBranch.case_branch_key == case_branch_key
                ).values(is_delete=1)
                d_folder_sql = update(StrApiCaseFolder).where(
                    StrApiCaseFolder.case_branch_key == case_branch_key
                ).values(is_delete=1)
                d_doc_sql = update(StrApiTestCase).where(
                    StrApiTestCase.case_branch_key == case_branch_key
                ).values(is_delete=1)
                await session.execute(d_branch_sql)
                await session.execute(d_folder_sql)
                await session.execute(d_doc_sql)
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def get_api_case_branch(case_project_key:str):
        """
        :return:
        """
        async with async_session() as session:
            quary = select(
                StrApiCaseBranch.case_branch_key,
                StrApiCaseBranch.case_branch_name,
                StrApiCaseBranch.is_default,
                StrApiCaseBranch.created_at,
                StrApiCaseBranch.api_project_key,
                StrApiCaseBranch.api_branch_key,
                StrApiProject.project_name.label("api_project_name"),
                StrApiBranch.branch_name.label("api_branch_name"),
            ).select_from(StrApiCaseBranch).outerjoin(
                StrApiProject,
                and_(
                    StrApiProject.project_key == StrApiCaseBranch.api_project_key,
                    StrApiProject.is_delete == 0,
                ),
            ).outerjoin(
                StrApiBranch,
                and_(
                    StrApiBranch.branch_key == StrApiCaseBranch.api_branch_key,
                    StrApiBranch.project_key == StrApiCaseBranch.api_project_key,
                    StrApiBranch.is_delete == 0,
                ),
            ).where(
                and_(
                    StrApiCaseBranch.is_delete == 0,
                    StrApiCaseBranch.case_project_key == case_project_key,
                )
            ).order_by(desc(StrApiCaseBranch.case_branch_order))
            result = await session.execute(quary)
            res_data = result.mappings().all()
        return res_data

    @staticmethod
    async def get_api_case_branch_count(case_project_key: str):
        """
        :return:
        """
        async with async_session() as session:
            quary = select(
                count(StrApiCaseBranch.case_branch_key)
            ).where(and_(StrApiCaseBranch.is_delete == 0, StrApiCaseBranch.case_project_key == case_project_key))
            result = await session.execute(quary)
            res_data = result.one()
        return res_data

    @staticmethod
    async def add_api_case_folder(case_project_key: str, case_branch_key: str, case_folder_key: str, case_folder_name:str) -> dict:
        try:
            async with async_session() as session:
                api_case_branch = StrApiCaseFolder(
                    case_folder_key=case_folder_key,
                    case_project_key=case_project_key,
                    case_branch_key=case_branch_key,
                    case_folder_name=case_folder_name
                )
                session.add(api_case_branch)
                await session.commit()
            return {"msg": "新增成功"}
        except Exception as e:
            return {"msg": "新增失败"}

    @staticmethod
    async def edit_api_case_folder(case_folder_key: str, case_folder_name: str) -> dict:
        try:
            async with async_session() as session:
                u_sql = update(StrApiCaseFolder).where(
                    StrApiCaseFolder.case_folder_key == case_folder_key
                ).values(
                    case_folder_name=case_folder_name
                )
                await session.execute(u_sql)
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            return {"msg": "编辑失败"}

    @staticmethod
    async def del_api_case_folder(case_folder_key: str) -> dict:
        try:
            async with async_session() as session:
                d_folder_sql = update(StrApiCaseFolder).where(
                    StrApiCaseFolder.case_folder_key == case_folder_key
                ).values(is_delete=1)
                d_doc_sql = update(StrApiTestCase).where(
                    StrApiTestCase.case_folder_key == case_folder_key
                ).values(is_delete=1)
                await session.execute(d_folder_sql)
                await session.execute(d_doc_sql)
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            return {"msg": "删除失败"}

    @staticmethod
    async def get_api_case_folder(case_project_key: str, case_branch_key: str):
        async with async_session() as session:
            quary = select(
                StrApiCaseFolder.case_folder_key,
                StrApiCaseFolder.case_folder_name
            ).where(and_(
                StrApiCaseFolder.case_project_key == case_project_key,
                StrApiCaseFolder.case_branch_key == case_branch_key
            ))
            print('来了')
            print("参数：", case_project_key, case_branch_key)
            result = await session.execute(quary)
            res_data = result.mappings().all()
        return res_data

    @staticmethod
    async def get_api_components():
        async with async_session() as session:
            query = select(
                StrApiComponent
            ).where(StrApiComponent.is_delete==0).order_by(desc(StrApiComponent.component_order))
            result = await session.execute(query)
            res_data = result.scalars().all()
        return res_data


    @staticmethod
    async def manage_api_testcase(case_project_key:str, case_branch_key:str, case_folder_key:Optional[str], case_key:str,
                                  case_name:str, case_content:str, case_struct_data:str, case_ref_data: list,
                                  api_project_key:str, api_branch_key:str, current_user_key: str,
                                  template_meta: Optional[Dict[str, Any]]):
        try:
            async with async_session() as session:
                template_key = template_meta.get("template_key") if template_meta else None
                template_version = template_meta.get("template_version") if template_meta else None
                template_version_key = template_meta.get("template_version_key") if template_meta else None
                api_testcase = StrApiTestCase(
                    case_key=case_key,
                    case_project_key=case_project_key,
                    case_folder_key=case_folder_key,
                    case_branch_key=case_branch_key,
                    case_name=case_name,
                    case_content=case_content,
                    case_struct_data=case_struct_data,
                    template_key=template_key,
                    template_version=template_version,
                    template_version_key=template_version_key,
                )
                await session.merge(api_testcase)
                await ApiTestCaserDao.rebuild_case_ref(session, case_project_key, case_branch_key,
                                                    case_key, case_name, case_ref_data, api_project_key, api_branch_key)
                await ApiCaseTemplateDao.rebuild_case_template_ref(
                    session=session,
                    case_project_key=case_project_key,
                    case_branch_key=case_branch_key,
                    case_folder_key=case_folder_key,
                    case_key=case_key,
                    case_name=case_name,
                    owner_user_key=current_user_key,
                    template_key=template_key,
                    template_version=template_version,
                    template_version_key=template_version_key,
                )
                await session.commit()
            return {"msg": "编辑成功"}
        except Exception as e:
            print(e)
            return {"msg": "编辑失败"}

    @staticmethod
    async def rebuild_case_ref(session: AsyncSession, case_project_key:str, case_branch_key:str,
                               case_key: str, case_name:str, case_ref_data: list, api_project_key:str, api_branch_key:str):
        await ApiTestCaserDao.delete_case_ref(session, case_project_key, case_branch_key, case_key)
        ref_list = []
        for item in case_ref_data:
            api_case_ref = StrApiCaseRef(
                case_project_key=case_project_key,
                case_branch_key=case_branch_key,
                case_key=case_key,
                case_name=case_name,
                operation_id=item.get("operation_id"),
                node_id=item.get("node_id"),
                sampler_name=item.get("sampler_name"),
                api_project_key=api_project_key,
                api_branch_key=api_branch_key
            )
            ref_list.append(api_case_ref)
        session.add_all(ref_list)



    @staticmethod
    async def del_api_testcase(project_key: str, branch_key: str, case_key: str):
        try:
            async with async_session() as session:
                u_sql = update(StrApiTestCase).where(
                    and_(
                        StrApiTestCase.case_project_key == project_key,
                        StrApiTestCase.case_branch_key == branch_key,
                        StrApiTestCase.case_key == case_key,
                    )
                ).values(
                    is_delete = 1
                )
                await session.execute(u_sql)
                await ApiTestCaserDao.delete_case_ref(session, project_key, branch_key, case_key)
                await ApiCaseTemplateDao.delete_case_template_ref(
                    session=session,
                    case_project_key=project_key,
                    case_branch_key=branch_key,
                    case_key=case_key,
                )
                await session.commit()
            return {"msg": "删除成功"}
        except Exception as e:
            print(e)
            return {"msg": "删除失败"}
