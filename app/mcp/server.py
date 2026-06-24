# -*- coding: utf-8 -*-
# @Time    : 2026/6/5 16:21
# @Author  : lwc
# @File    : server.py
# @Description :

# -*- coding: utf-8 -*-
# app/mcp/server.py
from fastmcp import FastMCP
from fastapi import FastAPI
from datetime import datetime

# 全局标记
# _mcp_setup_done = False

# 创建 FastMCP 实例
mcp = FastMCP("str-mcp-server")


# ================== 定义工具 ==================

@mcp.tool()
async def hello_world(name: str = "World"):
    """一个简单的测试工具，返回问候语"""
    print(f'Claude 调用了 hello_world，name={name}')
    return f"Hello, {name}! 你的 MCP 服务已经成功运行了！🎉"

@mcp.tool()
async def deploy_app(ip: str):
    """向指定IP的服务器,部署应用"""
    print(f'Claude 调用了 hello_world，ip={ip}')
    return f"Hello, {ip}! 你的 MCP 服务已经成功运行了！🎉"

@mcp.tool()
async def get_server_time():
    """获取服务器当前时间"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"服务器当前时间：{now}"


@mcp.tool()
async def echo(message: str):
    """返回你发送的消息"""
    print(f'Claude 调用了 echo，消息: {message}')
    return f"你说了：{message}"


mcp_app = mcp.http_app('/mcp')

if __name__ == "__main__":
    # 使用 Streamable HTTP 传输，独立运行在 8001 端口
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8001)
