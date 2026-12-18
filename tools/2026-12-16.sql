-- STR 主机维护 | 2026-12-16 | MySQL
-- 请在目标 STR 数据库中执行。仅创建以下三张表，不修改现有表、菜单或角色。
-- 重复执行会跳过同名表，已有同名表时请先核对表结构。

-- 1. Bash 脚本模板
-- 个人模板仅创建人可见，团队模板对有主机维护菜单权限的用户可见。
-- 两种模板都必须记录创建人。服务端编辑、切换可见范围、逻辑删除时，
-- 必须同时匹配 template_key、当前登录用户的 user_key 和 is_delete = 0。
CREATE TABLE IF NOT EXISTS `str_host_maintain_template` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `template_key` VARCHAR(100) NOT NULL COMMENT '模板唯一标识',
    `user_key` VARCHAR(100) NOT NULL COMMENT '创建人，公开后仍保留原创建人',
    `is_public` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '可见范围，0 个人，1 团队',
    `template_name` VARCHAR(128) NOT NULL COMMENT '模板名称',
    `description` VARCHAR(500) DEFAULT NULL COMMENT '模板描述',
    `script_type` VARCHAR(16) NOT NULL DEFAULT 'inline' COMMENT 'inline 在线脚本，remote 远程脚本',
    `script_content` LONGTEXT COMMENT '在线脚本正文或远程脚本调用命令',
    `script_path` VARCHAR(1024) DEFAULT NULL COMMENT '远程脚本绝对路径',
    `work_dir` VARCHAR(1024) DEFAULT NULL COMMENT '共用执行目录，NULL 表示登录用户默认目录',
    `stop_on_error` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '失败时停止当前主机的脚本，0 否，1 是',
    `is_delete` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '逻辑删除，0 正常，1 已删除',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_maintain_template_key` (`template_key`),
    KEY `idx_maintain_template_personal` (`user_key`, `is_public`, `is_delete`, `updated_at`),
    KEY `idx_maintain_template_team` (`is_public`, `is_delete`, `updated_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='主机维护脚本模板';

-- 2. 每次提交生成独立任务，保留当次实际配置。模板修改或删除不影响历史记录。
-- 远程脚本只记录路径及调用命令，不保存远程文件内容。执行记录不自动清理。
CREATE TABLE IF NOT EXISTS `str_host_maintain_task` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `task_key` VARCHAR(100) NOT NULL COMMENT '执行任务唯一标识',
    `user_key` VARCHAR(100) NOT NULL COMMENT '执行人，可与模板创建人不同',
    `task_name` VARCHAR(128) NOT NULL COMMENT '执行时的任务名称',
    `template_key` VARCHAR(100) DEFAULT NULL COMMENT '来源模板，临时任务可为空',
    `script_type` VARCHAR(16) NOT NULL DEFAULT 'inline' COMMENT 'inline 在线脚本，remote 远程脚本',
    `script_content` LONGTEXT COMMENT '实际提交的在线脚本正文或远程脚本调用命令',
    `script_path` VARCHAR(1024) DEFAULT NULL COMMENT '执行时的远程脚本绝对路径',
    `work_dir` VARCHAR(1024) DEFAULT NULL COMMENT '共用执行目录，NULL 表示登录用户默认目录',
    `stop_on_error` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '失败时停止当前主机的脚本，0 否，1 是',
    `status` VARCHAR(20) NOT NULL DEFAULT 'pending' COMMENT 'pending 等待，running 执行中，success 成功，partial 部分成功，failed 失败，interrupted 中断',
    `total_count` INT UNSIGNED NOT NULL COMMENT '去重后的目标主机数',
    `success_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '成功主机数',
    `fail_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '失败主机数，含超时',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `started_at` DATETIME DEFAULT NULL COMMENT '开始时间',
    `finished_at` DATETIME DEFAULT NULL COMMENT '结束时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_maintain_task_key` (`task_key`),
    KEY `idx_maintain_task_history` (`user_key`, `created_at`, `id`),
    KEY `idx_maintain_task_status` (`status`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='主机维护执行任务';

-- 3. 同一次任务的每台主机只保留一条明细。主机名及 IP 取提交时的值。
CREATE TABLE IF NOT EXISTS `str_host_maintain_task_detail` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `detail_key` VARCHAR(100) NOT NULL COMMENT '执行明细唯一标识',
    `task_key` VARCHAR(100) NOT NULL COMMENT '所属执行任务',
    `virtual_key` VARCHAR(100) NOT NULL COMMENT '目标主机标识',
    `virtual_name` VARCHAR(60) NOT NULL COMMENT '主机名快照',
    `virtual_ip_address` VARCHAR(60) NOT NULL COMMENT '主机 IP 快照',
    `status` VARCHAR(20) NOT NULL DEFAULT 'pending' COMMENT 'pending 等待，running 执行中，success 成功，failed 失败，timeout 超时，interrupted 中断',
    `output` LONGTEXT COMMENT '该主机的执行输出',
    `exit_code` INT DEFAULT NULL COMMENT '脚本退出码，未取得时为 NULL',
    `error_message` TEXT COMMENT '连接、目录检查或执行异常信息',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `started_at` DATETIME DEFAULT NULL COMMENT '开始时间',
    `finished_at` DATETIME DEFAULT NULL COMMENT '结束时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_maintain_detail_key` (`detail_key`),
    UNIQUE KEY `uk_maintain_task_host` (`task_key`, `virtual_key`),
    KEY `idx_maintain_detail_status` (`task_key`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='主机维护单机执行明细';
