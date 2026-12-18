# -*- coding: utf-8 -*-
"""master 创建与接口回归；SQLite 验证业务，独立 MySQL 库验证真实行锁。"""

import asyncio
import os
import unittest
import uuid
from contextlib import ExitStack
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import MetaData, create_engine, func, select
from sqlalchemy.dialects import mysql
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import registry
from sqlmodel import Session, SQLModel

from app.api.v1.test_resource.funct_testcase import router
from app.core.dependencies import get_current_user
from app.dao.test_resource import funct_testcase_dao as dao_module
from app.dao.test_resource.funct_testcase_dao import FunctTestCaseDao
from app.models.str_funct_branch import StrFunctBranch
from app.models.str_funct_project import StrFunctProject
from app.services.test_resource.funct_testcase_services import FunctCaseService


class AsyncSQLiteSession:
    """用真实 SQLite 查询验证 DAO；不将 SQLite 的行为当作 MySQL 行锁验证。"""

    def __init__(self, engine, statements):
        self.session = Session(engine, expire_on_commit=False)
        self.statements = statements

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.session.close()

    async def execute(self, statement):
        self.statements.append(statement)
        return self.session.execute(statement)

    def add(self, value):
        self.session.add(value)

    async def commit(self):
        self.session.commit()


class FunctMasterBranchTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine, tables=[
            StrFunctProject.__table__, StrFunctBranch.__table__,
        ])
        self.statements = []
        self.patches = ExitStack()
        self.patches.enter_context(patch.object(
            dao_module, "async_session",
            side_effect=lambda: AsyncSQLiteSession(self.engine, self.statements),
        ))
        self.patches.enter_context(patch(
            "app.utils.str_operation_decorator._record_operation_log_safely",
            new_callable=AsyncMock,
        ))
        self.app = FastAPI()
        self.app.include_router(router, prefix="/api/v1/funct_testcase")
        self.app.dependency_overrides[get_current_user] = lambda: "test-user"

    async def asyncTearDown(self):
        await asyncio.sleep(0)  # 等待装饰器的异步日志任务结束。
        self.patches.close()
        self.engine.dispose()

    def add_project(self, key="project-a", deleted=0):
        with Session(self.engine) as session:
            session.add(StrFunctProject(
                funct_project_key=key, funct_project_name=key, is_delete=deleted,
            ))
            session.commit()

    def add_branch(self, key="original", name="master", project="project-a", deleted=0):
        with Session(self.engine) as session:
            session.add(StrFunctBranch(
                funct_branch_key=key, funct_project_key=project,
                funct_branch_name=name, is_default=0, is_delete=deleted,
            ))
            session.commit()

    def branch_count(self):
        with Session(self.engine) as session:
            return session.execute(select(func.count()).select_from(StrFunctBranch)).scalar_one()

    async def request(self, payload):
        async with AsyncClient(transport=ASGITransport(app=self.app), base_url="http://test") as client:
            return await client.post("/api/v1/funct_testcase/add_funct_case_branch", json=payload)

    async def test_project_creation_does_not_create_master(self):
        result = await FunctCaseService.add_funct_case_project("DC", "test", 0, "11", "DC")
        self.assertEqual(result["msg"], "新增成功")
        self.assertEqual(self.branch_count(), 0)

    async def test_create_once_and_repeat_preserves_original_uuid(self):
        self.add_project()
        first = await self.request({"funct_project_key": "project-a"})
        self.assertEqual(first.status_code, 200)
        body = first.json()
        self.assertEqual(body["status"], 0)
        self.assertTrue(body["data"]["created"])
        branch = body["data"]["branch"]
        uuid.UUID(branch["funct_branch_key"])
        self.assertEqual(branch["funct_branch_name"], "master")
        self.assertEqual(branch["is_default"], 1)
        second = (await self.request({"funct_project_key": "project-a"})).json()
        self.assertFalse(second["data"]["created"])
        self.assertEqual(second["data"]["branch"], branch)
        self.assertEqual(self.branch_count(), 1)

    async def test_existing_master_name_and_default_are_preserved(self):
        self.add_project()
        self.add_branch(name=" MaStEr ")
        result = await FunctCaseService.add_funct_case_branch("project-a")
        self.assertEqual(result, {"created": False, "branch": {
            "funct_branch_key": "original", "funct_branch_name": " MaStEr ", "is_default": 0,
        }})
        self.assertEqual(self.branch_count(), 1)

    async def test_deleted_master_and_other_projects_do_not_block_creation(self):
        self.add_project()
        self.add_branch(key="deleted", deleted=1)
        self.add_branch(key="other-master", project="project-b")
        result = await FunctCaseService.add_funct_case_branch("project-a")
        self.assertTrue(result["created"])
        branches = await FunctTestCaseDao.get_funct_case_branch("project-a")
        self.assertEqual([row["funct_branch_key"] for row in branches], [result["branch"]["funct_branch_key"]])

    async def test_missing_or_deleted_project_creates_nothing(self):
        self.add_project(key="deleted-project", deleted=1)
        for project in ("missing", "deleted-project"):
            with self.subTest(project=project):
                response = await self.request({"funct_project_key": project})
                self.assertNotEqual(response.json()["status"], 0)
                self.assertIsNone(response.json()["data"])
        self.assertEqual(self.branch_count(), 0)

    async def test_ambiguous_master_is_rejected_without_inserting(self):
        self.add_project()
        self.add_branch(key="one")
        self.add_branch(key="two", name="MASTER")
        response = await self.request({"funct_project_key": "project-a"})
        self.assertNotEqual(response.json()["status"], 0)
        self.assertIn("多个有效 master", response.json()["message"])
        self.assertEqual(self.branch_count(), 2)

    async def test_request_rejects_blank_project_and_client_branch_settings(self):
        for payload in (
            {}, {"funct_project_key": "   "},
            {"funct_project_key": "p", "funct_branch_name": "release"},
            {"funct_project_key": "p", "funct_branch_key": "client-uuid"},
            {"funct_project_key": "p", "is_default": 0},
        ):
            with self.subTest(payload=payload):
                self.assertEqual((await self.request(payload)).status_code, 422)
        self.assertEqual(self.branch_count(), 0)

    async def test_request_requires_authentication(self):
        self.app.dependency_overrides.clear()
        self.assertEqual((await self.request({"funct_project_key": "project-a"})).status_code, 401)

    async def test_database_failure_is_logged_and_not_reported_as_success(self):
        with patch.object(FunctTestCaseDao, "create_master_branch_if_absent", side_effect=RuntimeError("test DB error")):
            with self.assertLogs("app.services.test_resource.funct_testcase_services", level="ERROR"):
                body = (await self.request({"funct_project_key": "project-a"})).json()
        self.assertNotEqual(body["status"], 0)
        self.assertNotIn("test DB error", body["message"])

    async def test_failed_commit_rolls_back_inserted_branch(self):
        self.add_project()

        async def fail_commit(adapter):
            adapter.session.flush()
            raise RuntimeError("commit failed")

        with patch.object(AsyncSQLiteSession, "commit", fail_commit):
            with self.assertLogs("app.services.test_resource.funct_testcase_services", level="ERROR"):
                body = (await self.request({"funct_project_key": "project-a"})).json()
        self.assertNotEqual(body["status"], 0)
        self.assertEqual(self.branch_count(), 0)

    async def test_project_lock_precedes_master_lock_in_mysql_queries(self):
        self.add_project()
        await FunctTestCaseDao.create_master_branch_if_absent("project-a", "new-master")
        queries = [str(stmt.compile(dialect=mysql.dialect())) for stmt in self.statements]
        self.assertEqual(len(queries), 2)
        self.assertIn("str_funct_project", queries[0])
        self.assertIn("str_funct_branch", queries[1])
        self.assertTrue(all("FOR UPDATE" in query for query in queries))


@unittest.skipUnless(os.getenv("STR_TEST_MYSQL_URL"), "未配置独立 STR_TEST_MYSQL_URL，跳过真实 MySQL 并发验证")
class FunctMasterBranchMySQLTest(unittest.IsolatedAsyncioTestCase):
    async def test_concurrent_requests_create_one_master(self):
        # 只允许显式指定的 str_test_* 数据库，不访问应用配置中的业务数据库。
        url = make_url(os.environ["STR_TEST_MYSQL_URL"])
        if url.drivername != "mysql+asyncmy" or not (url.database or "").startswith("str_test_"):
            self.fail("STR_TEST_MYSQL_URL 必须指向 mysql+asyncmy 的独立 str_test_* 数据库")
        engine = create_async_engine(url, echo=False)
        metadata = MetaData()
        suffix = uuid.uuid4().hex[:12]
        project_table = StrFunctProject.__table__.to_metadata(metadata, name=f"test_project_{suffix}")
        branch_table = StrFunctBranch.__table__.to_metadata(metadata, name=f"test_branch_{suffix}")
        for table in (project_table, branch_table):
            table.dialect_options["mysql"]["engine"] = "InnoDB"
        mappings = registry()
        project_model = type("TestProject", (), {})
        branch_model = type("TestBranch", (), {})
        mappings.map_imperatively(project_model, project_table)
        mappings.map_imperatively(branch_model, branch_table)
        sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        try:
            async with engine.begin() as conn:
                await conn.run_sync(metadata.create_all)
            async with sessions() as session:
                session.add(project_model(funct_project_key="project-a", funct_project_name="DC"))
                await session.commit()
            with patch.object(dao_module, "async_session", sessions), \
                 patch.object(dao_module, "StrFunctProject", project_model), \
                 patch.object(dao_module, "StrFunctBranch", branch_model):
                results = await asyncio.gather(*(
                    FunctTestCaseDao.create_master_branch_if_absent("project-a", str(uuid.uuid4()))
                    for _ in range(8)
                ))
            self.assertEqual(sum(result["created"] for result in results), 1)
            self.assertEqual(len({result["branch"]["funct_branch_key"] for result in results}), 1)
            async with sessions() as session:
                count = await session.scalar(select(func.count()).select_from(branch_table))
                self.assertEqual(count, 1)
        finally:
            async with engine.begin() as conn:
                await conn.run_sync(metadata.drop_all)
            mappings.dispose()
            await engine.dispose()


if __name__ == "__main__":
    unittest.main()
