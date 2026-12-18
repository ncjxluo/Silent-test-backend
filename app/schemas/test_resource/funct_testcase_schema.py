# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 13:17
# @Author  : lwc
# @File    : funct_testcase_schema.py
# @Description : 功能用例模块入参/出参。项目、分支、目录保留原管理契约；用例部分按 Agent + MCP 重写。

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AddFunctCaseProjectRequest(BaseModel):
    funct_project_name: str
    funct_project_desc: str
    is_default: int
    zentao_product_id: str
    zentao_product_name: str


class FunctCaseProjectItem(BaseModel):
    funct_project_key: str
    funct_project_name: str
    funct_project_desc: str
    is_default: int
    zentao_product_id: Optional[str] = None
    zentao_product_name: Optional[str] = None


class FunctCaseProjectResponse(BaseModel):
    funct_case_projects: List[FunctCaseProjectItem]


class DelFunctCaseProjectRequest(BaseModel):
    funct_project_key: str


class EditFunctCaseProjectRequest(BaseModel):
    funct_project_key: str
    funct_project_name: str
    funct_project_desc: str
    is_default: int
    zentao_product_id: str
    zentao_product_name: str


class AddFunctCaseBranchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    funct_project_key: str = Field(min_length=1, max_length=100)


class FunctCaseBranchItem(BaseModel):
    funct_branch_key: str
    funct_branch_name: str
    is_default: int


class FunctCaseBranchResponse(BaseModel):
    funct_case_branchs: List[FunctCaseBranchItem]


class AddFunctCaseBranchResponse(BaseModel):
    created: bool
    branch: FunctCaseBranchItem


class FunctCaseFoldersItem(BaseModel):
    funct_folder_key: str
    funct_folder_parent_key: str
    funct_folder_name: str
    case_count: int = Field(default=0, ge=0, description="本模块及所有下级模块的用例总数，含废弃")
    children: List["FunctCaseFoldersItem"] = Field(default_factory=list)


class FunctCaseFoldersResponse(BaseModel):
    funct_case_folders: List[FunctCaseFoldersItem]


class AddFunctCaseFolderRequest(BaseModel):
    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: str
    funct_folder_parent_key: str
    funct_folder_name: str


class ZentaoProductsResponse(BaseModel):
    products: List[Dict[str, Any]]


class ZentaoStoriesResponse(BaseModel):
    requirements: Any


class FunctCaseStep(BaseModel):
    """标准功能用例步骤，保持禅道 case steps 的 desc/expect 结构。"""

    step_no: Optional[int] = None
    desc: str
    expect: str
    remark: Optional[str] = ""


class RequirementAssetItem(BaseModel):
    requirement_asset_key: str
    source_type: str
    source_id: str
    source_url: Optional[str] = ""
    product_id: Optional[str] = ""
    title: str
    content_html: Optional[str] = ""
    content_text: Optional[str] = ""
    source_raw_json: Optional[str] = ""
    snapshot_hash: Optional[str] = ""
    snapshot_version: int
    snapshot_at: datetime


class RequirementAttachmentItem(BaseModel):
    attachment_key: str
    owner_type: str
    owner_key: str
    requirement_asset_key: Optional[str] = None
    case_set_key: Optional[str] = None
    attachment_type: str
    file_name: str
    mime_type: Optional[str] = ""
    storage_url: str
    original_url: Optional[str] = ""
    content_hash: Optional[str] = ""
    parsed_text_json: Optional[str] = ""
    created_at: datetime


class CreateRequirementCaseSetRequest(BaseModel):
    """页面或 MCP 拉取需求后创建用例集；folder 由用户/Agent 明确传入。"""

    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: str
    story_id: str
    product_id: Optional[str] = ""
    case_set_title: Optional[str] = ""
    requirement_asset_key: Optional[str] = None
    agent_run_id: Optional[str] = ""
    agent_conversation_id: Optional[str] = ""
    generation_mode: Optional[str] = "manual"
    relation_context_json: Optional[str] = ""


class CreateManualCaseSetRequest(BaseModel):
    """无需求入口的人工用例集，降低页面新增成本；后续仍可补绑需求资产。"""

    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: str
    case_set_title: str
    generation_mode: Optional[str] = "manual"


class UpdateCaseSetRequest(BaseModel):
    case_set_key: str
    funct_folder_key: Optional[str] = None
    case_set_title: Optional[str] = None
    case_set_status: Optional[str] = None
    relation_context_json: Optional[str] = None


class CaseSetItem(BaseModel):
    case_set_key: str
    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: str
    case_set_type: str
    requirement_asset_key: Optional[str] = None
    story_id: Optional[str] = ""
    case_set_title: str
    case_set_status: str
    created_source: str = "str_manual"
    agent_provider: Optional[str] = None
    agent_run_id: Optional[str] = ""
    agent_conversation_id: Optional[str] = ""
    generation_mode: Optional[str] = ""
    test_plan_markdown: Optional[str] = ""
    source_case_set_key: Optional[str] = None
    source_branch_key: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FunctCaseItem(BaseModel):
    index: Optional[int] = None
    funct_case_key: str
    case_set_key: Optional[str] = None
    case_set_title: Optional[str] = ""
    created_source: Optional[str] = "str_manual"
    agent_provider: Optional[str] = None
    current_version_key: Optional[str] = None
    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: str
    funct_case_name: str
    funct_case_priority: int
    funct_case_precondition: Optional[str] = ""
    funct_case_step: Any
    funct_case_status: str
    funct_case_belong_to_product: Optional[str] = ""
    funct_case_belong_to_story: Optional[str] = ""
    inherit_status: str
    source_branch_key: Optional[str] = None
    source_case_key: Optional[str] = None
    source_case_version_key: Optional[str] = None
    source_zentao_case_id: Optional[str] = None
    latest_zentao_case_id: Optional[str] = None
    zentao_sync_status: str
    zentao_sync_error: Optional[str] = ""
    zentao_execution_status: Optional[str] = ""
    zentao_execution_synced_at: Optional[datetime] = None
    zentao_execution_raw_json: Optional[str] = ""
    deprecated_reason: Optional[str] = ""
    deprecated_by: Optional[str] = None
    deprecated_by_name: Optional[str] = ""
    user_key: Optional[str] = None
    nickname: Optional[str] = ""
    username: Optional[str] = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class FunctCaseResponse(BaseModel):
    total_count: int
    query_context_id: Optional[str] = None
    funct_cases: List[FunctCaseItem]


class CreateFunctCaseRequest(BaseModel):
    case_set_key: str
    funct_case_name: str
    funct_case_priority: int = 3
    funct_case_precondition: Optional[str] = ""
    funct_case_step: List[FunctCaseStep]
    funct_case_status: str = "草稿"
    funct_case_belong_to_product: Optional[str] = ""
    funct_case_belong_to_story: Optional[str] = ""
    change_reason: Optional[str] = "新增用例"


class BatchCreateFunctCaseRequest(BaseModel):
    case_set_key: str
    funct_cases: List[CreateFunctCaseRequest]


class UpdateFunctCaseRequest(BaseModel):
    funct_case_key: str
    base_version_key: str
    funct_case_name: str
    funct_case_priority: int = 3
    funct_case_precondition: Optional[str] = ""
    funct_case_step: List[FunctCaseStep]
    funct_case_status: Optional[str] = None
    change_reason: Optional[str] = "编辑用例"


class UpdateFunctCaseStatusRequest(BaseModel):
    funct_case_key: str
    base_version_key: str
    funct_case_status: str
    change_reason: Optional[str] = "状态变更"


class DeprecateFunctCaseRequest(BaseModel):
    funct_case_key: str
    base_version_key: str
    deprecated_reason: str


class PushFunctCaseToZentaoRequest(BaseModel):
    funct_case_key: str
    base_version_key: str


class PushCaseSetToZentaoRequest(BaseModel):
    case_set_key: str
    funct_case_keys: Optional[List[str]] = None


class SyncExecutionStatusRequest(BaseModel):
    funct_project_key: str
    funct_branch_key: str


class PreviewCleanupDeprecatedZentaoCasesRequest(BaseModel):
    funct_project_key: str
    funct_branch_key: str


class ExecuteCleanupDeprecatedZentaoCasesRequest(BaseModel):
    cleanup_batch_key: str


class FunctCaseSyncLogItem(BaseModel):
    sync_log_key: str
    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: Optional[str] = None
    sync_type: str
    sync_scope: str
    trigger_source: str
    trigger_action: Optional[str] = None
    total_count: int
    success_count: int
    fail_count: int
    skip_count: int
    status: str
    message: Optional[str] = ""
    started_at: datetime
    finished_at: Optional[datetime] = None
    created_by: Optional[str] = None
    created_at: datetime


class FunctCaseSyncLogResponse(BaseModel):
    sync_logs: List[FunctCaseSyncLogItem]


class SyncZentaoExecutionStatusRequest(BaseModel):
    funct_project_key: str
    funct_branch_key: str
    funct_folder_key: Optional[str] = None
    case_set_key: Optional[str] = None
    funct_case_keys: Optional[List[str]] = None


class FunctCaseVersionItem(BaseModel):
    case_version_key: str
    funct_case_key: str
    case_set_key: str
    version_no: int
    version_type: str
    funct_case_name: str
    priority: int
    precondition: Optional[str] = ""
    steps_json: str
    status: str
    inherit_status: str
    zentao_case_id: Optional[str] = None
    source_zentao_case_id: Optional[str] = None
    zentao_sync_status: Optional[str] = ""
    agent_context_json: Optional[str] = ""
    source_snapshot_json: Optional[str] = ""
    source_case_version_key: Optional[str] = None
    change_reason: Optional[str] = ""
    created_by: Optional[str] = ""
    created_at: datetime


class CaseSetDetailResponse(BaseModel):
    case_set: CaseSetItem
    requirement: Optional[RequirementAssetItem] = None
    attachments: List[RequirementAttachmentItem] = Field(default_factory=list)
    funct_cases: List[FunctCaseItem] = Field(default_factory=list)


class RequirementCaseHistoryResponse(BaseModel):
    story_id: str
    requirements: List[RequirementAssetItem] = Field(default_factory=list)
    attachments: List[RequirementAttachmentItem] = Field(default_factory=list)
    case_sets: List[CaseSetItem] = Field(default_factory=list)
    funct_case_versions: List[FunctCaseVersionItem] = Field(default_factory=list)


class GetCaseSetContextByRequirementRequest(BaseModel):
    story_id: str
    funct_project_key: Optional[str] = None
    funct_branch_key: Optional[str] = None
    include_requirement_history: bool = True
    include_attachments: bool = True
    include_case_versions: bool = True


class CaseSetContextResponse(BaseModel):
    """MCP 给 Agent 的整体上下文；没找到时也返回可继续操作的建议。"""

    found: bool
    reason: Optional[str] = ""
    suggested_actions: List[str] = Field(default_factory=list)
    story_id: Optional[str] = None
    current_case_set: Optional[CaseSetItem] = None
    latest_cases: List[FunctCaseItem] = Field(default_factory=list)
    requirement_history: List[RequirementAssetItem] = Field(default_factory=list)
    attachments: List[RequirementAttachmentItem] = Field(default_factory=list)
    case_versions: List[FunctCaseVersionItem] = Field(default_factory=list)
    other_branch_matches: List[CaseSetItem] = Field(default_factory=list)


class AgentIndexedCaseListResponse(BaseModel):
    """Agent 展示给用户的序号列表；后续“修改第 5 条”必须基于这个序号映射。"""

    query_context_id: str
    case_set_key: str
    cases: List[FunctCaseItem]


# 兼容旧 API 名称，后续重写路由/service 时可逐步替换成更明确的新类名。
class AddFunctCaseRequest(BaseModel):
    funct_cases_list: Optional[List[Dict[str, Any]]] = None
    case_set_key: Optional[str] = None
    funct_cases: Optional[List[CreateFunctCaseRequest]] = None


class CaseValidityTarget(BaseModel):
    funct_folder_key: str = Field(min_length=1)
    funct_case_key: str = Field(min_length=1)
    base_version_key: Optional[str]


class ChangeCaseValidityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    funct_project_key: str = Field(min_length=1)
    funct_branch_key: str = Field(min_length=1)
    action: Literal["invalidate", "reactivate"]
    items: List[CaseValidityTarget] = Field(min_length=1, max_length=100)
    reason: str = Field(default="", max_length=200)

    @field_validator("items")
    @classmethod
    def distinct_cases(cls, items):
        if len({item.funct_case_key for item in items}) != len(items):
            raise ValueError("用例不能重复提交")
        return items


class DelFunctCaseRequest(BaseModel):
    funct_project_key: Optional[str] = None
    funct_branch_key: Optional[str] = None
    funct_folder_key: Optional[str] = None
    funct_case_key: str
    zentao_case_key: Optional[str] = None
    base_version_key: Optional[str] = None
    deprecated_reason: Optional[str] = ""


class EditFunctCaseRequest(BaseModel):
    funct_case: Optional[Dict[str, Any]] = None
    funct_case_key: Optional[str] = None
    base_version_key: Optional[str] = None
    funct_case_name: Optional[str] = None
    funct_case_priority: Optional[int] = None
    funct_case_precondition: Optional[str] = ""
    funct_case_step: Optional[List[FunctCaseStep]] = None
    funct_case_status: Optional[str] = None
    change_reason: Optional[str] = "编辑用例"
