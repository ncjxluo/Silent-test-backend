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

    async def get_stories(self, token):
        """获取产品需求列表"""
        stories_list = []
        headers = {"Token": token}
        executions_api = ZentaoApiEnum.GET_EXECUTIONS.value
        url = f'{self.base_url}{executions_api[1]}'
        executions_stories_api = ZentaoApiEnum.GET_STORIES.value
        async with httpx.AsyncClient() as client:
            executions_response = await client.get(
                url=url,
                headers=headers
            )
            executions_data = json.loads(executions_response.text)
            for item in executions_data.get("executions"):
                if item.get("status") != "closed":
                    executions_id = item.get("id")
                    print("✅ 获取执行:", executions_id)
                    url = f'{self.base_url}{executions_stories_api[1].format(executions_id=executions_id)}'
                    stories_response = await client.get(
                        url=url,
                        headers=headers
                    )

                    stories_list.extend(json.loads(stories_response.text).get("stories"))
                    print("✅ 获取执行下的需求列表数量:", len(stories_list))
        return stories_list

    async def create_test_case(self, token, product_id, json_data):
        """创建用例"""
        try:
            headers = {"Token": token}
            create_case_api = ZentaoApiEnum.CREATE_TEST_CASE.value
            url = f'{self.base_url}{create_case_api[1].format(product_id=product_id)}'
            async with httpx.AsyncClient() as client:
                create_case_response = await client.post(
                    url=url,
                    headers=headers,
                    json=json_data
                )
            return json.loads(create_case_response.text)
        except Exception as e:
            print(e)
            return {"status": "error", "message": "创建用例失败"}


    async def del_test_case(self, token, case_id):
        """删除用例"""
        try:
            headers = {"Token": token}
            del_case_api = ZentaoApiEnum.DELETE_TEST_CASE.value
            url = f'{self.base_url}{del_case_api[1].format(case_id=case_id)}'
            async with httpx.AsyncClient() as client:
                del_case_response = await client.delete(
                    url=url,
                    headers=headers
                )
            try:
                body = del_case_response.json()
            except ValueError:
                body = None
            if 200 <= del_case_response.status_code < 300:
                return {
                    "success": True,
                    "status_code": del_case_response.status_code,
                    "message": "删除用例成功",
                    "body": body,
                }
            message = ""
            if isinstance(body, dict):
                message = str(body.get("message") or body.get("error") or "")
            return {
                "success": False,
                "status_code": del_case_response.status_code,
                "message": message or del_case_response.text or "删除用例失败",
                "body": body,
            }
        except Exception as e:
            return {"success": False, "status_code": None, "message": f"删除用例失败: {e}"}


    async def edit_test_case(self, token, case_id, json_data):
        """编辑用例"""
        try:
            headers = {"Token": token}
            edit_case_api = ZentaoApiEnum.UPDATE_TEST_CASE.value
            url = f'{self.base_url}{edit_case_api[1].format(case_id=case_id)}'
            async with httpx.AsyncClient() as client:
                edit_case_response = await client.put(
                    url=url,
                    headers=headers,
                    json=json_data
                )
            return json.loads(edit_case_response.text)
        except Exception as e:
            print(e)
            return {"status": "error", "message": "编辑用例失败"}

    async def get_test_case_results(self, token, case_id):
        """获取用例执行结果历史"""
        try:
            headers = {"Token": token}
            api = ZentaoApiEnum.GET_TEST_CASE_RESULTS.value
            url = f'{self.base_url}{api[1].format(case_id=case_id)}'
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url=url,
                    headers=headers
                )
            return json.loads(response.text)
        except Exception as e:
            print(e)
            return {"status": "error", "results": None, "message": "获取用例执行结果失败"}


    async def create_bug(self, token, product_id, json_data):
        """提交bug"""
        try:

            headers = {"Token": token}
            create_case_api = ZentaoApiEnum.CREATE_BUG.value
            url = f'{self.base_url}{create_case_api[1].format(product_id=product_id)}'
            print(f"认证{token}")
            print(f"提交数据{json_data}")
            async with httpx.AsyncClient() as client:
                create_bug_response = await client.post(
                    url=url,
                    headers=headers,
                    json=json_data
                )
            print(create_bug_response.text)
            return {"msg": "创建bug成功"}
        except Exception as e:
            print(e)
            return {"msg": "创建bug失败"}

    async def get_story_detail(self, token, story_id):
        """获取需求详情"""
        api = ZentaoApiEnum.GET_STORY_DETAIL.value
        url = f'{self.base_url}{api[1].format(story_id=story_id)}'
        headers = {"Token": token}
        async with httpx.AsyncClient() as client:
            response = await client.get(
                url=url,
                headers=headers
            )
        return json.loads(response.text)

    async def get_static_file(self, token, file_id, ext):
        """获取静态文件（图片）二进制流"""
        api = ZentaoApiEnum.GET_STATIC_FILE.value
        url = f'{self.base_url}{api[1].format(file_id=file_id, ext=ext)}'
        headers = {"Token": token}
        async with httpx.AsyncClient() as client:
            response = await client.get(
                url=url,
                headers=headers
            )
        return response.content
