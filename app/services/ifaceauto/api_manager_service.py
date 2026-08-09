# -*- coding: utf-8 -*-
# @Time    : 2026/3/19 14:25
# @Author  : lwc
# @File    : api_manager_service.py
# @Description :

import json
from http.client import responses
from app.utils.my_util import normalize_example
from app.dao.ifaceauto.api_manager_dao import ApiManagerDao
import uuid
from app.utils.my_util import is_empty
from collections import defaultdict
from typing import List,Optional,Union,Dict,Any
from app.utils.http_request import api_request
from app.utils.http_content_type_enum import HttpContentTypeEnum
import yaml
import re

class ApiManagerService:
    @staticmethod
    def normalize_content_type(content_type: Optional[str], default: str = "json") -> str:
        normalized = (content_type or "").strip().lower()
        if not normalized or normalized == "*/*":
            return default
        media_type = normalized.split(";", 1)[0].strip()
        if media_type == "application/json" or media_type.endswith("+json"):
            return "json"
        if media_type == "multipart/form-data":
            return "form_data"
        if media_type == "text/plain":
            return "text"
        if media_type == "application/octet-stream":
            return "binary"
        if media_type in HttpContentTypeEnum.__members__:
            return media_type
        if normalized in HttpContentTypeEnum.__members__:
            return normalized
        return default

    @staticmethod
    async def add_api_project(project_name: str, project_desc: str, user_key:str,
                              zentao_product_id: str = None, zentao_product_name: str = None):
        project_key = str(uuid.uuid4())
        data = await ApiManagerDao.add_api_project(
            project_key, project_name, project_desc, user_key,
            zentao_product_id, zentao_product_name
        )
        return data

    @staticmethod
    async def get_api_projects():
        api_projects = await ApiManagerDao.get_api_projects()
        return api_projects

    @staticmethod
    async def edit_api_project(project_key: str, project_name: str, project_desc: str,
                               zentao_product_id: str = None, zentao_product_name: str = None):
        data = await ApiManagerDao.edit_api_project(
            project_key, project_name, project_desc,
            zentao_product_id, zentao_product_name
        )
        return data

    @staticmethod
    async def del_api_project(project_key: str):
        data = await ApiManagerDao.del_api_project(project_key)
        return data

    @staticmethod
    async def add_api_branch(project_key:str, branch_name: str, branch_source: str):
        b_count = await ApiManagerDao.get_api_branch_count(project_key)
        is_default = 0
        if b_count[0] == 0:
            is_default = 1
        branch_key = str(uuid.uuid4())
        if is_empty(branch_source):
            data = await ApiManagerDao.add_api_branch(project_key, branch_key, branch_name, is_default)
        else:
            data = await ApiManagerDao.add_api_copy_branch(project_key, branch_key, branch_name, branch_source)
        return data

    @staticmethod
    async def get_api_branchs(project_key:str):
        api_projects = await ApiManagerDao.get_api_branch(project_key)
        return api_projects

    @staticmethod
    async def edit_api_branch(project_key:str, branch_key: str, is_default: int):
        data = await ApiManagerDao.edit_api_branch(project_key, branch_key, is_default)
        return data

    @staticmethod
    async def del_api_branch(branch_key: str):
        data = await ApiManagerDao.del_api_branch(branch_key)
        return data

    @staticmethod
    async def get_apis(project_key: str, branch_key:str):
        folder_data = await ApiManagerDao.get_api_folders(project_key, branch_key)
        api_doc_data = await ApiManagerDao.get_api_docs(project_key, branch_key)
        api_map = defaultdict(list)
        no_folder_api_list = []
        for api_doc in api_doc_data:
            if is_empty(api_doc.folder_key):
                no_folder_api_list.append({**api_doc, 'label': api_doc.doc_name})
            else:
                api_map[api_doc.folder_key].append({**api_doc, 'label': api_doc.doc_name})
        api_docs = []
        for folder in folder_data:
            api_docs.append(
                {
                    "project_key": folder.project_key,
                    "branch_key": folder.branch_key,
                    "folder_key": folder.folder_key,
                    "folder_name": folder.folder_name,
                    "folder_order": folder.folder_order,
                    "type": folder.type,
                    "label": folder.folder_name,
                    "children": api_map.get(folder.folder_key, [])
                }
            )
        api_docs.extend(no_folder_api_list)
        return {"apis": api_docs}

    @staticmethod
    async def get_api(project_key: str, branch_key: str, interface_name:str):
        data = await ApiManagerDao.get_api_req_params(project_key, branch_key, interface_name)
        print(f"参数{data}")
        return {"req_params": json.loads(data[0].doc_req_params)}


    @staticmethod
    async def add_api_folder(project_key: str, branch_key: str, folder_key: str, folder_name: str):
        data = await ApiManagerDao.add_api_folder(project_key, branch_key, folder_key, folder_name)
        return data

    @staticmethod
    async def edit_api_folder(folder_key: str, folder_name: str):
        data = await ApiManagerDao.edit_api_folder(folder_key, folder_name)
        return data

    @staticmethod
    async def del_api_folder(folder_key: str):
        data = await ApiManagerDao.del_api_folder(folder_key)
        return data

    @staticmethod
    async def manage_api_env(env_key: str, env_name: str, env_icon: str, env_url: str, env_color: str):
        data = await ApiManagerDao.manage_api_env(env_key, env_name, env_icon, env_url, env_color)
        return data

    @staticmethod
    async def get_api_env():
        env_data = await ApiManagerDao.get_api_env()
        return {"envs": env_data}

    @staticmethod
    async def del_api_env(env_key: str):
        data = await ApiManagerDao.del_api_env(env_key)
        return data

    @staticmethod
    async def api_debug(env_url: str, doc_method: str, doc_path: str, req_content_type: str, api_header_params: dict, req_params: Optional[Union[dict,str]]) -> dict:
        pattern = r"/^https?:\/\/[^\s/$.?#].[^\s]*$/i"
        if re.search(pattern, doc_path):
            url = doc_method
        else:
            url = f"{env_url}{doc_path}"
        api_response = await api_request(
            headers=api_header_params,
            method=doc_method,
            url=url,
            req_content_type=req_content_type,
            params=req_params
        )
        return {"res": api_response}

    @staticmethod
    async def manage_api(project_key: str, branch_key: str, folder_key: str, doc_key: str, doc_name:str,
                         doc_operationId: Optional[str], doc_method: str, doc_path: str, doc_desc: str,
                         apiParams: List, apiParamsFdata:List, apiParamsJson: List,
                         debug_json_params: str, req_content_type: str, res_content_type: str,
                         apiResResult:List, version:str, author:str,
                         doc_req_required: Optional[List] = None):
        req_content_type = ApiManagerService.normalize_content_type(req_content_type)
        res_content_type = ApiManagerService.normalize_content_type(res_content_type)

        if doc_method == "GET":
            params = apiParams
        else:
            if req_content_type == 'json':
                params = apiParamsJson
            elif req_content_type == 'form_data':
                params = apiParamsFdata
            else:
                params = None
        if doc_req_required is None:
            # 老入口没有显式必填列表时，从参数树的状态字段兜底生成，避免保存后丢失必填信息。
            doc_req_required = [
                item.get("name") for item in (params or [])
                if item.get("name") and (item.get("status") is True or item.get("required") is True)
            ]
        existing_doc = await ApiManagerDao.get_api_doc_by_key(doc_key)
        operation_id = (
            (doc_operationId or "").strip()
            or (existing_doc.doc_operationId if existing_doc and existing_doc.doc_operationId else "").strip()
            or doc_name
        )
        swagger_yml = ApiManagerService.build_swagger_yaml(
            doc_name, operation_id, doc_method, doc_path, doc_desc, params, req_content_type, res_content_type, apiResResult,
            version, author
        )
        print(f"最后一步生成值:{swagger_yml}")
        res = await ApiManagerDao.manage_api(
            project_key, folder_key, branch_key, doc_key, doc_name, operation_id, doc_path, doc_method,
            req_content_type, json.dumps(params,ensure_ascii=False), res_content_type, json.dumps(apiResResult,ensure_ascii=False),
            doc_desc, swagger_yml, debug_json_params, json.dumps(doc_req_required, ensure_ascii=False)
        )
        return res

    @staticmethod
    def _normalize_param_path(path: Optional[str]) -> str:
        if not path:
            return ""
        return re.sub(r"\[\d+\]|\[\]", "", path).strip(".")

    @staticmethod
    def _write_param_tree_value(
        params: List[Dict[str, Any]],
        value: Any,
        param_node_id: Optional[str] = None,
        param_path: Optional[str] = None,
        parent_path: str = "",
    ) -> bool:
        target_path = ApiManagerService._normalize_param_path(param_path)
        for item in params or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "")
            current_path = f"{parent_path}.{name}" if parent_path and name else name
            if param_node_id and str(item.get("id") or "") == str(param_node_id):
                item["example"] = value
                return True
            if target_path and current_path == target_path:
                item["example"] = value
                return True
            children = item.get("children")
            if isinstance(children, list) and ApiManagerService._write_param_tree_value(
                children,
                value,
                param_node_id,
                target_path,
                current_path,
            ):
                return True
        return False

    @staticmethod
    def _safe_json_loads(value: Any, default: Any):
        if value in [None, ""]:
            return default
        if isinstance(value, (list, dict)):
            return value
        try:
            return json.loads(value)
        except Exception:
            return default

    @staticmethod
    async def write_api_param_value(
        doc_key: str,
        param_scope: str,
        param_node_id: Optional[str],
        param_path: Optional[str],
        value: Any,
        current_user_key: str,
    ):
        api_doc = await ApiManagerDao.get_api_doc_by_key(doc_key)
        if api_doc is None:
            return {"msg": "接口文档不存在"}

        scope = (param_scope or "req").lower()
        req_params = ApiManagerService._safe_json_loads(api_doc.doc_req_params, [])
        res_params = ApiManagerService._safe_json_loads(api_doc.doc_res_params, [])
        target_params = req_params if scope == "req" else res_params

        if not ApiManagerService._write_param_tree_value(target_params, value, param_node_id, param_path):
            return {"msg": "未找到目标参数"}

        req_content_type = ApiManagerService.normalize_content_type(api_doc.doc_req_content_type)
        res_content_type = ApiManagerService.normalize_content_type(api_doc.doc_res_content_type)
        swagger_yml = ApiManagerService.build_swagger_yaml(
            api_doc.doc_name,
            api_doc.doc_operationId,
            api_doc.doc_method,
            api_doc.doc_path,
            api_doc.doc_desc,
            req_params,
            req_content_type,
            res_content_type,
            res_params,
            "7.0.0",
            current_user_key,
        )
        res = await ApiManagerDao.update_api_param_value(
            doc_key,
            json.dumps(req_params, ensure_ascii=False),
            json.dumps(res_params, ensure_ascii=False),
            swagger_yml,
        )
        return {
            **res,
            "doc_key": doc_key,
            "param_scope": scope,
            "param_node_id": param_node_id,
            "param_path": param_path,
            "value": value,
        }

    @staticmethod
    def _build_request_body_properties(params: Optional[List[Dict[str, Any]]]) -> tuple[Dict[str, Any], List[str]]:
        """
        将请求参数树递归转换为 OpenAPI properties。
        这里要保留 children 的层级，否则扫描导入的 object/array 结构保存后会在执行端丢失。
        """
        properties: Dict[str, Any] = {}
        required: List[str] = []
        for param in params or []:
            prop_name = (param.get('name') or '').strip()
            if not prop_name:
                continue
            properties[prop_name] = ApiManagerService._build_request_body_schema(param)
            if param.get('status') is True or param.get('required') is True:
                required.append(prop_name)
        return properties, required

    @staticmethod
    def _build_request_body_schema(param: Dict[str, Any]) -> Dict[str, Any]:
        param_type = (param.get('type') or '').strip()
        schema: Dict[str, Any] = {}
        if param_type:
            schema["type"] = param_type
        desc = param.get('desc', '')
        if desc:
            schema["description"] = desc

        normalized_example = normalize_example(param.get('example'), param_type)
        if normalized_example not in (None, ''):
            schema["example"] = normalized_example

        children = param.get('children') if isinstance(param.get('children'), list) else []
        if param_type == 'object':
            child_properties, child_required = ApiManagerService._build_request_body_properties(children)
            schema["type"] = "object"
            schema["properties"] = child_properties
            if child_required:
                schema["required"] = child_required
        elif param_type == 'array':
            schema["type"] = "array"
            if children:
                child_properties, child_required = ApiManagerService._build_request_body_properties(children)
                items_schema: Dict[str, Any] = {
                    "type": "object",
                    "properties": child_properties
                }
                if child_required:
                    items_schema["required"] = child_required
                schema["items"] = items_schema
        return schema


    @staticmethod
    def build_swagger_yaml(doc_name:str, doc_operationId:str, doc_method:str, doc_path:str, doc_desc:str, req_params:List,
                           req_content_type:str, res_content_type:str, res_result_params:List,
                           version:str, author:str):
        """
        这个要生成swagger格式的yml文档，以便于后续用例执行的时候使用
        :param doc_name:
        :param doc_method:
        :param doc_path:
        :param doc_desc:
        :param req_params:
        :param req_content_type:
        :param res_content_type:
        :param res_result_params:
        :param version:
        :param author:
        :return:
        """
        req_content_type = ApiManagerService.normalize_content_type(req_content_type)
        res_content_type = ApiManagerService.normalize_content_type(res_content_type)
        parameters = []
        doc_method = doc_method.lower()
        if doc_method == 'get':
            for param in req_params:
                if param.get('type') == "":
                    schema_type = {}
                else:
                    schema_type = {"type": param.get('type')}
                parameters.append({
                    "in": "query",
                    "name": param.get('name'),
                    "schema": schema_type,
                    "description": param.get('desc', ''),
                    "example": normalize_example(param.get('example'), param.get('type'))
                    # "example": param.get('example')
                })
        request_body = None
        if doc_method not in ['get', 'delete', 'head'] and req_params is not None:
            properties, required = ApiManagerService._build_request_body_properties(req_params)
            request_body = {
                "content": {
                    HttpContentTypeEnum[req_content_type].swagger: {
                        "schema": {
                            "type": "object",
                            "properties": properties,
                            "required": required if required else []
                        }
                    }
                }
            }
        res_properties = {}
        res_required = []
        for res in res_result_params:
            name = res.get('name')
            res_type = res.get('type', 'string')
            res_properties[name] = {
                "type": res_type,
                "description": res.get('desc', '')
            }
            if res.get('status') is True:
                res_required.append(name)
            if res_type == 'array':
                res_properties[name]["items"] = {"type": "object"}

        openapi_spec: Dict[str, Any] = {
            "openapi": "3.0.0",
            "info": {
                "title": doc_name,
                "description": doc_desc,
                "version": version,
                "contact": {"name": f"{author}"}
            },
            "servers": [
                {"url": "${scheme}://${host}:${scheme_port}", "description": "接口测试服务器"}
            ],
            "paths": {
                doc_path: {
                    doc_method: {
                        "operationId": doc_operationId,
                        "summary": doc_desc,
                        "description": doc_desc,
                    }
                }
            }
        }
        if doc_method in ['get', 'delete', 'head']:
            if parameters:
                print('wolaile ')
                print(openapi_spec)
                openapi_spec["paths"][doc_path][doc_method]["parameters"] = parameters
        else:
            if request_body:
                openapi_spec["paths"][doc_path][doc_method]["requestBody"] = request_body
            elif parameters: # 这里应该是根据req_content_type来的
                openapi_spec["paths"][doc_path][doc_method]["parameters"] = parameters

        openapi_spec["paths"][doc_path][doc_method]["responses"] = {
            "200": {
                "description": "操作成功",
                "content": {
                    HttpContentTypeEnum[res_content_type].swagger: {
                        "schema": {
                            "type": "object",
                            "properties": res_properties,
                            "required": res_required if res_required else []
                        }
                    }
                }
            }
        }
        print(f"最后一步{openapi_spec}")

        # yaml_str = yaml.dump(openapi_spec, allow_unicode=True, sort_keys=False, width=10000, indent=2)
        return json.dumps(openapi_spec, ensure_ascii=False)

    @staticmethod
    async def del_api(doc_key: str):
        data = await ApiManagerDao.del_api(doc_key)
        return data

    @staticmethod
    async def copy_api(project_key: str, branch_key: str, doc_key: str):
        data = await ApiManagerDao.copy_api(project_key, branch_key, doc_key)
        return data
