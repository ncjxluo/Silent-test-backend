# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 13:17
# @Author  : lwc
# @File    : funct_testcase_schema.py
# @Description :

from pydantic import BaseModel
from typing import Optional,Dict,List,Union
from datetime import datetime
from app.schemas.base_res_model import BaseResponseModel

class AddFunctCaseProjectRequest(BaseModel):

    funct_project_name: str
    funct_project_desc: str
    is_default: int

class FunctCaseProjectItem(BaseModel):

    funct_project_key: str
    funct_project_name: str
    funct_project_desc: str
    is_default: int

class FunctCaseProjectResponse(BaseModel):

    funct_case_projects: List[FunctCaseProjectItem]

class DelFunctCaseProjectRequest(BaseModel):

    funct_project_key: str

class EditFunctCaseProjectRequest(BaseModel):

    funct_project_key: str
    funct_project_name: str
    funct_project_desc: str
    is_default: int


class FunctCaseBranchItem(BaseModel):

    funct_branch_key: str
    funct_branch_name: str
    is_default: int

class FunctCaseBranchResponse(BaseModel):

    funct_case_branchs: List[FunctCaseBranchItem]

class FunctCaseFoldersItem(BaseModel):

    funct_folder_key: str
    funct_folder_parent_key: str
    funct_folder_name: str
    children: List = []

class FunctCaseFoldersResponse(BaseModel):

    funct_case_folders: List[FunctCaseFoldersItem]

class AddFunctCaseFolderRequest(BaseModel):

    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: str
    funct_folder_parent_key: str
    funct_folder_name: str

class FunctCaseItem(BaseModel):

    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: str
    funct_case_key: str
    funct_case_name: str
    funct_case_priority: int
    funct_case_belong_to_story: str
    funct_case_precondition: str
    funct_case_step: str
    funct_case_status: str
    funct_case_belong_to_product: str
    funct_case_source_demand: str
    funct_case_source_ai: str
    funct_case_source_xmind: str
    funct_case_to_zentao_case: str
    user_key: str
    nickname: str

class FunctCaseResponse(BaseModel):

    total_count: int
    funct_cases: List[FunctCaseItem]

class ZentaoProductsResponse(BaseModel):
    products: List

class ZentaoStoriesResponse(BaseModel):
    requirements: List

class AddFunctCaseRequest(BaseModel):
    funct_cases_list: List[dict]

class DelFunctCaseRequest(BaseModel):
    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: str
    funct_case_key: str
    zentao_case_key: str

class EditFunctCaseRequest(BaseModel):
    funct_case : dict