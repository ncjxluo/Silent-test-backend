"""离线主机维护测试。拦截数据库、SSH 和操作日志，不执行脚本。"""
import asyncio
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.dialects import mysql

from app.api.v1.host_management.host_maintain import router
from app.core.dependencies import get_current_user
from app.dao.host_management import host_maintain_dao as dao
from app.services.host_management import host_maintain_service as service


class HostTaskTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch("app.utils.str_operation_decorator._record_operation_log_safely", new_callable=AsyncMock))
        session = stack.enter_context(patch.object(dao, "async_session"))
        self.db = session.return_value.__aenter__.return_value
        self.db.add = MagicMock()
        self.db.add_all = MagicMock()
        self.db.commit = AsyncMock()
        self.rows = MagicMock()
        self.db.execute = AsyncMock(return_value=self.rows)
        self.lookup = stack.enter_context(patch.object(service.ServerSettingDao, "get_virtual_machine_info"))
        self.lookup.return_value = [
            SimpleNamespace(virtual_key=k, virtual_name="host-" + k, virtual_ip_address="ip-" + k,
                            virtual_ip_port="22", virtual_username="tester", virtual_password="secret", is_delete=0)
            for k in ("A", "B")
        ]
        self.ssh = stack.enter_context(patch.object(service, "SSHSession", autospec=True))
        self.conn = self.ssh.return_value.get_conn.return_value
        self.conn.create_process = AsyncMock()
        self.conn.close = MagicMock()
        self.rows.scalar_one.side_effect = lambda: self.db.add.call_args.args[0]
        self.rows.rowcount = 1
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: "caller"
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test/")
        self.addAsyncCleanup(self.client.aclose)
        self.body = dict(task_name=" 测试 ", virtual_keys=["A", "B", "A"], script_content="# 示例\r\n")

    async def test_partial_and_snapshot(self):
        processes = [SimpleNamespace(stdout=SimpleNamespace(read=AsyncMock(side_effect=[b"ok", b""])),
                                     wait_closed=AsyncMock(), exit_status=code) for code in (0, 7)]
        self.conn.create_process.side_effect = processes
        response = await self.client.post("execute", json={**self.body, "work_dir": "/a b"})
        task = self.db.add.call_args.args[0]
        details = self.db.add_all.call_args.args[0]
        self.assertEqual(response.json()["data"]["task_key"], task.task_key)
        self.assertEqual([d.virtual_key for d in details], ["A", "B"])
        self.assertEqual((task.user_key, task.task_name, task.total_count), ("caller", "测试", 2))
        self.assertEqual((task.status, task.success_count, task.fail_count), ("partial", 1, 1))
        self.assertIsNotNone(task.finished_at)
        self.assertEqual(task.script_content, self.body["script_content"])
        self.assertEqual(self.conn.close.call_count, 2)
        command = self.conn.create_process.await_args
        self.assertEqual(command.args, ("bash -es",))
        self.assertEqual(command.kwargs["input"], "cd -- '/a b' || exit $?\n# 示例\n".encode())
        self.assertNotIn("secret", response.text)

    async def test_remote_and_output_limit(self):
        path = "/tmp/O'Reilly.sh"
        command = "bash -- '/tmp/O'\\''Reilly.sh' --check"
        script = {**self.body, "virtual_keys": ["A"], "script_type": "remote", "script_path": path,
                  "script_content": command}
        read = AsyncMock(side_effect=[b"123456", b"789", b""])
        self.conn.create_process.return_value = SimpleNamespace(
            stdout=SimpleNamespace(read=read), wait_closed=AsyncMock(), exit_status=0)
        with patch.object(service, "OUTPUT_LIMIT", 4):
            response = await self.client.post("execute", json=script)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.db.add.call_args.args[0].status, "success")
        self.assertEqual(self.conn.create_process.await_args.kwargs["input"],
                         command.replace("bash --", "bash -e --").encode())
        self.assertEqual(read.await_count, 3)
        self.assertTrue(self.db.execute.await_args.args[0].compile().params["output"].startswith("1234\n["))
        self.conn.create_process.side_effect = ConnectionError("secret")
        await self.client.post("execute", json={**script, "stop_on_error": 0})
        self.assertEqual(self.conn.create_process.await_args.args, ("bash -s",))
        self.assertEqual(self.conn.create_process.await_args.kwargs["input"], command.encode())
        self.assertNotIn("secret", self.db.execute.await_args.args[0].compile().params["error_message"])

    async def test_timeout_and_failure(self):
        self.ssh.return_value.get_conn.side_effect = [asyncio.TimeoutError(), OSError()]
        response = await self.client.post("execute", json=self.body)
        self.assertEqual(response.status_code, 200)
        task = self.db.add.call_args.args[0]
        self.assertEqual((task.status, task.fail_count), ("failed", 2))
        states = [call.args[0].compile().params["status"] for call in self.db.execute.await_args_list
                  if call.args[0].is_update]
        self.assertCountEqual(states, ["running", "running", "timeout", "failed"])

    async def test_batch_concurrency_and_no_replay(self):
        machines = [SimpleNamespace(**{**vars(self.lookup.return_value[0]), "virtual_key": str(i)})
                    for i in range(12)]
        self.lookup.return_value = machines
        running = peak = 0
        visits = []

        async def simulated_run(vm, script, stop_on_error, output):
            nonlocal running, peak
            visits.append(vm.virtual_key)
            running += 1
            peak = max(running, peak)
            await asyncio.sleep(0)
            running -= 1
            return 0

        keys = [vm.virtual_key for vm in machines]
        with patch.object(service.HostMaintainService, "run_bash", simulated_run):
            response = await self.client.post("execute", json={**self.body, "virtual_keys": keys})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(peak, 5)
        self.assertCountEqual(visits, keys)
        task = self.db.add.call_args.args[0]
        self.assertEqual(task.success_count, len(keys))
        self.assertFalse(await dao.HostMaintainDao.record_host(task.task_key, "completed", "running"))

    async def test_interruption_checks_last_activity(self):
        task = dao.Task(task_key="old", task_name="test", user_key="caller", total_count=2,
                        status="running", success_count=1)
        self.rows.scalar_one_or_none.return_value = task
        self.rows.first.return_value = (1,)
        await dao.HostMaintainDao.interrupt_task("old", task.created_at)
        self.assertEqual(task.status, "running")
        self.db.commit.assert_not_awaited()
        self.rows.first.return_value = None
        await dao.HostMaintainDao.interrupt_task("old", task.created_at)
        self.assertEqual(task.status, "interrupted")
        self.assertEqual(task.success_count, 1)
        self.assertIsNotNone(task.finished_at)
        sql = str(self.db.execute.await_args.args[0].compile(
            dialect=mysql.dialect(), compile_kwargs={"literal_binds": True}))
        self.assertIn("status IN ('pending', 'running')", sql)
        self.db.commit.assert_awaited_once()

    async def test_reject_before_submission(self):
        self.rows.scalar_one_or_none.return_value = None
        for fields in ({"virtual_keys": []}, {"virtual_keys": ["A", "missing"]}, {"work_dir": "relative"},
                       {"script_content": " "}, {"script_type": "remote", "script_path": "/wrong"},
                       {"user_key": "other"}, {"template_key": "private"}):
            response = await self.client.post("execute", json={**self.body, **fields})
            self.assertGreaterEqual(response.status_code, 400)
        self.rows.first.return_value = None
        response = await self.client.post("execute", json=self.body)
        self.assertEqual(response.status_code, 404)
        self.db.add.assert_not_called()
        self.ssh.assert_not_called()

    async def test_history_owner_and_detail_scope(self):
        self.rows.scalar_one.side_effect = None
        self.rows.scalar_one.return_value = 0
        self.rows.mappings.return_value.all.return_value = []
        response = await self.client.get("get_task")
        self.assertEqual(response.json()["data"]["total_count"], 0)
        query = self.db.execute.await_args.args[0]
        sql = str(query.compile(dialect=mysql.dialect(), compile_kwargs={"literal_binds": True}))
        self.assertIn("user_key = 'caller'", sql)
        self.assertNotIn("script_content", sql)
        self.rows.scalar_one_or_none.return_value = None
        response = await self.client.get("get_task_detail?task_key=other")
        self.assertEqual(response.status_code, 404)
        query = self.db.execute.await_args.args[0]
        sql = str(query.compile(dialect=mysql.dialect(), compile_kwargs={"literal_binds": True}))
        self.assertIn("user_key = 'caller'", sql)
        self.assertIn("task_key = 'other'", sql)
        task = dao.Task(task_key="own", task_name="test", user_key="caller", total_count=1, script_content="# script")
        host = dao.Detail(task_key="own", detail_key="one", virtual_key="A", virtual_name="a", virtual_ip_address="ip")
        self.rows.scalar_one_or_none.return_value = task
        self.rows.mappings.return_value.all.return_value = [host.model_dump()]
        self.rows.scalar_one.return_value = "output"
        response = await self.client.get("get_task_detail?task_key=own")
        self.assertEqual(response.json()["data"]["output"], "output")
        self.assertNotIn("user_key", response.text)
        query = self.db.execute.await_args.args[0]
        sql = str(query.compile(dialect=mysql.dialect(), compile_kwargs={"literal_binds": True}))
        self.assertIn("task_key = 'own'", sql)
        self.assertIn("detail_key = 'one'", sql)
        response = await self.client.get("get_task_detail?task_key=own&progress_only=true")
        self.assertEqual(response.json()["status"], 0)
        self.assertIsNone(response.json()["data"]["output"])
        self.assertIsNone(response.json()["data"]["script_content"])
        response = await self.client.get("get_task_detail?task_key=own&detail_key=other")
        self.assertEqual(response.status_code, 404)
