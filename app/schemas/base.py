# -*- coding: utf-8 -*-
# @Time    : 2025/11/4 16:09
# @Author  : lwc
# @File    : base.py
# @Description : 基础返回响应的模板

from enum import IntEnum
from typing import TypeVar, Generic, Optional
from pydantic.generics import GenericModel


T = TypeVar("T")


class ResultStatus(IntEnum):
    SUCCESS = 0
    FAIL = -1
    NOT_ACTIVE = -2
    NO_AUTH = -3
    IP_FORBIDDEN = -4
    UNAUTHORIZED = 401
    FORBIDDEN = 403


class ApiResponse(GenericModel, Generic[T]):

    status: int = ResultStatus.SUCCESS
    message: str = "操作成功！"
    data: Optional[T] = None

    @classmethod
    def success(cls, data: Optional[T] = None, message: str = "操作成功！"):
        return cls(data=data, status=ResultStatus.SUCCESS, message=message)

    @classmethod
    def fail(
        cls,
        data: Optional[T] = None,
        message: str = "操作失败！",
        status: int = ResultStatus.FAIL,
    ):
        return cls(data=data, status=status, message=message)

    def is_success(self) -> bool:
        return self.status == ResultStatus.SUCCESS
