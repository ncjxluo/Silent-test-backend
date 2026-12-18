# -*- coding: utf-8 -*-
# @Time    : 2026/3/16 16:57
# @Author  : lwc
# @File    : send_message.py
# @Description : 发送消息的模块

import httpx


async def send_mes(mes_url: str, mes_info: str, *, mention_all: bool = True) -> httpx.Response:
    """发送群机器人文本，保留部署通知默认提醒全员的行为。"""
    text = {"content": str(mes_info)}
    if mention_all:
        text["mentioned_mobile_list"] = ["@all"]
    async with httpx.AsyncClient() as client:
        return await client.post(mes_url, json={"msgtype": "text", "text": text})
