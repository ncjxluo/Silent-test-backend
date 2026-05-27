# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:04
# @Author  : lwc
# @File    : str_funct_branch.py
# @Description :
from sqlmodel import Field,SQLModel
from typing import Optional
from datetime import datetime
from sqlalchemy import SMALLINT
import uuid


class StrFunctBranch(SQLModel, table=True):

    __tablename__ = 'str_funct_branch'

    id: Optional[int] = Field(default=None, primary_key=True)
    funct_branch_key:str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()), description="分支的uuid")
    funct_project_key: str = Field(max_length=100, index=True, description="项目的uuid")
    funct_branch_name: str = Field(max_length=50, description="文档的名称,也是标题")
    funct_branch_order: Optional[int] = Field(sa_type=SMALLINT,default=1, description="文档排序")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    is_default: int = Field(sa_type=SMALLINT, default=0, description="是否是默认, 1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())