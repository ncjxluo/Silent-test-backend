# -*- coding: utf-8 -*-
# @Time    : 2026/3/16 11:47
# @Author  : lwc
# @File    : str_operation_decorator.py
# @Description : 记录操作日志的装饰器

import functools
import asyncio
from typing import Callable
from app.dao.systems.str_log_dao import StrLogDao


MAX_OPER_STATUS_LENGTH = 64


def _format_oper_status(message: str) -> str:
    if len(message) <= MAX_OPER_STATUS_LENGTH:
        return message
    return f"{message[:MAX_OPER_STATUS_LENGTH - 3]}..."


async def _record_operation_log_safely(
    user_key: str,
    oper_type: str,
    oper_module: str,
    oper_content: str,
    oper_ip: str,
    oper_status: str,
):
    try:
        await StrLogDao.record_operation_log(
            user_key,
            oper_type,
            oper_module,
            oper_content,
            oper_ip,
            _format_oper_status(oper_status),
        )
    except Exception as e:
        print(f"记录操作日志失败: {e}")


def log_operation(module: str = "", operation: str = "", content: str = ""):
    """
    统一记录接口操作日志的装饰器
    :param module: 模块
    :param operation: 操作类型
    :param content: 内容
    :return:
    """

    def decorator(func: Callable):
        @functools.wraps(func)
        # wraps 可以保留入口函数的信息
        async def wrapper(*args, **kwargs):
            current_user_key = kwargs.get("current_user_key", '未知')
            request_body = {}
            for key, value in kwargs.items():
                if hasattr(value, "dict"):
                    request_body = value.dict()
                    break
            if current_user_key == '未知':
                current_user_key = request_body.get("username")
            try:
                result = await func(*args, **kwargs)
                result_status = getattr(result, "status", 200)
                result_message = getattr(result, "message", "操作成功")
                msg = "操作成功" if result_status == 0 else f"操作失败：{result_message}"
            except Exception as e:
                msg = f"操作失败：{str(e)}"
                asyncio.create_task(_record_operation_log_safely(
                    current_user_key, operation, module, content, "", msg
                ))
                raise
            asyncio.create_task(_record_operation_log_safely(
                current_user_key, operation, module, content, "", msg
            ))
            return result
        return wrapper
    return decorator
