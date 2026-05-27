# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:04
# @Author  : lwc
# @File    : str_funct_folder.py
# @Description :
from sqlmodel import Field,SQLModel
from typing import Optional
from datetime import datetime
from sqlalchemy import SMALLINT, TEXT
import uuid

class StrFunctFolder(SQLModel, table=True):

    __tablename__ = 'str_funct_folder'

    id: Optional[int] = Field(default=None, primary_key=True)
    funct_folder_key:str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()), description="组的uuid")
    funct_folder_parent_key: str = Field(max_length=100, index=True, default=0 ,description="组的父级uuid")
    funct_project_key: str = Field(max_length=100, index=True, description="项目的uuid")
    funct_branch_key: str = Field(max_length=100, index=True, description="分支的uuid")
    funct_folder_name: str = Field(max_length=50, description="组的名称")
    funct_folder_order: Optional[int] = Field(sa_type=SMALLINT,default=1, description="文档排序")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())