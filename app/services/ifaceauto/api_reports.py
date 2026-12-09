# -*- coding: utf-8 -*-
# @Time    : 2025/11/11 14:43
# @Author  : lwc
# @File    : api_reports.py
# @Description : 定义获取接口自动化测试报告的业务方法

from app.dao.ifaceauto.api_reports import ApiReportsDao
from app.dao.ifaceauto.api_analysis_dao import ApiAnalysisDao
from app.dao.systems.zentaousers_dao import ZentaoUserDao
from app.models.str_test_case import StrTestCase
from app.models.str_test_suite import StrTestSuite
from app.models.str_test_plan import StrTestPlan
from app.schemas.ifaceauto.api_report_schema import CasesStatisticResponse,CaseStatisticInterFace,CasesResponse,CasesItem
from typing import List, Optional
from collections import defaultdict
from itertools import groupby
from app.utils.my_util import is_empty
from datetime import datetime
from openai import AsyncOpenAI
import json
import httpx

from app.utils.zentao_client import ZentaoClient


class ApiReportsService:
    @staticmethod
    def _format_duration(duration_seconds: int) -> str:
        duration_seconds = max(0, int(duration_seconds))
        hours, remainder = divmod(duration_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours > 0:
            return f"{hours}h {minutes}m"
        if minutes > 0:
            return f"{minutes}m {seconds}s"
        return f"{seconds}s"

    @staticmethod
    async def get_all_suites():
        suites = await ApiReportsDao.get_all_suites()
        grouped = defaultdict(list)
        for suite in suites:
            date = datetime.fromtimestamp(suite.created_at / 1000).strftime("%Y-%m-%d")
            grouped[date].append({
                "suite_key": suite.suite_key,
                "suite_name": suite.suite_name,
                "status": suite.status,
                "created_at": suite.created_at,
                "updated_at": suite.updated_at,
                "suite_agent_key": suite.suite_agent_key,
                "suite_agent_name": suite.suite_agent_name or suite.suite_agent_key,
                "trigger_user_name": suite.trigger_user_name or "暂无数据",
                "progress": str(int(suite.progress * 100)),
            })
        return dict(grouped)

    @staticmethod
    async def get_suite_report_summary(suite_key: str):
        suite_base = await ApiReportsDao.get_suite_report_base(suite_key)
        if not suite_base:
            return {
                "suite_key": suite_key,
                "suite_name": None,
                "status": None,
                "created_at": None,
                "updated_at": None,
                "start_time": None,
                "end_time": None,
                "duration_seconds": 0,
                "duration_display": "0m",
                "suite_agent_key": None,
                "suite_agent_name": None,
                "trigger_user_name": None,
                "plan_total": 0,
                "plan_finished": 0,
                "case_total": 0,
                "case_executed": 0,
                "case_failed": 0,
                "pass_rate": "0.00%",
            }
        statistics = await ApiReportsDao.get_suite_report_statistics(suite_key)
        analysis_summary = await ApiAnalysisDao.get_suite_analysis_aggregate(suite_key)
        summary = {**suite_base, **statistics}

        start_time = summary.get("created_at")
        end_time = summary.get("updated_at")
        if summary.get("status") != "finish":
            end_time = int(datetime.now().timestamp() * 1000)
        duration_seconds = max(0, int((end_time - start_time) / 1000)) if start_time and end_time else 0
        case_total = int(summary.get("case_total") or 0)
        case_success = int(summary.get("case_success") or 0)
        pass_rate = "0.00%"
        if case_total > 0:
            pass_rate = f"{round(case_success / case_total * 100, 2):.2f}%"

        return {
            "suite_key": summary.get("suite_key"),
            "suite_name": summary.get("suite_name"),
            "status": summary.get("status"),
            "created_at": summary.get("created_at"),
            "updated_at": summary.get("updated_at"),
            "start_time": start_time,
            "end_time": end_time,
            "duration_seconds": duration_seconds,
            "duration_display": ApiReportsService._format_duration(duration_seconds),
            "suite_agent_key": summary.get("suite_agent_key"),
            "suite_agent_name": summary.get("suite_agent_name") or summary.get("suite_agent_key"),
            "trigger_user_name": summary.get("trigger_user_name") or "暂无数据",
            "plan_total": int(summary.get("plan_total") or 0),
            "plan_finished": int(summary.get("plan_finished") or 0),
            "case_total": case_total,
            "case_executed": int(summary.get("case_executed") or 0),
            "case_failed": int(summary.get("case_failed") or 0),
            "pass_rate": pass_rate,
            "analysis_status": analysis_summary.get("analysis_status"),
            "analysis_overview_text": analysis_summary.get("analysis_overview_text"),
            "analysis_category_stats": analysis_summary.get("category_stats", []),
            "analysis_failed_case_count": int(analysis_summary.get("failed_case_count") or 0),
            "analysis_analyzed_case_count": int(analysis_summary.get("analyzed_case_count") or 0),
            "analysis_unknown_count": int(analysis_summary.get("unknown_count") or 0),
            "analysis_false_positive_count": int(analysis_summary.get("false_positive_count") or 0),
        }

    @staticmethod
    async def get_all_plans(suite_key: str, current_page:int = 1, current_count:int = 30, plan_name:str = None, sort_order: Optional[str] = None):
        if suite_key == '-1111111':
            plans = []
            total_count = [0]
        else:
            plan_rows = await ApiReportsDao.get_all_plans_new(suite_key, current_page, current_count, plan_name, sort_order)
            total_count = await ApiReportsDao.get_all_plans_counts(suite_key,plan_name)
            plans = [dict(plan) for plan in plan_rows]
            plan_keys = [plan.get("plan_key") for plan in plans]
            plan_failed_map = {
                plan.get("plan_key"): int(plan.get("failed_case_num") or 0)
                for plan in plans
                if plan.get("plan_key")
            }
            analysis_map = await ApiAnalysisDao.get_plan_analysis_aggregate(suite_key, plan_keys, plan_failed_map)
            for plan in plans:
                plan.update(analysis_map.get(plan.get("plan_key"), {}))
        return {"total_count": total_count[0], "plans": plans}

    @staticmethod
    async def get_cases_statistic(suite_key: str, plan_key: str):
        cases_basic = await ApiReportsDao.get_cases_statistic_basic_indicator(suite_key, plan_key)
        cases_performance_indicator = await ApiReportsDao.get_cases_statistic_performance_indicator(suite_key, plan_key)
        basic_fields = ["total_cases", "fail_cases", "success_cases", "pass_rate_percent"]
        basic_data = {}
        if cases_basic and cases_basic[0]:
            for i, field in enumerate(basic_fields):
                value = cases_basic[0][i]
                basic_data[field] = str(value) if value is not None else "暂无数据"
        else:
            basic_data = {field: "暂无数据" for field in basic_fields}
        performance_fields = [
            "case_path", "request_count", "avg_response_time",
            "min_response_time", "max_response_time", "median", "p90_response_time", "p95_response_time", "p99_response_time"
        ]
        case_statistics = []
        if cases_performance_indicator:
            for index in range(0, len(cases_performance_indicator)):
                case_data = {}
                for i, field in enumerate(performance_fields):
                    value = cases_performance_indicator[index][i]
                    case_data[field] = str(value) if value is not None else None
                case_statistics.append(CaseStatisticInterFace(**case_data))
        return CasesStatisticResponse(**basic_data, case_statistic=case_statistics)

    # @staticmethod
    # async def get_cases(suite_key: str, plan_key: str, current_page:int = 1, current_count:int = 30, path:str = None, status:str = None, s_time:str = None, e_time:str = None, fuzzy_search:str = None):
    #     if not is_empty(path) and all(is_empty(param) for param in [status,s_time,e_time,fuzzy_search]):
    #         case_data = await ApiReportsDao.get_case_datas(suite_key, plan_key, current_page, current_count)
    #         case_count = await ApiReportsDao.get_case_key_count(suite_key, plan_key)
    #     elif not is_empty(path) and not is_empty(status) and not is_empty(fuzzy_search) and all(is_empty(param) for param in [s_time,e_time]):
    #         case_data = await ApiReportsDao.get_case_datas(suite_key, plan_key, current_page, current_count,status=status,fuzzy_search=fuzzy_search)
    #         case_count = await ApiReportsDao.get_case_key_count(suite_key, plan_key, status=status,fuzzy_search=fuzzy_search)
    #     else:
    #         case_data = await ApiReportsDao.get_case_datas(suite_key, plan_key, current_page, current_count, status=status, s_time=s_time, e_time=e_time, path=path,fuzzy_search=fuzzy_search)
    #         case_count = await ApiReportsDao.get_case_key_count(suite_key, plan_key, status=status, s_time=s_time, e_time=e_time, path=path,fuzzy_search=fuzzy_search)
    #     result_list = []
    #     grouped = groupby(case_data, key=lambda x: x["case_key"])
    #
    #     for case_key, group in grouped:
    #         dic1 = dict()
    #         dic1["case_key"] = case_key
    #         dic1["case_status"] = "success"
    #         dic1["remarks"] = None
    #         c_lis = list()
    #         for item1 in group:
    #             if dic1["remarks"] is None:
    #                 dic1["remarks"] = item1.remarks
    #             if "precheck" in item1.request_url:
    #                 dic1["sql"] = json.loads(item1.request_param).get("sql")
    #             if item1.case_status == 1 and dic1["case_status"] == "success":
    #                 dic1["case_status"] = "fail"
    #             if is_empty(path):
    #                 c_lis.append(item1)
    #             else:
    #                 if item1.request_url == path:
    #                     c_lis.append(item1)
    #         dic1["child_item"] = c_lis
    #         result_list.append(dic1)
    #     return {"total_count": case_count[0], "cases": result_list}

    @staticmethod
    async def get_cases(suite_key: str, plan_key: str, current_page: int = 1, current_count: int = 30, path: str = None,
                        status: str = None, s_time: str = None, e_time: str = None, fuzzy_search: str = None,
                        case_key: str = None, failure_category: str = None):
        if not is_empty(failure_category):
            case_keys, total_count = await ApiReportsDao.get_case_keys_by_failure_category(
                suite_key, plan_key, failure_category, current_page, current_count
            )
        else:
            case_keys, total_count = await ApiReportsDao.get_paginated_case_keys(
                suite_key, plan_key, current_page, current_count, path, s_time, e_time, fuzzy_search, status, case_key
            )
        print(f"case_keys: {case_keys}")
        if not case_keys:
            return {"total_count": total_count, "cases": []}
        detail_resp = await ApiReportsDao.get_case_steps(suite_key, plan_key, case_keys)
        all_steps = [hit["_source"] for hit in detail_resp["hits"]["hits"]]
        grouped_steps = defaultdict(list)
        case_status_map = {}  # case_key -> status
        for step in all_steps:
            ck = step["case_key"]
            grouped_steps[ck].append(step)
            if ck not in case_status_map:
                case_status_map[ck] = 0
            if (
                step.get("assert_res_sign") == "整体断言:失败"
                or step.get("case_status") == 1
            ):
                case_status_map[ck] = 1
        case_map = await ApiReportsDao.get_case_datas(suite_key, plan_key, case_keys)
        result_list = []
        for ck in case_keys:  # 用第一步返回的顺序，保证分页稳定
            case_info = case_map.get(ck, {
                "suite_key": suite_key,
                "plan_key": plan_key,
                "case_key": ck,
                "raw_case_status": None,
                "remarks": None,
                "sum_zentao_status": "未提交",
                "created_at": None,
                "updated_at": None,
            })
            raw_case_status = case_info.get("raw_case_status")
            if raw_case_status in (0, 1):
                case_info["case_status"] = "success" if raw_case_status == 0 else "fail"
            else:
                case_info["case_status"] = "success" if case_status_map.get(ck, 0) == 0 else "fail"
            steps = grouped_steps.get(ck, [])
            for step in steps:
                if "step_id" in step and isinstance(step["step_id"], (int, float)):
                    step["step_id"] = str(step["step_id"])  # 转成字符串
                if "user_variables" in step and isinstance(step["user_variables"], dict):
                    step["user_variables"] = json.dumps(step["user_variables"], ensure_ascii=False)
                request_url = step.get("request_url") or ""
                if isinstance(request_url, str) and "precheck" in request_url:
                    req_param = step.get("request_param")
                    if isinstance(req_param, str):
                        param_dict = json.loads(req_param)
                    elif isinstance(req_param, dict):
                        param_dict = req_param
                    else:
                        param_dict = {}
                    sql_value = param_dict.get("sql") if isinstance(param_dict, dict) else None
                    if sql_value is not None:
                        case_info["sql"] = sql_value
                        case_info["sql_permission"] = "未匹配到权限，可能为铺底数据"

                        user_variables = step.get("user_variables")
                        if isinstance(user_variables, str):
                            try:
                                user_variables = json.loads(user_variables)
                            except json.JSONDecodeError:
                                user_variables = {}
                        if not isinstance(user_variables, dict):
                            user_variables = {}

                        username = user_variables.get("exec_username")
                        dbtype = user_variables.get("dbtype")
                        if (
                            isinstance(sql_value, str) and sql_value
                            and isinstance(username, str) and username.strip()
                            and dbtype is not None and str(dbtype).strip()
                        ):
                            sql_permission = await ApiReportsDao.get_sql_permission(
                                username=username.strip(),
                                dbtype=str(dbtype).strip(),
                                sql_value=sql_value,
                            )
                            if sql_permission:
                                case_info["sql_permission"] = sql_permission
            case_info["child_item"] = grouped_steps.get(ck, [])
            result_list.append(case_info)
        return {"total_count": total_count, "cases": result_list}


    @staticmethod
    async def get_path_select(suite_key: str, plan_key: str):
        res = await ApiReportsDao.get_case_path_select(suite_key, plan_key)
        data = [ {"path": item} for item in res]
        return data

    @staticmethod
    async def edit_case(suite_key: str, plan_key: str, case_key:str, remarks:str):
        res = await ApiReportsDao.edit_case(suite_key, plan_key, case_key, remarks)
        return res

    # @staticmethod
    # async def submit_zentao(suite_key: str, plan_key: str):
    #     res_data = await ApiReportsDao.submit_zentao(suite_key, plan_key)
    #     result_list = []
    #     grouped = groupby(res_data, key=lambda x: x["case_key"])
    #     for case_key, group in grouped:
    #         dic1 = dict()
    #         dic1["case_key"] = case_key
    #         dic1["case_status"] = "失败"
    #         dic1["case_step_name"] = ''
    #         dic1["step_details"] = ''
    #         for item1 in group:
    #             if "plan_name" not in dic1:
    #                 dic1["plan_name"] = item1.plan_name
    #             dic1["case_step_name"] = dic1.get("case_step_name") + item1.step_name
    #             dic1["case_env"] = item1.user_variables
    #             dic1["step_details"] = f"""
    #             {dic1.get("step_details")}<p></p><p>步骤:<p>{item1.step_id}</p><p>请求接口:</p>
    #             <p>{item1.request_url}</p><p>请求参数:</p><p>{item1.request_param}</p><p>真实返回:</p><p>{item1.real_response}</p><p>该步骤的期望:</p><p>{item1.assert_res_details}</p>
    #             """
    #         result_list.append(dic1)
    #     async with httpx.AsyncClient() as client:
    #         interface_prefix = "http://192.168.1.212/zentao/api.php/v1"
    #         response = await client.post(
    #             url= f"{interface_prefix}/tokens",
    #             json={"account": "wcheng.luo", "password": "luowencheng"},
    #             timeout=10  # 超时时间（可选）
    #         )
    #         token = response.json().get("token")
    #         for index in range(0,1):
    #             p_data = {
    #                 "branch": 0,
    #                 "title": f'【接口自动化】[{result_list[index].get("plan_name")}][{result_list[index].get("case_key")}][{result_list[index].get("case_step_name")}][{result_list[index].get("case_status")}]',
    #                 "severity": 3,
    #                 "pri": 3,
    #                 "steps": f'<p>前置条件: {result_list[index].get("case_env")}</p><p></p><p>详情:</p>{result_list[index].get("step_details")}</p>',
    #                 "type": "codeerror",
    #                 "openedBuild": [
    #                     "trunk"
    #                 ]
    #             }
    #             response = await client.post(
    #                 url=f"{interface_prefix}/products/20/bugs",
    #                 json=p_data,
    #                 headers = {
    #                     "Content-Type": "application/json",  # 可加（但 json 参数会自动加，冗余）
    #                     "token": token
    #                 }
    #             )
    #     return {}

    @staticmethod
    async def monitor_report(start_time:int, end_time:int):
        res = await ApiReportsDao.monitor_report(start_time, end_time)
        print(f"监控数据{res}")
        # grouped = defaultdict(list)
        monitor_data = {}
        metrics = []
        alerts = []
        count = 0
        for item in res:
            metrics.append(
                {
                    "timestamp": item.get("created_at"),
                    "container": item.get("container_name"),
                    "cpu": item.get("cpu_usage"),
                    "mem": item.get("mem_percent"),
                    "io": item.get("blkio_bytes"),
                    "lock": item.get("lock_wait"),
                    "alert": {
                      "has": 'false' if item.get("trigger_time",'无') == '无' else 'true',
                      "flameGraphUrl": item.get("file_path")
                    }
                }
            )
            if item.get("trigger_time",'无') != '无':
                alerts.append({
                    "id": f'id-{count}',
                    "timestamp": item.get("trigger_time"),
                    "container": item.get("container_name"),
                    "cpu": item.get("cpu_usage"),
                    "mem": item.get("mem_percent"),
                    "io": item.get("blkio_bytes"),
                    "lock": item.get("lock_wait"),
                    "type": item.get("event_type"),
                    "flameGraphUrl": item.get("file_path"),
                })
                count = count + 1
        monitor_data["metrics"] = metrics
        monitor_data["alerts"] = alerts
        return monitor_data

    @staticmethod
    async def get_api_case_ai_analyse(suite_key: str, plan_key: str, case_key: str):
        res = await ApiReportsDao.get_case_ai_analyse(suite_key, plan_key, case_key)
        print(res)
        return {"message": res[0].get("ai_analyse") if res[0].get("ai_analyse") is not None and res[0].get("ai_analyse") !='' else ""}

    @staticmethod
    async def edit_case_ai_analyse(suite_key: str, plan_key: str, case_key:str, ai_analyse:List):
        res = await ApiReportsDao.edit_case_ai_analyse(suite_key, plan_key, case_key, json.dumps(ai_analyse, ensure_ascii=False))
        return res

    @staticmethod
    async def submit_zentao(suite_key: str, plan_key: str, case_data: dict, plan_name: str, user_key: str):
        # print(case_data)
        test_plan = await ApiReportsDao.get_test_plan(suite_key, plan_key)
        if not test_plan:
            return {"msg": "未找到对应执行计划"}
        if is_empty(test_plan.zentao_product_id):
            return {"msg": "当前接口项目未绑定禅道产品，无法提交Bug"}
        zentao_user = await ZentaoUserDao.get_zentao_one_user(user_key)
        if not zentao_user:
            return {"msg": "当前用户未绑定禅道账号，无法提交Bug"}
        base_url = "https://api.xiaomimimo.com/v1"
        system_prompt = """你是一个专业的测试工程师，请将以下自动化测试数据转换为禅道Bug报告格式。
            你只需要提取步骤（第一步:通过|失败，第二步...），结果，期望, 严格按照{"title": "","content":{"step":"","result":"","expect":""}} 的格式，
        """
        client = AsyncOpenAI(
            api_key="sk-cd77ajuzuod7rua8nlfn6kghcecssom1cejf23l2cu8f3crf",
            base_url=base_url,
            timeout=240.0
        )
        # completion = await client.chat.completions.create(model="deepseek-v4-flash",messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": json.dumps(case_data)}], stream=False) # type: ignore
        completion = await client.chat.completions.create(model="mimo-v2.6-flash", # type: ignore
                                                          messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": json.dumps(case_data)}],
                                                          temperature=0.7,
                                                          stream=False)  # type: ignore
        result_content = completion.choices[0].message.content.strip()

        if result_content.startswith("```json"):
            result_content = result_content.replace("```json", "").replace("```", "").strip()
        if result_content.startswith("```"):
            result_content = result_content.replace("```", "").strip()
        print(type(result_content))
        print(f"清洗后{result_content}")
        bug_dict = json.loads(result_content)
        content = bug_dict.get("content")
        print(f"内容的类型{type(content)}")

        sql_text = case_data.get("sql", "")

        zentao_content = (
            f"<p>[步骤]</p>\r\n<p>{content.get('step')}</p>\r\n"
            f"<p>[结果]</p>\r\n<p>{content.get('result')}</p>\r\n"
            f"<p>[期望]</p>\r\n<p>{content.get('expect')}</p>\r\n"
            f"<p>--</p>\r\n"
            f"<p>执行SQL：</p>\r\n</p>\r\n<pre><code>{sql_text}</code></pre>"
            f"<p>完成执行记录：</p>\r\n</p>\r\n<pre><code>{case_data}</code></pre>"
        )

        json_data = {
            "branch": 0,
            "title": f'【{plan_name}-接口自动化】{case_data.get("sql", "")[:30]},{content.get("result")[0:30]} ',
            "severity": 3,
            "pri": 3,
            "steps": zentao_content,
            "type": "codeerror",
            "openedBuild": [
                "trunk"
            ]
        }
        z_client = ZentaoClient(zentao_user[0].get("zentao_username"), zentao_user[0].get("zentao_password"))
        token = await z_client.get_token()
        bug_res = await z_client.create_bug(token, test_plan.zentao_product_id, json_data)
        if bug_res.get("msg") == "创建bug成功" and case_data.get("case_key"):
            await ApiReportsDao.update_case_zentao_status(
                suite_key, plan_key, case_data.get("case_key"), "已提交"
            )
            bug_res["sum_zentao_status"] = "已提交"
        return bug_res
