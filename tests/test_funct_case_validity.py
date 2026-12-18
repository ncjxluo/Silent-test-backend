"""功能用例有效性回归。仅使用内存 SQLite 和进程内 HTTP，隔离禅道与系统日志。"""
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlmodel import Session, SQLModel, select

from app.api.v1.test_resource.funct_testcase import router
from app.core.dependencies import get_current_user
from app.dao.test_resource import funct_testcase_dao as dao
from app.services.test_resource.funct_testcase_services import FunctCaseService


class CaseValidityTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        self.addCleanup(self.engine.dispose)
        SQLModel.metadata.create_all(self.engine, tables=[
            model.__table__ for model in (
                dao.StrFunctCase, dao.StrFunctCaseVersion, dao.StrFunctFolder,
                dao.StrFunctCaseSet, dao.StrSysUser,
            )
        ])

        @asynccontextmanager
        async def session_factory():
            with Session(self.engine, expire_on_commit=False) as session:
                yield SimpleNamespace(
                    execute=AsyncMock(side_effect=session.execute), add=session.add,
                    flush=AsyncMock(side_effect=session.flush), commit=AsyncMock(side_effect=session.commit),
                )

        self.enterContext(patch.object(dao, "async_session", session_factory))
        self.enterContext(patch("app.utils.str_operation_decorator._record_operation_log_safely", new_callable=AsyncMock))
        self.sync = self.enterContext(patch.object(FunctCaseService, "_sync_cases_to_zentao"))
        self.client_class = self.enterContext(patch("app.services.test_resource.funct_testcase_services.ZentaoClient"))
        app = FastAPI()
        app.include_router(router, prefix="/funct_testcase")
        app.dependency_overrides[get_current_user] = lambda: "operator"
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

        with Session(self.engine) as session:
            for key, status in [("a", "定稿"), ("b", "定稿"), ("draft", "草稿"), ("old", "废弃")]:
                session.add(dao.StrFunctCase(
                    funct_case_key=key, funct_case_status=status, funct_case_name=key,
                    funct_project_key="p", funct_branch_key="b", funct_folder_key=key,
                    funct_case_step="[]", user_key="author", latest_zentao_case_id="123",
                    zentao_sync_status="已同步", zentao_execution_status="通过",
                    zentao_execution_raw_json='{"results":[]}', current_version_key="v-" + key,
                ))
            session.commit()

    @staticmethod
    def item(key):
        return {"funct_case_key": key, "funct_folder_key": key, "base_version_key": "v-" + key}

    async def change(self, items, action="invalidate", **options):
        payload = dict(funct_project_key="p", funct_branch_key="b", action=action, items=items)
        response = await self.client.post("/funct_testcase/change_case_validity", json={**payload, **options})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["data"]

    async def test_batch_round_trip_is_local_and_versioned(self):
        items = [self.item("a"), self.item("b")]
        self.assertEqual((await self.change(items, reason="需求变更"))["changed_count"], 2)
        for target in items:
            row = await dao.FunctTestCaseDao.get_funct_case_by_key(target["funct_case_key"])
            self.assertEqual(row.funct_case_status, "失效")
            self.assertIsNone(row.deprecated_by)
            self.assertIsNone(row.deprecated_reason)
            target["base_version_key"] = row.current_version_key
            self.assertEqual((await FunctCaseService._sync_single_case_to_zentao(row, "operator"))["result"], "skip")
            self.assertEqual((await FunctCaseService._sync_single_case_execution_status(row, "operator"))["result"], "skip")

        self.assertEqual((await self.change(items, "reactivate"))["changed_count"], 2)
        with Session(self.engine) as session:
            row = session.get(dao.StrFunctCase, "a")
            self.assertEqual(row.funct_case_status, "定稿")
            self.assertEqual((row.latest_zentao_case_id, row.zentao_sync_status, row.zentao_execution_status),
                             ("123", "已同步", "通过"))
            self.assertEqual(row.zentao_execution_raw_json, '{"results":[]}')
            version = dao.StrFunctCaseVersion
            versions = session.exec(select(version).where(version.funct_case_key == "a").order_by(version.version_no)).all()
            self.assertEqual([(v.version_type, v.status, v.created_by) for v in versions],
                             [("invalidated", "invalid", "operator"), ("reactivated", "final", "operator")])
            self.assertIn("需求变更", versions[0].change_reason)
            self.assertEqual(row.current_version_key, versions[1].case_version_key)
        self.sync.assert_not_awaited()
        self.client_class.assert_not_called()

    async def test_conflict_scope_and_ineligible_status(self):
        for override in ({"funct_project_key": "other"}, {"funct_branch_key": "other"}):
            self.assertEqual((await self.change([self.item("a")], **override))["changed_count"], 0)
        for override in ({"funct_folder_key": "other"}, {"base_version_key": "stale"}):
            self.assertEqual((await self.change([{**self.item("a"), **override}]))["changed_count"], 0)
        result = await self.change([self.item(k) for k in ("a", "draft", "old")])
        self.assertEqual(result["changed_count"], 1)
        self.assertEqual([f["funct_case_key"] for f in result["failures"]], ["draft", "old"])
        self.assertEqual((await self.change([self.item("a")]))["changed_count"], 0)
        self.assertEqual((await self.change([self.item("a")], "reactivate"))["changed_count"], 0)
        self.assertEqual((await self.change([self.item("old")], "reactivate"))["changed_count"], 0)
        await FunctCaseService.edit_funct_case({"funct_case_key": "a", "funct_case_status": "定稿"}, "operator")
        await FunctCaseService.del_funct_case("p", "b", "a", "a", "123", "operator")
        self.assertEqual((await dao.FunctTestCaseDao.get_funct_case_by_key("a")).funct_case_status, "失效")
        self.sync.assert_not_awaited()

    async def test_list_order_filter_cleanup_and_execution_scope(self):
        await self.change([self.item("a")])
        rows = await dao.FunctTestCaseDao.get_funct_cases("p", "b", ["a", "b", "draft", "old"], 2, 2)
        self.assertEqual([r["funct_case_status"] for r in rows], ["失效", "废弃"])
        result = await FunctCaseService.get_funct_cases("p", "b", "a", 1, 15, funct_case_status="失效")
        self.assertEqual(result["total_count"], 1)
        candidates = await dao.FunctTestCaseDao.get_deprecated_zentao_cleanup_candidates("p", "b")
        self.assertEqual([r[0].funct_case_key for r in candidates], ["old"])
        synced = await dao.FunctTestCaseDao.get_branch_cases_for_execution_sync("p", "b")
        self.assertEqual({r.funct_case_key for r in synced}, {"b", "draft"})
        await FunctCaseService.del_funct_case("p", "b", "b", "b", "123", "operator")
        candidates = await dao.FunctTestCaseDao.get_deprecated_zentao_cleanup_candidates("p", "b")
        self.assertEqual({r[0].funct_case_key for r in candidates}, {"old", "b"})

    async def test_normal_edit_sync_and_restore_after_existing_version(self):
        self.sync.return_value = {"sync_status": "已同步"}
        result = await FunctCaseService.edit_funct_case({
            "funct_case_key": "a", "funct_case_status": "定稿", "funct_case_name": "改名",
            "funct_case_step": "[]", "funct_case_priority": 1,
        }, "operator")
        self.assertEqual(result["msg"], "编辑成功")
        self.sync.assert_awaited_once_with(
            ["a"], "operator", trigger_source="page", trigger_action="save_final", sync_scope="single_case"
        )
        for action in ("invalidate", "reactivate"):
            row = await dao.FunctTestCaseDao.get_funct_case_by_key("a")
            item = {**self.item("a"), "base_version_key": row.current_version_key}
            self.assertEqual((await self.change([item], action))["changed_count"], 1)
        self.sync.assert_awaited_once()
        with Session(self.engine) as session:
            version = dao.StrFunctCaseVersion
            versions = session.exec(select(version).order_by(version.version_no)).all()
            self.assertEqual([v.version_no for v in versions], [1, 2, 3])
            self.assertEqual([v.status for v in versions], ["final", "invalid", "final"])
            self.assertTrue(all(v.funct_case_name == "改名" for v in versions))

    async def test_reject_duplicate_targets_and_unknown_action(self):
        for action, items in [("invalidate", [self.item("a")] * 2), ("delete", [self.item("a")])]:
            response = await self.client.post("/funct_testcase/change_case_validity", json={
                "funct_project_key": "p", "funct_branch_key": "b", "action": action, "items": items,
            })
            self.assertEqual(response.status_code, 422)
        self.assertEqual((await dao.FunctTestCaseDao.get_funct_case_by_key("a")).funct_case_status, "定稿")
