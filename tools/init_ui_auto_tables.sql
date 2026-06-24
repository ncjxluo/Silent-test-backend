CREATE TABLE IF NOT EXISTS `str_ui_env` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `env_key` VARCHAR(100) NOT NULL,
  `env_name` VARCHAR(100) NOT NULL,
  `base_url` VARCHAR(500) NOT NULL,
  `enabled` INT NOT NULL DEFAULT 1,
  `created_at` BIGINT NOT NULL,
  `updated_at` BIGINT NOT NULL,
  PRIMARY KEY (`id`),
  INDEX `ix_str_ui_env_env_key` (`env_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `str_ui_account` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `account_key` VARCHAR(100) NOT NULL,
  `env_key` VARCHAR(100) NOT NULL,
  `account_name` VARCHAR(100) NOT NULL,
  `account_role` VARCHAR(100) NULL,
  `username_env` VARCHAR(100) NOT NULL,
  `password_env` VARCHAR(100) NOT NULL,
  `enabled` INT NOT NULL DEFAULT 1,
  `created_at` BIGINT NOT NULL,
  `updated_at` BIGINT NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ux_str_ui_account_account_key` (`account_key`),
  INDEX `ix_str_ui_account_account_key` (`account_key`),
  INDEX `ix_str_ui_account_env_key` (`env_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `str_ui_case` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `case_key` VARCHAR(100) NOT NULL,
  `case_name` VARCHAR(200) NOT NULL,
  `file_path` VARCHAR(500) NOT NULL,
  `grep` VARCHAR(200) NULL,
  `tags_json` TEXT NOT NULL,
  `enabled` INT NOT NULL DEFAULT 1,
  `created_at` BIGINT NOT NULL,
  `updated_at` BIGINT NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ux_str_ui_case_case_key` (`case_key`),
  INDEX `ix_str_ui_case_case_key` (`case_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- If this script is applied to an early UI automation schema where credentials
-- were stored on str_ui_env, migrate each environment to a default account:
--
-- INSERT INTO str_ui_account (
--   account_key, env_key, account_name, account_role, username_env, password_env,
--   enabled, created_at, updated_at
-- )
-- SELECT
--   UUID(), env_key, CONCAT(env_name, '-默认账号'), 'default',
--   username_env, password_env, enabled, created_at, updated_at
-- FROM str_ui_env e
-- WHERE username_env IS NOT NULL
--   AND password_env IS NOT NULL
--   AND NOT EXISTS (
--     SELECT 1 FROM str_ui_account a WHERE a.env_key = e.env_key
--   );
--
-- After verifying migrated accounts, old columns can be removed manually:
-- ALTER TABLE str_ui_env DROP COLUMN username_env, DROP COLUMN password_env;
