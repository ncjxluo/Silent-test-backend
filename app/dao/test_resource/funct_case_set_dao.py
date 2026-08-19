# -*- coding: utf-8 -*-
"""功能用例集、需求快照与历史上下文的数据访问。"""

from datetime import datetime
from typing import Iterable, Optional

from sqlalchemy import desc, func
from sqlmodel import and_, select

from app.core.db import async_session
from app.models.str_funct_case import StrFunctCase
from app.models.str_funct_case_set import StrFunctCaseSet
from app.models.str_funct_case_version import StrFunctCaseVersion
from app.models.str_funct_case_set_version import StrFunctCaseSetVersion
from app.models.str_requirement_asset import StrRequirementAsset
from app.models.str_requirement_attachment import StrRequirementAttachment


class FunctCaseSetDao:
    @staticmethod
    async def get_requirement_asset(requirement_asset_key: str) -> Optional[StrRequirementAsset]:
        async with async_session() as session:
            result = await session.execute(select(StrRequirementAsset).where(and_(
                StrRequirementAsset.requirement_asset_key == requirement_asset_key,
                StrRequirementAsset.is_delete == 0,
            )))
            return result.scalars().first()

    @staticmethod
    async def get_requirement_assets(story_id: str):
        async with async_session() as session:
            result = await session.execute(
                select(StrRequirementAsset).where(and_(
                    StrRequirementAsset.source_type == "zentao",
                    StrRequirementAsset.source_id == str(story_id),
                    StrRequirementAsset.is_delete == 0,
                )).order_by(desc(StrRequirementAsset.snapshot_version))
            )
            return result.scalars().all()

    @staticmethod
    async def save_requirement_snapshot(snapshot: dict):
        """内容不变时复用快照；内容变化时为同一需求新增快照版本。"""
        source_type = snapshot.get("source_type") or "zentao"
        source_id = str(snapshot.get("source_id") or "")
        async with async_session() as session:
            result = await session.execute(
                select(StrRequirementAsset).where(and_(
                    StrRequirementAsset.source_type == source_type,
                    StrRequirementAsset.source_id == source_id,
                    StrRequirementAsset.is_delete == 0,
                )).order_by(desc(StrRequirementAsset.snapshot_version))
            )
            latest = result.scalars().first()
            if latest and latest.snapshot_hash == snapshot.get("snapshot_hash"):
                return latest, False

            version_result = await session.execute(
                select(func.max(StrRequirementAsset.snapshot_version)).where(and_(
                    StrRequirementAsset.source_type == source_type,
                    StrRequirementAsset.source_id == source_id,
                ))
            )
            max_version = version_result.scalar() or 0
            asset = StrRequirementAsset(
                source_type=source_type,
                source_id=source_id,
                source_url=snapshot.get("source_url"),
                product_id=snapshot.get("product_id"),
                title=snapshot.get("title") or f"需求 {source_id}",
                content_html=snapshot.get("content_html"),
                content_text=snapshot.get("content_text"),
                source_raw_json=snapshot.get("source_raw_json"),
                snapshot_hash=snapshot.get("snapshot_hash"),
                snapshot_version=int(max_version) + 1,
                snapshot_at=snapshot.get("snapshot_at") or datetime.now(),
                created_by=snapshot.get("created_by"),
            )
            session.add(asset)
            await session.commit()
            await session.refresh(asset)
            return asset, True

    @staticmethod
    async def create_case_set(case_set: StrFunctCaseSet) -> StrFunctCaseSet:
        async with async_session() as session:
            session.add(case_set)
            await session.commit()
            await session.refresh(case_set)
            return case_set

    @staticmethod
    async def get_case_set(case_set_key: str) -> Optional[StrFunctCaseSet]:
        async with async_session() as session:
            result = await session.execute(select(StrFunctCaseSet).where(and_(
                StrFunctCaseSet.case_set_key == case_set_key,
                StrFunctCaseSet.is_delete == 0,
            )))
            return result.scalars().first()

    @staticmethod
    async def get_case_sets_by_story(story_id: str, project_keys: Optional[Iterable[str]] = None):
        conditions = [
            StrFunctCaseSet.story_id == str(story_id),
            StrFunctCaseSet.is_delete == 0,
        ]
        keys = [key for key in (project_keys or []) if key]
        if keys:
            conditions.append(StrFunctCaseSet.funct_project_key.in_(keys))
        async with async_session() as session:
            result = await session.execute(
                select(StrFunctCaseSet).where(and_(*conditions)).order_by(desc(StrFunctCaseSet.updated_at))
            )
            return result.scalars().all()

    @staticmethod
    async def get_cases_by_story(story_id: str, project_keys: Optional[Iterable[str]] = None):
        conditions = [
            StrFunctCase.funct_case_belong_to_story == str(story_id),
            StrFunctCase.is_delete == 0,
        ]
        keys = [key for key in (project_keys or []) if key]
        if keys:
            conditions.append(StrFunctCase.funct_project_key.in_(keys))
        async with async_session() as session:
            result = await session.execute(
                select(StrFunctCase).where(and_(*conditions)).order_by(desc(StrFunctCase.updated_at))
            )
            return result.scalars().all()

    @staticmethod
    async def search_cases(keyword: str, project_key: Optional[str] = None, limit: int = 20):
        conditions = [StrFunctCase.is_delete == 0]
        if project_key:
            conditions.append(StrFunctCase.funct_project_key == project_key)
        if keyword:
            fuzzy = f"%{keyword}%"
            conditions.append((
                StrFunctCase.funct_case_name.like(fuzzy)
                | StrFunctCase.funct_case_belong_to_story.like(fuzzy)
            ))
        async with async_session() as session:
            result = await session.execute(
                select(StrFunctCase).where(and_(*conditions)).order_by(desc(StrFunctCase.updated_at)).limit(limit)
            )
            return result.scalars().all()

    @staticmethod
    async def get_cases_by_case_set(case_set_key: str):
        async with async_session() as session:
            result = await session.execute(
                select(StrFunctCase).where(and_(
                    StrFunctCase.case_set_key == case_set_key,
                    StrFunctCase.is_delete == 0,
                )).order_by(StrFunctCase.created_at)
            )
            return result.scalars().all()

    @staticmethod
    async def get_case_versions(case_keys: Iterable[str]):
        keys = [key for key in case_keys if key]
        if not keys:
            return []
        async with async_session() as session:
            result = await session.execute(
                select(StrFunctCaseVersion).where(
                    StrFunctCaseVersion.funct_case_key.in_(keys)
                ).order_by(desc(StrFunctCaseVersion.created_at))
            )
            return result.scalars().all()

    @staticmethod
    async def create_case_set_version(version: StrFunctCaseSetVersion) -> StrFunctCaseSetVersion:
        async with async_session() as session:
            session.add(version)
            await session.commit()
            await session.refresh(version)
            return version

    @staticmethod
    async def get_case_set_versions(case_set_key: str):
        async with async_session() as session:
            result = await session.execute(
                select(StrFunctCaseSetVersion).where(
                    StrFunctCaseSetVersion.case_set_key == case_set_key
                ).order_by(desc(StrFunctCaseSetVersion.version_no))
            )
            return result.scalars().all()

    @staticmethod
    async def get_attachments(
            requirement_asset_keys: Optional[Iterable[str]] = None,
            case_set_keys: Optional[Iterable[str]] = None,
    ):
        requirement_keys = [key for key in (requirement_asset_keys or []) if key]
        set_keys = [key for key in (case_set_keys or []) if key]
        if not requirement_keys and not set_keys:
            return []
        conditions = [StrRequirementAttachment.is_delete == 0]
        relation_conditions = []
        if requirement_keys:
            relation_conditions.append(StrRequirementAttachment.requirement_asset_key.in_(requirement_keys))
        if set_keys:
            relation_conditions.append(StrRequirementAttachment.case_set_key.in_(set_keys))
        conditions.append(relation_conditions[0] if len(relation_conditions) == 1 else relation_conditions[0] | relation_conditions[1])
        async with async_session() as session:
            result = await session.execute(
                select(StrRequirementAttachment).where(and_(*conditions)).order_by(desc(StrRequirementAttachment.created_at))
            )
            return result.scalars().all()

    @staticmethod
    async def add_attachments(attachments):
        if not attachments:
            return []
        async with async_session() as session:
            session.add_all(attachments)
            await session.commit()
            for attachment in attachments:
                await session.refresh(attachment)
            return attachments
