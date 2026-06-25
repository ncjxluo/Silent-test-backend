-- UI automation menus for dynamic frontend routes.
-- Frontend route composition:
--   parent menu_path = 'uiauto'
--   child menu_path  = 'uireports'
--   final URL        = '/uiauto/uireports'

INSERT IGNORE INTO `str_sys_menu` (
  `menu_key`,
  `menu_parent_key`,
  `menu_name`,
  `menu_path`,
  `menu_router_name`,
  `menu_component`,
  `menu_icon`,
  `menu_type`,
  `menu_order`,
  `is_visible`,
  `permission_code`,
  `created_at`,
  `updated_at`
) VALUES
  (
    'uiauto',
    '0',
    'UI自动化',
    'uiauto',
    'uiauto',
    NULL,
    'carbon:test-tool',
    'menu',
    90,
    1,
    NULL,
    NOW(),
    NOW()
  ),
  (
    'uiauto_env',
    'uiauto',
    '环境与账号',
    'env',
    'uiautoenv',
    'uiauto/UiEnvPage',
    'carbon:cloud-service-management',
    'menu',
    91,
    1,
    NULL,
    NOW(),
    NOW()
  ),
  (
    'uiauto_cases',
    'uiauto',
    'UI用例',
    'cases',
    'uiautocases',
    'uiauto/UiCasePage',
    'carbon:test-tool',
    'menu',
    92,
    1,
    NULL,
    NOW(),
    NOW()
  ),
  (
    'uiauto_tasks',
    'uiauto',
    '任务下发',
    'tasks',
    'uiautotasks',
    'uiauto/UiTaskPage',
    'carbon:play',
    'menu',
    93,
    1,
    NULL,
    NOW(),
    NOW()
  ),
  (
    'uiauto_reports',
    'uiauto',
    'UI报告',
    'uireports',
    'uireports',
    'uiauto/UiReportsPage',
    'carbon:report',
    'menu',
    94,
    1,
    NULL,
    NOW(),
    NOW()
  );

-- Grant UI automation menus to administrator roles.
INSERT IGNORE INTO `str_sys_role_menu` (
  `menu_key`,
  `role_key`,
  `created_at`,
  `updated_at`
)
SELECT
  m.`menu_key`,
  r.`role_key`,
  NOW(),
  NOW()
FROM `str_sys_menu` m
JOIN `str_sys_role` r
WHERE m.`menu_key` IN (
  'uiauto',
  'uiauto_env',
  'uiauto_cases',
  'uiauto_tasks',
  'uiauto_reports'
)
AND r.`is_delete` = 0
AND r.`role_name` IN ('管理员', '系统管理员');
