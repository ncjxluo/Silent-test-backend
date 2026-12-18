-- 执行前确认两张表尚未包含该列；已有数据需要另行回填。
ALTER TABLE str_test_template
ADD COLUMN sql_permission VARCHAR(2000) NULL COMMENT '执行 SQL 所需权限';

ALTER TABLE str_test_schema_template
ADD COLUMN sql_permission VARCHAR(2000) NULL COMMENT '执行 SQL 所需权限';
