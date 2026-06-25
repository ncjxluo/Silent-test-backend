-- 工作台接口自动化统计索引
-- 用于优化 /api/v1/dashboard/get_iface_automation_statistics

ALTER TABLE str_test_suite
  ADD INDEX idx_str_test_suite_type_created_suite (`type`, created_at, suite_key);

ALTER TABLE str_test_case
  ADD INDEX idx_str_test_case_suite_status (suite_key, case_status);

ALTER TABLE str_api_document
  ADD INDEX idx_str_api_document_is_delete (is_delete);

ALTER TABLE str_api_test_case
  ADD INDEX idx_str_api_test_case_is_delete (is_delete);
