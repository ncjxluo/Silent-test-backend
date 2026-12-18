# -*- coding: utf-8 -*-
# @Time    : 2026/2/28 16:36
# @Author  : lwc
# @File    : manage.py
# @Description :
from pydantic import BaseModel, Field
from app.schemas.base_res_model import BaseResponseModel
from typing import Optional,List,Dict,Any
from datetime import datetime


class NoticeResponse(BaseResponseModel):

    notice_title: Optional[str]
    notice_content: Optional[str]
    created_at: Optional[datetime]


class MemoRequest(BaseModel):

    memo_title: Optional[str]
    memo_content: Optional[str]
    memo_level: Optional[str]
    memo_complete: Optional[str]

class DelMemoRequest(BaseModel):

    memo_key: Optional[str]

class EditMemoRequest(BaseModel):

    memo_key: Optional[str]
    memo_complete: Optional[str]


class MemoItemResponse(BaseResponseModel):

    memo_key: Optional[str]
    memo_title: Optional[str]
    memo_content: Optional[str]
    memo_level: Optional[str]
    memo_complete: Optional[str]
    created_at: Optional[datetime]

class MemosResponse(BaseResponseModel):

    total_count: int
    memos: List[MemoItemResponse]


class TodoNoticeItemResponse(BaseResponseModel):

    notice_key: Optional[str]
    todo_type: Optional[str]
    todo_title: Optional[str]
    todo_content: Optional[str]
    todo_status: Optional[str]
    is_read: int
    biz_type: Optional[str]
    biz_key: Optional[str]
    project_key: Optional[str]
    sender_user_key: Optional[str]
    receiver_user_key: Optional[str]
    action_payload: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[datetime]


class OvertimeAlert(BaseModel):
    notice_key: str
    todo_title: str


class ReadOvertimeRequest(BaseModel):
    notice_keys: List[str] = Field(min_length=1)


class TodoNoticeListResponse(BaseResponseModel):

    total_count: int
    notice_list: List[TodoNoticeItemResponse]
    overtime_alerts: List[OvertimeAlert] = Field(default_factory=list)


class CompleteTodoNoticeRequest(BaseModel):

    notice_key: Optional[str]


class CompleteTodoNoticeResponse(BaseResponseModel):

    msg: Optional[str]


class BugPieItemResponse(BaseResponseModel):

    name: str
    value: int


class IfaceAutomationStatisticsResponse(BaseResponseModel):

    managed_interface_count: int
    managed_case_count: int
    execution_task_count: int
    recent_day_bug_count: int
    bug_pie_data: List[BugPieItemResponse]
