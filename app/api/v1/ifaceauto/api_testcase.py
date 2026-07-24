# -*- coding: utf-8 -*-
# @Time    : 2026/3/30 15:56
# @Author  : lwc
# @File    : api_testcase.py
# @Description :

import asyncio
import shlex

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from typing import List
from app.core.dependencies import get_current_user
from app.core.security import verify_token
from app.schemas.base import ApiResponse
from app.schemas.ifaceauto.api_testcase_schema import (
    AddApiCaseProjectRequest,
    ApiCaseProjectResponse,
    EditApiCaseProjectRequest,
    DelApiCaseProjectRequest,
    AddApiCaseBranchRequest,
    EditApiCaseBranchRequest,
    ApiCaseBranchResponse,
    TestCaseDataResponse,
    AddApiCaseFolderRequest,
    CopyApiCaseFolderRequest,
    EditApiCaseFolderRequest,
    DelApiCaseFolderRequest,
    ComponentsItem,
    ApiTestCaseRequest,
    DebugTestCaseRequest,
    DebugHistoryResponse,
    DebugResultResponse,
    TaskTestCaseRequest,
    DelTestCaseRequest,
    FoldersResponse
)
from app.services.ifaceauto.api_testcase_service import ApiTestCaseService
from app.utils.ssh_async_utils import SSHSession

router = APIRouter()

@router.post("/add_api_case_project",response_model=ApiResponse)
async def add_api_case_project(obj:AddApiCaseProjectRequest, current_user_key: str = Depends(get_current_user)):
    print(obj)
    res = await ApiTestCaseService.add_api_case_project(obj.case_project_name, obj.case_project_name, current_user_key)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_api_case_projects",response_model=ApiResponse[List[ApiCaseProjectResponse]])
async def get_api_case_projects(current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.get_api_case_projects()
    return ApiResponse(data=res) # type: ignore


@router.post("/edit_api_case_project",response_model=ApiResponse)
async def edit_api_case_project(obj:EditApiCaseProjectRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.edit_api_case_project(obj.case_project_key, obj.case_project_name, obj.case_project_desc)
    return ApiResponse(data=res) # type: ignore

@router.post("/del_api_case_project",response_model=ApiResponse)
async def del_api_case_project(obj:DelApiCaseProjectRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.del_api_case_project(obj.case_project_key)
    return ApiResponse(data=res) # type: ignore


@router.post("/add_api_case_branch",response_model=ApiResponse)
async def add_api_case_branch(obj:AddApiCaseBranchRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.add_api_case_branch(
        obj.case_project_key, obj.case_branch_name, obj.case_branch_source,
        obj.api_project_key, obj.api_branch_key, current_user_key
    )
    return ApiResponse(data=res) # type: ignore

@router.post("/edit_api_case_branch",response_model=ApiResponse)
async def edit_api_case_branch(obj:EditApiCaseBranchRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.edit_api_case_branch(obj.case_project_key, obj.case_branch_key, obj.is_default)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_api_case_branchs",response_model=ApiResponse[List[ApiCaseBranchResponse]])
async def get_api_case_branchs(case_project_key:str=None, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.get_api_case_branchs(case_project_key)
    return ApiResponse(data=res) # type: ignore


@router.get("/get_api_testcases",response_model=ApiResponse[TestCaseDataResponse])
async def get_api_testcases(case_project_key:str=None, case_branch_key:str=None, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.get_testcases(case_project_key, case_branch_key)
    return ApiResponse(data=res) # type: ignore


@router.post("/add_api_case_folder",response_model=ApiResponse)
async def add_api_case_folder(obj:AddApiCaseFolderRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.add_api_case_folder(obj.case_project_key, obj.case_branch_key, obj.case_folder_key, obj.case_folder_name)
    return ApiResponse(data=res) # type: ignore

@router.post("/copy_api_case_folder",response_model=ApiResponse)
async def copy_api_case_folder(obj:CopyApiCaseFolderRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.copy_api_case_folder(
        obj.case_project_key, obj.case_branch_key, obj.case_folder_key,
        obj.case_folder_name, obj.case_folder_order, current_user_key
    )
    return ApiResponse(data=res) # type: ignore


@router.post("/edit_api_case_folder",response_model=ApiResponse)
async def edit_api_case_folder(obj:EditApiCaseFolderRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.edit_api_case_folder(obj.case_folder_key, obj.case_folder_name)
    return ApiResponse(data=res) # type: ignore

@router.post("/del_api_case_folder",response_model=ApiResponse)
async def del_api_case_folder(obj:DelApiCaseFolderRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.del_api_case_folder(obj.case_folder_key)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_api_case_folder",response_model=ApiResponse[List[FoldersResponse]])
async def get_api_case_folder(case_project_key:str=None, case_branch_key:str=None, current_user_key: str = Depends(get_current_user)):

    res = await ApiTestCaseService.get_api_case_folder(case_project_key, case_branch_key)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_api_components",response_model=ApiResponse[List[ComponentsItem]])
async def get_api_components(current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.get_api_components()
    return ApiResponse(data=res) # type: ignore


@router.post("/manage_api_testcase",response_model=ApiResponse)
async def manage_api_testcase(obj:ApiTestCaseRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.manage_api_testcase(obj.case_project_key, obj.case_branch_key, obj.case_folder_key,
                                                       obj.case_key, obj.case_name, obj.case_content, obj.case_struct_data,
                                                       obj.api_project_key, obj.api_branch_key, current_user_key,
                                                       obj.template_meta.model_dump() if obj.template_meta else None)
    return ApiResponse(data=res) # type: ignore


@router.post("/debug_api_testcase",response_model=ApiResponse)
async def debug_api_testcase(obj:DebugTestCaseRequest, current_user_key: str = Depends(get_current_user)):
    print(obj)
    res = await ApiTestCaseService.debug_api_testcase(
        obj.agent_key,
        obj.case_key,
        obj.case_name,
        obj.case_content,
        current_user_key,
        obj.api_project_key,
        obj.api_branch_key
    )
    return ApiResponse(data=res) # type: ignore


@router.get("/get_latest_debug_result", response_model=ApiResponse[DebugResultResponse | None])
async def get_latest_debug_result(case_key: str, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.get_latest_debug_result(case_key, current_user_key)
    return ApiResponse(data=res) # type: ignore


@router.get("/get_api_case_debug_history", response_model=ApiResponse[DebugHistoryResponse])
async def get_api_case_debug_history(case_key: str, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.get_debug_history(case_key, current_user_key)
    return ApiResponse(data=res) # type: ignore


@router.post("/send_case_task",response_model=ApiResponse)
async def send_case_task(obj:TaskTestCaseRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.send_case_task(
        obj.agent_key,
        obj.task_name,
        obj.case_keys,
        obj.twins_flame,
        current_user_key,
        obj.case_project_key,
        obj.case_branch_key,
        obj.api_project_key,
        obj.api_branch_key,
    )
    return ApiResponse(data=res) # type: ignore


@router.post("/del_api_testcase",response_model=ApiResponse)
async def del_api_testcase(obj:DelTestCaseRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiTestCaseService.del_api_testcase(obj.case_project_key, obj.case_branch_key, obj.case_key)
    return ApiResponse(data=res) # type: ignore


@router.websocket("/ws_debug_log")
async def ws_debug_log(ws: WebSocket):
    await ws.accept()
    ssh_session = None
    try:
        token = ws.query_params.get("token")
        suite_key = ws.query_params.get("suite_key")
        plan_key = ws.query_params.get("plan_key")

        if not token:
            await ws.send_json({"type": "error", "content": "缺少登录令牌"})
            return
        verify_token(token)

        if not suite_key or not plan_key:
            await ws.send_json({"type": "error", "content": "缺少suite_key或plan_key"})
            return

        context = await ApiTestCaseService.get_debug_log_context(suite_key, plan_key)
        log_file = context["log_file"]
        quoted_log_file = shlex.quote(log_file)

        await ws.send_json({"type": "init", "content": "开始连接执行节点..."})

        ssh_session = SSHSession(
            context["ssh_host"],
            int(context.get("ssh_port") or 22),
            context["ssh_username"],
            context["ssh_password"],
        )

        check_result = await ssh_session.run_cmd(
            f"test -f {quoted_log_file} && printf '__EXISTS__' || printf '__MISSING__'"
        )
        if not check_result.get("status"):
            await ws.send_json({"type": "error", "content": "连接执行节点失败"})
            return
        if "__MISSING__" in str(check_result.get("stdout", "")):
            await ws.send_json({"type": "status", "content": "日志文件尚未生成，正在等待新日志..."})

        await ssh_session.connect(rows=24, cols=120)
        await ssh_session.write(f"tail -n 200 -F --retry {quoted_log_file} 2>&1\n")
        await asyncio.gather(
            _stream_debug_log_to_ws(ssh_session, ws),
            _wait_for_ws_disconnect(ws),
            return_exceptions=True
        )
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await ws.send_json({"type": "error", "content": str(e)})
        except Exception:
            pass
    finally:
        if ssh_session is not None:
            try:
                await ssh_session.close()
            except Exception:
                pass
        try:
            await ws.close()
        except Exception:
            pass


async def _stream_debug_log_to_ws(ssh_session: SSHSession, ws: WebSocket):
    while True:
        data = await ssh_session.read(4096)
        if data:
            await ws.send_json({"type": "log", "content": data})
        else:
            await asyncio.sleep(0.05)


async def _wait_for_ws_disconnect(ws: WebSocket):
    while True:
        await ws.receive_text()
