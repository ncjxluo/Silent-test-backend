# -*- coding: utf-8 -*-
# @Time    : 2026/3/14 18:08
# @Author  : lwc
# @File    : deploy_task_service.py
# @Description : 部署执行的业务操作
import asyncio
import json
from typing import List, Optional, Tuple
import os
import re
from string import Template
from app.utils.my_util import is_empty
from app.utils.ssh_async_utils import SSHSession
from app.dao.systems.str_log_dao import StrLogDao
from app.dao.deployment.app_config_dao import AppconfigDao
from app.dao.message_center.message_dao import MessageDao
from app.dao.host_management.server_setting_dao import ServerSettingDao
import uuid
from app.utils.send_message import send_mes

class DeployTaskService:

    DOWNLOAD_PROGRESS_START = 12
    DOWNLOAD_PROGRESS_END = 45
    DEPLOY_PROGRESS_START = 55
    DEPLOY_PROGRESS_END = 82
    VERIFY_PROGRESS_START = 88
    VERIFY_PROGRESS_END = 95
    PACKAGE_SIZE_TIMEOUT = 35
    DEPLOY_STEP_PATTERN = re.compile(r"\[\s*(\d+)\s*/\s*(\d+)\s*\]")

    @staticmethod
    async def get_deploy_result(task_id:str) -> dict:
        sign = '0'
        logs = [dict(item) for item in await StrLogDao.get_deploy_log(task_id)]
        for log in logs:
            if DeployTaskService.is_deploy_log_finished(log):
                log["status"] = "complete"
                log["progress"] = "100"
            stage, stage_desc = DeployTaskService.parse_deploy_stage(log)
            log["stage"] = stage
            log["stage_desc"] = stage_desc
        all_logs_complete = logs and all(v.get("status") == "complete" for v in logs)
        all_logs_finished = all(
            DeployTaskService.is_deploy_log_finished(v)
            for v in logs
        )
        if all_logs_complete and all_logs_finished:
            sign = '1'
        return {"sign": sign, "logs": logs}

    @staticmethod
    def is_deploy_log_finished(log: dict) -> bool:
        content = log.get("content") or ""
        return (
            "silent test run deploy task success" in content or
            "silent test run deploy task fail" in content
        )

    @staticmethod
    def parse_deploy_stage(log: dict) -> Tuple[str, str]:
        content = log.get("content") or ""
        progress = DeployTaskService.safe_progress(log.get("progress"))
        lines = [item.strip() for item in content.splitlines() if item.strip()]
        last_line = next(
            (
                item for item in reversed(lines)
                if item not in ["silent test run deploy task success", "silent test run deploy task fail"]
            ),
            "",
        )
        if "silent test run deploy task fail" in content:
            return "failed", last_line or "部署失败"
        if "silent test run deploy task success" in content and log.get("status") == "complete":
            return "success", "部署完成"
        if log.get("status") == "ready" and progress == 0:
            return "ready", "等待部署"
        if "正在发送部署后通知" in last_line:
            return "notify_after", "正在发送部署后通知"
        if "正在执行部署后命令" in last_line:
            return "post_command", "正在执行部署后命令"
        if "正在执行校验命令" in last_line:
            return "verify", "正在执行校验命令"
        if "正在执行部署命令" in last_line:
            return "deploy", "正在执行部署命令"
        if "正在下载" in last_line:
            return "download", last_line
        if "正在获取应用包大小" in last_line:
            return "package_check", "正在获取应用包大小"
        if "正在清理历史应用包" in last_line:
            return "cleanup", "正在清理历史应用包"
        if DeployTaskService.VERIFY_PROGRESS_START <= progress < DeployTaskService.VERIFY_PROGRESS_END:
            return "verify", "正在执行校验命令"
        if DeployTaskService.DEPLOY_PROGRESS_START <= progress < DeployTaskService.DEPLOY_PROGRESS_END:
            deploy_step = DeployTaskService.get_last_deploy_step(lines)
            if deploy_step:
                return "deploy", f"正在执行部署命令（{deploy_step[0]}/{deploy_step[1]}）"
            return "deploy", "正在执行部署命令"
        if DeployTaskService.DOWNLOAD_PROGRESS_START <= progress <= DeployTaskService.DOWNLOAD_PROGRESS_END:
            return "download", "正在下载应用包"
        if progress < DeployTaskService.DOWNLOAD_PROGRESS_START:
            return "prepare", "正在准备部署"
        if last_line:
            return "running", last_line
        return "running", "部署处理中"

    @staticmethod
    def safe_progress(progress: str) -> int:
        try:
            return max(0, min(100, int(float(progress or 0))))
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def map_stage_progress(stage_start: int, stage_end: int, stage_progress: int) -> str:
        bounded_progress = max(0, min(100, stage_progress))
        value = stage_start + int((stage_end - stage_start) * bounded_progress / 100)
        return str(max(stage_start, min(stage_end, value)))

    @staticmethod
    def get_last_deploy_step(lines: List[str]) -> Optional[Tuple[int, int]]:
        for line in reversed(lines):
            match = DeployTaskService.DEPLOY_STEP_PATTERN.search(line)
            if not match:
                continue
            current = int(match.group(1))
            total = int(match.group(2))
            if total > 0:
                return current, total
        return None

    @staticmethod
    async def append_process_output(process, on_line):
        async def consume_stream(stream):
            if stream is None:
                return
            async for line in stream:
                text = line.strip()
                if text:
                    await on_line(text)

        await asyncio.gather(
            consume_stream(process.stdout),
            consume_stream(process.stderr),
        )
        await process.wait()

    @staticmethod
    async def run_ssh_command(ssh_client, cmd: str, timeout: int):
        return await asyncio.wait_for(
            ssh_client.run(cmd, check=False),
            timeout=timeout,
        )

    @staticmethod
    def get_enabled_message_channel(message_channel: list):
        return next(
            (
                item for item in message_channel
                if item.is_enable == 1 and item.is_delete == 0
            ),
            None,
        )

    @staticmethod
    def can_send_message(message_config: dict, timings: list, disable_wechat_notify: bool = False) -> bool:
        return (
            not disable_wechat_notify and
            message_config.get("timing_sending") in timings and
            message_config.get("is_enable") == 1 and
            not is_empty(message_config.get("mes_url"))
        )


    @staticmethod
    async def create_deploy_task(strategy_key: str,strategy_name: str,process_mode: str,app_product_line: str,
        virtual_key: str,virtual_name: str,app_config: List,deployment_path: str,deployment_config_content: dict,
        message_config: dict, deploy_tool_internal_path:str, current_user_key:str, deploy_cmd:str,
        disable_wechat_notify: bool = False, is_restart: bool = False) -> dict:
        """
        部署前的准备工作
        :param strategy_key:
        :param strategy_name:
        :param process_mode:
        :param app_product_line:
        :param virtual_key:
        :param virtual_name:
        :param app_config:
        :param deployment_path:
        :param deployment_config_content:
        :param message_config:
        :param deploy_tool_internal_path:
        :param current_user_key:
        :param deploy_cmd:
        :return:
        """
        try:
            task_id = str(uuid.uuid4())
            deploy_apps = await AppconfigDao.get_deploy_app([ item.get("app_id") for item in app_config])
            # print(f"deploy_apps${deploy_apps}")
            message_channel = await MessageDao.get_message(message_config.get("message_key"))
            vm = await ServerSettingDao.get_virtual_machine_info([virtual_key])
            # ------------------------------------------------------------------------------------
            enabled_message_channel = DeployTaskService.get_enabled_message_channel(message_channel)
            message_config["is_enable"] = 1 if enabled_message_channel else 0
            message_config["mes_url"] = enabled_message_channel.mes_url if enabled_message_channel else ""
            map1 = {item["app_id"]: item for item in app_config}
            # print(f"map1{map1}")
            map2 = {item1["id"]: item1 for item1 in [item.model_dump() for item in deploy_apps] }
            # print(f"map2{map2}")
            deploy_tasks = []
            for key in map1:
                merged = {**map1[key], **map2.get(key, {})}
                deploy_tasks.append(merged)

            await StrLogDao.record_deploy_log(
                task_id,
                current_user_key,
                deploy_tasks,
                "0",
                virtual_name,
                app_product_line
            )
            print(f"部署的应用${deploy_apps}")
            asyncio.create_task(DeployTaskService.exec_deploy_task(
                task_id, process_mode, deployment_path, deployment_config_content, deploy_tool_internal_path,
                [ item.model_dump() for item in vm][0],
                message_config,
                deploy_tasks,
                app_product_line,
                virtual_name,
                deploy_cmd,
                disable_wechat_notify,
                is_restart
            ))
            return {"msg": "重启开始" if is_restart else "部署开始", "task_id": task_id}
        except Exception as e:
            print(e)
            return {"msg": "重启下发失败" if is_restart else "部署下发失败", "task_id": 0}


    @staticmethod
    async def exec_deploy_task(task_id:str, process_mode: str, deployment_path: str, deployment_config_content: dict, deploy_tool_internal_path: str,
                               virtual_machine: dict, message_config: dict, apps: list, app_product_line:str, virtual_name:str,
                               deploy_cmd:str, disable_wechat_notify: bool = False, is_restart: bool = False):
        """
        开始部署
        :param task_id: 任务编号
        :param process_mode: 处理模式
        :param deployment_path: 部署工具所在机器的路径
        :param deployment_config_content: 部署工具的配置文件
        :param deploy_tool_internal_path: 部署工具内部的路径，deployment_config_content + deploy_tool_internal_path + 应用名字,便成为了全路径
        :param virtual_machine: 要部署的虚机的信息
        :param message_config: 消息通道的设置
        :param apps: 本次要部署的应用
        :param app_product_line: 产品线
        :param virtual_name: 虚机名字
        :param deploy_cmd: 最后要执行的命令
        :return: 无返回值
        """
        ssh_client = None
        try:

            if disable_wechat_notify:
                await StrLogDao.append_deploy_task_log(task_id, "3", "本次执行已临时关闭微信通知", "running")
            if DeployTaskService.can_send_message(message_config, ["部署前", "部署前后"], disable_wechat_notify):
                await StrLogDao.append_deploy_task_log(task_id, "3", "正在发送部署前通知", "running")
                if is_restart:
                    send_content = f"产品线：{app_product_line}\n部署机器：{virtual_name}\n{apps[0]['app_nickname']}应用正在重启"
                else:
                    send_content = DeployTaskService.build_params_dict(
                        message_config.get("before_content"), apps, app_product_line, virtual_name
                    )
                # print(f"部署前发送的内容（验证）:{send_content}")
                await send_mes(message_config.get("mes_url"), send_content)
            await StrLogDao.append_deploy_task_log(task_id, "5", "正在连接部署服务器", "running")
            ssh_session = SSHSession(virtual_machine.get("virtual_ip_address"), virtual_machine.get("virtual_ip_port"),
                                     virtual_machine.get("virtual_username"), virtual_machine.get("virtual_password"))
            ssh_client = await ssh_session.get_conn()
            await StrLogDao.append_deploy_task_log(task_id, "8", "正在写入部署配置", "running")
            c_path = os.path.join(deployment_path,'cluster.json')
            cmd = f"""cat > {c_path} << 'EOF' 
{json.dumps(deployment_config_content,ensure_ascii=False,indent=2)} 
EOF"""
            await ssh_client.run(cmd)
            if process_mode == '串行':
                for app in apps:
                    await DeployTaskService.deploy(task_id, app, deployment_path, deploy_tool_internal_path, ssh_client, is_restart)
            else:
                tasks = [
                    DeployTaskService.deploy(task_id, app, deployment_path, deploy_tool_internal_path, ssh_client, is_restart) for app in apps
                ]
                await asyncio.gather(*tasks)
            if not is_restart and not is_empty(deploy_cmd):
                print("最终的命令执行了")
                await StrLogDao.append_deploy_task_log(task_id, "96", "正在执行部署后命令", "running")
                await ssh_client.run(f"cd {deployment_path} && {deploy_cmd}")
            if DeployTaskService.can_send_message(message_config, ["部署后", "部署前后"], disable_wechat_notify):
                await StrLogDao.append_deploy_task_log(task_id, "98", "正在发送部署后通知", "running")
                if is_restart:
                    send_content = f"产品线：{app_product_line}\n部署机器：{virtual_name}\n{apps[0]['app_nickname']}应用重启完成"
                else:
                    send_content = DeployTaskService.build_params_dict(
                        message_config.get("end_content"), apps, app_product_line, virtual_name
                    )
                print(f"部署后发送的内容（验证）:{send_content}")
                await send_mes(message_config.get("mes_url"), send_content)
            await StrLogDao.append_deploy_task_log(task_id, "100", "", "complete")
        except Exception as e:
            print(f"报错了:{e}")
            await StrLogDao.append_deploy_task_log(task_id, "100", f"部署任务异常: {e}\nsilent test run deploy task fail", "complete")
        finally:
            if ssh_client is not None:
                ssh_client.close()
                await ssh_client.wait_closed()


    @staticmethod
    async def deploy(task_id:str, app:dict, deployment_path:str, deploy_tool_internal_path:str, ssh_client, is_restart: bool = False):
        try:
            if is_restart:
                await StrLogDao.append_deploy_log(
                    task_id, app.get('app_nickname'), str(DeployTaskService.DOWNLOAD_PROGRESS_END),
                    '重启应用，跳过清理和下载应用包', "2"
                )
            else:
                await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '10', '正在清理历史应用包', "2")
                # 构建删除原有包的命令
                rm_cmd = f"rm -rf {os.path.join(deployment_path, deploy_tool_internal_path, app.get('app_deploy_name'), 'package', app.get('app_before_name'))}*{app.get('app_end_name')}"
                print(f"删除命令{rm_cmd}")
                await ssh_client.run(rm_cmd)
                # 构建名字
                f_name = f"{app.get('app_before_name')}{app.get('version')}{app.get('app_end_name')}"
                if app.get("app_download_type") == 'ftp':
                    down_path = f"{app.get('app_download_type')}://{app.get('app_download_ip')}:{app.get('app_download_port')}/{os.path.join(app.get('app_download_path'), f_name)}"
                    save_path = f"{os.path.join(deployment_path, deploy_tool_internal_path, app.get('app_deploy_name'), 'package', f_name)}"
                    curl_auth = f"--user {app.get('app_download_uname')}:{app.get('app_download_passwd')}"
                    down_cmd = f"curl -sI --connect-timeout 10 --max-time 30 {curl_auth} {down_path} | grep -i Content-Length | awk '{{print $2}}' | tr -d '\\r'"
                    cmd = f"curl -s --connect-timeout 10 {curl_auth} {down_path} -o {save_path}"
                else:
                    down_path = f"{app.get('app_download_type')}://{app.get('app_download_ip')}:{app.get('app_download_port')}{os.path.join(app.get('app_download_path') + app.get('version'), f_name)}"
                    save_path = f"{os.path.join(deployment_path, deploy_tool_internal_path, app.get('app_deploy_name'), 'package', f_name)}"
                    down_cmd = f"curl -sI --connect-timeout 10 --max-time 30 {down_path} | grep -i Content-Length | awk '{{print $2}}' | tr -d '\\r'"
                    cmd = f"curl -s --connect-timeout 10 -o {save_path} {down_path}"
                await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '12', '正在获取应用包大小', "2")
                total_size = 0
                try:
                    total_size_result = await DeployTaskService.run_ssh_command(
                        ssh_client,
                        down_cmd,
                        DeployTaskService.PACKAGE_SIZE_TIMEOUT,
                    )
                    total_size_stdout = (total_size_result.stdout or "").strip()
                    total_size = int(total_size_stdout) if total_size_stdout.isdigit() else 0
                except asyncio.TimeoutError:
                    await StrLogDao.append_deploy_log(
                        task_id,
                        app.get('app_nickname'),
                        '13',
                        f'获取{f_name}大小超时，继续下载应用包',
                        "2",
                    )
                except Exception as e:
                    await StrLogDao.append_deploy_log(
                        task_id,
                        app.get('app_nickname'),
                        '13',
                        f'获取{f_name}大小失败: {e}，继续下载应用包',
                        "2",
                    )
                if total_size <= 0:
                    await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '15', f'未获取到{f_name}大小，正在下载应用包', "2")
                else:
                    await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), str(DeployTaskService.DOWNLOAD_PROGRESS_START), f'正在下载{f_name}', "2")
                process = await ssh_client.create_process(cmd)
                download_wait_task = asyncio.create_task(process.wait())
                last_progress = -1
                while not download_wait_task.done():
                    try:
                        if total_size > 0:
                            cmd_current = f"stat -c %s {save_path} 2>/dev/null || echo 0"
                            current_result = await ssh_client.run(cmd_current, check=False)
                            current_size = int((current_result.stdout or "0").strip() or 0)
                            progress = int((current_size / total_size) * 100)
                            if progress != last_progress and progress <= 100:
                                overall_progress = DeployTaskService.map_stage_progress(
                                    DeployTaskService.DOWNLOAD_PROGRESS_START,
                                    DeployTaskService.DOWNLOAD_PROGRESS_END,
                                    progress,
                                )
                                await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), overall_progress, '', "0")
                                last_progress = progress
                        elif last_progress < 0:
                            await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '30', '', "0")
                            last_progress = 30
                    except Exception as e:
                        print(f"报错了 {e}")
                    await asyncio.sleep(0.5)
                await download_wait_task
                if process.exit_status != 0:
                    await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '100', f'{f_name}下载失败，退出码: {process.exit_status}', "2")
                    await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '', 'silent test run deploy task fail', "1")
                    return ''
                await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), str(DeployTaskService.DOWNLOAD_PROGRESS_END), f'{f_name}下载完成', "2")

            # 构建部署命令
            deploy_cmd = f"cd {deployment_path} && {app.get('exec_cmd')}"
            # 执行部署命令
            await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), str(DeployTaskService.DEPLOY_PROGRESS_START), '正在执行部署命令', "2")
            process = await ssh_client.create_process(f"{deploy_cmd}")
            last_deploy_progress = DeployTaskService.DEPLOY_PROGRESS_START

            async def append_deploy_line(line: str):
                nonlocal last_deploy_progress
                match = DeployTaskService.DEPLOY_STEP_PATTERN.search(line)
                if match:
                    current = int(match.group(1))
                    total = int(match.group(2))
                    overall_progress = DeployTaskService.safe_progress(
                        DeployTaskService.map_stage_progress(
                            DeployTaskService.DEPLOY_PROGRESS_START,
                            DeployTaskService.DEPLOY_PROGRESS_END,
                            int(current * 100 / total) if total > 0 else 0,
                        )
                    )
                    if overall_progress > last_deploy_progress:
                        last_deploy_progress = overall_progress
                        await StrLogDao.append_deploy_log(
                            task_id,
                            app.get('app_nickname'),
                            str(overall_progress),
                            line,
                            "2",
                        )
                        return
                await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '', line, "1")

            await DeployTaskService.append_process_output(process, append_deploy_line)
            await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), str(DeployTaskService.DEPLOY_PROGRESS_END), '部署命令执行完成', "2")
            if not is_empty(app.get("verify_cmd")):
                await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), str(DeployTaskService.VERIFY_PROGRESS_START), '正在执行校验命令', "2")
                process = await ssh_client.create_process(app.get('verify_cmd'))
                await DeployTaskService.append_process_output(
                    process,
                    lambda line: StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '', line, "1"),
                )
            await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), str(DeployTaskService.VERIFY_PROGRESS_END), '应用部署流程完成，等待收尾', "2")
            await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '', 'silent test run deploy task success', "1")

            return ''
        except Exception as e:
            print(e)
            await StrLogDao.append_deploy_log(task_id, app.get('app_nickname'), '100',
                                              'silent test run deploy task fail', "2")
            return ''

    @staticmethod
    def build_params_dict(mes_content: str, apps:list, p_line:str, v_name:str) -> str:
        """
        构建参数字典
        :param mes_content:
        :param apps:
        :param p_line:
        :param v_name:
        :return:
        """
        pattern = r'\$\{([^}]+)\}'
        result = re.findall(pattern, mes_content)
        deploy_dic = {app.get("app_nickname").replace('-','_'):app.get("version") for app in apps}
        p_dic = {}
        for item in result:
            if item == 'app_product_line':
                p_dic[item] = p_line
            elif item == 'virtual_name':
                p_dic[item] = v_name
            else:
                p_dic[item] = deploy_dic.get(item, '')
        content = Template(mes_content).substitute(p_dic)
        return content
