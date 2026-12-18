import asyncio
import logging
import shlex
import uuid
from datetime import datetime, timedelta

import asyncssh
from fastapi import BackgroundTasks, HTTPException

from app.dao.host_management.host_maintain_dao import HostMaintainDao
from app.dao.host_management.server_setting_dao import ServerSettingDao
from app.models.str_host_maintain_task import StrHostMaintainTask, StrHostMaintainTaskDetail
from app.models.str_host_maintain_template import StrHostMaintainTemplate
from app.schemas.host_management.host_maintain import EditTemplateRequest, ExecuteRequest, TemplateDetail, TemplateRequest
from app.utils.ssh_async_utils import SSHSession


HOST_TIMEOUT = 900
OUTPUT_LIMIT = 1024 * 1024
logger = logging.getLogger(__name__)


class HostMaintainService:
    @staticmethod
    async def require_menu(user_key: str):
        # 与前端动态菜单的路由名一致。未授权的资源统一按不可见处理。
        if not await HostMaintainDao.has_menu(user_key, "hostmaintenance"):
            raise HTTPException(status_code=404, detail="未获得主机维护菜单权限")

    @staticmethod
    async def get_templates(user_key: str, is_public: int, keyword: str, page: int, size: int):
        return await HostMaintainDao.get_templates(user_key, is_public, keyword.strip(), page, size)

    @staticmethod
    async def get_template_detail(user_key: str, template_key: str):
        template = await HostMaintainDao.get_template_detail(user_key, template_key)
        if template is None:
            raise HTTPException(status_code=404, detail="模板不存在或已不再共享")
        return TemplateDetail(
            **template.model_dump(exclude={"id", "user_key", "is_delete", "created_at", "updated_at"}),
            is_owner=template.user_key == user_key,
        )

    @staticmethod
    async def save_template(user_key: str, obj: TemplateRequest):
        values = obj.model_dump(exclude={"template_key"})
        values["template_name"] = obj.template_name.strip()
        if not values["template_name"] or not obj.script_content.strip():
            raise HTTPException(status_code=400, detail="模板名称和脚本内容不能为空")
        values["description"] = (obj.description or "").strip() or None
        values["work_dir"] = (obj.work_dir or "").strip() or None
        if values["work_dir"] and not values["work_dir"].startswith("/"):
            raise HTTPException(status_code=400, detail="执行目录必须为绝对路径")
        if obj.script_type == "remote":
            if not obj.script_path or not obj.script_path.startswith("/"):
                raise HTTPException(status_code=400, detail="请选择远程脚本的绝对路径")
        else:
            values["script_path"] = None

        if isinstance(obj, EditTemplateRequest):
            template_key = obj.template_key
            if not await HostMaintainDao.update_owned_template(user_key, template_key, values):
                raise HTTPException(status_code=404, detail="模板不存在或仅创建人可编辑")
        else:
            template_key = str(uuid.uuid4())
            await HostMaintainDao.add_template(
                StrHostMaintainTemplate(template_key=template_key, user_key=user_key, **values)
            )
        return {"template_key": template_key}

    @staticmethod
    async def delete_template(user_key: str, template_key: str):
        if not await HostMaintainDao.update_owned_template(user_key, template_key, {"is_delete": 1}):
            raise HTTPException(status_code=404, detail="模板不存在或仅创建人可删除")

    @staticmethod
    async def submit_task(user_key: str, obj: ExecuteRequest, background: BackgroundTasks):
        keys = list(dict.fromkeys(obj.virtual_keys))
        name = obj.task_name.strip()
        directory = (obj.work_dir or "").strip() or None
        if not name or not obj.script_content.strip() or "\0" in obj.script_content:
            raise HTTPException(400, "请填写有效的任务名称和 Bash 脚本")
        if any(not key.strip() or len(key) > 100 for key in keys):
            raise HTTPException(400, "目标主机标识无效")
        if directory and (not directory.startswith("/") or any(c in directory for c in "\0\r\n")):
            raise HTTPException(400, "执行目录必须为绝对路径")
        path = obj.script_path if obj.script_type == "remote" else None
        script = obj.script_content.replace("\r\n", "\n")
        if obj.script_type == "remote":
            if not path or not path.startswith("/") or any(c in path for c in "\0\r\n"):
                raise HTTPException(400, "请选择有效的远程脚本")
            # 与选择器生成的引用一致，保留用户追加的参数。子 Bash 也需显式开启 -e。
            command = "bash -- '" + path.replace("'", "'\\''") + "'"
            if script.rstrip() != command and not script.startswith((command + " ", command + "\t")):
                raise HTTPException(400, "调用命令与远程脚本路径不一致，请重新选择脚本")
            if obj.stop_on_error:
                script = "bash -e" + script[4:]
        if obj.template_key:
            await HostMaintainService.get_template_detail(user_key, obj.template_key)
        machines = await ServerSettingDao.get_virtual_machine_info(keys)
        hosts = {vm.virtual_key: vm for vm in machines if not vm.is_delete}
        if any(key not in hosts for key in keys):
            raise HTTPException(400, "部分主机已不可用，请重新选择目标主机")

        task = StrHostMaintainTask(
            task_key=str(uuid.uuid4()), user_key=user_key, task_name=name, template_key=obj.template_key,
            script_type=obj.script_type, script_content=obj.script_content, script_path=path,
            work_dir=directory, stop_on_error=obj.stop_on_error, total_count=len(keys),
        )
        details = [StrHostMaintainTaskDetail(
            detail_key=str(uuid.uuid4()), task_key=task.task_key, virtual_key=key,
            virtual_name=hosts[key].virtual_name, virtual_ip_address=hosts[key].virtual_ip_address,
        ) for key in keys]
        if directory:
            script = f"cd -- {shlex.quote(directory)} || exit $?\n" + script
        await HostMaintainDao.add_task(task, details)
        background.add_task(HostMaintainService.run_batch, task.task_key, details, hosts,
                            script.encode("utf-8"), bool(obj.stop_on_error))
        return {"task_key": task.task_key}

    @staticmethod
    async def run_batch(task_key: str, details: list, hosts: dict, script: bytes, stop_on_error: bool):
        # 每批最多五个并发连接。单机命令失败不阻塞其他主机，也不自动重试。
        pending = iter(details)

        async def worker():
            for item in pending:
                if not await HostMaintainDao.record_host(task_key, item.detail_key, "running"):
                    continue
                vm = hosts[item.virtual_key]
                output = bytearray()
                code = error = None
                status = "failed"
                try:
                    code = await asyncio.wait_for(
                        HostMaintainService.run_bash(vm, script, stop_on_error, output), HOST_TIMEOUT
                    )
                    if code == 0:
                        status = "success"
                    elif code is None or code < 0:
                        error = "未取得正常退出码，请核实远程主机状态"
                    else:
                        error = f"Bash 退出码 {code}"
                except asyncio.TimeoutError:
                    status = "timeout"
                    error = "等待执行结果超时，远程进程可能仍在运行，请核实后再操作。"
                except Exception as exc:
                    error = f"SSH 连接或执行失败（{type(exc).__name__}），请检查主机配置及网络"
                text = output[:OUTPUT_LIMIT].decode("utf-8", errors="replace")
                if len(output) > OUTPUT_LIMIT:
                    text += "\n[输出超过 1 MiB，后续内容已截断]"
                await HostMaintainDao.record_host(task_key, item.detail_key, status, output=text,
                                                  exit_code=code, error_message=error)

        workers = [asyncio.create_task(worker()) for _ in range(min(5, len(details)))]
        try:
            await asyncio.gather(*workers)
        except (Exception, asyncio.CancelledError):
            for job in workers:
                job.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            logger.exception("主机维护任务中断 task_key=%s", task_key)
            await HostMaintainDao.interrupt_task(task_key)
            raise

    @staticmethod
    async def run_bash(vm, script: bytes, stop_on_error: bool, output: bytearray):
        ssh = SSHSession(vm.virtual_ip_address, int(vm.virtual_ip_port), vm.virtual_username, vm.virtual_password)
        connection = await ssh.get_conn()
        try:
            # 脚本通过标准输入交给远端 Bash，避免拼入 SSH 命令行或在主机落临时文件。
            process = await connection.create_process(
                "bash -es" if stop_on_error else "bash -s",
                input=script, encoding=None, stderr=asyncssh.STDOUT,
            )
            while True:
                chunk = await process.stdout.read(32768)
                if not chunk:
                    break
                # 达到存储上限后仍需持续读取，避免通道写满阻塞脚本。
                if len(output) <= OUTPUT_LIMIT:
                    output.extend(chunk[:OUTPUT_LIMIT + 1 - len(output)])
            await process.wait_closed()
            return process.exit_status
        finally:
            connection.close()

    @staticmethod
    async def get_tasks(user_key: str, page: int, size: int):
        result = await HostMaintainDao.get_tasks(user_key, page, size)
        # 进程意外退出没有机会写回状态。只在整批超过单机超时且无新进展时标记中断。
        cutoff = datetime.now() - timedelta(seconds=HOST_TIMEOUT + 120)
        changed = False
        for item in result["tasks"]:
            if item["status"] in ("pending", "running") and item["created_at"] < cutoff:
                if await HostMaintainDao.interrupt_task(item["task_key"], cutoff):
                    changed = True
        if changed:
            return await HostMaintainDao.get_tasks(user_key, page, size)
        return result

    @staticmethod
    async def get_task_detail(user_key: str, task_key: str, detail_key: str, progress_only: bool):
        detail = await HostMaintainDao.get_task_detail(user_key, task_key, detail_key, progress_only)
        if detail is None:
            raise HTTPException(404, "执行记录不存在或无权查看")
        cutoff = datetime.now() - timedelta(seconds=HOST_TIMEOUT + 120)
        if not detail["finished_at"] and detail["created_at"] < cutoff:
            if await HostMaintainDao.interrupt_task(task_key, cutoff):
                return await HostMaintainDao.get_task_detail(user_key, task_key, detail_key, progress_only)
        return detail
