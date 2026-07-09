# -*- coding: utf-8 -*-
# @Time    : 2026/7/5 21:30
# @Author  : Codex
# @File    : remote_file.py
# @Description : 远程文件管理接口

import os

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.host_management.remote_file import RemoteFileListResponse, RemoteFileUploadResponse
from app.services.host_management.remote_file_service import RemoteFileService

router = APIRouter()


def _cleanup_local_file(file_path: str):
    if os.path.exists(file_path):
        os.remove(file_path)


@router.get("/list", response_model=ApiResponse[RemoteFileListResponse])
async def get_remote_file_list(v_key: str, path: str = "/", current_user_key: str = Depends(get_current_user)):
    res = await RemoteFileService.list_dir(v_key, path)
    return ApiResponse(data=res) # type: ignore


@router.post("/upload", response_model=ApiResponse[RemoteFileUploadResponse])
async def upload_remote_file(
    v_key: str = Form(...),
    target_path: str = Form("/"),
    extract: bool = Form(False),
    file: UploadFile = File(...),
    current_user_key: str = Depends(get_current_user)
):
    res = await RemoteFileService.upload_file(v_key, target_path, file, extract)
    return ApiResponse(data=res) # type: ignore


@router.get("/download")
async def download_remote_file(v_key: str, path: str, current_user_key: str = Depends(get_current_user)):
    local_file_path, file_name = await RemoteFileService.download_file(v_key, path)
    return FileResponse(
        path=local_file_path,
        filename=file_name,
        media_type="application/octet-stream",
        background=BackgroundTask(_cleanup_local_file, local_file_path)
    )


@router.get("/download_dir")
async def download_remote_dir(v_key: str, path: str, current_user_key: str = Depends(get_current_user)):
    local_file_path, file_name = await RemoteFileService.download_dir(v_key, path)
    return FileResponse(
        path=local_file_path,
        filename=file_name,
        media_type="application/gzip",
        background=BackgroundTask(_cleanup_local_file, local_file_path)
    )
