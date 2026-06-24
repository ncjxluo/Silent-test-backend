# -*- coding: utf-8 -*-
# @Time    : 2026/6/10 14:32
# @Author  : lwc
# @File    : sql_conversion.py
# @Description : 利用llm 转换不同数据库的sql语句

import sqlparse
from app.core.db import async_session
from app.models.str_sql_template import StrSqlTemplate
from app.models.str_sql_template_temp import StrSqlTemplateTemp
from sqlmodel import select,and_
import json
import asyncio
from openai import AsyncOpenAI

async def create_sql_temp_data():
    url = "https://api.deepseek.com/chat/completions"
    headers = {
        "Authorization": "Bearer sk-a9fd2b9fc3974e87a69491b4ffb06fcd",
        "Content-Type": "application/json"
    }
    system_prompt = """你是一个专业的数据库专家,你需要将我给的sql语句根据我给你的数据库类型转成对应的sql语句。
            严格限制:
            1、对象名（schema、表）等的名字不允许修改
            2、只转换成对应数据库类型的语法
            3、返回给我的必须是json格式{"sql":"xxxx"},不要返回格式以为的其他内容
            4、如果目标数据库没有对应的语法(比如目标数据库不支持函数)，不要随意乱转换,保持{"sql": "0"} 这个结构
            """

    db_dict = {
        1: "Oracle", 2: "MySQL", 3: "SQLServer", 4: "MariaDB", 5: "DB2", 16: "DB2 ISeries/AS 400", 6: "OceanBase-MySQL",
        7: "OceanBase-Oracle", 8: "Kingbase", 9: "TiDB", 10: "达梦", 11: "GoldenDB", 12: "PostgreSQL",
        13: "GBase8a MPP", 14: "GBase8s", 15: "GaussDB(DWS)", 43: "GaussDB", 17: "ClickHouse", 18: "Vertica",
        19: "TencentDB for MySQL", 20: "TencentDB for PostgreSQL", 21: "Hive", 25: "ADB3.0-MySQL", 22: "ADB2.0-MySQL",
        23: "Greenplum", 24: "HANA", 26: "MongoDB", 27: "Impala", 28: "Redis", 29: "Informix", 30: "Inceptor",
        31: "Mycat", 32: "神通", 37: "神通xCluster", 33: "HetuEngine", 34: "Spark", 35: "OushuDB", 36: "Elasticsearch",
        38: "HBase", 39: "VastbaseG100", 40: "SequoiaDB for MySQL", 41: "RASESQL", 42: "Doris", 44: "StarRocks",
        45: "HGDB", 46: "SAP IQ", 47: "PolarDB", 48: "RDS-MySQL", 49: "RDS-PostgreSQL", 50: "RDS-SQLServer",
        51: "ADB-PostgreSQL", 52: "YashanDB"
    }
    x = 1
    async with (async_session() as session):
        query = select(StrSqlTemplate).where(and_(
            StrSqlTemplate.sql_type == 1,
            StrSqlTemplate.is_enable == 1
        ))
        result = await session.execute(query)
        sqls = result.scalars().all()
        total_count = len(sqls)
        for item in sqls:
            messages = [
                    {"role": "system", "content": system_prompt},
                    {'role': 'user', 'content': f"源数据库类型:{db_dict.get(int(item.sql_type))}, sql语句:{item.sql_lang},需要转换为数据库类型:达梦数据库的sql语句"}

                ]
            client = AsyncOpenAI(
                api_key='sk-a9fd2b9fc3974e87a69491b4ffb06fcd',
                base_url='https://api.deepseek.com/',
                timeout=300.0
            )
            completion = await client.chat.completions.create(model='deepseek-v4-flash', # type: ignore
                                                              messages=messages,
                                                              temperature=0.5,
                                                              stream=False)  # type: ignore
            # 取出大模型返回的纯文本 JSON
            result_content = completion.choices[0].message.content.strip()
            # 在 result_content 取值后加清洗逻辑
            # 移除 markdown 代码块标记
            if result_content.startswith("```json"):
                result_content = result_content.replace("```json", "").replace("```", "").strip()
            if result_content.startswith("```"):
                result_content = result_content.replace("```", "").strip()
            new_sql = json.loads(result_content).get("sql")
            ready = StrSqlTemplateTemp(
                sql_type = "10",
                sql_lang = new_sql,
                sql_permission = item.sql_permission,
                sql_effect = item.sql_effect,
                sql_exec_timing = item.sql_exec_timing,
                is_enable = 1
            )
            session.add(ready)
            await session.commit()
            print(f"任务进度, 当前进度:{x}, 共{total_count}")
            x = x + 1


if __name__ == '__main__':
    asyncio.run(create_sql_temp_data())