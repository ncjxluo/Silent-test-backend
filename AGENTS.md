# AGENTS.md

## 项目范围

当前目录是 `dc-slient-backend`，自动化测试平台 FastAPI 后端服务，提供平台 API、MCP 挂载、Agent 看门狗、数据库、ES、SSH 等能力。

## 常用命令

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

也可以用：

```sh
uvicorn main:app --host 0.0.0.0 --port 8000
```

配置在 `app/config/config.json`。入口 `main.py` 会加载 `/api/v1` 路由、挂载 `/static`、挂载 `/mcp`，并在 lifespan 中启动 `api_agent_watchdog()`。

## 代码地图

- `app/api/router.py`: 汇总所有一级路由。
- `app/api/v1/<domain>/`: FastAPI 路由层，只做参数接收、鉴权依赖、调用 Service、包装 `ApiResponse`。
- `app/schemas/<domain>/`: Pydantic 请求和响应模型。通用响应是 `app/schemas/base.py` 的 `ApiResponse`。
- `app/services/<domain>/`: 业务编排层。生成 key、组合多个 DAO、处理流程判断放这里。
- `app/dao/<domain>/`: 数据访问层。使用 `app/core/db.py` 中的 `async_session` 和 SQLModel/SQLAlchemy 查询。
- `app/models/`: SQLModel 表模型，命名多为 `str_*`。
- `app/utils/`: 通用工具，如配置、日志、XML 解析、SSH、ZenTao、消息发送。
- `app/mcp/server.py`: MCP 服务挂载点。
- `tools/`: 一次性或离线 SQL/Excel 辅助脚本，不要把在线业务逻辑放这里。

典型调用链是：

```text
api/v1/.../*.py -> services/.../*_services.py -> dao/.../*_dao.py -> models/str_*.py
```

## 开发约定

- 新增后端模块通常依次增加或复用 `models`、`schemas`、`dao`、`services`、`api/v1`，并在 `app/api/router.py` include。
- 需要鉴权的接口使用 `Depends(get_current_user)`。
- 路由返回统一用 `ApiResponse(data=...)`，不要在路由层拼散乱响应结构。
- 数据库访问保持异步风格，使用 `async with async_session() as session`，写操作后显式 `await session.commit()`。
- DAO 层不要吞掉关键异常后只返回笼统字符串；如果改动较大，优先补充日志或让 Service 层能区分失败原因。
- 涉及操作日志的写接口优先复用 `app/utils/str_operation_decorator.py` 的 `@log_operation`。
- 后端改动至少运行相关模块导入检查或 `python3 -m py_compile`；涉及接口时检查 `/docs` 或对应 HTTP 调用。

