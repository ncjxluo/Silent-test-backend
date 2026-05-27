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
    GET_STORIES = ("GET", "/zentao/api.php/v1/products/{product_id}/stories?status=active&page=1&limit=10")

    # 创建用例
    CREATE_TEST_CASE = ("POST", "/zentao/api.php/v1/products/{product_id}/testcases")

    # 编辑用例
    UPDATE_TEST_CASE = ("PUT", "/zentao/api.php/v1/testcases/{case_id}")

    # 删除用例
    DELETE_TEST_CASE = ("DELETE", "/zentao/api.php/v1/testcases/{case_id}")