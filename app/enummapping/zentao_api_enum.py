# -*- coding: utf-8 -*-
# @Time    : 2026/5/21 16:33
# @Author  : lwc
# @File    : zentao_api_enum.py
# @Description :

from enum import Enum

class ZentaoApiEnum(Enum):
    BASIC_URL = "http://192.168.1.212"

    # 获取token
    GET_TOKEN = ("POST", "/zentao/api.php/v1/tokens")

    # 获取产品
    GET_PRODUCTS = ("GET", "/zentao/api.php/v1/products")

    # 获取产品需求
    # GET_STORIES = ("GET", "/zentao/api.php/v1/products/{product_id}/stories?status=active&page=1&limit=10")
    # 1 获取执行 executions
    GET_EXECUTIONS = ("GET", "/zentao/api.php/v1/executions")
    # 2 获取执行下的需求列表 stories
    GET_STORIES = ("GET", "/zentao/api.php/v1/executions/{executions_id}/stories?limit=100")

    # 创建用例
    CREATE_TEST_CASE = ("POST", "/zentao/api.php/v1/products/{product_id}/testcases")

    # 编辑用例
    UPDATE_TEST_CASE = ("PUT", "/zentao/api.php/v1/testcases/{case_id}")

    # 获取用例执行结果历史
    GET_TEST_CASE_RESULTS = ("GET", "/zentao/api.php/v1/testcases/{case_id}/results")

    # 删除用例
    DELETE_TEST_CASE = ("DELETE", "/zentao/api.php/v1/testcases/{case_id}")

    # 提交bug
    CREATE_BUG = ("POST", "/zentao/api.php/v1/products/{product_id}/bugs")

    # 获取需求详情
    GET_STORY_DETAIL = ("GET", "/zentao/api.php/v1/stories/{story_id}")

    # 获取静态文件（图片）
    GET_STATIC_FILE = ("GET", "/zentao/file-read-{file_id}.{ext}")
