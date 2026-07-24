# -*- coding: utf-8 -*-
# @Time    : 2026/3/30 15:56
# @Author  : lwc
# @File    : api_testcase_schema.py
# @Description :

from pydantic import BaseModel
from typing import Optional,Dict,List,Union
from pydantic import RootModel
from datetime import datetime
from app.schemas.base_res_model import BaseResponseModel
from app.schemas.ifaceauto.api_report_schema import ApiPlansResponse


class AddApiCaseProjectRequest(BaseModel):
    case_project_name: str
    case_project_desc: Optional[str]


class EditApiCaseProjectRequest(BaseModel):
    case_project_key: str
    case_project_name: str
    case_project_desc: Optional[str]

class DelApiCaseProjectRequest(BaseModel):
    case_project_key: str

class ApiCaseProjectResponse(BaseResponseModel):

    case_project_key: Optional[str]
    case_project_name: Optional[str]
    case_project_desc: Optional[str]
    user_key: Optional[str]
    created_at: Optional[datetime]

class AddApiCaseBranchRequest(BaseModel):

    case_project_key: str
    case_branch_name: str
    case_branch_source: str
    api_project_key: str
    api_branch_key: str

class EditApiCaseBranchRequest(BaseModel):

    case_project_key: str
    case_branch_key: str
    is_default: int

class DelApiBranchRequest(BaseModel):

    branch_key: str

class ApiCaseBranchResponse(BaseResponseModel):

    case_branch_key: Optional[str]
    case_branch_name: Optional[str]
    is_default: Optional[int]
    created_at: Optional[datetime]
    api_project_key: Optional[str]
    api_branch_key: Optional[str]
    api_project_name: Optional[str]
    api_branch_name: Optional[str]

class TestCaseItem(BaseModel):
    case_project_key: str
    case_branch_key: str
    case_folder_key: Optional[str] = None
    case_key: str
    case_name: str
    case_content: str
    case_struct_data: str
    type:Optional[str] = ''
    label:Optional[str] = ''

class TestCasesData(BaseModel):
    case_project_key: str
    case_branch_key: str
    case_folder_key: str
    case_folder_name: str
    case_folder_order: int
    type: Optional[str] = ''
    label: Optional[str] = ''
    children: Optional[List[TestCaseItem]] = None


class TestCaseDataResponse(BaseModel):
    testcases: List[Union[TestCaseItem, TestCasesData]]


class AddApiCaseFolderRequest(BaseModel):

    case_project_key: str
    case_branch_key: str
    case_folder_key: str
    case_folder_name: str

class CopyApiCaseFolderRequest(BaseModel):

    case_project_key: str
    case_branch_key: str
    case_folder_key: str
    case_folder_name: str
    case_folder_order: int


class EditApiCaseFolderRequest(BaseModel):

    case_folder_key: str
    case_folder_name: str


class DelApiCaseFolderRequest(BaseModel):
    case_folder_key: str

class FoldersResponse(BaseModel):

    case_folder_key:str
    case_folder_name: str


class ComponentsItem(BaseModel):

    component_key: str
    component_name: str
    component_type: str
    component_category: str
    component_xml_tag: str
    is_container: int
    parent_keys: List
    allow_child_categories: List
    props:List
    component_order: int
    component_desc: str

class CaseTemplateMetaRequest(BaseModel):
    template_key: str
    template_version: int
    template_version_key: str

class ApiTestCaseRequest(BaseModel):

    case_key:str
    case_project_key:str
    case_folder_key: Optional[str] = None
    case_branch_key: str
    case_name: str
    case_content: str
    case_struct_data: List
    template_meta: Optional[CaseTemplateMetaRequest] = None
    api_project_key: Optional[str] = None
    api_branch_key: Optional[str] = None


class DebugTestCaseRequest(BaseModel):

    agent_key: str
    case_key: str
    case_name: str
    case_content: str
    api_project_key: Optional[str] = None
    api_branch_key: Optional[str] = None


class DebugResultResponse(BaseModel):
    """承载某个用例最近一次调试结果的定位信息。"""

    suite_key: str
    plan_key: str
    case_key: str
    case_name: Optional[str] = None


class DebugHistoryResponse(BaseModel):
    """承载某个原始用例的全部调试历史摘要。"""

    case_key: str
    case_name: Optional[str] = None
    histories: List[ApiPlansResponse] = []


class TaskTestCaseRequest(BaseModel):

    task_name: str
    twins_flame: bool
    agent_key: str
    case_keys: List[str]
    case_project_key: str
    case_branch_key: str
    api_project_key: Optional[str] = None
    api_branch_key: Optional[str] = None

class DelTestCaseRequest(BaseModel):

    case_project_key: str
    case_branch_key: str
    case_key: str
