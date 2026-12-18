"""需求任务中心接口，沿用 /task_center 路由前缀。"""
from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.test_resource import task_center_schema as schema
from app.services.test_resource.task_center_services import TaskCenterService
from app.utils.str_operation_decorator import log_operation

router = APIRouter()


async def task_center_user(current_user_key: str = Depends(get_current_user)) -> str:
    await TaskCenterService.require_menu(current_user_key)
    return current_user_key


@router.get("/get_options", response_model=ApiResponse[schema.TaskOptions], summary="查询测试人员和可选消息通道")
async def get_options(current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.get_options()
    return ApiResponse(data=data)


@router.get("/get_products", response_model=ApiResponse[schema.ProductPage], summary="查询产品")
async def get_products(params: schema.PageQuery = Query(), current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.get_products(params)
    return ApiResponse(data=data)


@router.post("/add_product", response_model=ApiResponse[schema.ProductKey], summary="新增产品")
@log_operation(module="需求任务中心", operation="新增", content="新增产品")
async def add_product(obj: schema.ProductInput, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.save_product(obj)
    return ApiResponse(data=data)


@router.post("/edit_product", response_model=ApiResponse[schema.ProductKey], summary="编辑产品")
@log_operation(module="需求任务中心", operation="编辑", content="编辑产品")
async def edit_product(obj: schema.ProductItem, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.save_product(obj)
    return ApiResponse(data=data)


@router.post("/del_product", response_model=ApiResponse, summary="删除产品")
@log_operation(module="需求任务中心", operation="删除", content="删除产品")
async def del_product(obj: schema.ProductKey, current_user_key: str = Depends(task_center_user)):
    await TaskCenterService.delete_product(obj.product_key)
    return ApiResponse.success()


@router.get("/get_kanban_temp", response_model=ApiResponse[schema.BoardPage], summary="查询看板模板和阶段配置")
async def get_kanban_temp(params: schema.PageQuery = Query(), current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.get_templates(params)
    return ApiResponse(data=data)


@router.post("/add_kanban_temp", response_model=ApiResponse[schema.BoardKey], summary="新增看板模板")
@log_operation(module="需求任务中心", operation="新增", content="新增看板模板")
async def add_kanban_temp(obj: schema.BoardInput, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.add_template(obj)
    return ApiResponse(data=data)


@router.post("/edit_kanban_temp", response_model=ApiResponse[schema.BoardKey], summary="编辑看板模板")
@log_operation(module="需求任务中心", operation="编辑", content="编辑看板模板")
async def edit_kanban_temp(obj: schema.EditBoard, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.edit_template(obj)
    return ApiResponse(data=data)


@router.post("/del_kanban_temp", response_model=ApiResponse, summary="删除看板模板")
@log_operation(module="需求任务中心", operation="删除", content="删除看板模板")
async def del_kanban_temp(obj: schema.BoardKey, current_user_key: str = Depends(task_center_user)):
    await TaskCenterService.delete_template(obj.board_key)
    return ApiResponse.success()


@router.get("/get_versions", response_model=ApiResponse[schema.VersionPage], summary="按产品查询版本及任务进度")
async def get_versions(params: schema.VersionQuery = Query(), current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.get_versions(params)
    return ApiResponse(data=data)


@router.post("/add_version", response_model=ApiResponse[schema.CreatedVersion], summary="选择看板模板并新建版本")
@log_operation(module="需求任务中心", operation="新增", content="选择看板模板并新建版本")
async def add_version(obj: schema.AddVersion, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.add_version(current_user_key, obj)
    return ApiResponse(data=data)


@router.post("/edit_version", response_model=ApiResponse[schema.VersionKey], summary="修改版本信息及下发配置")
@log_operation(module="需求任务中心", operation="编辑", content="修改版本信息及下发配置")
async def edit_version(obj: schema.EditVersion, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.edit_version(current_user_key, obj)
    return ApiResponse(data=data)


@router.post("/del_version", response_model=ApiResponse, summary="删除版本及所属任务")
@log_operation(module="需求任务中心", operation="删除", content="删除版本及所属任务")
async def del_version(obj: schema.VersionKey, current_user_key: str = Depends(task_center_user)):
    await TaskCenterService.delete_version(current_user_key, obj.version_key)
    return ApiResponse.success()


@router.get("/get_version_board", response_model=ApiResponse[schema.BoardItem], summary="读取版本的只读看板快照")
async def get_version_board(params: schema.VersionKey = Query(), current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.get_version_board(params.version_key)
    return ApiResponse(data=data)


@router.post("/dispatch_tasks", response_model=ApiResponse, summary="手动发送版本任务下发通知")
@log_operation(module="需求任务中心", operation="发送", content="下发版本任务通知")
async def dispatch_tasks(obj: schema.DispatchTasks, current_user_key: str = Depends(task_center_user)):
    await TaskCenterService.dispatch_tasks(current_user_key, obj)
    return ApiResponse.success()


@router.post("/notify_acceptance", response_model=ApiResponse, summary="手动发送待验收需求清单")
@log_operation(module="需求任务中心", operation="发送", content="发送验收通知")
async def notify_acceptance(obj: schema.AcceptanceNotice, current_user_key: str = Depends(task_center_user)):
    await TaskCenterService.dispatch_tasks(current_user_key, obj)
    return ApiResponse.success()


@router.get("/get_tasks", response_model=ApiResponse[schema.TaskPage], summary="分页查询版本任务")
async def get_tasks(params: schema.TaskQuery = Query(), current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.get_tasks(params)
    return ApiResponse(data=data)


@router.post("/update_task_flow", response_model=ApiResponse[schema.FlowResult], summary="故事墙任务估时、流转与验收")
@log_operation(module="需求任务中心", operation="修改", content="更新故事墙任务进度")
async def update_task_flow(obj: schema.TaskFlow, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.update_task_flow(current_user_key, obj)
    return ApiResponse(data=data)


@router.post("/add_task", response_model=ApiResponse[schema.TaskKey], summary="追加单条任务")
@log_operation(module="需求任务中心", operation="新增", content="追加单条任务")
async def add_task(obj: schema.AddTask, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.save_task(current_user_key, obj)
    return ApiResponse(data=data)


@router.post("/add_tasks", response_model=ApiResponse[schema.CreatedTasks], summary="批量追加版本任务")
@log_operation(module="需求任务中心", operation="新增", content="批量新增测试任务")
async def add_tasks(obj: schema.AddTasks, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.save_task(current_user_key, obj)
    return ApiResponse(data=data)


@router.post("/edit_task", response_model=ApiResponse[schema.TaskKey], summary="编辑待测试任务")
@log_operation(module="需求任务中心", operation="编辑", content="编辑待测试任务")
async def edit_task(obj: schema.EditTask, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.save_task(current_user_key, obj)
    return ApiResponse(data=data)


@router.post("/del_task", response_model=ApiResponse, summary="删除单条任务")
@log_operation(module="需求任务中心", operation="删除", content="删除单条任务")
async def del_task(obj: schema.TaskKey, current_user_key: str = Depends(task_center_user)):
    await TaskCenterService.delete_task(current_user_key, obj)
    return ApiResponse.success()


@router.get("/get_story_detail", response_model=ApiResponse[schema.StoryDetailResponse], summary="查看关联禅道需求")
async def get_story_detail(story_id: str, fields: str = None, current_user_key: str = Depends(task_center_user)):
    data = await TaskCenterService.get_story_detail(story_id, current_user_key, fields)
    return ApiResponse(data=data)
