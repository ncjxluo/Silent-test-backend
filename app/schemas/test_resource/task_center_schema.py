"""需求任务中心。任务维护请求不接收估时、流转列或验收结果。"""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator


Key = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
VersionNumber = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
ClockTime = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
NotifyMode = Literal["none", "manual", "auto"]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PageQuery(Request):
    current_page: int = Field(1, ge=1)
    current_count: int = Field(30, ge=1, le=200)
    keyword: str = Field("", max_length=200)


class ProductKey(Request):
    product_key: Key


class ProductInput(Request):
    product_name: Key
    description: Optional[str] = Field(None, max_length=500)


class ProductItem(ProductInput, ProductKey):
    pass


class ProductPage(BaseModel):
    total_count: int
    products: list[ProductItem]


class WorkTime(Request):
    timezone: str = "Asia/Shanghai"
    weekdays: list[Annotated[int, Field(ge=1, le=7)]] = Field(default_factory=lambda: [1, 2, 3, 4, 5], min_length=1)
    work_periods: list[tuple[ClockTime, ClockTime]] = Field(
        default_factory=lambda: [("09:00", "12:00"), ("13:00", "18:00")], min_length=1
    )
    holidays: list[date] = Field(default_factory=list)
    extra_workdays: list[date] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_calendar(self):
        try:
            ZoneInfo(self.timezone)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError("无效时区") from exc
        if len(set(self.weekdays)) != len(self.weekdays):
            raise ValueError("工作日不能重复")
        if set(self.holidays).intersection(self.extra_workdays):
            raise ValueError("休假与调休不能设置为同一天")
        previous = ""
        for start, end in self.work_periods:
            if start >= end or start < previous:
                raise ValueError("工作时段请按时间顺序填写，不能重叠")
            previous = end
        return self


class TestingRound(Request):
    column_name: str = Field(min_length=1, max_length=60)
    time_ratio: Decimal = Field(gt=0, le=1, max_digits=5, decimal_places=4)


class BoardKey(Request):
    board_key: Key


class BoardInput(Request):
    board_name: Key
    board_description: Optional[str] = Field(None, max_length=500)
    work_time_config: WorkTime = Field(default_factory=WorkTime)
    overtime_notify: bool = False
    complete_notify_mode: NotifyMode = "manual"
    rounds: list[TestingRound] = Field(min_length=1)

    @field_validator("rounds")
    @classmethod
    def validate_rounds(cls, rounds):
        names = {r.column_name for r in rounds}
        if len(names) != len(rounds) or names.intersection({"待测试", "待验收"}):
            raise ValueError("看板列名称不能重复")
        if sum(r.time_ratio for r in rounds) != Decimal(1):
            raise ValueError("测试轮次占比合计必须为 1")
        return rounds


class EditBoard(BoardInput, BoardKey):
    pass


class ColumnItem(BaseModel):
    column_key: str
    column_name: str
    column_type: str
    sort_order: int
    time_ratio: float


class BoardItem(BaseModel):
    board_key: str
    board_name: str
    board_description: Optional[str]
    source_board_key: Optional[str]
    is_template: bool
    work_time_config: WorkTime
    overtime_notify: bool
    complete_notify_mode: NotifyMode
    columns: list[ColumnItem]
    locked: bool = False


class BoardPage(BaseModel):
    total_count: int
    kanbans: list[BoardItem]


class VersionKey(Request):
    version_key: Key


class DispatchTasks(VersionKey):
    message_key: Key
    content: str = Field(min_length=1, max_length=16000)


class AcceptanceNotice(DispatchTasks):
    task_keys: list[Key] = Field(min_length=1)


class TaskInput(Request):
    title: str = Field(min_length=1, max_length=200)
    correlation_num: Optional[str] = Field(None, max_length=50)
    priority: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = Field(None, max_length=16000)
    assignee_key: Key
    sort_order: int = Field(0, ge=0, le=4294967295)


class AddTask(VersionKey, TaskInput):
    pass


class AddTasks(VersionKey):
    tasks: list[TaskInput] = Field(min_length=1)


class CreatedTasks(VersionKey):
    task_keys: list[str]


class TaskKey(VersionKey):
    task_key: Key


class EditTask(TaskKey, TaskInput):
    pass


class TaskQuery(PageQuery):
    version_key: Key
    assignee_key: Optional[Key] = None
    column_key: Optional[Key] = None


class TaskFlow(TaskKey):
    action: Literal["estimate", "move", "pause", "resume", "accept", "revoke"]
    active_log_id: int = Field(gt=0)
    estimate_days: Optional[Decimal] = Field(None, gt=0, max_digits=6, decimal_places=2)
    target_column_key: Optional[Key] = None
    remark: Optional[str] = Field(None, max_length=500)

    @model_validator(mode="after")
    def validate_action(self):
        if (self.action == "estimate") != (self.estimate_days is not None):
            raise ValueError("仅估时操作需要填写预估人天")
        if (self.action == "move") != (self.target_column_key is not None):
            raise ValueError("仅拖动操作需要指定目标列")
        if self.action == "pause" and not self.remark:
            raise ValueError("请填写暂停原因")
        return self


class FlowResult(BaseModel):
    outcome: Literal["estimated", "moved", "rolled_back", "cancelled", "paused", "resumed",
                     "accepted", "revoked", "reason_required"]


class RoundTime(BaseModel):
    column_key: str
    column_name: str
    allocated_minutes: Optional[int]
    actual_seconds: int
    planned_start: Optional[datetime] = None
    planned_end: Optional[datetime] = None


class Forecast(BaseModel):
    started_at: datetime
    planned_end: datetime
    expected_end: Optional[datetime]
    completed_at: Optional[datetime]
    as_of: datetime


class FlowEntry(BaseModel):
    column_key: str
    column_type: str
    column_name: str
    entered_at: datetime
    left_at: Optional[datetime]
    action: Literal["stage", "rollback", "pause", "resume", "accept", "revoke"]
    operator_name: Optional[str] = None
    remark: Optional[str]


class FlowState(BaseModel):
    active_log_id: Optional[int]
    estimate_days: Optional[float]
    paused: bool
    actual_seconds: int
    paused_seconds: int
    tick_seconds: int
    undo_seconds: int
    provisional_seconds: int = 0
    forecast: Optional[Forecast] = None
    rounds: list[RoundTime]
    history: list[FlowEntry]


class TaskItem(BaseModel):
    flow: FlowState
    task_key: str
    version_key: str
    title: str
    correlation_num: Optional[str]
    description: Optional[str]
    priority: Optional[str]
    assignee_key: str
    assignee_name: Optional[str]
    sort_order: int
    column_key: Optional[str]
    column_type: Optional[str]
    column_name: Optional[str]
    estimate_minutes: Optional[int]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    acceptance_status: str


class TaskPage(BaseModel):
    total_count: int
    tasks: list[TaskItem]


class VersionQuery(PageQuery):
    product_key: Optional[Key] = None
    version_key: Optional[Key] = Field(None, description="按版本标识精确查询")
    is_archived: bool = False


class VersionFields(Request):
    version_num: VersionNumber
    version_name: Optional[str] = Field(None, max_length=200)
    release_date: Optional[date] = None
    message_key: Optional[Key] = None
    dispatch_content: Optional[str] = Field(None, max_length=16000)


class AddVersion(VersionFields, ProductKey):
    template_key: Key = Field(description="创建版本时选定的看板模板")
    tasks: list[TaskInput] = Field(default_factory=list)


class EditVersion(VersionFields, VersionKey):
    version_num: Optional[VersionNumber] = None

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set.difference({"version_key"}):
            raise ValueError("请指定要修改的版本信息")
        if "version_num" in self.model_fields_set and self.version_num is None:
            raise ValueError("版本号不能为空")
        return self


class VersionItem(BaseModel):
    version_key: str
    product_key: str
    product_name: str
    version_num: str
    version_name: Optional[str]
    release_date: Optional[date]
    creator_key: Optional[str]
    board_key: Optional[str]
    message_key: Optional[str]
    dispatch_content: Optional[str]
    is_archived: bool
    task_count: int
    completed_count: int


class VersionPage(BaseModel):
    total_count: int
    versions: list[VersionItem]


class CreatedVersion(VersionKey, BoardKey):
    task_keys: list[str]


class UserOption(BaseModel):
    user_key: str
    nickname: str
    username: str


class MessageOption(BaseModel):
    mes_key: str
    mes_name: str


class TaskOptions(BaseModel):
    users: list[UserOption]
    channels: list[MessageOption]


class StoryDetailResponse(BaseModel):
    realname: Optional[str] = ""
    spec: Optional[str] = ""
    msg: Optional[str] = ""
