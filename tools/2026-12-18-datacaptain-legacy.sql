-- STR 需求任务中心 | DataCaptain 历史数据试迁移 | MySQL / InnoDB
-- 在目标 STR 库的独立连接中执行整个文件（需支持 DELIMITER 和创建、删除存储过程）。
-- 仅新增版本、看板快照、快照列和任务。保留旧表，不写日志、待办或通知。
-- 已核对的首批数据为 12 个版本、176 个任务。7.2.3 保留现状，不合并、不覆盖。
-- 业务数据在一个事务中提交，异常时回滚。再次执行跳过本脚本已导入的版本。

DELIMITER $$
DROP PROCEDURE IF EXISTS str_import_dc_legacy_20261218$$
CREATE PROCEDURE str_import_dc_legacy_20261218()
SQL SECURITY INVOKER
BEGIN
    DECLARE v_product VARCHAR(100);
    DECLARE v_template VARCHAR(100);
    DECLARE v_version VARCHAR(100);
    DECLARE v_name VARCHAR(200);
    DECLARE v_num VARCHAR(50);
    DECLARE v_release DATE;
    DECLARE v_created DATETIME;
    DECLARE v_updated DATETIME;
    DECLARE v_board VARCHAR(100);
    DECLARE v_acceptance VARCHAR(100);
    DECLARE v_count INT;
    DECLARE v_expected INT;
    DECLARE v_versions INT DEFAULT 0;
    DECLARE v_tasks INT DEFAULT 0;
    DECLARE v_skipped INT DEFAULT 0;
    DECLARE v_done BOOLEAN DEFAULT FALSE;
    DECLARE v_error VARCHAR(128);

    -- 纯日期保持原值。旧页面序列化的 UTC 时间先转东八区，再取发版日。
    DECLARE versions_to_import CURSOR FOR
        SELECT task_key, task_name, TRIM(version_num),
               CASE WHEN RIGHT(TRIM(release_time), 1) = 'Z'
                    THEN DATE(DATE_ADD(STR_TO_DATE(LEFT(TRIM(release_time), 19),
                                                   '%Y-%m-%dT%H:%i:%s'), INTERVAL 8 HOUR))
                    ELSE STR_TO_DATE(TRIM(release_time), '%Y-%m-%d')
               END,
               created_at, updated_at
        FROM str_testing_task_legacy
        WHERE TRIM(version_num) <> '7.2.3'
        ORDER BY created_at, task_key;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = TRUE;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;
    -- 锁定产品，与平台新建版本使用相同的锁，避免并发创建同号版本。
    SELECT product_key INTO v_product
    FROM str_testing_product
    WHERE product_name = 'DataCaptain' AND is_delete = 0
    FOR UPDATE;
    IF v_product IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '未找到有效的 DataCaptain 产品';
    END IF;

    -- 读取当前公共模板，不使用旧版 60% / 40% 配置，不依赖 7.2.3 的快照。
    SELECT board_key INTO v_template
    FROM str_testing_board
    WHERE board_name = '两轮测试模板' AND is_template = 1 AND is_delete = 0
    FOR UPDATE;
    IF v_template IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '未找到有效的公共模板「两轮测试模板」';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM str_testing_column WHERE board_key = v_template
        GROUP BY board_key
        HAVING COUNT(*) = 4
           AND SUM(column_type = 'pending' AND sort_order = 1) = 1
           AND SUM(column_type = 'testing' AND sort_order IN (2, 3) AND time_ratio > 0) = 2
           AND SUM(IF(column_type = 'testing', time_ratio, 0)) = 1
           AND SUM(column_type = 'acceptance' AND sort_order = 4) = 1
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '模板需要待测试、两轮测试和最后一列待验收，两轮占比合计需为 100%';
    END IF;

    OPEN versions_to_import;
    import_versions: LOOP
        FETCH versions_to_import INTO v_version, v_name, v_num, v_release, v_created, v_updated;
        IF v_done THEN
            LEAVE import_versions;
        END IF;
        IF v_num = '' OR v_release IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '历史版本号或发版日期无效';
        END IF;

        -- 沿用旧主表 task_key 作为版本标识，快照标识单独生成，便于识别重复执行。
        SET v_board = CONCAT('dc-legacy-', SHA2(v_version, 256));
        IF EXISTS (
            SELECT 1 FROM str_testing_version
            WHERE version_key = v_version AND product_key = v_product AND version_num = v_num
              AND board_key = v_board AND is_delete = 0
        ) THEN
            SET v_skipped = v_skipped + 1;
            ITERATE import_versions;
        END IF;
        IF EXISTS (
            SELECT 1 FROM str_testing_version
            WHERE version_key = v_version
               OR (product_key = v_product AND version_num = v_num AND is_delete = 0)
        ) THEN
            SET v_error = CONCAT('版本标识或 DataCaptain 版本号冲突，已停止迁移：', v_num);
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_error;
        END IF;

        INSERT INTO str_testing_board
            (board_key, board_name, board_description, is_template, source_board_key,
             work_time_config, overtime_notify, complete_notify_mode)
        SELECT v_board, board_name, board_description, 0, board_key, work_time_config, 0, 'none'
        FROM str_testing_board WHERE board_key = v_template;

        SET v_acceptance = UUID();
        INSERT INTO str_testing_column
            (column_key, board_key, column_name, column_type, sort_order, time_ratio)
        SELECT IF(column_type = 'acceptance', v_acceptance, UUID()),
               v_board, column_name, column_type, sort_order, time_ratio
        FROM str_testing_column WHERE board_key = v_template ORDER BY sort_order;

        INSERT INTO str_testing_version
            (version_key, product_key, version_name, version_num, release_date, creator_key,
             board_key, is_archived, created_at, updated_at)
        VALUES (v_version, v_product, v_name, v_num, v_release, NULL,
                v_board, 0, v_created, COALESCE(v_updated, v_created));

        -- 以实际明细为准，不按需求号去重。保留原测试人员，找不到人员时整批回滚。
        SELECT COUNT(*) INTO v_expected FROM str_testing_task_details_legacy WHERE task_key = v_version;
        -- completed_at 仅用于完成数统计，取发版日零点，不代表真实验收时刻。
        -- 不填开测时间，不导入任何流转段，实际用时自然为 0。
        INSERT INTO str_testing_task
            (task_key, version_key, title, correlation_num, description, priority, assignee_key,
             column_key, estimate_minutes, started_at, completed_at, acceptance_status,
             created_at, updated_at)
        SELECT d.task_details_key, v_version, d.task_details_title, d.correlation_num,
               d.description, d.priority, d.assignee_key, v_acceptance, 0, NULL, v_release, 'passed',
               d.created_at, COALESCE(d.updated_at, d.created_at)
        FROM str_testing_task_details_legacy d
        JOIN str_sys_user u ON u.user_key = d.assignee_key
        WHERE d.task_key = v_version
        ORDER BY d.created_at, d.task_details_key;
        SET v_count = ROW_COUNT();
        IF v_count <> v_expected THEN
            SET v_error = CONCAT('任务数量不符，请核对历史测试人员：', v_num);
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_error;
        END IF;
        SET v_versions = v_versions + 1;
        SET v_tasks = v_tasks + v_count;
    END LOOP;
    CLOSE versions_to_import;
    COMMIT;

    SELECT v_versions AS 新增版本数, v_tasks AS 新增任务数, v_skipped AS 跳过已迁移版本数;
END$$
DELIMITER ;

CALL str_import_dc_legacy_20261218();
DROP PROCEDURE str_import_dc_legacy_20261218;
