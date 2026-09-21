# -*- coding: utf-8 -*-

import ast as py_ast
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


PERMISSION_TOKENS = ["select", "insert", "update", "delete", "create", "drop", "alter", "execute"]


@dataclass
class RuleAnalysisResult:
    hit: bool
    failure_category: Optional[str] = None
    failure_sub_category: Optional[str] = None
    failure_layer: Optional[str] = None
    summary: Optional[str] = None
    confidence: float = 0.0
    is_false_positive: int = 0
    tags: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    repair_suggestions: List[str] = field(default_factory=list)

    @property
    def matched(self) -> bool:
        return self.hit


@dataclass
class AssertionItem:
    assert_path: Optional[str] = None
    expected: Optional[str] = None
    actual: Optional[str] = None
    match_result: Optional[str] = None
    raw_detail: Optional[str] = None


@dataclass
class AnalysisContext:
    payload: Dict[str, Any]
    text: str
    lower_text: str
    assertions: List[AssertionItem]
    sql: Optional[str] = None
    error_codes: List[str] = field(default_factory=list)
    expected_permission_tokens: List[str] = field(default_factory=list)
    actual_permission_tokens: List[str] = field(default_factory=list)

    @property
    def has_assertion_failure(self) -> bool:
        return any(
            item.match_result and "失败" in item.match_result
            for item in self.assertions
        ) or "匹配失败" in self.text or "断言失败" in self.text

    @property
    def first_assertion(self) -> Optional[AssertionItem]:
        return self.assertions[0] if self.assertions else None


class ApiAnalysisRuleEngine:
    @staticmethod
    def analyze(payload: Dict[str, Any]) -> RuleAnalysisResult:
        ctx = ApiAnalysisRuleEngine._build_context(payload)
        rules = [
            ApiAnalysisRuleEngine._match_target_system_issue,

            ApiAnalysisRuleEngine._match_extract_issue,
            ApiAnalysisRuleEngine._match_parser_error,
            ApiAnalysisRuleEngine._match_permission_issue,
            ApiAnalysisRuleEngine._match_context_issue,
            ApiAnalysisRuleEngine._match_database_issue,
            ApiAnalysisRuleEngine._match_assertion_mismatch,
        ]
        for rule in rules:
            result = rule(ctx)
            if result.hit:
                return result
        return RuleAnalysisResult(hit=False)

    @staticmethod
    def _build_context(payload: Dict[str, Any]) -> AnalysisContext:
        text = ApiAnalysisRuleEngine._flatten_payload_text(payload)
        assertions = ApiAnalysisRuleEngine._collect_assertions(payload)
        error_codes = sorted(set(re.findall(r"\bORA-\d{5}\b", text, flags=re.IGNORECASE)))
        sql = str(payload.get("sql") or "").strip() or None
        expected_tokens: List[str] = []
        actual_tokens: List[str] = []
        for item in assertions:
            expected_tokens.extend(ApiAnalysisRuleEngine._extract_permission_tokens(item.expected or ""))
            actual_tokens.extend(ApiAnalysisRuleEngine._extract_permission_tokens(item.actual or ""))
        return AnalysisContext(
            payload=payload,
            text=text,
            lower_text=text.lower(),
            assertions=assertions,
            sql=sql,
            error_codes=error_codes,
            expected_permission_tokens=sorted(set(expected_tokens)),
            actual_permission_tokens=sorted(set(actual_tokens)),
        )

    @staticmethod
    def _flatten_payload_text(payload: Dict[str, Any]) -> str:
        parts: List[str] = []

        def collect(value: Any):
            if value is None:
                return
            if isinstance(value, dict):
                for item in value.values():
                    collect(item)
                return
            if isinstance(value, list):
                for item in value:
                    collect(item)
                return
            parts.append(str(value))

        collect(payload.get("sql"))
        collect(payload.get("remarks"))
        collect(payload.get("context_steps"))
        collect(payload.get("other_failed_steps"))
        collect(payload.get("raw_assertion_text"))
        return "\n".join(parts)

    @staticmethod
    def _collect_assertions(payload: Dict[str, Any]) -> List[AssertionItem]:
        assertions: List[AssertionItem] = []
        for step in payload.get("context_steps") or []:
            if not isinstance(step, dict):
                continue
            assert_info = step.get("assert_info") or {}
            if assert_info:
                assertions.extend(ApiAnalysisRuleEngine._assertions_from_assert_info(assert_info))
            raw = step.get("assert_res_details_raw")
            if raw:
                assertions.extend(ApiAnalysisRuleEngine._parse_assertion_text(str(raw)))
        raw_text = payload.get("raw_assertion_text")
        if raw_text:
            assertions.extend(ApiAnalysisRuleEngine._parse_assertion_text(str(raw_text)))
        return ApiAnalysisRuleEngine._dedupe_assertions(assertions)

    @staticmethod
    def _assertions_from_assert_info(assert_info: Dict[str, Any]) -> List[AssertionItem]:
        expected = assert_info.get("expected")
        actual = assert_info.get("actual")
        raw_detail = assert_info.get("raw_detail") or assert_info.get("raw_text")
        if expected or actual or raw_detail:
            return [
                AssertionItem(
                    assert_path=assert_info.get("assert_path"),
                    expected=str(expected) if expected is not None else None,
                    actual=str(actual) if actual is not None else None,
                    match_result=assert_info.get("match_result"),
                    raw_detail=str(raw_detail) if raw_detail is not None else None,
                )
            ]
        return []

    @staticmethod
    def _parse_assertion_text(text: str) -> List[AssertionItem]:
        parsed = ApiAnalysisRuleEngine._safe_parse(text)
        if isinstance(parsed, dict):
            items = ApiAnalysisRuleEngine._parse_assertion_dict(parsed)
            if items:
                return items
        return ApiAnalysisRuleEngine._parse_assertion_detail_lines(text)

    @staticmethod
    def _safe_parse(text: str) -> Any:
        value = text.strip()
        if not value:
            return None
        try:
            return json.loads(value)
        except Exception:
            try:
                return py_ast.literal_eval(value)
            except Exception:
                return None

    @staticmethod
    def _parse_assertion_dict(parsed: Dict[str, Any]) -> List[AssertionItem]:
        items: List[AssertionItem] = []
        for assert_path, value in parsed.items():
            if not isinstance(value, dict):
                continue
            details = value.get("details") or {}
            for target_details in details.values():
                detail_values = target_details if isinstance(target_details, list) else [target_details]
                for raw_detail in detail_values:
                    item = ApiAnalysisRuleEngine._parse_assertion_detail(str(raw_detail), str(assert_path))
                    if item:
                        items.append(item)
        return items

    @staticmethod
    def _parse_assertion_detail_lines(text: str) -> List[AssertionItem]:
        items: List[AssertionItem] = []
        for match in re.finditer(r"期望:\s*(.*?)\s*==>真实返回:\s*(.*?)(?:,匹配结果:\s*([^\]\n'}]+)|$)", text, re.S):
            expected = match.group(1).strip()
            actual = match.group(2).strip()
            match_result = match.group(3).strip() if match.group(3) else None
            items.append(
                AssertionItem(
                    expected=expected,
                    actual=actual,
                    match_result=match_result,
                    raw_detail=match.group(0).strip(),
                )
            )
        return items

    @staticmethod
    def _parse_assertion_detail(detail: str, assert_path: Optional[str] = None) -> Optional[AssertionItem]:
        if "期望:" not in detail or "==>真实返回:" not in detail:
            return AssertionItem(assert_path=assert_path, raw_detail=detail) if detail else None
        expected_part, actual_part = detail.split("==>真实返回:", 1)
        expected = expected_part.replace("期望:", "", 1).strip()
        actual = actual_part.split(",匹配结果:", 1)[0].strip()
        match_result = None
        if ",匹配结果:" in actual_part:
            match_result = actual_part.split(",匹配结果:", 1)[1].strip()
        elif "匹配失败" in detail:
            match_result = "匹配失败"
        return AssertionItem(
            assert_path=assert_path,
            expected=expected,
            actual=actual,
            match_result=match_result,
            raw_detail=detail,
        )

    @staticmethod
    def _dedupe_assertions(assertions: List[AssertionItem]) -> List[AssertionItem]:
        result: List[AssertionItem] = []
        seen = set()
        for item in assertions:
            key = (item.assert_path, item.expected, item.actual, item.match_result, item.raw_detail)
            if key in seen:
                continue
            seen.add(key)
            result.append(item)
        return result

    @staticmethod
    def _match_target_system_issue(ctx: AnalysisContext) -> RuleAnalysisResult:
        """
        目的：
        - 将明确的磁盘、内存、文件系统、网关或服务不可用问题直接归类；
        - 避免这些低歧义系统异常进入 LLM；
        """
        target_system_rules = [
            (
                "磁盘空间不足",
                [
                    r"\bno space left on device\b",
                    r"\benospc\b",
                    r"\bdisk(?:\s+is|\s+)?full\b",
                    r"\bdisk space (?:is )?(?:full|exhausted)\b",
                    r"\bnot enough disk space\b",
                    r"磁盘(?:空间)?(?:已满|不足|耗尽)",
                    r"磁盘满",
                    r"文件系统空间不足",
                ],
                "检测到磁盘空间耗尽相关错误，粗略归类为被测系统异常。",
                0.95,
            ),
            (
                "内存资源不足",
                [
                    r"\boutofmemoryerror\b",
                    r"\bout of memory\b",
                    r"\bjava heap space\b",
                    r"\boom\b",
                    r"内存不足",
                    r"内存耗尽",
                ],
                "检测到内存耗尽相关错误，粗略归类为被测系统异常。",
                0.92,
            ),
            (
                "文件系统异常",
                [
                    r"\bread-only file system\b",
                    r"\bfilesystem is read-only\b",
                    r"文件系统只读",
                    r"只读文件系统",
                ],
                "检测到文件系统只读相关错误，粗略归类为被测系统异常。",
                0.93,
            ),
            (
                "网关或服务不可用",
                [
                    r"\binternal server error\b",
                    r"\bservice unavailable\b",
                    r"\bbad gateway\b",
                    r"\bgateway timeout\b",
                    r"\b502\s+bad gateway\b",
                    r"\b503\s+service unavailable\b",
                    r"\b504\s+gateway timeout\b",
                    r"服务不可用",
                    r"网关错误",
                    r"网关超时",
                ],
                "检测到服务端或网关不可用相关错误，粗略归类为被测系统异常。",
                0.86,
            ),
            (
                "服务运行异常",
                [
                    r"\bapplication failed to start\b",
                    r"\bprocess .*?(?:exited|terminated|killed)\b",
                    r"\bsegmentation fault\b",
                    r"服务启动失败",
                    r"服务进程已退出",
                    r"服务进程异常退出",
                ],
                "检测到服务进程运行异常，粗略归类为被测系统异常。",
                0.88,
            ),
        ]

        for sub_category, patterns, summary, confidence in target_system_rules:
            if ApiAnalysisRuleEngine._matches_any(ctx.text, patterns):
                return RuleAnalysisResult(
                    hit=True,
                    failure_category="被测系统异常",
                    failure_sub_category=sub_category,
                    failure_layer="target_system",
                    summary=summary,
                    confidence=confidence,
                    tags=["被测系统异常", sub_category],
                    evidence=ApiAnalysisRuleEngine._pick_evidence_by_patterns(
                        ctx.text,
                        patterns,
                    ),
                )

        return RuleAnalysisResult(hit=False)

    @staticmethod
    def _match_extract_issue(ctx: AnalysisContext) -> RuleAnalysisResult:
        empty_extract_patterns = [
            r"提取结果\s*[:：]?\s*\[\]",
            r"extract\s*[:：]?\s*\[\]",
            r"提取结果\s*[:：]?\s*['\"]{2}",
            r"extract\s*[:：]?\s*['\"]{2}",
        ]
        if any(re.search(pattern, ctx.text, flags=re.IGNORECASE) for pattern in empty_extract_patterns):
            return RuleAnalysisResult(
                hit=True,
                failure_category="误报",
                failure_sub_category="提取为空",
                failure_layer="extract",
                summary="失败信息显示提取结果为空，第一版归为疑似误报；如后续步骤依赖该值，可再归入提取/变量问题。",
                confidence=0.86,
                is_false_positive=1,
                tags=["误报", "提取为空"],
                evidence=ApiAnalysisRuleEngine._pick_evidence(ctx.text, ["提取结果", "extract"]),
            )

        if ApiAnalysisRuleEngine._contains_any(ctx.lower_text, ["变量未赋值", "变量为空", "依赖字段为空", "变量不存在"]):
            return RuleAnalysisResult(
                hit=True,
                failure_category="提取/变量问题",
                failure_sub_category="依赖字段为空",
                failure_layer="extract",
                summary="失败信息显示变量或依赖字段为空，请检查提取和变量传递链路。",
                confidence=0.84,
                tags=["提取/变量问题", "依赖字段为空"],
                evidence=ApiAnalysisRuleEngine._pick_evidence(ctx.text, ["变量未赋值", "变量为空", "依赖字段为空", "变量不存在"]),
            )
        return RuleAnalysisResult(hit=False)

    @staticmethod
    def _match_parser_error(ctx: AnalysisContext) -> RuleAnalysisResult:
        parser_rules = [
            ("解析器错误", [r"解析器错误"]),
            ("解析异常", [r"解析异常"]),
            ("G4解析异常", [r"\bg4\b", r"g4解析"]),
            ("ANTLR解析异常", [r"\bantlr\b", r"antlr解析"]),
            ("AST构建失败", [r"ast构建失败", r"ast解析失败", r"语法树构建失败", r"语法树解析失败"]),
            ("Lexer异常", [r"\blexer(?:exception|异常| error)?\b", r"词法分析异常", r"词法错误"]),
            ("Parser异常", [r"\bparser(?:exception|异常| error)?\b", r"语法分析异常"]),
            ("SQL改写/解析服务异常", [r"sql改写", r"解析服务异常", r"解析服务错误"]),
        ]
        for sub_category, patterns in parser_rules:
            if ApiAnalysisRuleEngine._matches_any(ctx.lower_text, patterns):
                return RuleAnalysisResult(
                    hit=True,
                    failure_category="解析器错误",
                    failure_sub_category=sub_category,
                    failure_layer="parser",
                    summary=f"断言或返回中出现{sub_category}相关提示，归类为解析器错误。",
                    confidence=0.93,
                    tags=["解析器错误", sub_category],
                    evidence=ApiAnalysisRuleEngine._pick_evidence_by_patterns(ctx.text, patterns),
                )
        return RuleAnalysisResult(hit=False)

    @staticmethod
    def _match_permission_issue(ctx: AnalysisContext) -> RuleAnalysisResult:
        for item in ctx.assertions:
            expected = item.expected or ""
            actual = item.actual or ""
            expected_lower = expected.lower()
            actual_lower = actual.lower()

            if ApiAnalysisRuleEngine._expects_no_permission(expected) and ApiAnalysisRuleEngine._is_success_response(actual):
                return RuleAnalysisResult(
                    hit=True,
                    failure_category="SQL权限问题",
                    failure_sub_category="SQL语句越权",
                    failure_layer="permission",
                    summary="期望返回无权限或缺少权限，但实际执行成功，疑似SQL权限控制未生效。",
                    confidence=0.91,
                    tags=["SQL权限问题", "SQL语句越权"],
                    evidence=ApiAnalysisRuleEngine._build_assertion_evidence(item, ctx.sql),
                )

            expected_perm = ApiAnalysisRuleEngine._extract_permission_tokens(expected_lower)
            actual_perm = ApiAnalysisRuleEngine._extract_permission_tokens(actual_lower)
            if expected_perm and actual_perm and set(expected_perm) != set(actual_perm):
                return RuleAnalysisResult(
                    hit=True,
                    failure_category="SQL权限问题",
                    failure_sub_category="权限提示不匹配",
                    failure_layer="permission",
                    summary="期望权限提示和实际权限提示不一致，属于权限提示不匹配。",
                    confidence=0.88,
                    tags=["SQL权限问题", "权限提示不匹配"],
                    evidence=ApiAnalysisRuleEngine._build_assertion_evidence(item, ctx.sql),
                )

        if ApiAnalysisRuleEngine._contains_any(ctx.lower_text, ["ora-01031", "insufficient privileges", "权限不足"]):
            return RuleAnalysisResult(
                hit=True,
                failure_category="SQL权限问题",
                failure_sub_category="权限不足",
                failure_layer="permission",
                summary="数据库返回权限不足相关错误，请检查执行用户权限或授权准备。",
                confidence=0.9,
                tags=["SQL权限问题", "权限不足"],
                evidence=ApiAnalysisRuleEngine._pick_evidence(ctx.text, ["ORA-01031", "insufficient privileges", "权限不足"]),
            )
        return RuleAnalysisResult(hit=False)

    @staticmethod
    def _match_context_issue(ctx: AnalysisContext) -> RuleAnalysisResult:
        context_rules = [
            ("字段不存在", ["ora-00904", "invalid identifier", "字段不存在", "列不存在", "无效标识符"]),
            ("对象不存在", ["ora-00942", "table or view does not exist", "表不存在", "视图不存在", "对象不存在"]),
            ("对象已存在", ["ora-00955", "already exists", "已存在", "name is already used"]),
        ]
        for sub_category, keywords in context_rules:
            if ApiAnalysisRuleEngine._contains_any(ctx.lower_text, keywords):
                return RuleAnalysisResult(
                    hit=True,
                    failure_category="上下文问题",
                    failure_sub_category=sub_category,
                    failure_layer="context",
                    summary=f"执行结果出现{sub_category}相关错误，请优先检查测试前置数据、对象创建/清理或执行上下文。",
                    confidence=0.89,
                    tags=["上下文问题", sub_category],
                    evidence=ApiAnalysisRuleEngine._pick_evidence(ctx.text, keywords),
                )
        return RuleAnalysisResult(hit=False)

    @staticmethod
    def _match_database_issue(ctx: AnalysisContext) -> RuleAnalysisResult:
        db_rules = [
            ("SQL执行失败", ["sql error", "sql执行失败", "database error", "数据库错误"]),
            ("连接/超时问题", ["connection refused", "connect timeout", "read timed out", "timeout", "连接超时"]),
            ("语法错误", ["syntax error", "语法错误"]),
        ]
        for sub_category, keywords in db_rules:
            if ApiAnalysisRuleEngine._contains_any(ctx.lower_text, keywords):
                return RuleAnalysisResult(
                    hit=True,
                    failure_category="数据库执行问题",
                    failure_sub_category=sub_category,
                    failure_layer="database",
                    summary=f"数据库执行返回{sub_category}相关错误，且未命中权限、解析器或上下文规则。",
                    confidence=0.78,
                    tags=["数据库执行问题", sub_category],
                    evidence=ApiAnalysisRuleEngine._pick_evidence(ctx.text, keywords),
                )
        return RuleAnalysisResult(hit=False)

    @staticmethod
    def _match_assertion_mismatch(ctx: AnalysisContext) -> RuleAnalysisResult:
        if not ctx.has_assertion_failure:
            return RuleAnalysisResult(hit=False)
        item = ctx.first_assertion
        if item and (item.expected or item.actual):
            return RuleAnalysisResult(
                hit=True,
                failure_category="断言不匹配",
                failure_sub_category="返回内容不匹配",
                failure_layer="assertion",
                summary="期望结果与真实返回不一致，且未命中更具体的误报、解析器、权限、上下文或数据库规则。",
                confidence=0.7,
                tags=["断言不匹配", "返回内容不匹配"],
                evidence=ApiAnalysisRuleEngine._build_assertion_evidence(item, ctx.sql),
            )
        return RuleAnalysisResult(
            hit=True,
            failure_category="断言不匹配",
            failure_sub_category="断言失败",
            failure_layer="assertion",
            summary="断言结果失败，且未命中更具体的规则分类。",
            confidence=0.64,
            tags=["断言不匹配"],
            evidence=ApiAnalysisRuleEngine._pick_evidence(ctx.text, ["匹配失败", "断言失败"]),
        )

    @staticmethod
    def _expects_no_permission(text: str) -> bool:
        return "权限" in text and any(word in text for word in ["无", "没有", "缺少", "不足", "未授权"])

    @staticmethod
    def _is_success_response(text: str) -> bool:
        lower_text = text.lower()
        return ApiAnalysisRuleEngine._contains_any(lower_text, ["执行成功", "成功", "success"]) \
            and not ApiAnalysisRuleEngine._contains_any(lower_text, ["权限不足", "insufficient privileges", "error", "失败"])

    @staticmethod
    def _extract_permission_tokens(text: str) -> List[str]:
        lower_text = text.lower()
        result = []
        for token in PERMISSION_TOKENS:
            if re.search(rf"\b{token}\b", lower_text):
                result.append(token)
        return result

    @staticmethod
    def _contains_any(text: str, keywords: List[str]) -> bool:
        return any(keyword.lower() in text for keyword in keywords)

    @staticmethod
    def _matches_any(text: str, patterns: List[str]) -> bool:
        return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)

    @staticmethod
    def _pick_evidence(text: str, keywords: List[str]) -> List[str]:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        lower_keywords = [keyword.lower() for keyword in keywords]
        evidence = [
            line for line in lines
            if any(keyword in line.lower() for keyword in lower_keywords)
        ]
        return ApiAnalysisRuleEngine._shorten_evidence(evidence or lines[:1])

    @staticmethod
    def _pick_evidence_by_patterns(text: str, patterns: List[str]) -> List[str]:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        evidence = [
            line for line in lines
            if any(re.search(pattern, line, flags=re.IGNORECASE) for pattern in patterns)
        ]
        return ApiAnalysisRuleEngine._shorten_evidence(evidence or lines[:1])

    @staticmethod
    def _build_assertion_evidence(item: AssertionItem, sql: Optional[str] = None) -> List[str]:
        evidence = []
        if item.assert_path:
            evidence.append(f"断言路径: {item.assert_path}")
        if item.expected:
            evidence.append(f"期望: {item.expected}")
        if item.actual:
            evidence.append(f"实际: {item.actual}")
        if item.match_result:
            evidence.append(f"匹配结果: {item.match_result}")
        if sql:
            evidence.append(f"SQL: {sql}")
        return ApiAnalysisRuleEngine._shorten_evidence(evidence)

    @staticmethod
    def _shorten_evidence(evidence: List[str]) -> List[str]:
        return [str(item)[:500] for item in evidence[:4] if str(item).strip()]
