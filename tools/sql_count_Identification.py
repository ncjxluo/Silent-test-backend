# -*- coding: utf-8 -*-
# @Time    : 2026/6/4 10:30
# @Author  : lwc
# @File    : sql_count_Identification.py
# @Description :

import sqlparse
from app.models.str_sql_template import StrSqlTemplate
from app.core.db import async_session
from sqlmodel import select,and_
import asyncio
from openpyxl import Workbook


async def create_sql_temp_data():
    count_index = 1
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
    async with (async_session() as session):
        query = select(StrSqlTemplate.id, StrSqlTemplate.sql_lang, StrSqlTemplate.sql_type)
        result = await session.execute(query)
        sqls = result.mappings().all()
        wb = Workbook()
        sheet = wb.active
        sheet.title = "sql测试用例集合"
        sheet['A1'] = "序号"
        sheet['B1'] = "sql"
        sheet['C1'] = "sql条数"
        sheet['D1'] = "数据库类型"
        sheet['E1'] = "数据库key"
        for item in sqls:
            if item.sql_lang is None:
                print(f"数据有问题{item.id}")
                continue
            # print(item.sql_lang)
            sheet[f'A{count_index}'] = count_index
            sheet[f'B{count_index}'] = item.sql_lang
            sheet[f'C{count_index}'] = len(sqlparse.split(item.sql_lang))
            sheet[f'D{count_index}'] = db_dict.get(int(item.sql_type))
            sheet[f'E{count_index}'] = item.sql_type
            print(f"拆分到{count_index}条")
            count_index = count_index + 1

        wb.save("sql集合.0db.xlsx")

if __name__ == '__main__':
    asyncio.run(create_sql_temp_data())