# -*- coding: utf-8 -*-
# @Time    : 2025/11/4 15:44
# @Author  : lwc
# @File    : router.py
# @Description : 汇总所有路由

from fastapi import APIRouter
from app.api.v1 import auth
from app.api.v1.dashboard import dashboard
from app.api.v1.ifaceauto import api_reports, api_manager, api_testcase, api_scan, api_case_template, api_analysis, api_record, api_case_ai
from app.api.v1.agent import agent
from app.api.v1.systems import users,depts,roles,menus,sys,llm,zentaosuers
from app.api.v1.message_center import message_channel
from app.api.v1.host_management import server_setting, web_sockets, remote_file, host_maintain
from app.api.v1.deployment import app_config,deploy_strategy,deploy_task
from app.api.v1.test_resource import task_center, funct_testcase
from app.api.v1.ai import ai_chat
from app.api.v1.logs_center import operation_log, deploy_log
from app.api.v1.zentao import zentao
from app.api.v1.uiauto import ui_auto

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(api_reports.router, prefix="/apireport", tags=["apireport"])
api_router.include_router(api_manager.router, prefix="/api_manager", tags=["api_manager"])
api_router.include_router(api_testcase.router, prefix="/api_testcase", tags=["api_testcase"])
api_router.include_router(api_scan.router, prefix="/api_scan", tags=["api_scan"])
api_router.include_router(api_case_template.router, prefix="/api_case_template", tags=["api_case_template"])
api_router.include_router(api_analysis.router, prefix="/api_analysis", tags=["api_analysis"])
api_router.include_router(api_record.router, prefix="/api_record", tags=["api_record"])
api_router.include_router(api_case_ai.router, prefix="/api_case_ai", tags=["api_case_ai"])
api_router.include_router(agent.router, prefix="/agent", tags=["agent"])
api_router.include_router(users.router, prefix="/systems", tags=["systems"])
api_router.include_router(depts.router, prefix="/systems", tags=["systems"])
api_router.include_router(roles.router, prefix="/systems", tags=["systems"])
api_router.include_router(llm.router, prefix="/systems", tags=["systems"])
api_router.include_router(menus.router, prefix="/systems", tags=["systems"])
api_router.include_router(sys.router, prefix="/systems", tags=["systems"])
api_router.include_router(zentaosuers.router, prefix="/systems", tags=["systems"])
api_router.include_router(message_channel.router, prefix="/message_center", tags=["message_center"])
api_router.include_router(server_setting.router, prefix="/server_setting", tags=["server_setting"])
api_router.include_router(host_maintain.router, prefix="/host_maintain", tags=["host_maintain"])
api_router.include_router(remote_file.router, prefix="/remote_file", tags=["remote_file"])
api_router.include_router(web_sockets.router, prefix="/ws", tags=["ws"])
api_router.include_router(app_config.router, prefix="/app_config", tags=["app_config"])
api_router.include_router(deploy_strategy.router, prefix="/deploy_strategy", tags=["deploy_strategy"])
api_router.include_router(deploy_task.router, prefix="/deploy_task", tags=["deploy_task"])
api_router.include_router(task_center.router, prefix="/task_center", tags=["task_center"])
api_router.include_router(funct_testcase.router, prefix="/funct_testcase", tags=["funct_testcase"])
api_router.include_router(ui_auto.router, prefix="/uiauto", tags=["uiauto"])
api_router.include_router(ai_chat.router, prefix="/ai", tags=["ai"])
api_router.include_router(operation_log.router, prefix="/logs_center", tags=["logs_center"])
api_router.include_router(deploy_log.router, prefix="/logs_center", tags=["logs_center"])
api_router.include_router(zentao.router, prefix="/zentao", tags=["zentao"])
