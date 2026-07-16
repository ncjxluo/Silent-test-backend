# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : api_case_template_dao.py
# @Description : 接口用例模板数据访问层

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import and_, delete, desc, select

from app.core.db import async_session
from app.models.str_case_template import StrCaseTemplate
from app.models.str_case_template_case_ref import StrCaseTemplateCaseRef
from app.models.str_case_template_slot import StrCaseTemplateSlot
from app.models.str_case_template_version import StrCaseTemplateVersion
from app.models.str_todo_notice import StrTodoNotice


class ApiCaseTemplateDao:

    @staticmethod
    def _dump_json(value: Any) -> Optional[str]:
        if value is None:
            return None
        return json.dumps(value, ensure_ascii=False)

    @staticmethod
    def _load_json(value: Optional[str], default: Any):
        if not value:
            return default
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return default

    @staticmethod
    async def save_case_template(
        current_user_key: str,
        template_key: Optional[str],
        template_name: str,
        scene_type: str,
        template_desc: Optional[str],
        source_case_key: Optional[str],
        source_case_name: Optional[str],
        template_tree: List[Dict[str, Any]],
        slots: List[Dict[str, Any]],
        parent_version_key: Optional[str],
        upgrade_summary: Optional[Dict[str, Any]],
    ) -> dict:
        try:
            async with async_session() as session:
                template = None
                if template_key:
                    result = await session.execute(
                        select(StrCaseTemplate).where(
                            and_(
                                StrCaseTemplate.template_key == template_key,
                                StrCaseTemplate.creator_user_key == current_user_key,
                                StrCaseTemplate.is_delete == 0,
                            )
                        )
                    )
                    template = result.scalars().first()

                if template is None:
                    template_key = template_key or str(uuid.uuid4())
                    template = StrCaseTemplate(
                        template_key=template_key,
                        template_name=template_name,
                        scene_type=scene_type,
                        template_desc=template_desc,
                        source_case_key=source_case_key,
                        source_case_name=source_case_name,
                        latest_version=0,
                        latest_slot_count=0,
                        creator_user_key=current_user_key,
                    )
                    session.add(template)
                    next_version = 1
                else:
                    next_version = template.latest_version + 1
                    template.template_name = template_name
                    template.scene_type = scene_type
                    template.template_desc = template_desc
                    template.source_case_key = source_case_key
                    template.source_case_name = source_case_name
                    template.updated_at = datetime.now()

                version_key = str(uuid.uuid4())
                slot_count = len(slots)
                version = StrCaseTemplateVersion(
                    version_key=version_key,
                    template_key=template.template_key,
                    template_version=next_version,
                    parent_version_key=parent_version_key,
                    template_desc=template_desc,
                    source_case_key=source_case_key,
                    source_case_name=source_case_name,
                    template_tree=ApiCaseTemplateDao._dump_json(template_tree) or "[]",
                    slot_count=slot_count,
                    upgrade_summary=ApiCaseTemplateDao._dump_json(upgrade_summary),
                    creator_user_key=current_user_key,
                )
                session.add(version)
                await ApiCaseTemplateDao.add_version_slots(
                    session=session,
                    template_key=template.template_key,
                    version_key=version_key,
                    slots=slots,
                )

                template.latest_version = next_version
                template.latest_version_key = version_key
                template.latest_slot_count = slot_count
                template.updated_at = datetime.now()
                todo_notice_count = 0
                if next_version > 1:
                    todo_notice_count = await ApiCaseTemplateDao.create_upgrade_todo_notices(
                        session=session,
                        current_user_key=current_user_key,
                        template=template,
                        version=version,
                    )

                await session.commit()
            return {
                "msg": "保存成功",
                "template_key": template.template_key,
                "version_key": version_key,
                "template_version": next_version,
                "todo_notice_count": todo_notice_count,
            }
        except Exception as e:
            print(e)
            return {"msg": "保存失败"}

    @staticmethod
    async def create_upgrade_todo_notices(
        session: AsyncSession,
        current_user_key: str,
        template: StrCaseTemplate,
        version: StrCaseTemplateVersion,
    ) -> int:
        """模板升级后，只给其他负责人创建待处理通知，自己名下的实例仍由当前操作者自行处理。"""
        impacted_result = await session.execute(
            select(StrCaseTemplateCaseRef).where(
                and_(
                    StrCaseTemplateCaseRef.template_key == template.template_key,
                    StrCaseTemplateCaseRef.is_delete == 0,
                    StrCaseTemplateCaseRef.owner_user_key != current_user_key,
                    StrCaseTemplateCaseRef.template_version < version.template_version,
                )
            )
        )
        impacted_refs = impacted_result.scalars().all()
        created_count = 0

        for case_ref in impacted_refs:
            biz_key = f"{template.template_key}:{case_ref.case_key}"
            await session.execute(
                delete(StrTodoNotice).where(
                    and_(
                        StrTodoNotice.todo_type == "template_upgrade",
                        StrTodoNotice.biz_type == "case_template_upgrade",
                        StrTodoNotice.biz_key == biz_key,
                        StrTodoNotice.receiver_user_key == case_ref.owner_user_key,
                        StrTodoNotice.todo_status != "completed",
                        StrTodoNotice.is_delete == 0,
                    )
                )
            )
            action_payload = ApiCaseTemplateDao._dump_json(
                {
                    "entry_type": "api_case_template_upgrade",
                    "biz_key": biz_key,
                    "project_key": case_ref.case_project_key,
                    "case_key": case_ref.case_key,
                    "case_branch_key": case_ref.case_branch_key,
                    "case_folder_key": case_ref.case_folder_key,
                    "template_key": template.template_key,
                    "template_version": version.template_version,
                    "template_version_key": version.version_key,
                }
            )
            session.add(
                StrTodoNotice(
                    todo_type="template_upgrade",
                    todo_title=f"模板升级待处理：{template.template_name}",
                    todo_content=(
                        f"模板 {template.template_name} 已升级到 v{version.template_version}，"
                        f"请处理用例《{case_ref.case_name}》的模板升级。"
                    ),
                    todo_status="pending",
                    biz_type="case_template_upgrade",
                    biz_key=biz_key,
                    project_key=case_ref.case_project_key,
                    sender_user_key=current_user_key,
                    receiver_user_key=case_ref.owner_user_key,
                    action_payload=action_payload,
                )
            )
            created_count += 1
        return created_count

    @staticmethod
    async def add_version_slots(
        session: AsyncSession,
        template_key: str,
        version_key: str,
        slots: List[Dict[str, Any]],
    ):
        slot_rows = []
        for index, slot in enumerate(slots):
            slot_rows.append(
                StrCaseTemplateSlot(
                    template_key=template_key,
                    version_key=version_key,
                    slot_key=slot.get("slot_key"),
                    slot_label=slot.get("slot_label"),
                    field_label=slot.get("field_label"),
                    component_category=slot.get("component_category"),
                    component_category_label=slot.get("component_category_label"),
                    component_group_label=slot.get("component_group_label"),
                    component_name=slot.get("component_name"),
                    thread_group_id=slot.get("thread_group_id"),
                    thread_group_name=slot.get("thread_group_name"),
                    field_type=slot.get("field_type"),
                    default_value=ApiCaseTemplateDao._dump_json(slot.get("default_value")),
                    current_value_text=slot.get("current_value_text"),
                    binding=ApiCaseTemplateDao._dump_json(slot.get("binding")) or "{}",
                    slot_order=index,
                )
            )
        session.add_all(slot_rows)

    @staticmethod
    async def get_case_templates(current_user_key: str, scene_type: Optional[str]):
        async with async_session() as session:
            conditions = [
                StrCaseTemplate.creator_user_key == current_user_key,
                StrCaseTemplate.is_delete == 0,
            ]
            if scene_type:
                conditions.append(StrCaseTemplate.scene_type == scene_type)
            result = await session.execute(
                select(StrCaseTemplate)
                .where(and_(*conditions))
                .order_by(desc(StrCaseTemplate.updated_at), desc(StrCaseTemplate.created_at))
            )
            return result.scalars().all()

    @staticmethod
    async def get_case_template_versions(current_user_key: str, template_key: str):
        async with async_session() as session:
            result = await session.execute(
                select(StrCaseTemplateVersion)
                .join(StrCaseTemplate, StrCaseTemplate.template_key == StrCaseTemplateVersion.template_key)
                .where(
                    and_(
                        StrCaseTemplateVersion.template_key == template_key,
                        StrCaseTemplateVersion.is_delete == 0,
                        StrCaseTemplate.creator_user_key == current_user_key,
                        StrCaseTemplate.is_delete == 0,
                    )
                )
                .order_by(desc(StrCaseTemplateVersion.template_version))
            )
            return result.scalars().all()

    @staticmethod
    async def get_case_template_detail(
        current_user_key: str,
        template_key: str,
        version_key: Optional[str] = None,
        template_version: Optional[int] = None,
    ) -> Optional[dict]:
        async with async_session() as session:
            template_result = await session.execute(
                select(StrCaseTemplate).where(
                    and_(
                        StrCaseTemplate.template_key == template_key,
                        StrCaseTemplate.creator_user_key == current_user_key,
                        StrCaseTemplate.is_delete == 0,
                    )
                )
            )
            template = template_result.scalars().first()
            if not template:
                return None

            version_conditions = [
                StrCaseTemplateVersion.template_key == template_key,
                StrCaseTemplateVersion.is_delete == 0,
            ]
            if version_key:
                version_conditions.append(StrCaseTemplateVersion.version_key == version_key)
            elif template_version is not None:
                version_conditions.append(StrCaseTemplateVersion.template_version == template_version)
            else:
                version_conditions.append(StrCaseTemplateVersion.version_key == template.latest_version_key)

            version_result = await session.execute(
                select(StrCaseTemplateVersion).where(and_(*version_conditions))
            )
            version = version_result.scalars().first()
            if not version:
                return None

            slot_result = await session.execute(
                select(StrCaseTemplateSlot)
                .where(
                    and_(
                        StrCaseTemplateSlot.version_key == version.version_key,
                        StrCaseTemplateSlot.is_delete == 0,
                    )
                )
                .order_by(StrCaseTemplateSlot.slot_order)
            )
            slots = slot_result.scalars().all()

            return {
                "template_key": template.template_key,
                "template_name": template.template_name,
                "scene_type": template.scene_type,
                "template_desc": version.template_desc or template.template_desc,
                "source_case_key": version.source_case_key or template.source_case_key,
                "source_case_name": version.source_case_name or template.source_case_name,
                "template_version": version.template_version,
                "version_key": version.version_key,
                "parent_version_key": version.parent_version_key,
                "latest_version": template.latest_version,
                "latest_version_key": template.latest_version_key,
                "template_tree": ApiCaseTemplateDao._load_json(version.template_tree, []),
                "slots": [
                    {
                        "slot_key": item.slot_key,
                        "slot_label": item.slot_label,
                        "field_label": item.field_label,
                        "component_category": item.component_category,
                        "component_category_label": item.component_category_label,
                        "component_group_label": item.component_group_label,
                        "component_name": item.component_name,
                        "thread_group_id": item.thread_group_id,
                        "thread_group_name": item.thread_group_name,
                        "field_type": item.field_type,
                        "default_value": ApiCaseTemplateDao._load_json(item.default_value, None),
                        "current_value_text": item.current_value_text,
                        "binding": ApiCaseTemplateDao._load_json(item.binding, {}),
                    }
                    for item in slots
                ],
                "upgrade_summary": ApiCaseTemplateDao._load_json(version.upgrade_summary, None),
                "created_at": template.created_at,
                "updated_at": template.updated_at,
                "version_created_at": version.created_at,
            }

    @staticmethod
    async def get_case_template_case_refs(current_user_key: str, template_key: str):
        async with async_session() as session:
            template_result = await session.execute(
                select(StrCaseTemplate).where(
                    and_(
                        StrCaseTemplate.template_key == template_key,
                        StrCaseTemplate.creator_user_key == current_user_key,
                        StrCaseTemplate.is_delete == 0,
                    )
                )
            )
            template = template_result.scalars().first()
            if not template:
                return []

            result = await session.execute(
                select(StrCaseTemplateCaseRef)
                .where(
                    and_(
                        StrCaseTemplateCaseRef.template_key == template_key,
                        StrCaseTemplateCaseRef.is_delete == 0,
                    )
                )
                .order_by(desc(StrCaseTemplateCaseRef.applied_at), desc(StrCaseTemplateCaseRef.updated_at))
            )
            return result.scalars().all()

    @staticmethod
    async def rebuild_case_template_ref(
        session: AsyncSession,
        case_project_key: str,
        case_branch_key: str,
        case_folder_key: Optional[str],
        case_key: str,
        case_name: str,
        owner_user_key: str,
        template_key: Optional[str],
        template_version: Optional[int],
        template_version_key: Optional[str],
    ):
        await ApiCaseTemplateDao.delete_case_template_ref(
            session=session,
            case_project_key=case_project_key,
            case_branch_key=case_branch_key,
            case_key=case_key,
        )
        if not template_key or template_version is None or not template_version_key:
            return
        try:
            template_version = int(template_version)
        except (TypeError, ValueError):
            return

        version_result = await session.execute(
            select(StrCaseTemplateVersion).where(
                and_(
                    StrCaseTemplateVersion.template_key == template_key,
                    StrCaseTemplateVersion.template_version == template_version,
                    StrCaseTemplateVersion.version_key == template_version_key,
                    StrCaseTemplateVersion.is_delete == 0,
                )
            )
        )
        version = version_result.scalars().first()
        if not version:
            return

        template_result = await session.execute(
            select(StrCaseTemplate).where(
                and_(
                    StrCaseTemplate.template_key == template_key,
                    StrCaseTemplate.is_delete == 0,
                )
            )
        )
        template = template_result.scalars().first()
        template_name = template.template_name if template else ""

        session.add(
            StrCaseTemplateCaseRef(
                template_key=template_key,
                version_key=version.version_key,
                template_name=template_name,
                template_version=version.template_version,
                case_project_key=case_project_key,
                case_branch_key=case_branch_key,
                case_folder_key=case_folder_key,
                case_key=case_key,
                case_name=case_name,
                owner_user_key=owner_user_key,
                applied_user_key=owner_user_key,
                applied_at=datetime.now(),
            )
        )

    @staticmethod
    async def delete_case_template_ref(
        session: AsyncSession,
        case_project_key: str,
        case_branch_key: str,
        case_key: str,
    ):
        await session.execute(
            delete(StrCaseTemplateCaseRef).where(
                and_(
                    StrCaseTemplateCaseRef.case_project_key == case_project_key,
                    StrCaseTemplateCaseRef.case_branch_key == case_branch_key,
                    StrCaseTemplateCaseRef.case_key == case_key,
                )
            )
        )

    @staticmethod
    async def delete_case_template(current_user_key: str, template_key: str) -> dict:
        try:
            async with async_session() as session:
                template_result = await session.execute(
                    select(StrCaseTemplate).where(
                        and_(
                            StrCaseTemplate.template_key == template_key,
                            StrCaseTemplate.creator_user_key == current_user_key,
                            StrCaseTemplate.is_delete == 0,
                        )
                    )
                )
                template = template_result.scalars().first()
                if not template:
                    return {
                        "msg": "模板不存在或无权限删除",
                        "template_key": template_key,
                        "case_ref_count": 0,
                    }

                ref_result = await session.execute(
                    select(StrCaseTemplateCaseRef).where(
                        and_(
                            StrCaseTemplateCaseRef.template_key == template_key,
                            StrCaseTemplateCaseRef.is_delete == 0,
                        )
                    )
                )
                case_refs = ref_result.scalars().all()
                if case_refs:
                    return {
                        "msg": "该模板已被用例应用，禁止删除",
                        "template_key": template_key,
                        "case_ref_count": len(case_refs),
                    }

                now = datetime.now()
                template.is_delete = 1
                template.updated_at = now

                version_result = await session.execute(
                    select(StrCaseTemplateVersion).where(
                        and_(
                            StrCaseTemplateVersion.template_key == template_key,
                            StrCaseTemplateVersion.is_delete == 0,
                        )
                    )
                )
                versions = version_result.scalars().all()
                version_keys = [item.version_key for item in versions]
                for version in versions:
                    version.is_delete = 1
                    version.updated_at = now

                if version_keys:
                    slot_result = await session.execute(
                        select(StrCaseTemplateSlot).where(
                            and_(
                                StrCaseTemplateSlot.version_key.in_(version_keys),
                                StrCaseTemplateSlot.is_delete == 0,
                            )
                        )
                    )
                    for slot in slot_result.scalars().all():
                        slot.is_delete = 1
                        slot.updated_at = now

                await session.commit()
                return {
                    "msg": "删除成功",
                    "template_key": template_key,
                    "case_ref_count": 0,
                }
        except Exception as e:
            print(e)
            return {
                "msg": "删除失败",
                "template_key": template_key,
                "case_ref_count": 0,
            }
