# -*- coding: utf-8 -*-
# @Description : AI 写接口用例 DAO

from datetime import datetime
from typing import Optional

from sqlalchemy import and_, case, or_
from sqlmodel import select

from app.core.db import async_session
from app.models.str_ai_case_session import StrAiCaseSession
from app.models.str_api_case_branch import StrApiCaseBranch
from app.models.str_api_case_folder import StrApiCaseFolder
from app.models.str_api_case_project import StrApiCaseProject
from app.models.str_api_branch import StrApiBranch
from app.models.str_api_document import StrApiDocument
from app.models.str_api_project import StrApiProject


class ApiCaseAiDao:
    @staticmethod
    async def get_case_branch(case_project_key: str, case_branch_key: str) -> Optional[StrApiCaseBranch]:
        async with async_session() as session:
            result = await session.execute(
                select(StrApiCaseBranch).where(
                    StrApiCaseBranch.case_project_key == case_project_key,
                    StrApiCaseBranch.case_branch_key == case_branch_key,
                    StrApiCaseBranch.is_delete == 0,
                )
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def get_case_project(case_project_key: str) -> Optional[StrApiCaseProject]:
        async with async_session() as session:
            result = await session.execute(
                select(StrApiCaseProject).where(
                    StrApiCaseProject.case_project_key == case_project_key,
                    StrApiCaseProject.is_delete == 0,
                )
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def get_case_folder(case_folder_key: str) -> Optional[StrApiCaseFolder]:
        async with async_session() as session:
            result = await session.execute(
                select(StrApiCaseFolder).where(
                    StrApiCaseFolder.case_folder_key == case_folder_key,
                    StrApiCaseFolder.is_delete == 0,
                )
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def get_api_project(project_key: str) -> Optional[StrApiProject]:
        async with async_session() as session:
            result = await session.execute(
                select(StrApiProject).where(
                    StrApiProject.project_key == project_key,
                    StrApiProject.is_delete == 0,
                )
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def get_api_branch(project_key: str, branch_key: str) -> Optional[StrApiBranch]:
        async with async_session() as session:
            result = await session.execute(
                select(StrApiBranch).where(
                    StrApiBranch.project_key == project_key,
                    StrApiBranch.branch_key == branch_key,
                    StrApiBranch.is_delete == 0,
                )
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def create_session(session_item: StrAiCaseSession) -> StrAiCaseSession:
        async with async_session() as session:
            session.add(session_item)
            await session.commit()
            await session.refresh(session_item)
            return session_item

    @staticmethod
    async def get_session(session_key: str) -> Optional[StrAiCaseSession]:
        async with async_session() as session:
            result = await session.execute(
                select(StrAiCaseSession).where(StrAiCaseSession.session_key == session_key)
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def search_api_docs(
        project_key: str,
        branch_key: str,
        keyword: str = "",
        method: str = "",
        path: str = "",
        limit: int = 20,
    ) -> list[dict]:
        conditions = [
            StrApiDocument.is_delete == 0,
            StrApiDocument.project_key == project_key,
            StrApiDocument.branch_key == branch_key,
        ]
        normalized_keyword = (keyword or "").strip()
        normalized_method = (method or "").strip().upper()
        normalized_path = (path or "").strip()
        if normalized_path and not normalized_path.startswith("/"):
            normalized_path = f"/{normalized_path}"
        normalized_path = normalized_path.rstrip("/")
        path_without_slash = normalized_path[1:] if normalized_path.startswith("/") else normalized_path
        path_variants = [item for item in {normalized_path, path_without_slash} if item]
        if normalized_keyword and not normalized_path:
            like_value = f"%{normalized_keyword}%"
            conditions.append(
                or_(
                    StrApiDocument.doc_name.like(like_value),
                    StrApiDocument.doc_path.like(like_value),
                    StrApiDocument.doc_operationId.like(like_value),
                    StrApiDocument.doc_desc.like(like_value),
                )
            )
        if normalized_method:
            conditions.append(StrApiDocument.doc_method == normalized_method)
        if normalized_path:
            path_conditions = [StrApiDocument.doc_path.like(f"%{normalized_path}%")]
            if path_without_slash:
                path_conditions.append(StrApiDocument.doc_path.like(f"%{path_without_slash}%"))
            conditions.append(or_(*path_conditions))

        safe_limit = max(1, min(int(limit or 20), 100))
        order_by_items = []
        if path_variants:
            order_by_items.append(case((StrApiDocument.doc_path.in_(path_variants), 0), else_=1))
        keyword_like = f"%{normalized_keyword}%" if normalized_keyword else ""
        if normalized_keyword:
            order_by_items.append(
                case(
                    (
                        or_(
                            StrApiDocument.doc_name.like(keyword_like),
                            StrApiDocument.doc_path.like(keyword_like),
                            StrApiDocument.doc_operationId.like(keyword_like),
                            StrApiDocument.doc_desc.like(keyword_like),
                        ),
                        0,
                    ),
                    else_=1,
                )
            )
        order_by_items.extend([StrApiDocument.doc_order, StrApiDocument.created_at.desc()])
        async with async_session() as session:
            result = await session.execute(
                select(
                    StrApiDocument.doc_key,
                    StrApiDocument.folder_key,
                    StrApiDocument.doc_name,
                    StrApiDocument.doc_path,
                    StrApiDocument.doc_method,
                    StrApiDocument.doc_operationId,
                    StrApiDocument.doc_desc,
                )
                .where(and_(*conditions))
                .order_by(*order_by_items)
                .limit(safe_limit)
            )
            return [dict(row) for row in result.mappings().all()]

    @staticmethod
    async def get_api_doc_detail(project_key: str, branch_key: str, doc_key: str) -> Optional[dict]:
        async with async_session() as session:
            result = await session.execute(
                select(
                    StrApiDocument.doc_key,
                    StrApiDocument.project_key,
                    StrApiDocument.branch_key,
                    StrApiDocument.folder_key,
                    StrApiDocument.doc_name,
                    StrApiDocument.doc_transfer_protocol,
                    StrApiDocument.doc_ip,
                    StrApiDocument.doc_port,
                    StrApiDocument.doc_path,
                    StrApiDocument.doc_method,
                    StrApiDocument.doc_operationId,
                    StrApiDocument.doc_req_content_type,
                    StrApiDocument.doc_req_params,
                    StrApiDocument.doc_req_required,
                    StrApiDocument.doc_res_status,
                    StrApiDocument.doc_res_content_type,
                    StrApiDocument.doc_res_params,
                    StrApiDocument.doc_res_required,
                    StrApiDocument.doc_desc,
                    StrApiDocument.doc_debug_json,
                ).where(
                    and_(
                        StrApiDocument.is_delete == 0,
                        StrApiDocument.project_key == project_key,
                        StrApiDocument.branch_key == branch_key,
                        StrApiDocument.doc_key == doc_key,
                    )
                )
            )
            row = result.mappings().one_or_none()
            return dict(row) if row else None

    @staticmethod
    async def update_session_draft(session_key: str, draft: dict, validation_result: dict) -> Optional[StrAiCaseSession]:
        async with async_session() as session:
            result = await session.execute(
                select(StrAiCaseSession).where(StrAiCaseSession.session_key == session_key)
            )
            session_item = result.scalar_one_or_none()
            if not session_item:
                return None
            session_item.skeleton_json = draft
            session_item.validation_result_json = validation_result
            session_item.status = "draft_submitted"
            session_item.updated_at = datetime.now()
            session.add(session_item)
            await session.commit()
            await session.refresh(session_item)
            return session_item
