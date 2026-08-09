# -*- coding: utf-8 -*-
# @Time    : 2026/3/30 15:59
# @Author  : lwc
# @File    : api_testcase_service.py
# @Description :

import json
import os
from http.client import responses
from exceptiongroup import catch
from sqlalchemy import false
from app.dao.ifaceauto.api_testcase_dao import ApiTestCaserDao
import uuid
from app.utils.my_util import is_empty
from collections import defaultdict
from typing import List,Optional,Union,Dict,Any
from app.utils.http_request import api_request
from app.utils.http_content_type_enum import HttpContentTypeEnum
from app.utils.parser_xml import parse_test_plan_xml
from app.dao.ifaceauto.api_task_dao import ApiTaskDao
from app.dao.ifaceauto.api_manager_dao import ApiManagerDao
from app.services.ifaceauto.api_reports import ApiReportsService
from app.models.str_test_suite import StrTestSuite
from app.models.str_test_plan import StrTestPlan
import yaml
import re
from app.utils.extract_smeter_element import ExtractSmeterElement

class ApiTestCaseService:

    @staticmethod
    async def add_api_case_project(case_project_name: str, case_project_desc: str, user_key:str):
        case_project_key = str(uuid.uuid4())
        data = await ApiTestCaserDao.add_api_case_project(case_project_key, case_project_name, case_project_desc, user_key)
        return data

    @staticmethod
    async def get_api_case_projects():
        api_projects = await ApiTestCaserDao.get_api_case_projects()
        return api_projects

    @staticmethod
    async def edit_api_case_project(case_project_key: str, case_project_name: str, case_project_desc: str):
        data = await ApiTestCaserDao.edit_api_case_project(case_project_key, case_project_name, case_project_desc)
        return data

    @staticmethod
    async def del_api_case_project(case_project_key: str):
        data = await ApiTestCaserDao.del_api_case_project(case_project_key)
        return data

    @staticmethod
    async def add_api_case_branch(case_project_key:str, case_branch_name: str, branch_source: str,
                                  api_project_key: str, api_branch_key: str, current_user_key: str):
        b_count = await ApiTestCaserDao.get_api_case_branch_count(case_project_key)
        is_default = 0
        if b_count[0] == 0:
            is_default = 1
        branch_key = str(uuid.uuid4())
        if is_empty(branch_source):
            data = await ApiTestCaserDao.add_api_case_branch(case_project_key, branch_key, case_branch_name, is_default, api_project_key, api_branch_key)
        else:
            data = await ApiTestCaserDao.add_api_copy_branch(
                case_project_key, branch_key, case_branch_name, branch_source,
                api_project_key, api_branch_key, current_user_key
            )
        return data

    @staticmethod
    async def get_api_case_branchs(case_project_key:str):
        api_projects = await ApiTestCaserDao.get_api_case_branch(case_project_key)
        return api_projects

    @staticmethod
    async def edit_api_case_branch(case_project_key: str, case_branch_key: str, is_default: int):
        data = await ApiTestCaserDao.edit_api_case_branch(case_project_key, case_branch_key, is_default)
        return data

    @staticmethod
    async def del_api_case_branch(case_branch_key: str):
        data = await ApiTestCaserDao.del_api_case_branch(case_branch_key)
        return data

    @staticmethod
    async def get_testcases(case_project_key: str, case_branch_key:str):
        case_folder_data = await ApiTestCaserDao.get_api_case_folders(case_project_key, case_branch_key)
        test_case_data = await ApiTestCaserDao.get_api_testcase(case_project_key, case_branch_key)
        api_case_map = defaultdict(list)
        no_folder_api_list = []
        for test_case in test_case_data:
            if is_empty(test_case.case_folder_key):
                no_folder_api_list.append({**test_case, 'label': test_case.case_name})
            else:
                api_case_map[test_case.case_folder_key].append({**test_case, 'label': test_case.case_name})
        test_cases = []
        for case_folder in case_folder_data:
            test_cases.append(
                {
                    "case_project_key": case_folder.case_project_key,
                    "case_branch_key": case_folder.case_branch_key,
                    "case_folder_key": case_folder.case_folder_key,
                    "case_folder_name": case_folder.case_folder_name,
                    "case_folder_order": case_folder.case_folder_order,
                    "type": case_folder.type,
                    "label": case_folder.case_folder_name,
                    "children": api_case_map.get(case_folder.case_folder_key, [])
                }
            )
        test_cases.extend(no_folder_api_list)
        # print(f"testcase是:{json.dumps(test_cases, indent=4, ensure_ascii=False)}")
        # test_cases_json = json.dumps(test_cases, indent=4, ensure_ascii=False)
        return {"testcases": test_cases}


    @staticmethod
    async def add_api_case_folder(case_project_key: str, case_branch_key: str, case_folder_key: str, case_folder_name: str):
        data = await ApiTestCaserDao.add_api_case_folder(case_project_key, case_branch_key, case_folder_key, case_folder_name)
        return data

    @staticmethod
    async def copy_api_case_folder(case_project_key: str, case_branch_key: str, case_folder_key: str,
                                   case_folder_name: str, case_folder_order: int, current_user_key: str):
        # cases_data = await ApiTestCaserDao.get_api_testcase_for_folder(case_project_key, case_branch_key, case_folder_key)
        case_folder_key_new = str(uuid.uuid4())
        data = await ApiTestCaserDao.copy_api_case_folder(case_project_key, case_branch_key, case_folder_key,
                                                          case_folder_key_new, case_folder_name, case_folder_order,
                                                          current_user_key)
        return data

    @staticmethod
    async def edit_api_case_folder(case_folder_key: str, case_folder_name: str):
        data = await ApiTestCaserDao.edit_api_case_folder(case_folder_key, case_folder_name)
        return data

    @staticmethod
    async def del_api_case_folder(case_folder_key: str):
        data = await ApiTestCaserDao.del_api_case_folder(case_folder_key)
        return data

    @staticmethod
    async def get_api_case_folder(case_project_key: str, case_branch_key: str):
        data = await ApiTestCaserDao.get_api_case_folder(case_project_key, case_branch_key)
        print(f"目录{data}")
        return data
    
    @staticmethod
    async def get_api_components():
        data = await ApiTestCaserDao.get_api_components()
        result_list = []
        for item in data:
            data_dict = item.dict()
            for key in ["parent_keys", "allow_child_categories", "props"]:
                value = data_dict.get(key)
                if value:  # 不为空才解析
                    try:
                        data_dict[key] = json.loads(value)
                    except json.JSONDecodeError:
                        data_dict[key] = []
            result_list.append(data_dict)
        return result_list


    @staticmethod
    async def manage_api_testcase(case_project_key:str, case_branch_key:str, case_folder_key:Optional[str], case_key:str, case_name:str,
                                  case_content:str, case_struct_data:List, api_project_key:str, api_branch_key:str,
                                  current_user_key: str, template_meta: Optional[Dict[str, Any]]):
        ese = ExtractSmeterElement()
        api_case_ref = ese.parse_http_sampler_refs(case_struct_data)
        print(f"映射{api_case_ref}")
        data = await ApiTestCaserDao.manage_api_testcase(case_project_key, case_branch_key, case_folder_key, case_key, case_name,
                     case_content, json.dumps(case_struct_data, ensure_ascii=False), api_case_ref, api_project_key,
                     api_branch_key, current_user_key, template_meta)
        return data
        # return {}


    @staticmethod
    async def del_api_testcase(project_key: str, branch_key: str, case_key: str):
        data = await ApiTestCaserDao.del_api_testcase(project_key, branch_key, case_key)
        return data

    @staticmethod
    async def debug_api_testcase(agent_key:str, case_key:str, case_name:str, case_content:str, current_user_key:str, api_project_key:str, api_branch_key:str):
        try:
            api_data = parse_test_plan_xml(case_content)
            api_list = []
            for item in api_data:
                # res_data = await ApiManagerDao.get_api_yml(item.get('api_project'),item.get('api_branch'),item.get('interface_name'))
                res_data = await ApiManagerDao.get_api_yml(api_project_key, api_branch_key,
                                                           item.get('interface_name'))
                api_list.append(res_data[0].doc_content)
            task_key = str(uuid.uuid4())
            plan_key = str(uuid.uuid4())
            res = await ApiTaskDao.assign_temp_task(
                task_key, '临时调试任务', agent_key, 'ready', 'api',
                plan_key, case_key, case_name, case_content, json.dumps(api_list, ensure_ascii=False), current_user_key
            )
            return {"msg": f"{res.get('msg')}", "task_key": f"{task_key}"}
        except Exception as e:
            print(e)
            return {"msg": "任务下发失败"}

    @staticmethod
    async def get_latest_debug_result(case_key: str, current_user_key: str):
        """返回当前用户某个用例最近一次调试对应的 suite/plan/case 信息。"""
        record = await ApiTaskDao.get_latest_debug_record(current_user_key, case_key)
        if record is None:
            return None
        return {
            "suite_key": record.suite_key,
            "plan_key": record.plan_key,
            "case_key": record.case_key,
            "case_name": record.case_name,
        }

    @staticmethod
    async def get_debug_history(case_key: str, current_user_key: str):
        """返回当前用户某个原始用例的全部调试历史摘要。"""
        records = await ApiTaskDao.get_debug_history_records(current_user_key, case_key)
        if not records:
            return {"case_key": case_key, "case_name": None, "histories": []}

        histories = []
        for record in records:
            plan_resp = await ApiReportsService.get_all_plans(record.suite_key, 1, 200, None)
            target_plan = None
            for plan in plan_resp.get("plans", []):
                if hasattr(plan, "get"):
                    plan_key_value = plan.get("plan_key")
                else:
                    plan_key_value = getattr(plan, "plan_key", None)
                if plan_key_value == record.plan_key:
                    target_plan = plan
                    break

            if target_plan is None:
                histories.append({
                    "suite_key": record.suite_key,
                    "plan_key": record.plan_key,
                    "plan_name": record.case_name,
                    "created_at": record.created_at,
                })
                continue

            if hasattr(target_plan, "model_dump"):
                plan_data = target_plan.model_dump()
            elif hasattr(target_plan, "items"):
                plan_data = dict(target_plan)
            else:
                plan_data = {
                    "suite_key": getattr(target_plan, "suite_key", None),
                    "plan_key": getattr(target_plan, "plan_key", None),
                    "plan_name": getattr(target_plan, "plan_name", None),
                    "plan_task_sum": getattr(target_plan, "plan_task_sum", None),
                    "executed_case_num": getattr(target_plan, "executed_case_num", None),
                    "failed_case_num": getattr(target_plan, "failed_case_num", None),
                    "status": getattr(target_plan, "status", None),
                    "created_at": getattr(target_plan, "created_at", None),
                    "updated_at": getattr(target_plan, "updated_at", None),
                }
            if not plan_data.get("created_at"):
                plan_data["created_at"] = record.created_at
            histories.append(plan_data)

        return {
            "case_key": case_key,
            "case_name": records[0].case_name,
            "histories": histories,
        }

    @staticmethod
    async def get_debug_log_context(suite_key: str, plan_key: str):
        context = await ApiTestCaserDao.get_debug_log_context(suite_key)
        if context is None:
            raise ValueError("未找到对应测试任务")
        if is_empty(context.get("suite_agent_key")):
            raise ValueError("该任务未绑定执行节点")

        missing_fields = []
        for field in ["ssh_host", "ssh_username", "ssh_password", "log_dir"]:
            if is_empty(context.get(field)):
                missing_fields.append(field)
        if missing_fields:
            raise ValueError(f"该节点未配置日志查看所需信息: {', '.join(missing_fields)}")

        log_dir = str(context.get("log_dir")).rstrip("/")
        log_file = os.path.join(log_dir, f"{suite_key}_{plan_key}.log")
        return {
            **context,
            "plan_key": plan_key,
            "ssh_port": context.get("ssh_port") or 22,
            "log_file": log_file,
        }

    @staticmethod
    async def send_case_task(agent_key: str, task_name: str, case_keys: List[str], twins_flame: bool, current_user_key: str, case_project_key: str, case_branch_key: str, api_project_key:str, api_branch_key:str):
        try:
            if not case_keys:
                return {"msg": "未检测到待下发用例"}

            testcase_rows = await ApiTestCaserDao.get_api_testcases_by_keys(
                case_project_key,
                case_branch_key,
                case_keys
            )
            testcase_map = {item.case_key: item for item in testcase_rows}
            missing_case_keys = [case_key for case_key in case_keys if case_key not in testcase_map]
            if missing_case_keys:
                return {"msg": f"存在 {len(missing_case_keys)} 条用例已不存在或未同步到当前分支"}

            api_project = await ApiManagerDao.get_api_project(api_project_key)
            zentao_product_id = api_project.zentao_product_id if api_project else None
            zentao_product_name = api_project.zentao_product_name if api_project else None

            plans = []
            task_key = str(uuid.uuid4())
            for case_key in case_keys:
                task = testcase_map.get(case_key)
                if task is None:
                    continue

                api_data = parse_test_plan_xml(task.case_content)
                api_list = []
                for api in api_data:
                    # res_data = await ApiManagerDao.get_api_yml(api.get('api_project'), api.get('api_branch'),
                    #                                            api.get('interface_name'))
                    res_data = await ApiManagerDao.get_api_yml(api_project_key, api_branch_key,
                                                               api.get('interface_name'))
                    api_list.append(res_data[0].doc_content)
                plan_key = str(uuid.uuid4())
                plans.append(
                    StrTestPlan(
                        suite_key=task_key,
                        plan_key=plan_key,
                        plan_name=task.case_name,
                        case_content=task.case_content,
                        doc_content=json.dumps(api_list, ensure_ascii=False),
                        zentao_product_id=zentao_product_id,
                        zentao_product_name=zentao_product_name,
                        status='ready'
                    )
                )
            suite = StrTestSuite(
                user_key=current_user_key,
                suite_key=task_key,
                suite_name=task_name,
                suite_agent_key=agent_key,
                twins_flame=1 if twins_flame else 0,
                status='ready',
                type='api',
                suite_type='report'
            )
            res = await ApiTaskDao.assign_tasks(suite, plans)
            return {"msg": f"{res.get('msg')}", "task_key": f"{task_key}"}
        except Exception as e:
            print(e)
            return {"msg": "任务下发失败"}
