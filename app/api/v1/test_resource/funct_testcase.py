# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 13:16
# @Author  : lwc
# @File    : funct_testcase.py
# @Description :

from datetime import datetime

from fastapi import APIRouter, Depends
from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.test_resource.funct_testcase_schema import (AddFunctCaseProjectRequest, AddFunctCaseBranchRequest, AddFunctCaseBranchResponse, FunctCaseProjectResponse, EditFunctCaseProjectRequest,
                                                             DelFunctCaseProjectRequest, FunctCaseBranchResponse, AddFunctCaseFolderRequest, FunctCaseFoldersResponse,
                                                             FunctCaseResponse, ZentaoProductsResponse,ZentaoStoriesResponse,AddFunctCaseRequest,DelFunctCaseRequest,
                                                             ChangeCaseValidityRequest,
                                                             EditFunctCaseRequest, SyncExecutionStatusRequest, FunctCaseSyncLogResponse,
                                                             PreviewCleanupDeprecatedZentaoCasesRequest, ExecuteCleanupDeprecatedZentaoCasesRequest)
from typing import List
from app.services.test_resource.funct_testcase_services import FunctCaseService
from app.services.test_resource.funct_case_set_services import FunctCaseSetService
from app.utils.str_operation_decorator import log_operation

router = APIRouter()

@router.post("/add_funct_case_project",response_model=ApiResponse)
async def add_funct_case_project(obj:AddFunctCaseProjectRequest, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.add_funct_case_project(
        obj.funct_project_name, obj.funct_project_desc, obj.is_default,
        obj.zentao_product_id, obj.zentao_product_name,
    )
    return ApiResponse(data=res) # type: ignore

@router.get("/get_funct_case_projects",response_model=ApiResponse[FunctCaseProjectResponse])
async def get_funct_case_projects(current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.get_funct_case_project()
    return ApiResponse(data=res) # type: ignore

@router.post("/edit_funct_case_projects",response_model=ApiResponse)
async def edit_funct_case_projects(obj:EditFunctCaseProjectRequest, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.edit_funct_case_project(
        obj.funct_project_key, obj.funct_project_name, obj.funct_project_desc, obj.is_default,
        obj.zentao_product_id, obj.zentao_product_name,
    )
    return ApiResponse(data=res) # type: ignore

@router.post("/del_funct_case_projects",response_model=ApiResponse)
async def del_funct_case_projects(obj:DelFunctCaseProjectRequest, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.del_funct_case_project(obj.funct_project_key)
    return ApiResponse(data=res) # type: ignore

@router.post("/add_funct_case_branch", response_model=ApiResponse[AddFunctCaseBranchResponse])
@log_operation(module="功能用例", operation="新增", content="手动创建 master 分支")
async def add_funct_case_branch(
    obj: AddFunctCaseBranchRequest,
    current_user_key: str = Depends(get_current_user),
):
    res = await FunctCaseService.add_funct_case_branch(obj.funct_project_key)
    if res.get("error_code"):
        return ApiResponse.fail(message=res["message"])
    message = "master 分支创建成功" if res["created"] else "master 分支已存在"
    return ApiResponse.success(data=res, message=message)


@router.get("/get_funct_case_branchs",response_model=ApiResponse[FunctCaseBranchResponse])
async def get_funct_case_branchs(funct_project_key:str=None, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.get_funct_case_branch(funct_project_key)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_funct_case_folders",response_model=ApiResponse[FunctCaseFoldersResponse])
async def get_funct_case_folders(funct_project_key:str=None,funct_branch_key:str=None, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.get_funct_case_folders(funct_project_key, funct_branch_key)
    return ApiResponse(data=res) # type: ignore

@router.post("/add_funct_case_folders",response_model=ApiResponse)
async def add_funct_case_folders(obj:AddFunctCaseFolderRequest, current_user_key: str = Depends(get_current_user)):
    print(obj)
    res = await FunctCaseService.add_funct_case_folder(obj.funct_project_key, obj.funct_branch_key, obj.funct_folder_key, obj.funct_folder_parent_key, obj.funct_folder_name)
    return ApiResponse(data=res) # type: ignore

@router.post("/edit_funct_case_folders",response_model=ApiResponse)
async def edit_funct_case_folders(obj:AddFunctCaseFolderRequest, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.edit_funct_case_folder(obj.funct_project_key, obj.funct_branch_key, obj.funct_folder_key, obj.funct_folder_parent_key, obj.funct_folder_name)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_funct_cases",response_model=ApiResponse[FunctCaseResponse])
async def get_funct_cases(
    funct_project_key:str=None,
    funct_branch_key:str=None,
    funct_folder_key:str=None,
    current_page: int=0,
    current_count: int=0,
    funct_case_name: str = None,
    quick_keyword: str = None,
    funct_case_status: str = None,
    funct_case_priority: int = None,
    creator: str = None,
    created_at_start: datetime = None,
    created_at_end: datetime = None,
    include_descendants: bool = False,
    zentao_sync_status: str = None,
    zentao_execution_status: str = None,
    current_user_key: str = Depends(get_current_user)
):
    res = await FunctCaseService.get_funct_cases(
        funct_project_key, funct_branch_key, funct_folder_key, current_page, current_count,
        funct_case_name=funct_case_name, quick_keyword=quick_keyword, funct_case_status=funct_case_status,
        funct_case_priority=funct_case_priority, creator=creator,
        created_at_start=created_at_start, created_at_end=created_at_end,
        include_descendants=include_descendants, zentao_sync_status=zentao_sync_status,
        zentao_execution_status=zentao_execution_status,
    )
    return ApiResponse(data=res) # type: ignore

@router.post("/add_funct_cases",response_model=ApiResponse)
async def add_funct_cases(obj:AddFunctCaseRequest, current_user_key: str = Depends(get_current_user)):
    if obj.funct_cases_list is not None:
        funct_cases_list = obj.funct_cases_list
    else:
        funct_cases_list = []
        for item in obj.funct_cases or []:
            case_dict = item.dict()
            case_dict["case_set_key"] = obj.case_set_key
            funct_cases_list.append(case_dict)
    res = await FunctCaseService.add_funct_case(funct_cases_list, current_user_key)
    return ApiResponse(data=res) # type: ignore

@router.post("/change_case_validity", response_model=ApiResponse)
@log_operation(module="功能用例", operation="编辑", content="变更用例有效性")
async def change_case_validity(obj: ChangeCaseValidityRequest, current_user_key: str = Depends(get_current_user)):
    result = await FunctCaseService.change_case_validity(obj, current_user_key)
    if not result["changed_count"]:
        return ApiResponse.fail(message=result["failures"][0]["reason"], data=result)
    return ApiResponse.success(data=result)


@router.post("/del_funct_case",response_model=ApiResponse)
async def del_funct_case(obj:DelFunctCaseRequest, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.del_funct_case(obj.funct_project_key, obj.funct_branch_key, obj.funct_folder_key, obj.funct_case_key, obj.zentao_case_key, current_user_key)
    return ApiResponse(data=res) # type: ignore

@router.post("/edit_funct_case",response_model=ApiResponse)
async def edit_funct_case(obj:EditFunctCaseRequest, current_user_key: str = Depends(get_current_user)):
    if obj.funct_case is not None:
        funct_case = obj.funct_case
    else:
        funct_case = obj.dict(exclude_none=True)
    res = await FunctCaseService.edit_funct_case(funct_case, current_user_key)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_case_set_detail", response_model=ApiResponse)
async def get_case_set_detail(case_set_key: str, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseSetService.get_case_set_detail(case_set_key)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_requirement_case_history", response_model=ApiResponse)
async def get_requirement_case_history(story_id: str, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseSetService.get_requirement_history(story_id)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_zentao_products",response_model=ApiResponse[ZentaoProductsResponse])
async def get_zentao_products(current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.get_zentao_products(current_user_key)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_zentao_stories",response_model=ApiResponse[ZentaoStoriesResponse])
async def get_zentao_stories(funct_project_key: str, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.get_zentao_stories(current_user_key, funct_project_key)
    return ApiResponse(data=res) # type: ignore

@router.post("/sync_zentao_execution_status", response_model=ApiResponse)
async def sync_zentao_execution_status(obj: SyncExecutionStatusRequest, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.sync_zentao_execution_status(
        obj.funct_project_key,
        obj.funct_branch_key,
        current_user_key,
    )
    return ApiResponse(data=res) # type: ignore

@router.post("/preview_cleanup_deprecated_zentao_cases", response_model=ApiResponse)
async def preview_cleanup_deprecated_zentao_cases(
    obj: PreviewCleanupDeprecatedZentaoCasesRequest,
    current_user_key: str = Depends(get_current_user),
):
    res = await FunctCaseService.preview_cleanup_deprecated_zentao_cases(
        obj.funct_project_key, obj.funct_branch_key, current_user_key
    )
    return ApiResponse(data=res) # type: ignore

@router.get("/get_cleanup_batch_items", response_model=ApiResponse)
async def get_cleanup_batch_items(
    cleanup_batch_key: str,
    current_page: int = 1,
    current_count: int = 100,
    current_user_key: str = Depends(get_current_user),
):
    res = await FunctCaseService.get_cleanup_batch_items(
        cleanup_batch_key, current_user_key, current_page, current_count
    )
    return ApiResponse(data=res) # type: ignore

@router.post("/execute_cleanup_deprecated_zentao_cases", response_model=ApiResponse)
async def execute_cleanup_deprecated_zentao_cases(
    obj: ExecuteCleanupDeprecatedZentaoCasesRequest,
    current_user_key: str = Depends(get_current_user),
):
    res = await FunctCaseService.execute_cleanup_deprecated_zentao_cases(
        obj.cleanup_batch_key, current_user_key
    )
    return ApiResponse(data=res) # type: ignore

@router.get("/get_sync_logs", response_model=ApiResponse[FunctCaseSyncLogResponse])
async def get_sync_logs(funct_project_key: str, funct_branch_key: str, current_user_key: str = Depends(get_current_user)):
    res = await FunctCaseService.get_sync_logs(funct_project_key, funct_branch_key)
    return ApiResponse(data=res) # type: ignore
