from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import defer

from app.core.db import async_session
from app.models.str_host_maintain_task import StrHostMaintainTask as Task, StrHostMaintainTaskDetail as Detail
from app.models.str_host_maintain_template import StrHostMaintainTemplate as Template
from app.models.str_sys_menu import StrSysMenu
from app.models.str_sys_role import StrSysRole
from app.models.str_sys_role_menu import StrSysRoleMenu
from app.models.str_sys_user import StrSysUser
from app.models.str_sys_user_role import StrSysUserRole


class HostMaintainDao:
    @staticmethod
    async def has_menu(user_key: str, router_name: str) -> bool:
        query = (
            select(StrSysMenu.menu_key)
            .join(StrSysRoleMenu, StrSysRoleMenu.menu_key == StrSysMenu.menu_key)
            .join(StrSysRole, StrSysRole.role_key == StrSysRoleMenu.role_key)
            .join(StrSysUserRole, StrSysUserRole.role_key == StrSysRole.role_key)
            .join(StrSysUser, StrSysUser.user_key == StrSysUserRole.user_key)
            .where(StrSysUser.user_key == user_key, StrSysUser.status == 1,
                   StrSysRole.is_delete == 0, StrSysMenu.menu_router_name == router_name)
            .limit(1)
        )
        async with async_session() as session:
            return (await session.execute(query)).first() is not None

    @staticmethod
    async def get_templates(user_key: str, is_public: int, keyword: str, page: int, size: int):
        filters = [Template.is_delete == 0, Template.is_public == is_public]
        if not is_public:
            filters.append(Template.user_key == user_key)
        if keyword:
            filters.append(Template.template_name.contains(keyword, autoescape=True))

        # 列表不读取 LONGTEXT，使用、编辑或另存时再按当前权限读取正文。
        query = (
            select(Template.template_key, Template.template_name, Template.description,
                   Template.is_public, Template.updated_at, StrSysUser.username.label("creator"),
                   (Template.user_key == user_key).label("is_owner"))
            .outerjoin(StrSysUser, StrSysUser.user_key == Template.user_key)
            .where(*filters)
            .order_by(Template.updated_at.desc(), Template.id.desc())
            .offset((page - 1) * size).limit(size)
        )
        async with async_session() as session:
            count = await session.execute(select(func.count(Template.id)).where(*filters))
            rows = await session.execute(query)
            return {"total_count": count.scalar_one(), "templates": rows.mappings().all()}

    @staticmethod
    async def get_template_detail(user_key: str, template_key: str):
        query = select(Template).where(
            Template.template_key == template_key, Template.is_delete == 0,
            or_(Template.user_key == user_key, Template.is_public == 1),
        )
        async with async_session() as session:
            return (await session.execute(query)).scalar_one_or_none()

    @staticmethod
    async def add_template(template: Template):
        async with async_session() as session:
            session.add(template)
            await session.commit()

    @staticmethod
    async def update_owned_template(user_key: str, template_key: str, values: dict) -> bool:
        # 编辑、变更共享范围和软删除使用同一条带归属条件的更新，避免先查后写。
        statement = update(Template).where(
            Template.template_key == template_key,
            Template.user_key == user_key,
            Template.is_delete == 0,
        ).values(**values, updated_at=datetime.now())
        async with async_session() as session:
            result = await session.execute(statement)
            await session.commit()
            return result.rowcount == 1

    @staticmethod
    async def add_task(task: Task, details: list):
        async with async_session() as session:
            session.add(task)
            session.add_all(details)
            await session.commit()

    @staticmethod
    async def record_host(task_key: str, detail_key: str, status: str, **result) -> bool:
        # 统一先锁任务行，避免多台主机同时结束时汇总计数被覆盖。
        async with async_session() as session:
            task = (await session.execute(
                select(Task).options(defer(Task.script_content)).where(Task.task_key == task_key).with_for_update()
            )).scalar_one()
            if task.status not in ("pending", "running"):
                return False
            now = datetime.now()
            starting = status == "running"
            result["started_at" if starting else "finished_at"] = now
            change = await session.execute(update(Detail).where(
                Detail.task_key == task_key, Detail.detail_key == detail_key,
                Detail.status == ("pending" if starting else "running"),
            ).values(status=status, **result))
            if not change.rowcount:
                return False
            if starting:
                task.status = "running"
                task.started_at = task.started_at or now
            else:
                if status == "success":
                    task.success_count += 1
                else:
                    task.fail_count += 1
                if task.success_count + task.fail_count == task.total_count:
                    task.status = "success" if not task.fail_count else "failed"
                    if task.success_count and task.fail_count:
                        task.status = "partial"
                    task.finished_at = now
            await session.commit()
            return True

    @staticmethod
    async def interrupt_task(task_key: str, inactive_before=None):
        async with async_session() as session:
            task = (await session.execute(select(Task).options(defer(Task.script_content)).where(
                Task.task_key == task_key, Task.status.in_(("pending", "running")),
            ).with_for_update())).scalar_one_or_none()
            if task is None:
                return
            if inactive_before:
                recent = await session.execute(select(Detail.id).where(
                    Detail.task_key == task_key,
                    func.coalesce(Detail.finished_at, Detail.started_at, Detail.created_at) >= inactive_before,
                ).limit(1))
                if recent.first():
                    return
            task.status = "interrupted"
            task.finished_at = datetime.now()
            await session.execute(update(Detail).where(
                Detail.task_key == task_key, Detail.status.in_(("pending", "running")),
            ).values(status="interrupted", finished_at=task.finished_at,
                     error_message="执行中断，未取得最终结果，请核实主机状态后再操作。"))
            await session.commit()
            return True

    @staticmethod
    async def get_tasks(user_key: str, page: int, size: int):
        query = select(
            Task.task_key, Task.task_name, Task.status, Task.total_count, Task.success_count,
            Task.fail_count, Task.created_at, Task.started_at, Task.finished_at,
        ).where(Task.user_key == user_key).order_by(
            Task.created_at.desc(), Task.id.desc()
        ).offset((page - 1) * size).limit(size)
        async with async_session() as session:
            count = await session.execute(select(func.count(Task.id)).where(Task.user_key == user_key))
            rows = await session.execute(query)
            return {"total_count": count.scalar_one(), "tasks": rows.mappings().all()}

    @staticmethod
    async def get_task_detail(user_key: str, task_key: str, detail_key: str, progress_only: bool):
        async with async_session() as session:
            query = select(Task).where(Task.task_key == task_key, Task.user_key == user_key)
            if progress_only:
                query = query.options(defer(Task.script_content))
            task = (await session.execute(query)).scalar_one_or_none()
            if not task:
                return None
            hosts = (await session.execute(select(
                Detail.detail_key, Detail.virtual_name, Detail.virtual_ip_address, Detail.status,
                Detail.exit_code, Detail.error_message, Detail.started_at, Detail.finished_at,
            ).where(Detail.task_key == task_key).order_by(Detail.id))).mappings().all()
            if not hosts:
                return None
            # 仅加载选中主机的输出，且必须属于本人的本次任务。
            selected = detail_key or hosts[0]["detail_key"]
            if not any(row["detail_key"] == selected for row in hosts):
                return None
            result = task.model_dump(exclude={"id", "user_key", "template_key", "script_content"})
            if not progress_only:
                result["script_content"] = task.script_content
                result["output"] = (await session.execute(select(Detail.output).where(
                    Detail.task_key == task_key, Detail.detail_key == selected,
                ))).scalar_one()
            return {**result, "hosts": hosts, "detail_key": selected}
