# -*- coding: utf-8 -*-
"""功能用例模块汇总范围的回归测试。"""

import unittest
from types import SimpleNamespace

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


if __name__ == "__main__":
    unittest.main()
