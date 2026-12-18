"""需求任务中心的数据访问。一次业务写入共用同一会话和事务。"""
from contextlib import asynccontextmanager
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import async_session
from app.models.str_sys_menu import StrSysMenu
from app.models.str_sys_message import StrSysMessage as Message
from app.models.str_sys_role import StrSysRole
from app.models.str_sys_role_menu import StrSysRoleMenu
from app.models.str_sys_user import StrSysUser as User
from app.models.str_sys_user_role import StrSysUserRole
from app.models.str_testing_board import StrTestingBoard as Board
from app.models.str_testing_column import StrTestingColumn as Column
from app.models.str_testing_product import StrTestingProduct as Product
from app.models.str_testing_task import StrTestingTask as Task
from app.models.str_testing_task_log import StrTestingTaskLog as Log
from app.models.str_testing_version import StrTestingVersion as Version
from app.models.str_todo_notice import StrTodoNotice as Todo


class TaskCenterDao:
    def __init__(self, session: AsyncSession):
        self.session = session

    @classmethod
    @asynccontextmanager
    async def open(cls, *, write=False):
        async with async_session() as session:
            try:
                yield cls(session)
                if write:
                    await session.commit()
            except Exception:
                await session.rollback()
                raise

    def add(self, *records):
        self.session.add_all(records)

    @staticmethod
    async def has_menu(user_key: str) -> bool:
        query = (
            select(StrSysMenu.menu_key)
            .join(StrSysRoleMenu, StrSysRoleMenu.menu_key == StrSysMenu.menu_key)
            .join(StrSysRole, StrSysRole.role_key == StrSysRoleMenu.role_key)
            .join(StrSysUserRole, StrSysUserRole.role_key == StrSysRole.role_key)
            .join(User, User.user_key == StrSysUserRole.user_key)
            .where(User.user_key == user_key, User.status == 1, StrSysRole.is_delete == 0,
                   StrSysMenu.menu_router_name == "demandcenter").limit(1)
        )
        async with async_session() as session:
            return (await session.execute(query)).first() is not None

    async def options(self):
        # 多角色用户只列一次，测试人员优先，组内按账号创建时间排序。
        tester = (
            select(StrSysUserRole.user_key)
            .join(StrSysRole, StrSysRole.role_key == StrSysUserRole.role_key)
            .where(StrSysUserRole.user_key == User.user_key, StrSysRole.is_delete == 0,
                   StrSysRole.role_name == "测试").exists()
        )
        users = (select(User.user_key, User.nickname, User.username)
                 .where(User.status == 1).order_by(tester.desc(), User.created_at, User.id))
        channels = select(Message.mes_key, Message.mes_name).where(
            Message.is_enable == 1, Message.is_delete == 0
        ).order_by(Message.mes_name)
        return {
            "users": (await self.session.execute(users)).mappings().all(),
            "channels": (await self.session.execute(channels)).mappings().all(),
        }

    async def active_users(self, keys):
        query = select(User.user_key).where(User.user_key.in_(keys), User.status == 1)
        return set((await self.session.execute(query)).scalars())

    async def enabled_channel_url(self, key):
        query = select(Message.mes_url).where(
            Message.mes_key == key, Message.is_delete == 0, Message.is_enable == 1
        )
        return (await self.session.execute(query)).scalar_one_or_none()

    async def has_tasks(self, version_key):
        query = select(Task.id).where(Task.version_key == version_key, Task.is_delete == 0).limit(1)
        return (await self.session.execute(query)).first() is not None

    async def page(self, query, params):
        count = select(func.count()).select_from(query.order_by(None).subquery())
        total = (await self.session.execute(count)).scalar_one()
        query = query.offset((params.current_page - 1) * params.current_count).limit(params.current_count)
        return total, (await self.session.execute(query)).mappings().all()

    async def products(self, params):
        query = select(Product.product_key, Product.product_name, Product.description).where(Product.is_delete == 0)
        if params.keyword:
            query = query.where(Product.product_name.contains(params.keyword, autoescape=True))
        total, products = await self.page(query.order_by(Product.id.desc()), params)
        return {"total_count": total, "products": products}

    async def lock_product(self, key):
        query = select(Product).where(Product.product_key == key, Product.is_delete == 0).with_for_update()
        return (await self.session.execute(query)).scalar_one_or_none()

    async def product_name_taken(self, name, exclude=None):
        query = select(Product.id).where(Product.product_name == name, Product.is_delete == 0)
        if exclude:
            query = query.where(Product.product_key != exclude)
        return (await self.session.execute(query.limit(1).with_for_update())).first() is not None

    async def has_versions(self, product_key):
        query = select(Version.id).where(Version.product_key == product_key, Version.is_delete == 0)
        return (await self.session.execute(query.limit(1))).first() is not None

    async def version_num_taken(self, product_key, number, exclude=None):
        query = select(Version.id).where(
            Version.product_key == product_key, Version.version_num == number, Version.is_delete == 0
        )
        if exclude:
            query = query.where(Version.version_key != exclude)
        return (await self.session.execute(query.limit(1))).first() is not None

    async def versions(self, params):
        query = (
            select(Version.version_key, Version.version_num, Version.version_name, Version.release_date,
                   Version.product_key, Product.product_name, Version.creator_key, Version.board_key,
                   Version.is_archived, Version.message_key, Version.dispatch_content)
            .join(Product, Product.product_key == Version.product_key)
            .where(Product.is_delete == 0, Version.is_delete == 0, Version.is_archived == params.is_archived)
        )
        if params.product_key:
            query = query.where(Version.product_key == params.product_key)
        if params.version_key:
            query = query.where(Version.version_key == params.version_key)
        if params.keyword:
            query = query.where(or_(
                Version.version_name.contains(params.keyword, autoescape=True),
                Version.version_num.contains(params.keyword, autoescape=True),
                Product.product_name.contains(params.keyword, autoescape=True),
            ))
        total, versions = await self.page(query.order_by(Version.id.desc()), params)
        counts = {}
        if versions:
            stats = select(Task.version_key, func.count(Task.id), func.count(Task.completed_at)).where(
                Task.is_delete == 0, Task.version_key.in_([r.version_key for r in versions])
            ).group_by(Task.version_key)
            counts = {k: (n, done) for k, n, done in (await self.session.execute(stats)).all()}
        data = []
        for row in versions:
            count, done = counts.get(row.version_key, (0, 0))
            data.append(dict(row, task_count=count, completed_count=done))
        return {"total_count": total, "versions": data}

    async def version(self, key, *, lock=False):
        query = select(Version).where(Version.version_key == key, Version.is_delete == 0)
        if lock:
            query = query.with_for_update()
        return (await self.session.execute(query)).scalar_one_or_none()

    async def templates(self, params):
        query = select(Board).where(Board.is_template == 1, Board.is_delete == 0)
        if params.keyword:
            query = query.where(Board.board_name.contains(params.keyword, autoescape=True))
        total, rows = await self.page(query.order_by(Board.id.desc()), params)
        return total, [r[Board] for r in rows]

    async def board(self, key, *, template, lock=False):
        query = select(Board).where(Board.board_key == key, Board.is_template == template, Board.is_delete == 0)
        if lock:
            query = query.with_for_update()
        return (await self.session.execute(query)).scalar_one_or_none()

    async def columns(self, board_keys, *, lock=False):
        if not board_keys:
            return []
        query = select(Column).where(Column.board_key.in_(board_keys)).order_by(Column.board_key, Column.sort_order)
        if lock:
            query = query.with_for_update()
        return (await self.session.execute(query)).scalars().all()

    async def replace_rounds(self, board_key, rounds):
        # 仅替换模板的测试轮次，保留待测试和待验收两列。
        await self.session.execute(delete(Column).where(
            Column.board_key == board_key, Column.column_type == "testing"
        ))
        await self.session.execute(update(Column).where(
            Column.board_key == board_key, Column.column_type == "acceptance"
        ).values(sort_order=len(rounds) + 2))
        self.add(*rounds)

    async def tasks(self, params):
        query = (
            select(Task.task_key, Task.version_key, Task.title, Task.correlation_num, Task.description,
                   Task.priority, Task.assignee_key, User.nickname.label("assignee_name"),
                   Task.sort_order, Task.column_key, Column.column_name, Column.column_type,
                   Task.estimate_minutes, Task.started_at, Task.completed_at, Task.acceptance_status)
            .outerjoin(User, User.user_key == Task.assignee_key)
            .outerjoin(Column, Column.column_key == Task.column_key)
            .where(Task.version_key == params.version_key, Task.is_delete == 0)
        )
        if params.assignee_key:
            query = query.where(Task.assignee_key == params.assignee_key)
        if params.column_key:
            query = query.where(Task.column_key == params.column_key)
        if params.keyword:
            query = query.where(or_(
                Task.title.contains(params.keyword, autoescape=True),
                Task.correlation_num.contains(params.keyword, autoescape=True),
                User.nickname.contains(params.keyword, autoescape=True),
            ))
        total, tasks = await self.page(query.order_by(Task.sort_order, Task.id), params)
        return {"total_count": total, "tasks": tasks}

    async def lock_task(self, version_key, task_key):
        query = select(Task).where(
            Task.version_key == version_key, Task.task_key == task_key, Task.is_delete == 0
        ).with_for_update()
        return (await self.session.execute(query)).scalar_one_or_none()

    async def overtime_versions(self):
        query = (select(Version.version_key, Product.product_name)
                 .join(Product, Product.product_key == Version.product_key)
                 .join(Board, Board.board_key == Version.board_key)
                 .where(Product.is_delete == 0, Version.is_delete == 0, Version.is_archived == 0,
                        Board.is_delete == 0, Board.is_template == 0, Board.overtime_notify == 1,
                        select(Task.id).where(Task.version_key == Version.version_key,
                                              Task.is_delete == 0, Task.started_at.is_not(None),
                                              Task.completed_at.is_(None)).exists()))
        return (await self.session.execute(query)).all()

    async def overtime_tasks(self, version):
        query = (select(Task, func.coalesce(func.nullif(User.nickname, ""), User.username))
                 .join(Column, Column.column_key == Task.column_key)
                 .outerjoin(User, User.user_key == Task.assignee_key)
                 .where(Task.version_key == version.version_key, Task.is_delete == 0,
                        Task.started_at.is_not(None), Task.completed_at.is_(None),
                        Task.estimate_minutes > 0, Task.acceptance_status == "pending",
                        Column.board_key == version.board_key, Column.column_type == "testing"))
        return (await self.session.execute(query)).all()

    async def existing_overtime_keys(self, task_keys):
        # 已处理、已删除的待办也参与去重。
        query = select(Todo.notice_key).where(Todo.biz_type == "testing_task",
                                              Todo.biz_key.in_(task_keys), Todo.todo_type == "testing_overtime")
        return set((await self.session.execute(query)).scalars())

    async def finish_overtime(self, task_keys, at):
        await self.session.execute(update(Todo).where(
            Todo.biz_type == "testing_task", Todo.biz_key.in_(task_keys),
            Todo.todo_type == "testing_overtime", Todo.todo_status == "pending",
            Todo.is_delete == 0
        ).values(todo_status="completed", is_read=1, updated_at=at)
            .execution_options(synchronize_session=False))

    async def pending_acceptance_keys(self, version):
        query = (select(Task.task_key).join(Column, Column.column_key == Task.column_key)
                 .where(Task.version_key == version.version_key, Task.is_delete == 0,
                        Column.board_key == version.board_key, Column.column_type == "acceptance",
                        Task.acceptance_status == "pending"))
        return set((await self.session.execute(query)).scalars())

    async def task_history(self, task_keys):
        query = (select(Log, func.coalesce(func.nullif(User.nickname, ""), User.username, Log.operator_key))
                 .outerjoin(User, User.user_key == Log.operator_key)
                 .where(Log.task_key.in_(task_keys), Log.is_cancelled == 0,
                        Log.log_type.in_(("stage", "pause", "accept", "revoke")))
                 .order_by(Log.task_key, Log.entered_at, Log.id))
        return (await self.session.execute(query)).all()

    async def lock_task_segments(self, task_key):
        query = select(Log).where(
            Log.task_key == task_key, Log.is_cancelled == 0, Log.log_type.in_(("stage", "pause"))
        ).order_by(Log.entered_at, Log.id).with_for_update()
        return (await self.session.execute(query)).scalars().all()

    async def finish_segment(self, segment_id, at, minutes, *, cancelled=False):
        # 先释放唯一活动槽，再插入新段或重新打开上一段，避免依赖 ORM 的提交顺序。
        await self.session.execute(update(Log).where(
            Log.id == segment_id, Log.open_slot == 1
        ).values(left_at=at, duration_minutes=minutes, is_cancelled=int(cancelled))
            .execution_options(synchronize_session=False))

    async def close_segments(self, version_key, at: datetime, task_key=None):
        keys = select(Task.task_key).where(Task.version_key == version_key, Task.is_delete == 0)
        if task_key:
            keys = keys.where(Task.task_key == task_key)
        await self.finish_overtime(keys, at)
        await self.session.execute(update(Log).where(
            Log.task_key.in_(keys), Log.open_slot == 1
        ).values(left_at=at).execution_options(synchronize_session=False))

    async def delete_version_tasks(self, version_key):
        await self.session.execute(update(Task).where(
            Task.version_key == version_key, Task.is_delete == 0
        ).values(is_delete=1))
