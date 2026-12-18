"""主机模板的离线接口测试。拦截数据库会话和操作日志，只编译 MySQL 语句。"""
import asyncio
import unittest
from contextlib import ExitStack
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.dialects import mysql

from app.api.v1.host_management.host_maintain import router
from app.core.dependencies import get_current_user
from app.dao.host_management import host_maintain_dao


class HostTemplateTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch("app.utils.str_operation_decorator._record_operation_log_safely", new_callable=AsyncMock))
        session = stack.enter_context(patch.object(host_maintain_dao, "async_session"))
        self.db = session.return_value.__aenter__.return_value
        self.db.add = MagicMock()
        self.result = MagicMock()
        self.db.execute = AsyncMock(return_value=self.result)
        self.db.commit = AsyncMock()
        app = FastAPI()
        app.include_router(router, prefix="/host_maintain")
        app.dependency_overrides[get_current_user] = lambda: "caller"
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test/host_maintain/")
        self.addAsyncCleanup(self.client.aclose)
        self.body = {"template_name": " 测试模板 ", "script_content": "#!/bin/bash\n\n# 示例\n"}

    async def asyncTearDown(self):
        await asyncio.sleep(0)

    def statement(self):
        query = self.db.execute.await_args.args[0]
        return str(query.compile(dialect=mysql.dialect(), compile_kwargs={"literal_binds": True}))

    async def test_menu_required(self):
        self.result.first.return_value = None
        response = await self.client.post("add_template", json=self.body)
        self.assertEqual(response.status_code, 404)
        self.assertIn("hostmaintenance", self.statement())
        self.db.add.assert_not_called()

    async def test_create_and_validate(self):
        for invalid in ({"user_key": "other"}, {"is_public": 2}, {"template_key": "forged"},
                        {"script_content": "   "}, {"work_dir": "relative"}, {"template_name": " "}):
            response = await self.client.post("add_template", json={**self.body, **invalid})
            self.assertGreaterEqual(response.status_code, 400)
        self.db.add.assert_not_called()
        response = await self.client.post("add_template", json=self.body)
        template = self.db.add.call_args.args[0]
        self.assertEqual(response.json()["data"]["template_key"], template.template_key)
        self.assertEqual((template.user_key, template.is_public, template.template_name), ("caller", 0, "测试模板"))
        self.assertEqual(template.script_content, self.body["script_content"])
        self.db.commit.assert_awaited_once()

    async def test_list_and_detail_access(self):
        self.result.scalar_one.return_value = 0
        self.result.mappings.return_value.all.return_value = []
        for scope in (0, 1):
            response = await self.client.get("get_template", params={"is_public": scope})
            self.assertEqual(response.json()["data"]["templates"], [])
            sql = self.statement()
            where = sql.split("WHERE")[1]
            self.assertIn(f"is_public = {scope}", where)
            self.assertIn("is_delete = 0", where)
            self.assertEqual("user_key = 'caller'" in where, scope == 0)
            self.assertNotIn("script_content", sql)

        self.result.scalar_one_or_none.return_value = host_maintain_dao.Template(
            user_key="other", template_key="team", is_public=1, **self.body
        )
        response = await self.client.get("get_template_detail", params={"template_key": "team"})
        detail = response.json()["data"]
        self.assertFalse(detail["is_owner"])
        self.assertNotIn("user_key", detail)
        self.assertIn("user_key = 'caller' OR str_host_maintain_template.is_public = 1", self.statement())
        self.result.scalar_one_or_none.return_value = None
        response = await self.client.get("get_template_detail", params={"template_key": "private"})
        self.assertEqual(response.status_code, 404)

    async def test_only_owner_may_publish_edit_or_delete(self):
        key = {"template_key": "item"}
        for route, fields in (("edit_template", {**self.body, "is_public": 1}), ("del_template", {})):
            for matched in (0, 1):
                self.result.rowcount = matched
                response = await self.client.post(route, json={**fields, **key})
                self.assertEqual(response.status_code, 200 if matched else 404)
                change, where = self.statement().split("WHERE")
                self.assertIn("template_key = 'item'", where)
                self.assertIn("user_key = 'caller'", where)
                self.assertIn("is_delete = 0", where)
                self.assertNotIn("user_key=", change)
                self.assertIn("is_delete=1" if route == "del_template" else "is_public=1", change)
