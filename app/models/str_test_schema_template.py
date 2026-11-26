# -*- coding: utf-8 -*-
# @Time    : 2026/11/26 19:32
# @Author  : lwc
# @File    : str_test_schema_template.py
# @Description :

from sqlmodel import SQLModel, Field
from sqlalchemy.dialects.mysql import LONGTEXT
from typing import Optional

class StrTestSchemaTemplate(SQLModel, table=True):

    __tablename__ = 'str_test_schema_template'

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(max_length=100, index=True, description="测试过程中,使用的用户")
    dbname: str = Field(max_length=100, description="数据库实例的名字")
    schemaname: str = Field(max_length=100, description="数据库schema的名字")
    dbtype: str = Field(max_length=100, description="数据库的类型")
    sql: str = Field(sa_type=LONGTEXT, description="执行的sql语句")
    expect: str = Field(max_length=200, description="执行之后的期望")
    sql_permission: Optional[str] = Field(default=None, max_length=2000, description="执行sql期望权限")
