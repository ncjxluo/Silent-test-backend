# -*- coding: utf-8 -*-
# @Time    : 2026/6/30
# @Author  : lwc
# @File    : zentao.py
# @Description : 禅道静态文件代理（图片接口，不鉴权）

from fastapi import APIRouter, Response
from app.services.test_resource.task_center_services import TaskCenterService

router = APIRouter()


@router.get("/static/{file_id}")
async def get_static(file_id: str, ext: str = "png"):
    """图片代理接口：用任意禅道账号取 token 拉取图片二进制流"""
    content = await TaskCenterService.get_static_file(file_id, ext)
    if content is None:
        return Response(status_code=404)
    media_type = "image/jpeg" if ext == "jpg" else f"image/{ext}"
    return Response(content=content, media_type=media_type)
