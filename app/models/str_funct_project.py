# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:04
# @Author  : lwc
# @File    : str_funct_project.py
# @Description :
from sqlmodel import Field,SQLModel
from typing import Optional
from datetime import datetime
from sqlalchemy import SMALLINT, TEXT
import uuid

class StrFunctProject(SQLModel, table=True):

    __tablename__ = 'str_funct_project'

    id: Optional[int] = Field(default=None, primary_key=True)
    funct_project_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()), description="项目的uuid")
    funct_project_name: str = Field(max_length=50, description="项目名称")
    funct_project_desc: Optional[str] = Field(sa_type=TEXT, description="项目描述")
    zentao_product_id: Optional[str] = Field(max_length=100, default=None, index=True, description="绑定的禅道产品ID")
    zentao_product_name: Optional[str] = Field(max_length=200, default=None, description="绑定的禅道产品名称")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    is_default: int = Field(sa_type=SMALLINT, default=0, description="是否是默认, 1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
