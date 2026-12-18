-- STR 需求任务中心 | 2026-12-18 | MySQL 增量变更
-- 适用于已执行 2026-12-17.sql 的库，仅执行一次。

-- 1. 标记误拖后撤销的流转记录，已有记录默认有效。
ALTER TABLE `str_testing_task_log`
    ADD COLUMN `is_cancelled` TINYINT UNSIGNED NOT NULL DEFAULT 0
    COMMENT '流转是否已撤销，0 有效，1 已撤销（不计入工时和回退统计）';

-- 2. 新增看板未指定验收通知方式时默认手动通知，保留已有模板和快照的设置。
ALTER TABLE `str_testing_board`
    ALTER COLUMN `complete_notify_mode` SET DEFAULT 'manual';
