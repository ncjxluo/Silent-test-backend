# -*- coding: utf-8 -*-
"""功能用例集详情与历史的页面服务。"""

from app.dao.test_resource.funct_case_set_dao import FunctCaseSetDao


class FunctCaseSetService:
    @staticmethod
    def _dump(model):
        if model is None:
            return None
        if hasattr(model, "model_dump"):
            return model.model_dump()
        return model.dict()

    @classmethod
    async def get_case_set_detail(cls, case_set_key: str):
        case_set = await FunctCaseSetDao.get_case_set(case_set_key)
        if not case_set:
            return {"msg": "用例集不存在"}
        requirement = await FunctCaseSetDao.get_requirement_asset(case_set.requirement_asset_key) if case_set.requirement_asset_key else None
        cases = await FunctCaseSetDao.get_cases_by_case_set(case_set_key)
        attachments = await FunctCaseSetDao.get_attachments(
            requirement_asset_keys=[case_set.requirement_asset_key],
            case_set_keys=[case_set_key],
        )
        return {
            "case_set": cls._dump(case_set),
            "requirement": cls._dump(requirement),
            "attachments": [cls._dump(item) for item in attachments],
            "funct_cases": [cls._dump(item) for item in cases],
            "case_set_versions": [
                cls._dump(item) for item in await FunctCaseSetDao.get_case_set_versions(case_set_key)
            ],
            "funct_case_versions": [
                cls._dump(item) for item in await FunctCaseSetDao.get_case_versions(
                    [case.funct_case_key for case in cases]
                )
            ],
        }

    @classmethod
    async def get_requirement_history(cls, story_id: str):
        requirement_assets = await FunctCaseSetDao.get_requirement_assets(story_id)
        case_sets = await FunctCaseSetDao.get_case_sets_by_story(story_id)
        cases = await FunctCaseSetDao.get_cases_by_story(story_id)
        attachments = await FunctCaseSetDao.get_attachments(
            requirement_asset_keys=[item.requirement_asset_key for item in requirement_assets],
            case_set_keys=[item.case_set_key for item in case_sets],
        )
        return {
            "story_id": str(story_id),
            "requirements": [cls._dump(item) for item in requirement_assets],
            "case_sets": [cls._dump(item) for item in case_sets],
            "attachments": [cls._dump(item) for item in attachments],
            "funct_case_versions": [
                cls._dump(item) for item in await FunctCaseSetDao.get_case_versions(
                    [case.funct_case_key for case in cases]
                )
            ],
        }
