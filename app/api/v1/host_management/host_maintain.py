from fastapi import APIRouter, BackgroundTasks, Depends, Query

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.host_management.host_maintain import (
    EditTemplateRequest, ExecuteRequest, TaskDetail, TaskKey, TaskList,
    TemplateDetail, TemplateKey, TemplateList, TemplateRequest,
)
from app.services.host_management.host_maintain_service import HostMaintainService
from app.utils.str_operation_decorator import log_operation

router = APIRouter()


async def maintain_user(current_user_key: str = Depends(get_current_user)) -> str:
    await HostMaintainService.require_menu(current_user_key)
    return current_user_key


@router.get("/get_template", response_model=ApiResponse[TemplateList])
async def get_template(
    is_public: int = Query(0, ge=0, le=1),
    fuzzy_search: str = Query("", max_length=128),
    current_page: int = Query(1, ge=1),
    current_count: int = Query(10, ge=1, le=100),
    current_user_key: str = Depends(maintain_user),
):
    data = await HostMaintainService.get_templates(
        current_user_key, is_public, fuzzy_search, current_page, current_count
    )
    return ApiResponse(data=data)


@router.get("/get_template_detail", response_model=ApiResponse[TemplateDetail])
async def get_template_detail(
    template_key: str = Query(..., min_length=1, max_length=100),
    current_user_key: str = Depends(maintain_user),
):
    data = await HostMaintainService.get_template_detail(current_user_key, template_key)
    return ApiResponse(data=data)


@router.post("/add_template", response_model=ApiResponse[TemplateKey])
@log_operation(module="主机维护", operation="新增", content="新增脚本模板")
async def add_template(obj: TemplateRequest, current_user_key: str = Depends(maintain_user)):
    data = await HostMaintainService.save_template(current_user_key, obj)
    return ApiResponse(data=data)


@router.post("/edit_template", response_model=ApiResponse[TemplateKey])
@log_operation(module="主机维护", operation="编辑", content="编辑脚本模板")
async def edit_template(obj: EditTemplateRequest, current_user_key: str = Depends(maintain_user)):
    data = await HostMaintainService.save_template(current_user_key, obj)
    return ApiResponse(data=data)


@router.post("/del_template", response_model=ApiResponse)
@log_operation(module="主机维护", operation="删除", content="删除脚本模板")
async def del_template(obj: TemplateKey, current_user_key: str = Depends(maintain_user)):
    await HostMaintainService.delete_template(current_user_key, obj.template_key)
    return ApiResponse.success()


@router.post("/execute", response_model=ApiResponse[TaskKey])
@log_operation(module="主机维护", operation="执行", content="提交主机维护任务")
async def execute(obj: ExecuteRequest, background_tasks: BackgroundTasks,
                  current_user_key: str = Depends(maintain_user)):
    data = await HostMaintainService.submit_task(current_user_key, obj, background_tasks)
    return ApiResponse(data=data)


@router.get("/get_task", response_model=ApiResponse[TaskList])
async def get_task(
    current_page: int = Query(1, ge=1),
    current_count: int = Query(10, ge=1, le=100),
    current_user_key: str = Depends(maintain_user),
):
    data = await HostMaintainService.get_tasks(current_user_key, current_page, current_count)
    return ApiResponse(data=data)


@router.get("/get_task_detail", response_model=ApiResponse[TaskDetail])
async def get_task_detail(
    task_key: str = Query(..., min_length=1, max_length=100),
    detail_key: str = Query("", max_length=100),
    progress_only: bool = False,
    current_user_key: str = Depends(maintain_user),
):
    data = await HostMaintainService.get_task_detail(current_user_key, task_key, detail_key, progress_only)
    return ApiResponse(data=data)
