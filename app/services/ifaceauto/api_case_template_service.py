# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : api_case_template_service.py
# @Description : 接口用例模板服务层

from typing import Optional

from app.dao.ifaceauto.api_case_template_dao import ApiCaseTemplateDao


class ApiCaseTemplateService:

    @staticmethod
    async def save_case_template(
        current_user_key: str,
        template_key: Optional[str],
        template_name: str,
        scene_type: str,
        template_desc: Optional[str],
        source_case_key: Optional[str],
        source_case_name: Optional[str],
        template_tree: list,
        slots: list,
        parent_version_key: Optional[str],
        upgrade_summary: Optional[dict],
    ):
        data = await ApiCaseTemplateDao.save_case_template(
            current_user_key=current_user_key,
            template_key=template_key,
            template_name=template_name,
            scene_type=scene_type,
            template_desc=template_desc,
            source_case_key=source_case_key,
            source_case_name=source_case_name,
            template_tree=template_tree,
            slots=slots,
            parent_version_key=parent_version_key,
            upgrade_summary=upgrade_summary,
        )
        return data

    @staticmethod
    async def get_case_templates(current_user_key: str, scene_type: Optional[str]):
        data = await ApiCaseTemplateDao.get_case_templates(current_user_key, scene_type)
        return data

    @staticmethod
    async def get_case_template_versions(current_user_key: str, template_key: str):
        data = await ApiCaseTemplateDao.get_case_template_versions(current_user_key, template_key)
        return data

    @staticmethod
    async def get_case_template_detail(
        current_user_key: str,
        template_key: str,
        version_key: Optional[str],
        template_version: Optional[int],
    ):
        data = await ApiCaseTemplateDao.get_case_template_detail(
            current_user_key=current_user_key,
            template_key=template_key,
            version_key=version_key,
            template_version=template_version,
        )
        return data

    @staticmethod
    async def get_case_template_case_refs(current_user_key: str, template_key: str):
        data = await ApiCaseTemplateDao.get_case_template_case_refs(current_user_key, template_key)
        return data

    @staticmethod
    async def delete_case_template(current_user_key: str, template_key: str):
        data = await ApiCaseTemplateDao.delete_case_template(current_user_key, template_key)
        return data
