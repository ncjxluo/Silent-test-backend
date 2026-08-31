# -*- coding: utf-8 -*-
"""OpenAPI 参数树递归展开的回归测试。"""

import unittest

from app.services.ifaceauto.api_scan_service import ApiScanService


class ApiScanServiceSchemaTreeTest(unittest.TestCase):
    def test_direct_recursive_schema_is_truncated_at_the_cycle(self):
        components = {
            "schemas": {
                "Node": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "children": {
                            "type": "array",
                            "items": {"$ref": "#/components/schemas/Node"}
                        }
                    }
                }
            }
        }

        tree = ApiScanService._schema_to_param_tree(
            {"$ref": "#/components/schemas/Node"}, components
        )

        self.assertEqual([item["name"] for item in tree], ["name", "children"])
        children = next(item for item in tree if item["name"] == "children")
        self.assertEqual(children["type"], "array")
        self.assertEqual(children["children"], [])

    def test_indirect_recursive_schema_is_truncated_at_the_cycle(self):
        components = {
            "schemas": {
                "A": {
                    "type": "object",
                    "properties": {"b": {"$ref": "#/components/schemas/B"}}
                },
                "B": {
                    "type": "object",
                    "properties": {"a": {"$ref": "#/components/schemas/A"}}
                }
            }
        }

        tree = ApiScanService._schema_to_param_tree(
            {"$ref": "#/components/schemas/A"}, components
        )

        b_node = tree[0]
        self.assertEqual(b_node["name"], "b")
        self.assertEqual(b_node["children"][0]["name"], "a")
        self.assertNotIn("children", b_node["children"][0])

    def test_reused_schema_in_sibling_fields_is_not_globally_truncated(self):
        components = {
            "schemas": {
                "User": {
                    "type": "object",
                    "properties": {"id": {"type": "string"}}
                },
                "Audit": {
                    "type": "object",
                    "properties": {
                        "createdBy": {"$ref": "#/components/schemas/User"},
                        "updatedBy": {"$ref": "#/components/schemas/User"}
                    }
                }
            }
        }

        tree = ApiScanService._schema_to_param_tree(
            {"$ref": "#/components/schemas/Audit"}, components
        )

        self.assertEqual(tree[0]["children"][0]["name"], "id")
        self.assertEqual(tree[1]["children"][0]["name"], "id")


if __name__ == "__main__":
    unittest.main()
