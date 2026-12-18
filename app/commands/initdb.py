# -*- coding: utf-8 -*-
# @Time    : 2025/11/3 15:46
# @Author  : lwc
# @File    : initdb.py
# @Description : 初始化数据库

import asyncio
from sqlmodel import SQLModel
from app.core.db import engine
from app.models.str_sys_user import StrSysUser
from app.models.str_sys_role import StrSysRole
from app.models.str_sys_menu import StrSysMenu
from app.models.str_sys_dept import StrSysDept
from app.models.str_sys_user_role import StrSysUserRole
from app.models.str_sys_role_menu import StrSysRoleMenu
from app.models.str_test_suite import StrTestSuite
from app.models.str_test_plan import StrTestPlan
from app.models.str_test_case import StrTestCase
from app.models.str_case_template import StrCaseTemplate
from app.models.str_case_template_version import StrCaseTemplateVersion
from app.models.str_case_template_slot import StrCaseTemplateSlot
from app.models.str_case_template_case_ref import StrCaseTemplateCaseRef
from app.models.str_todo_notice import StrTodoNotice
from app.models.str_api_analysis_task import StrApiAnalysisTask
from app.models.str_api_analysis_case_result import StrApiAnalysisCaseResult
from app.models.str_api_analysis_task_log import StrApiAnalysisTaskLog
from app.models.str_api_debug_record import StrApiDebugRecord
from app.models.str_api_record_session import StrApiRecordSession
from app.models.str_api_record_request import StrApiRecordRequest
from app.models.str_api_doc_param_record import StrApiDocParamRecord
from app.models.str_agent_token import StrAgentToken
from app.models.str_ai_case_session import StrAiCaseSession
from app.models.str_funct_project import StrFunctProject
from app.models.str_funct_branch import StrFunctBranch
from app.models.str_funct_folder import StrFunctFolder
from app.models.str_funct_case import StrFunctCase
from app.models.str_funct_case_set import StrFunctCaseSet
from app.models.str_funct_case_version import StrFunctCaseVersion
from app.models.str_funct_case_set_version import StrFunctCaseSetVersion
from app.models.str_funct_case_sync_log import StrFunctCaseSyncLog
from app.models.str_funct_case_sync_log_detail import StrFunctCaseSyncLogDetail
from app.models.str_funct_case_cleanup_batch import StrFunctCaseCleanupBatch
from app.models.str_funct_case_cleanup_item import StrFunctCaseCleanupItem
from app.models.str_requirement_asset import StrRequirementAsset
from app.models.str_requirement_attachment import StrRequirementAttachment
from app.models.str_host_maintain_template import StrHostMaintainTemplate
from app.models.str_host_maintain_task import StrHostMaintainTask, StrHostMaintainTaskDetail
from app.models.str_testing_product import StrTestingProduct
from app.models.str_testing_version import StrTestingVersion
from app.models.str_testing_task import StrTestingTask
from app.models.str_testing_board import StrTestingBoard
from app.models.str_testing_column import StrTestingColumn
from app.models.str_testing_task_log import StrTestingTaskLog
from app.models.str_testing_notification import StrTestingNotification

async def init_db():
    """
    通过该函数，来初始化数据库
    :return:
    """
    print("Creating database tables...")
    async with engine.begin() as conn:
        # 等价于 Base.metadata.create_all()
        await conn.run_sync(SQLModel.metadata.create_all)

    print("Inserting base data...")
    async with engine.begin() as conn:

        await conn.execute(
            StrSysUser.__table__.insert(),
            [{"nickname": "admin", "username": "admin"}]
        )

        await conn.execute(
            StrSysDept.__table__.insert(),
            [{"dept_name": "产品部"},{"dept_name": "研发部"},{"dept_name": "测试部"}]
        )

        await conn.execute(
            StrSysRole.__table__.insert(),
            [{"role_name": "管理员", "description": "拥有系统最高权限"},
             {"role_name": "测试", "description": "拥有系统测试、部署相关权限"},
             {"role_name": "研发", "description": "拥有系统测试报告查看、部署相关权限"},
             {"role_name": "产品", "description": "拥有系统测试报告查看、部分部署相关权限"}]
        )

    print("Database initialized.")


if __name__ == "__main__":
    asyncio.run(init_db())
