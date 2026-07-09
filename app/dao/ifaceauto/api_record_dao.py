# -*- coding: utf-8 -*-
# @Time    : 2026/7/6
# @Author  : codex
# @File    : api_record_dao.py
# @Description : 接口录制相关DAO

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlmodel import and_, delete, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import async_session
from app.models.str_api_doc_param_record import StrApiDocParamRecord
from app.models.str_api_document import StrApiDocument
from app.models.str_api_record_request import StrApiRecordRequest
from app.models.str_api_record_session import StrApiRecordSession


class ApiRecordDao:
    @staticmethod
    async def create_record_session(
        case_project_key: str,
        case_branch_key: str,
        api_project_key: str,
        api_branch_key: str,
        env_key: Optional[str],
        env_url: Optional[str],
        whitelist_hosts: List[str],
        creator: str,
    ) -> Dict[str, Any]:
        async with async_session() as session:
            record_session = StrApiRecordSession(
                case_project_key=case_project_key,
                case_branch_key=case_branch_key,
                api_project_key=api_project_key,
                api_branch_key=api_branch_key,
                env_key=env_key,
                env_url=env_url,
                whitelist_hosts=json.dumps(whitelist_hosts, ensure_ascii=False),
                creator=creator,
                status="recording",
            )
            session.add(record_session)
            await session.commit()
            await session.refresh(record_session)
            return {
                "session_key": record_session.session_key,
                "capture_token": record_session.capture_token,
                "status": record_session.status,
            }

    @staticmethod
    async def get_record_session(session_key: str) -> Optional[StrApiRecordSession]:
        async with async_session() as session:
            query = select(StrApiRecordSession).where(StrApiRecordSession.session_key == session_key)
            return (await session.execute(query)).scalar_one_or_none()

    @staticmethod
    async def get_record_session_by_capture_token(capture_token: str) -> Optional[StrApiRecordSession]:
        async with async_session() as session:
            query = select(StrApiRecordSession).where(StrApiRecordSession.capture_token == capture_token)
            return (await session.execute(query)).scalar_one_or_none()

    @staticmethod
    async def update_record_session_status(
        session_key: str,
        status: str,
        error_message: Optional[str] = None,
    ) -> None:
        async with async_session() as session:
            query = select(StrApiRecordSession).where(StrApiRecordSession.session_key == session_key)
            record_session = (await session.execute(query)).scalar_one_or_none()
            if record_session is None:
                return
            record_session.status = status
            record_session.error_message = error_message
            record_session.updated_at = datetime.now()
            session.add(record_session)
            await session.commit()

    @staticmethod
    async def save_record_requests(session_key: str, requests: List[Dict[str, Any]]) -> Dict[str, Any]:
        async with async_session() as session:
            await session.execute(
                delete(StrApiRecordRequest).where(StrApiRecordRequest.session_key == session_key)
            )

            records: List[StrApiRecordRequest] = []
            for item in requests:
                records.append(
                    StrApiRecordRequest(
                        session_key=session_key,
                        request_key=item.get("request_key") or str(uuid.uuid4()),
                        request_order=item.get("request_order") or 0,
                        method=item.get("method") or "GET",
                        url=item.get("url") or "",
                        path=item.get("path"),
                        query_params_json=json.dumps(item.get("query_params_json"), ensure_ascii=False)
                        if item.get("query_params_json") is not None
                        else None,
                        request_params_json=json.dumps(item.get("request_params_json"), ensure_ascii=False)
                        if item.get("request_params_json") is not None
                        else None,
                        response_body_json=json.dumps(item.get("response_body_json"), ensure_ascii=False)
                        if item.get("response_body_json") is not None
                        else None,
                        response_status=item.get("response_status"),
                        matched_doc_key=item.get("matched_doc_key"),
                        matched_doc_operationId=item.get("matched_doc_operationId"),
                        matched_doc_name=item.get("matched_doc_name"),
                        matched_env_key=item.get("matched_env_key"),
                    )
                )
            session.add_all(records)
            await session.commit()
            return {"msg": "保存成功", "count": len(records)}

    @staticmethod
    async def append_record_request(session_key: str, request: Dict[str, Any]) -> Dict[str, Any]:
        async with async_session() as session:
            record = StrApiRecordRequest(
                session_key=session_key,
                request_key=request.get("request_key") or str(uuid.uuid4()),
                request_order=request.get("request_order") or 0,
                method=request.get("method") or "GET",
                url=request.get("url") or "",
                path=request.get("path"),
                query_params_json=json.dumps(request.get("query_params_json"), ensure_ascii=False)
                if request.get("query_params_json") is not None
                else None,
                request_params_json=json.dumps(request.get("request_params_json"), ensure_ascii=False)
                if request.get("request_params_json") is not None
                else None,
                response_body_json=json.dumps(request.get("response_body_json"), ensure_ascii=False)
                if request.get("response_body_json") is not None
                else None,
                response_status=request.get("response_status"),
                matched_doc_key=request.get("matched_doc_key"),
                matched_doc_operationId=request.get("matched_doc_operationId"),
                matched_doc_name=request.get("matched_doc_name"),
                matched_env_key=request.get("matched_env_key"),
            )
            session.add(record)
            await session.commit()
            return {"msg": "追加成功", "request_key": record.request_key}

    @staticmethod
    async def finish_record_session(session_key: str) -> Dict[str, Any]:
        async with async_session() as session:
            query = select(StrApiRecordSession).where(StrApiRecordSession.session_key == session_key)
            record_session = (await session.execute(query)).scalar_one_or_none()
            if record_session is None:
                return {"msg": "录制会话不存在"}
            record_session.status = "completed"
            record_session.finished_at = datetime.now()
            record_session.updated_at = datetime.now()
            session.add(record_session)
            await session.commit()
            return {"msg": "录制结束"}

    @staticmethod
    async def get_record_requests(session_key: str) -> List[StrApiRecordRequest]:
        async with async_session() as session:
            query = (
                select(StrApiRecordRequest)
                .where(StrApiRecordRequest.session_key == session_key)
                .order_by(StrApiRecordRequest.request_order)
            )
            return list((await session.execute(query)).scalars().all())

    @staticmethod
    async def get_record_request_count(session_key: str) -> int:
        async with async_session() as session:
            query = select(func.count()).select_from(StrApiRecordRequest).where(
                StrApiRecordRequest.session_key == session_key
            )
            return int((await session.execute(query)).one()[0] or 0)

    @staticmethod
    async def get_record_session_detail(session_key: str):
        session_item = await ApiRecordDao.get_record_session(session_key)
        if session_item is None:
            return None, []
        request_items = await ApiRecordDao.get_record_requests(session_key)
        return session_item, request_items

    @staticmethod
    async def get_api_docs_for_branch(project_key: str, branch_key: str) -> List[Dict[str, Any]]:
        async with async_session() as session:
            query = select(
                StrApiDocument.doc_key,
                StrApiDocument.doc_name,
                StrApiDocument.doc_operationId,
                StrApiDocument.doc_method,
                StrApiDocument.doc_path,
            ).where(
                and_(
                    StrApiDocument.project_key == project_key,
                    StrApiDocument.branch_key == branch_key,
                    StrApiDocument.is_delete == 0,
                )
            )
            result = await session.execute(query)
            return list(result.mappings().all())

    @staticmethod
    async def get_api_document(doc_key: str, db_session: Optional[AsyncSession] = None) -> Optional[StrApiDocument]:
        owns_session = db_session is None
        session = db_session or async_session()
        try:
            query = select(StrApiDocument).where(
                and_(StrApiDocument.doc_key == doc_key, StrApiDocument.is_delete == 0)
            )
            return (await session.execute(query)).scalar_one_or_none()
        finally:
            if owns_session:
                await session.close()

    @staticmethod
    async def get_param_record(
        doc_key: str,
        param_node_id: str,
        param_scope: str,
        db_session: Optional[AsyncSession] = None,
    ) -> Optional[StrApiDocParamRecord]:
        owns_session = db_session is None
        session = db_session or async_session()
        try:
            query = select(StrApiDocParamRecord).where(
                and_(
                    StrApiDocParamRecord.doc_key == doc_key,
                    StrApiDocParamRecord.param_node_id == param_node_id,
                    StrApiDocParamRecord.param_scope == param_scope,
                    StrApiDocParamRecord.status == 1,
                )
            )
            return (await session.execute(query)).scalar_one_or_none()
        finally:
            if owns_session:
                await session.close()

    @staticmethod
    async def save_apply_result(session_key: str, result_json: dict) -> None:
        async with async_session() as session:
            query = select(StrApiRecordSession).where(StrApiRecordSession.session_key == session_key)
            record_session = (await session.execute(query)).scalar_one_or_none()
            if record_session is None:
                return
            record_session.result_json = json.dumps(result_json, ensure_ascii=False)
            record_session.status = "applied"
            record_session.updated_at = datetime.now()
            session.add(record_session)
            await session.commit()

    @staticmethod
    async def apply_param_writebacks(
        session_key: str,
        updates_by_doc: Dict[str, Dict[str, List[Dict[str, Any]]]],
        created_by: str,
    ) -> Dict[str, Any]:
        updated_doc_count = 0
        created_param_record_count = 0
        conflict_items: List[str] = []

        async with async_session() as session:
            for doc_key, scope_updates in updates_by_doc.items():
                api_doc = await ApiRecordDao.get_api_document(doc_key, session)
                if api_doc is None:
                    conflict_items.append(f"{doc_key}: 文档不存在")
                    continue

                req_params = json.loads(api_doc.doc_req_params or "[]")
                res_params = json.loads(api_doc.doc_res_params or "[]")
                doc_changed = False

                for scope, updates in scope_updates.items():
                    target_tree = req_params if scope == "req" else res_params
                    for update in updates:
                        existed = await ApiRecordDao.get_param_record(
                            doc_key,
                            update["param_node_id"],
                            scope,
                            session,
                        )
                        if existed is not None:
                            conflict_items.append(f"{doc_key}:{update['param_name']} 已回写过")
                            continue

                        if not ApiRecordDao._write_param_example(
                            target_tree,
                            update["param_node_id"],
                            update["target_value"],
                        ):
                            conflict_items.append(f"{doc_key}:{update['param_name']} 未找到目标节点")
                            continue

                        session.add(
                            StrApiDocParamRecord(
                                session_key=session_key,
                                doc_key=doc_key,
                                param_node_id=update["param_node_id"],
                                param_scope=scope,
                                param_name=update["param_name"],
                                param_path=update.get("param_path"),
                                write_type=update["write_type"],
                                record_value=update.get("record_value"),
                                variable_name=update.get("variable_name"),
                                status=1,
                                created_by=created_by,
                            )
                        )
                        created_param_record_count += 1
                        doc_changed = True

                if doc_changed:
                    api_doc.doc_req_params = json.dumps(req_params, ensure_ascii=False)
                    api_doc.doc_res_params = json.dumps(res_params, ensure_ascii=False)
                    api_doc.updated_at = datetime.now()
                    session.add(api_doc)
                    updated_doc_count += 1

            await session.commit()

        return {
            "updated_doc_count": updated_doc_count,
            "created_param_record_count": created_param_record_count,
            "conflict_items": conflict_items,
        }

    @staticmethod
    def _write_param_example(nodes: List[Dict[str, Any]], node_id: str, target_value: str) -> bool:
        for node in nodes:
            if node.get("id") == node_id:
                node["example"] = target_value
                return True
            children = node.get("children") or []
            if children and ApiRecordDao._write_param_example(children, node_id, target_value):
                return True
        return False
