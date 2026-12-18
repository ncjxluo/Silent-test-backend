import unittest
from unittest.mock import AsyncMock, patch

from app.mcp.server import api_report_get_case_steps, api_report_list_failed_cases


class McpApiReportsTest(unittest.IsolatedAsyncioTestCase):
    async def test_list_status_filters_and_actual_case_status(self):
        with patch("app.mcp.server.ApiReportsDao.get_paginated_case_keys", new_callable=AsyncMock) as keys, \
             patch("app.mcp.server.ApiReportsDao.get_case_datas", new_callable=AsyncMock) as data:
            keys.return_value = (["success", "failed"], 2)
            data.return_value = {"success": {"raw_case_status": 0}, "failed": {"raw_case_status": 1}}
            for status, expected in (("failed", "1"), ("success", "0"), ("all", None)):
                result = await api_report_list_failed_cases("suite", "plan", status=status)
                self.assertEqual(keys.await_args.kwargs["case_status"], expected)
                self.assertEqual([case["case_status"] for case in result["cases"]], ["success", "fail"])
            await api_report_list_failed_cases("suite", "plan")
            self.assertEqual(keys.await_args.kwargs["case_status"], "1")

    async def test_steps_include_page_sql_permission(self):
        steps = [{"step_id": 1, "request_url": "/precheck", "request_param": '{"sql":"select 1"}',
                  "user_variables": '{"exec_username":" db_instance_user ","dbtype":"mysql"}'}]
        with patch("app.mcp.server._get_case_steps", new_callable=AsyncMock, return_value=steps), \
             patch("app.mcp.server.ApiReportsDao.get_case_datas", new_callable=AsyncMock,
                   return_value={"case": {"raw_case_status": 0}}), \
             patch("app.services.ifaceauto.api_reports.ApiReportsDao.get_sql_permission", new_callable=AsyncMock,
                   return_value="SELECT") as permission:
            result = await api_report_get_case_steps("suite", "plan", "case")
            self.assertEqual(result["case"]["case_status"], "success")
            self.assertEqual(result["case"]["sql_permission"], "SELECT")
            permission.assert_awaited_once_with(username="db_instance_user", dbtype="mysql", sql_value="select 1")
            permission.return_value = None
            result = await api_report_get_case_steps("suite", "plan", "case")
            self.assertEqual(result["case"]["sql_permission"], "未匹配到权限，可能为铺底数据")

    async def test_missing_sql_or_variables(self):
        with patch("app.mcp.server._get_case_steps", new_callable=AsyncMock) as steps, \
             patch("app.mcp.server.ApiReportsDao.get_case_datas", new_callable=AsyncMock, return_value={}), \
             patch("app.services.ifaceauto.api_reports.ApiReportsDao.get_sql_permission", new_callable=AsyncMock) as permission:
            steps.return_value = [{"step_id": 1, "request_url": "/other"}]
            result = await api_report_get_case_steps("suite", "plan", "case")
            self.assertNotIn("sql_permission", result["case"])
            self.assertIsNone(result["case"]["case_status"])
            steps.return_value = [{"step_id": 1, "request_url": "/precheck", "request_param": {"sql": "select 1"}}]
            result = await api_report_get_case_steps("suite", "plan", "case")
            self.assertEqual(result["case"]["sql_permission"], "未匹配到权限，可能为铺底数据")
            permission.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
