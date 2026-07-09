# -*- coding: utf-8 -*-
# @Time    : 2026/7/5 21:30
# @Author  : Codex
# @File    : remote_file.py
# @Description : 远程文件管理 schema

from typing import List
from pydantic import BaseModel


class RemoteFileItem(BaseModel):
    name: str
    path: str
    type: str
    size: int
    mtime: str
    has_children: bool = False


class RemoteFileListResponse(BaseModel):
    path: str
    items: List[RemoteFileItem]


class RemoteFileUploadResponse(BaseModel):
    target_path: str
    file_name: str
    uploaded: bool
    extracted: bool = False
