# -*- coding: utf-8 -*-
# @Time    : 2026/7/5 21:30
# @Author  : Codex
# @File    : remote_file_service.py
# @Description : 远程文件管理服务

import os
import shlex
import tempfile
import uuid
from typing import Tuple

from fastapi import HTTPException, UploadFile

from app.dao.host_management.server_setting_dao import ServerSettingDao
from app.utils.ssh_async_utils import SSHSession


class RemoteFileService:

    @staticmethod
    async def _get_vm(v_key: str):
        vm_data = await ServerSettingDao.get_virtual_machine_info([v_key])
        if not vm_data:
            raise HTTPException(status_code=404, detail="虚拟机不存在")
        return vm_data[0]

    @staticmethod
    async def _get_ssh(v_key: str) -> SSHSession:
        vm = await RemoteFileService._get_vm(v_key)
        return SSHSession(
            vm.virtual_ip_address,
            vm.virtual_ip_port,
            vm.virtual_username,
            vm.virtual_password
        )

    @staticmethod
    async def list_dir(v_key: str, path: str = "/") -> dict:
        ssh_session = await RemoteFileService._get_ssh(v_key)
        target_path = path or "/"
        quoted_path = shlex.quote(target_path)
        cmd = (
            "if [ ! -d {path} ]; then "
            "echo '__REMOTE_FILE_ERROR__NOT_DIR__'; "
            "exit 1; "
            "fi; "
            "find {path} -mindepth 1 -maxdepth 1 "
            "-printf '%f\\t%p\\t%y\\t%s\\t%T@\\n' 2>/dev/null | sort"
        ).format(path=quoted_path)
        res = await ssh_session.run_cmd(cmd)
        if not res.get("status"):
            raise HTTPException(status_code=500, detail=res.get("resultset", "获取目录失败"))
        stdout = res.get("stdout", "")
        stderr = res.get("stderr", "")
        if "__REMOTE_FILE_ERROR__NOT_DIR__" in stdout or res.get("exit_code") != 0:
            raise HTTPException(status_code=400, detail=stderr.strip() or f"{target_path} 不是目录")

        items = []
        for line in stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) != 5:
                continue
            name, item_path, file_type, size, mtime = parts
            item_kind = "dir" if file_type == "d" else "file"
            items.append({
                "name": name,
                "path": item_path,
                "type": item_kind,
                "size": int(float(size or 0)),
                "mtime": mtime,
                "has_children": item_kind == "dir"
            })

        items.sort(key=lambda item: (item["type"] != "dir", item["name"].lower()))
        return {
            "path": target_path,
            "items": items
        }

    @staticmethod
    async def upload_file(v_key: str, target_path: str, file: UploadFile, extract: bool = False) -> dict:
        ssh_session = await RemoteFileService._get_ssh(v_key)
        target_dir = target_path or "/"
        remote_file_path = os.path.join(target_dir, file.filename or "upload.bin")
        suffix = os.path.splitext(file.filename or "")[1]
        temp_path = ""
        extracted = False
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
                temp_path = temp_file.name
                while chunk := await file.read(1024 * 1024):
                    temp_file.write(chunk)

            await ssh_session.upload_file(temp_path, remote_file_path)

            if extract:
                lower_name = (file.filename or "").lower()
                if lower_name.endswith(".tar.gz") or lower_name.endswith(".tgz"):
                    extract_cmd = f"tar -xzf {shlex.quote(remote_file_path)} -C {shlex.quote(target_dir)}"
                elif lower_name.endswith(".tar"):
                    extract_cmd = f"tar -xf {shlex.quote(remote_file_path)} -C {shlex.quote(target_dir)}"
                else:
                    raise HTTPException(status_code=400, detail="仅支持解压 .tar/.tar.gz/.tgz 文件")

                res = await ssh_session.run_cmd(extract_cmd)
                if not res.get("status") or res.get("exit_code") != 0:
                    raise HTTPException(status_code=500, detail=res.get("stderr") or "远程解压失败")
                extracted = True

            return {
                "target_path": target_dir,
                "file_name": file.filename or "upload.bin",
                "uploaded": True,
                "extracted": extracted
            }
        finally:
            await file.close()
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

    @staticmethod
    async def download_file(v_key: str, path: str) -> Tuple[str, str]:
        ssh_session = await RemoteFileService._get_ssh(v_key)
        quoted_path = shlex.quote(path)
        stat_cmd = f"if [ ! -f {quoted_path} ]; then echo '__REMOTE_FILE_ERROR__NOT_FILE__'; exit 1; fi"
        stat_res = await ssh_session.run_cmd(stat_cmd)
        if "__REMOTE_FILE_ERROR__NOT_FILE__" in stat_res.get("stdout", "") or stat_res.get("exit_code") != 0:
            raise HTTPException(status_code=400, detail=f"{path} 不是文件")

        local_file = tempfile.NamedTemporaryFile(delete=False)
        local_file_path = local_file.name
        local_file.close()
        await ssh_session.download_file(path, local_file_path)
        return local_file_path, os.path.basename(path)

    @staticmethod
    async def download_dir(v_key: str, path: str) -> Tuple[str, str]:
        ssh_session = await RemoteFileService._get_ssh(v_key)
        target_path = path.rstrip("/") or "/"
        base_name = os.path.basename(target_path) or "root"
        remote_tar_path = f"/tmp/qop_download_{uuid.uuid4().hex}.tar.gz"
        parent_dir = os.path.dirname(target_path) or "/"
        tar_cmd = (
            "if [ ! -d {path} ]; then "
            "echo '__REMOTE_FILE_ERROR__NOT_DIR__'; "
            "exit 1; "
            "fi; "
            "tar -czf {tar_path} -C {parent_dir} {base_name}"
        ).format(
            path=shlex.quote(target_path),
            tar_path=shlex.quote(remote_tar_path),
            parent_dir=shlex.quote(parent_dir),
            base_name=shlex.quote(base_name)
        )
        tar_res = await ssh_session.run_cmd(tar_cmd)
        if "__REMOTE_FILE_ERROR__NOT_DIR__" in tar_res.get("stdout", "") or tar_res.get("exit_code") != 0:
            raise HTTPException(status_code=400, detail=tar_res.get("stderr") or f"{path} 不是目录")

        local_file = tempfile.NamedTemporaryFile(delete=False, suffix=".tar.gz")
        local_file_path = local_file.name
        local_file.close()
        try:
            await ssh_session.download_file(remote_tar_path, local_file_path)
            return local_file_path, f"{base_name}.tar.gz"
        finally:
            await ssh_session.run_cmd(f"rm -f {shlex.quote(remote_tar_path)}")
