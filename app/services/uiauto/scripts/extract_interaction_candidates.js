/*
 * 在扫描根内识别可用于“结构探索”的交互候选。
 *
 * 第一版目标：
 * - 找出 tab、详情/查看、新增、编辑、删除入口
 * - 把部分可点击的 span/div/tag 也纳入候选
 * - 明确标记保存/提交/确认类按钮，但默认不点击
 */
(rootSelector) => {
  const root = rootSelector ? document.querySelector(rootSelector) : document.body;
  if (!root) return [];

  root.querySelectorAll('[data-ui-scan-candidate-id]').forEach((node) => {
    node.removeAttribute('data-ui-scan-candidate-id');
  });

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
  const clickableLike = (el) => {
    if (!el) return false;
    const style = window.getComputedStyle(el);
    const role = el.getAttribute('role') || '';
    const tag = (el.tagName || '').toLowerCase();
    return tag === 'button'
      || tag === 'a'
      || role === 'button'
      || role === 'tab'
      || el.hasAttribute('tabindex')
      || style.cursor === 'pointer'
      || el.classList.contains('ant-tabs-tab')
      || el.classList.contains('el-tabs__item');
  };
  const getText = (el) => normalizeText(el.innerText || el.textContent || '').slice(0, 80);
  const getTestId = (el) => el.getAttribute('data-testid') || '';
  const classify = (text, el) => {
    const source = text || '';
    const role = el.getAttribute('role') || '';
    if (role === 'tab' || el.classList.contains('ant-tabs-tab') || el.classList.contains('el-tabs__item')) {
      return { action_type: 'switch_tab', risk_level: 'low', click_allowed: true, commit_allowed: false };
    }
    if (/(详情|查看|预览|展开|更多|配置)/.test(source)) {
      return { action_type: 'open_detail', risk_level: 'low', click_allowed: true, commit_allowed: false };
    }
    if (/新增/.test(source)) {
      return { action_type: 'open_create', risk_level: 'low', click_allowed: true, commit_allowed: false };
    }
    if (/编辑/.test(source)) {
      return { action_type: 'open_edit', risk_level: 'low', click_allowed: true, commit_allowed: false };
    }
    if (/(删除|移除|清空)/.test(source)) {
      return { action_type: 'open_delete_confirm', risk_level: 'high', click_allowed: true, commit_allowed: false };
    }
    if (/(保存)/.test(source)) {
      return { action_type: 'save', risk_level: 'high', click_allowed: false, commit_allowed: false };
    }
    if (/(提交)/.test(source)) {
      return { action_type: 'submit', risk_level: 'high', click_allowed: false, commit_allowed: false };
    }
    if (/(确定|确认)/.test(source)) {
      return { action_type: 'confirm', risk_level: 'high', click_allowed: false, commit_allowed: false };
    }
    return { action_type: 'generic_click', risk_level: 'medium', click_allowed: false, commit_allowed: false };
  };

  const rawNodes = Array.from(root.querySelectorAll('button,a,span,div,[role="button"],[role="tab"],.ant-tabs-tab,.el-tabs__item'))
    .filter((el) => visible(el))
    .filter((el) => clickableLike(el))
    .slice(0, 200);

  const dedup = new Set();
  const result = [];
  rawNodes.forEach((el, index) => {
    const text = getText(el);
    const testId = getTestId(el);
    const key = `${el.tagName.toLowerCase()}|${text}|${testId}`;
    if (!text && !testId && !el.getAttribute('role')) return;
    if (dedup.has(key)) return;
    dedup.add(key);

    const action = classify(text, el);
    const candidateId = `candidate-${index}`;
    el.setAttribute('data-ui-scan-candidate-id', candidateId);
    result.push({
      candidate_id: candidateId,
      action_name: text || testId || candidateId,
      action_type: action.action_type,
      text,
      test_id: testId,
      element_type: (el.tagName || '').toLowerCase(),
      risk_level: action.risk_level,
      click_allowed: action.click_allowed,
      commit_allowed: action.commit_allowed,
    });
  });

  return result.slice(0, 30);
};
