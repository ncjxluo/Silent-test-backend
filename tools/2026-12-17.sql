-- STR 需求任务中心 | 2026-12-17 | MySQL | InnoDB（需支持 JSON、生成列及 3072 字节索引上限）
-- 旧库升级时先停用旧模块，确认下列 5 张旧表均存在且目标表名未占用。
-- 重命名仅执行一次。新库或已完成重命名的库直接从第 1 节开始。
-- 旧 str_testing_task 存版本，新 str_testing_task 存任务卡片。重命名失败时请停止执行。
RENAME TABLE
    `str_testing_task`         TO `str_testing_task_legacy`,
    `str_testing_task_details` TO `str_testing_task_details_legacy`,
    `str_kanban_boards`        TO `str_kanban_boards_legacy`,
    `str_kanban_columns`       TO `str_kanban_columns_legacy`,
    `str_task_column_log`      TO `str_task_column_log_legacy`;

-- 以下创建 7 张新表，不迁移历史数据。
-- 业务 key 由服务端生成，跨表使用 key 关联。用户复用 str_sys_user.user_key。

-- 1. 仅供需求任务中心使用的产品目录。
CREATE TABLE IF NOT EXISTS `str_testing_product` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `product_key` VARCHAR(100) NOT NULL COMMENT '测试产品唯一标识',
    `product_name` VARCHAR(100) NOT NULL COMMENT '产品名称',
    `description` VARCHAR(500) DEFAULT NULL COMMENT '产品描述',
    `is_delete` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '逻辑删除，0 正常，1 已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_testing_product_key` (`product_key`),
    KEY `idx_testing_product_name` (`is_delete`, `product_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='需求任务中心测试产品';

-- 2. 创建版本时复制模板和列，生成新 board_key 和 column_key。模板修改不影响已创建的版本。
-- 工作日按 1 至 7 表示周一至周日。示例按每天 480 分钟计算，时区和例外日期随版本冻结。
-- {"timezone":"Asia/Shanghai","weekdays":[1,2,3,4,5],"work_periods":[["09:00","12:00"],["13:00","18:00"]],"holidays":[],"extra_workdays":[]}
CREATE TABLE IF NOT EXISTS `str_testing_board` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `board_key` VARCHAR(100) NOT NULL COMMENT '看板唯一标识',
    `board_name` VARCHAR(100) NOT NULL COMMENT '看板名称',
    `board_description` VARCHAR(500) DEFAULT NULL COMMENT '看板描述',
    `is_template` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1 公共模板，0 版本独立看板',
    `source_board_key` VARCHAR(100) DEFAULT NULL COMMENT '创建版本时使用的模板标识',
    `work_time_config` JSON NOT NULL COMMENT '工作时区、工作日、每日工作区间及休假和调休日期',
    `overtime_notify` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '阶段超时提醒，0 关闭，1 提醒任务本人及版本创建人',
    `complete_notify_mode` VARCHAR(16) NOT NULL DEFAULT 'auto' COMMENT '整版全部待验收后，auto 自动通知，manual 手动通知，none 不通知',
    `is_delete` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '逻辑删除，0 正常，1 已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_testing_board_key` (`board_key`),
    KEY `idx_testing_board_template` (`is_template`, `is_delete`, `updated_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试看板模板及版本看板';

-- 3. 每块看板有一个待测试列、若干测试列和一个待验收列。
-- 服务端按 sort_order 排序，校验测试列比例合计为 1，其他列为 0。首项开测后冻结时间分配。
CREATE TABLE IF NOT EXISTS `str_testing_column` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `column_key` VARCHAR(100) NOT NULL COMMENT '看板列唯一标识',
    `board_key` VARCHAR(100) NOT NULL COMMENT '所属看板',
    `column_name` VARCHAR(60) NOT NULL COMMENT '显示名称，如第一轮测试',
    `column_type` VARCHAR(20) NOT NULL COMMENT 'pending 待测试，testing 测试轮次，acceptance 待验收',
    `sort_order` INT UNSIGNED NOT NULL COMMENT '列顺序，从 1 开始',
    `time_ratio` DECIMAL(5,4) NOT NULL DEFAULT 0.0000 COMMENT '该轮预估时间占比，0 至 1，例如 0.7000',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_testing_column_key` (`column_key`),
    UNIQUE KEY `uk_testing_column_order` (`board_key`, `sort_order`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试看板阶段及工时分配';

-- 4. 产品可同日发版、使用相同版本号。按 version_key 操作，版本独占一份看板配置。
-- 版本创建人默认承担测试总负责人的职责。下发、超时及测试完成使用同一个已有通道。
-- 归档版本仅供复盘，不计时、不触发通知。仅导入历史时间时允许看板及创建人未知。
CREATE TABLE IF NOT EXISTS `str_testing_version` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `version_key` VARCHAR(100) NOT NULL COMMENT '测试版本唯一标识，迁移可沿用旧主表 task_key',
    `product_key` VARCHAR(100) NOT NULL COMMENT '所属测试产品',
    `version_name` VARCHAR(200) DEFAULT NULL COMMENT '版本名称',
    `version_num` VARCHAR(50) NOT NULL COMMENT '产品内的版本号',
    `release_date` DATE DEFAULT NULL COMMENT '计划发版日期，按业务时区取日期',
    `creator_key` VARCHAR(100) DEFAULT NULL COMMENT '新建时写入登录用户，历史创建人未知可为空',
    `board_key` VARCHAR(100) DEFAULT NULL COMMENT '版本独立看板，新建时必填',
    `message_key` VARCHAR(100) DEFAULT NULL COMMENT '关联 str_sys_message.mes_key，未选择时不发通知',
    `dispatch_content` TEXT COMMENT '任务下发文案，可编辑后保存',
    `is_archived` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0 正常，1 只读归档',
    `is_delete` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '逻辑删除，0 正常，1 已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_testing_version_key` (`version_key`),
    UNIQUE KEY `uk_testing_version_board` (`board_key`),
    KEY `idx_testing_version_num` (`product_key`, `version_num`),
    KEY `idx_testing_version_release` (`product_key`, `is_delete`, `is_archived`, `release_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试版本及下发配置';

-- 5. 卡片按 assignee_key 分泳道。同一需求可拆成多张卡片，需求号不唯一。
-- 新建任务使用本版本的待测试列。仅本人在待测试时填写估时，1 人天按该版本每日工作分钟数换算。
-- 到达待验收表示测试结束，completed_at 是提验时间。产品是否通过另看 acceptance_status。
CREATE TABLE IF NOT EXISTS `str_testing_task` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `task_key` VARCHAR(100) NOT NULL COMMENT '卡片唯一标识，迁移可沿用旧 task_details_key',
    `version_key` VARCHAR(100) NOT NULL COMMENT '所属测试版本',
    `title` VARCHAR(200) NOT NULL COMMENT '测试任务名称',
    `correlation_num` VARCHAR(50) DEFAULT NULL COMMENT '关联的外部需求号',
    `description` TEXT COMMENT '任务描述',
    `priority` VARCHAR(20) DEFAULT NULL COMMENT '优先级',
    `assignee_key` VARCHAR(100) NOT NULL COMMENT '执行测试的人员',
    `column_key` VARCHAR(100) DEFAULT NULL COMMENT '当前看板列，新建时必填，仅归档任务可未知',
    `sort_order` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '同一人员同一列内的卡片顺序',
    `estimate_minutes` INT UNSIGNED DEFAULT NULL COMMENT '预估工作分钟，NULL 表示未填写或历史口径未确认',
    `legacy_expect_day` VARCHAR(20) DEFAULT NULL COMMENT '仅归档保留旧 expect_day 原值，不参与新任务计时',
    `estimate_at` DATETIME DEFAULT NULL COMMENT '本人首次填写预估的时间',
    `started_at` DATETIME DEFAULT NULL COMMENT '首次进入测试轮次的时间',
    `completed_at` DATETIME DEFAULT NULL COMMENT '最近一次进入待验收的时间，重开时清空',
    `acceptance_status` VARCHAR(16) NOT NULL DEFAULT 'pending' COMMENT 'pending 尚未通过，passed 产品已通过，unknown 历史未知',
    `is_delete` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '逻辑删除，0 正常，1 已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_testing_task_key` (`task_key`),
    KEY `idx_testing_task_lane` (`version_key`, `is_delete`, `assignee_key`, `column_key`, `sort_order`),
    KEY `idx_testing_task_stage` (`version_key`, `is_delete`, `column_key`),
    KEY `idx_testing_task_requirement` (`version_key`, `correlation_num`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='版本测试任务及当前产品验收状态';

-- 6. 时间段与产品验收事件共用一张日志表。切换、暂停和恢复均在同一事务内先关闭旧段再打开新段。
-- stage 为所处列的时间段，pause 为暂停段，暂停原因必填且不改变列。恢复时回到同一轮。
-- 净测试分钟只累计 stage 且 column_type = 'testing' 的段。暂停不分配新预算，同一轮的预算只取一次。
-- accept / revoke 为逐项验收通过 / 撤销事件，entered_at = left_at = 实际操作时刻，时长为 0。
-- 验收只追加事件并同步卡片验收状态，不关闭待验收段、不改变测试完成时间、不重复触发提验。
-- legacy 为原始历史时间段，不产生新计时任务。未闭合的旧段保留 NULL，禁止用导入时间补齐。
CREATE TABLE IF NOT EXISTS `str_testing_task_log` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `task_key` VARCHAR(100) NOT NULL COMMENT '关联 str_testing_task.task_key',
    `column_key` VARCHAR(100) DEFAULT NULL COMMENT '所在看板列，归档时可保留旧列标识',
    `column_name` VARCHAR(60) DEFAULT NULL COMMENT '操作时的列名快照',
    `column_type` VARCHAR(20) DEFAULT NULL COMMENT '阶段类型快照，历史无法识别时为 NULL',
    `log_type` VARCHAR(16) NOT NULL COMMENT 'stage 阶段，pause 暂停，accept 验收通过，revoke 撤销验收，legacy 历史原始段',
    `operator_key` VARCHAR(100) DEFAULT NULL COMMENT '实际操作人，验收事件记录产品人员，历史未知留空',
    `assignee_key` VARCHAR(100) DEFAULT NULL COMMENT '当时的任务测试人员，历史未知留空',
    `remark` VARCHAR(500) DEFAULT NULL COMMENT '暂停原因、验收意见或撤销说明',
    `entered_at` DATETIME(6) NOT NULL COMMENT '开始时间或事件发生时间',
    `left_at` DATETIME(6) DEFAULT NULL COMMENT '结束时间，未结束的时间段为空',
    `duration_minutes` INT UNSIGNED DEFAULT NULL COMMENT '本段在工作日历内的分钟数，未结算或历史不明留空',
    `allocated_minutes` INT UNSIGNED DEFAULT NULL COMMENT '首次进入本轮时记录的预算分钟，恢复时不重复分配',
    `legacy_log_id` BIGINT DEFAULT NULL COMMENT '旧 str_task_column_log.id，防止同一历史段重复导入',
    `open_slot` TINYINT GENERATED ALWAYS AS (
        CASE WHEN `left_at` IS NULL AND `log_type` IN ('stage', 'pause') THEN 1 ELSE NULL END
    ) STORED COMMENT '只标记当前活动段，历史段及验收事件不参与占位',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_testing_log_active` (`task_key`, `open_slot`),
    UNIQUE KEY `uk_testing_log_legacy` (`legacy_log_id`),
    KEY `idx_testing_log_timeline` (`task_key`, `entered_at`, `id`),
    KEY `idx_testing_log_active` (`open_slot`, `log_type`, `column_type`, `entered_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试流转、暂停和产品逐项验收记录';

-- 7. 版本下发、阶段超时、整版提验与业务变更在同一事务内登记。发送端按状态领取并复核通道是否启用。
-- event_key 建议使用规范化业务标识的 SHA-256 十六进制值。下发按请求标识、超时按任务和轮次、
-- 整版提验按版本首次到齐去重。手动与自动提验共用同一事件。重试更新原记录，不另建事件。
-- 整版判定只统计该版本全部未删除任务，数量必须大于零。归档及历史导入禁止触发消息。
CREATE TABLE IF NOT EXISTS `str_testing_notification` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `event_key` CHAR(64) NOT NULL COMMENT '通知业务事件唯一标识',
    `event_type` VARCHAR(20) NOT NULL COMMENT 'dispatch 下发，overtime 超时，complete 整版提验',
    `version_key` VARCHAR(100) NOT NULL COMMENT '所属测试版本',
    `task_key` VARCHAR(100) DEFAULT NULL COMMENT '超时任务标识，版本级通知为空',
    `column_key` VARCHAR(100) DEFAULT NULL COMMENT '超时对应的测试轮次',
    `message_key` VARCHAR(100) NOT NULL COMMENT '发送时版本通道标识快照，不保存机器人地址',
    `operator_key` VARCHAR(100) DEFAULT NULL COMMENT '手动触发人，系统触发为空',
    `receiver_keys` JSON DEFAULT NULL COMMENT '定向提醒的用户标识列表',
    `content` TEXT NOT NULL COMMENT '通知正文快照',
    `send_status` VARCHAR(16) NOT NULL DEFAULT 'pending' COMMENT 'pending 待发，sending 发送中，sent 成功，failed 失败，unknown 结果待核对，cancelled 已取消',
    `retry_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '已重试次数',
    `next_retry_at` DATETIME DEFAULT NULL COMMENT '下一次重试时间',
    `error_message` VARCHAR(500) DEFAULT NULL COMMENT '脱敏后的失败原因',
    `sent_at` DATETIME DEFAULT NULL COMMENT '成功发送时间',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_testing_notify_event` (`event_key`),
    KEY `idx_testing_notify_queue` (`send_status`, `next_retry_at`, `id`),
    KEY `idx_testing_notify_version` (`version_key`, `event_type`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试通知待发及投递记录';
