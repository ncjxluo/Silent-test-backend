# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:05
# @Author  : lwc
# @File    : str_funct_case.py
# @Description :
from sqlmodel import Field,SQLModel
from typing import Optional
from datetime import datetime
from sqlalchemy import SMALLINT, TEXT
import uuid

class StrFunctCase(SQLModel, table=True):

    __tablename__ = 'str_funct_case'
    # 文档代表接文档

    funct_case_key:str = Field(max_length=100, primary_key=True, default_factory=lambda: str(uuid.uuid4()), description="文档的uuid")
    funct_project_key: str = Field(max_length=100, index=True, description="项目的uuid")
    funct_folder_key: Optional[str]  = Field(max_length=100, index=True, default=None, description="组的uuid")
    funct_branch_key: str = Field(max_length=100, index=True, description="文档的分支")
    funct_case_name: str = Field(max_length=500, description="用例的名称,也是标题")
    funct_case_priority: int = Field(max_length=50, description="用例的优先级")
    funct_case_precondition: str = Field(max_length=500, description="用例的前置条件")
    funct_case_step: str = Field(sa_type=TEXT, description="用例的步骤")
    funct_case_status: str = Field(max_length=50, description="用例的状态(草稿|定稿)")
    funct_case_belong_to_product: str= Field(max_length=50, description="用例所属的产品")
    funct_case_belong_to_story: str = Field(max_length=50, description="用例关联的需求")
    funct_case_source_demand: str= Field(sa_type=TEXT, description="用例的来源(ai)")
    funct_case_source_ai: str= Field(sa_type=TEXT, description="用例的来源(ai)")
    funct_case_source_xmind: str = Field(max_length=500, description="用例的来源(思维导图)")
    funct_case_to_zentao_case: str = Field(max_length=500, description="对接禅道的用例id")
    user_key: str = Field(max_length=100, description="用户的uuid")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())