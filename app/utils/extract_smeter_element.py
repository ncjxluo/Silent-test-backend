# -*- coding: utf-8 -*-
# @Time    : 2026/6/15 22:39
# @Author  : lwc
# @File    : extract_smeter_element.py
# @Description : 处理元器件的类

from typing import List


class ExtractSmeterElement:

    def walk_http_sampler(self, nodes: list, refs: list) -> None:
        for node in nodes:
            if node.get("component_category") == "sampler" and node.get("label") == "http取样器":
                props = node.get("props_values", {})
                operation_id = None
                for item in props.get("httpProp", []):
                    if item.get("name") == "h:interface":
                        operation_id = item.get("value")
                        break
                if operation_id:
                    refs.append(
                        {
                            "node_id": node.get("id"),
                            "sampler_name": props.get("name"),
                            "operation_id": operation_id
                        }
                    )
            children = node.get("children", [])
            if children:
                self.walk_http_sampler(children, refs)


    def parse_http_sampler_refs(self,nodes: list) -> List[dict]:
        refs = []
        self.walk_http_sampler(nodes, refs)
        return refs