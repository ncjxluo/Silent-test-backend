/*
 * 在点击一个安全入口后，捕获本次交互带来的显式变化。
 *
 * 第一版只关注：
 * - 抽屉 / 弹窗 / popconfirm
 * - toast / message / notification
 * - 当前激活 tab 名称
 */
(rootSelector) => {
  const normalizeText = (text) => (text || '').replace(/\s+/g, ' ').trim();
  const visible = (el) => {
    if (!el) return false;
    const style = window.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    return style.display !== 'none'
      && style.visibility !== 'hidden'
      && rect.width > 0
      && rect.height > 0;
  };
  const getText = (el) => normalizeText(el.innerText || el.textContent || '').slice(0, 200);

  const overlays = Array.from(document.querySelectorAll('[role="dialog"],.el-dialog,.ant-modal,.el-drawer,.ant-drawer,.ant-popover,.ant-popconfirm'))
    .filter((el) => visible(el))
    .map((el, index) => ({
      overlay_id: el.getAttribute('data-testid') || `overlay-${index}`,
      overlay_type: el.getAttribute('role') || (el.tagName || '').toLowerCase(),
      overlay_name: getText(el).slice(0, 80),
    }))
    .slice(0, 10);

  const feedbackEvents = Array.from(document.querySelectorAll('.ant-message-notice,.ant-notification-notice,.el-message,.el-notification'))
    .filter((el) => visible(el))
    .map((el, index) => ({
      event_id: `feedback-${index}`,
      text: getText(el),
      level: el.className || '',
    }))
    .slice(0, 10);

  const activeTab = document.querySelector('[role="tab"][aria-selected="true"] .title, [role="tab"][aria-selected="true"] .cp-ellipsis, .ant-tabs-tab-active .title, .ant-tabs-tab-active .cp-ellipsis');

  return {
    overlays,
    feedback_events: feedbackEvents,
    active_tab_name: normalizeText(activeTab?.textContent || ''),
    root_selector: rootSelector || '',
  };
};
