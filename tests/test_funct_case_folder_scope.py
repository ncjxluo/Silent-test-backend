# -*- coding: utf-8 -*-
"""功能用例模块汇总范围的回归测试。"""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.dao.test_resource import funct_testcase_dao
from app.schemas.test_resource.funct_testcase_schema import FunctCaseFoldersResponse
from app.services.test_resource.funct_testcase_services import FunctCaseService


class FunctCaseFolderScopeTest(unittest.TestCase):
    def setUp(self):
        self.folders = [
            SimpleNamespace(funct_folder_key="root", funct_folder_parent_key="0"),
            SimpleNamespace(funct_folder_key="child-a", funct_folder_parent_key="root"),
            SimpleNamespace(funct_folder_key="child-b", funct_folder_parent_key="root"),
            SimpleNamespace(funct_folder_key="grandchild", funct_folder_parent_key="child-a"),
        ]

    def test_parent_scope_contains_self_and_all_descendants(self):
        keys = FunctCaseService.collect_folder_scope(self.folders, "root", True)
        self.assertEqual(set(keys), {"root", "child-a", "child-b", "grandchild"})

    def test_leaf_scope_contains_only_leaf(self):
        keys = FunctCaseService.collect_folder_scope(self.folders, "child-b", True)
        self.assertEqual(keys, ["child-b"])

    def test_exact_scope_does_not_expand_descendants(self):
        keys = FunctCaseService.collect_folder_scope(self.folders, "root", False)
        self.assertEqual(keys, ["root"])


class FunctCaseFolderCountTest(unittest.IsolatedAsyncioTestCase):
    async def test_tree_counts_descendants_and_keeps_empty_and_same_name_folders(self):
        rows = [
            (SimpleNamespace(funct_folder_key=key, funct_folder_parent_key=parent,
                             funct_folder_name="同名模块"), count)
            for key, parent, count in [
                ("leaf", "child", 3), ("root", "0", 2), ("child", "root", 1),
                ("empty", "root", 0), ("other", "0", 4),
            ]
        ]
        with patch.object(funct_testcase_dao, "async_session") as factory:
            session = factory.return_value.__aenter__.return_value
            session.execute = AsyncMock(return_value=Mock(all=Mock(return_value=rows)))
            result = await FunctCaseService.get_funct_case_folders("project", "branch")
            session.execute.assert_awaited_once()

        root, other = FunctCaseFoldersResponse(**result).funct_case_folders
        self.assertEqual((root.case_count, other.case_count), (6, 4))
        self.assertEqual([child.case_count for child in root.children], [4, 0])
        self.assertEqual(root.children[0].children[0].case_count, 3)
        self.assertEqual(FunctCaseService.build_tree([]), [])

    async def test_list_scope_query_skips_case_aggregation(self):
        with patch.object(funct_testcase_dao, "async_session") as factory:
            session = factory.return_value.__aenter__.return_value
            session.execute = AsyncMock(return_value=Mock())
            await funct_testcase_dao.FunctTestCaseDao.get_funct_case_folder("project", "branch")
            session.execute.assert_awaited_once()
            self.assertNotIn("str_funct_case", str(session.execute.call_args.args[0]))


if __name__ == "__main__":
    unittest.main()
