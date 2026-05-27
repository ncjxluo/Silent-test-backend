# -*- coding: utf-8 -*-
# @Time    : 2026/5/21 17:53
# @Author  : lwc
# @File    : zentao_client.py
# @Description : 对接禅道
from app.enummapping.zentao_api_enum import ZentaoApiEnum
import httpx
import json

class ZentaoClient:

    def __init__(self, account, password):
        self.account = account
        self.password = password
        self.token = None
        self.base_url = ZentaoApiEnum.BASIC_URL.value

    async def get_token(self):
        """获取token"""
        api = ZentaoApiEnum.GET_TOKEN.value
        url = f'{self.base_url}{api[1]}'
        data = {
            "account": self.account,
            "password": self.password
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(
                url=url,
                json=data
            )
        # resp = requests.post(url, json=data)
        # self.token = resp.json()["token"]
        return json.loads(response.text).get("token")

    async def get_products(self, token):
        """获取产品列表"""
        api = ZentaoApiEnum.GET_PRODUCTS.value
        url = f'{self.base_url}{api[1]}'
        headers = {"Token": token}
        async with httpx.AsyncClient() as client:
            response = await client.get(
                url=url,
                headers=headers
            )
        return json.loads(response.text)

    async def get_stories(self, token, product_id):
        """获取产品需求列表"""
        api = ZentaoApiEnum.GET_STORIES.value
        url = f'{self.base_url}{api[1].format(product_id=product_id)}'
        headers = {"Token": token}
        async with httpx.AsyncClient() as client:
            response = await client.get(
                url=url,
                headers=headers
            )
        return json.loads(response.text)