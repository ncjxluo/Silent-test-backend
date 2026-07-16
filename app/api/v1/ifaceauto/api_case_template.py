# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : api_case_template.py
# @Description : 接口用例模板接口

from typing import List, Optional

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.ifaceauto.api_case_template_schema import (
    CaseTemplateCaseRefResponse,
    CaseTemplateDetailResponse,
    CaseTemplateListResponse,
    CaseTemplateVersionResponse,
    DeleteCaseTemplateRequest,
    DeleteCaseTemplateResponse,
    SaveCaseTemplateRequest,
    SaveCaseTemplateResponse,
)
from app.services.ifaceauto.api_case_template_service import ApiCaseTemplateService

router = APIRouter()


@router.post("/save_case_template", response_model=ApiResponse[SaveCaseTemplateResponse])
async def save_case_template(obj: SaveCaseTemplateRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiCaseTemplateService.save_case_template(
        current_user_key=current_user_key,
        template_key=obj.template_key,
        template_name=obj.template_name,
        scene_type=obj.scene_type,
        template_desc=obj.template_desc,
        source_case_key=obj.source_case_key,
        source_case_name=obj.source_case_name,
        template_tree=obj.template_tree,
        slots=[item.model_dump() for item in obj.slots],
        parent_version_key=obj.parent_version_key,
        upgrade_summary=obj.upgrade_summary,
    )
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_case_templates", response_model=ApiResponse[List[CaseTemplateListResponse]])
async def get_case_templates(
    scene_type: Optional[str] = None,
    current_user_key: str = Depends(get_current_user),
):
    res = await ApiCaseTemplateService.get_case_templates(current_user_key, scene_type)
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_case_template_versions", response_model=ApiResponse[List[CaseTemplateVersionResponse]])
async def get_case_template_versions(template_key: str, current_user_key: str = Depends(get_current_user)):
    res = await ApiCaseTemplateService.get_case_template_versions(current_user_key, template_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_case_template_detail", response_model=ApiResponse[CaseTemplateDetailResponse])
async def get_case_template_detail(
    template_key: str,
    version_key: Optional[str] = None,
    template_version: Optional[int] = None,
    current_user_key: str = Depends(get_current_user),
):
    res = await ApiCaseTemplateService.get_case_template_detail(
        current_user_key=current_user_key,
        template_key=template_key,
        version_key=version_key,
        template_version=template_version,
    )
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_case_template_case_refs", response_model=ApiResponse[List[CaseTemplateCaseRefResponse]])
async def get_case_template_case_refs(template_key: str, current_user_key: str = Depends(get_current_user)):
    res = await ApiCaseTemplateService.get_case_template_case_refs(current_user_key, template_key)
    return ApiResponse(data=res)  # type: ignore


@router.post("/delete_case_template", response_model=ApiResponse[DeleteCaseTemplateResponse])
async def delete_case_template(obj: DeleteCaseTemplateRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiCaseTemplateService.delete_case_template(
        current_user_key=current_user_key,
        template_key=obj.template_key,
    )
    return ApiResponse(data=res)  # type: ignore
