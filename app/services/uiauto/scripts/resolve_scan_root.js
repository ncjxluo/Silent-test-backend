/*
 * 在页面上下文中根据“锚点 + 相对关系”锁定主业务区域。
 *
 * 输入：
 * - selector: 任务表单里填写的业务区域锚点
 * - relation: sibling / child / parent
 * - marker: Python 侧生成的唯一标记，用于把最终扫描根回传给 page.locator
 *
 * 输出：
 * - 是否命中锚点
 * - 最终扫描根的标签/类名
 * - 是否进行了二次收缩
 */
({ selector, relation, marker }) => {
  document.querySelectorAll('[data-ui-scan-root-id]').forEach((node) => {
    if (node.getAttribute('data-ui-scan-root-id')) {
      node.removeAttribute('data-ui-scan-root-id');
    }
  });

  const visible = (el) => {
    if (!el) return false;
    const style = window.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    return style.display !== 'none'
      && style.visibility !== 'hidden'
      && rect.width > 0
      && rect.height > 0;
  };

  const isBusinessLike = (el) => {
    if (!el) return false;
    const tag = (el.tagName || '').toLowerCase();
    if (tag.includes('-')) return true;
    return !!el.querySelector('form,table,[data-testid],[role="tabpanel"],button,input,textarea,select');
  };

  const pickVisible = (nodes) => {
    return nodes.find((node) => visible(node) && isBusinessLike(node))
      || nodes.find((node) => visible(node))
      || null;
  };

  const anchors = Array.from(document.querySelectorAll(selector || 'router-outlet'))
    .filter((node) => visible(node) || node.tagName.toLowerCase() === 'router-outlet');
  if (!anchors.length) {
    return { found: false, reason: 'anchor_not_found' };
  }

  const anchor = anchors[0];
  let target = null;
  if (relation === 'child') {
    target = pickVisible(Array.from(anchor.children || []));
  } else if (relation === 'parent') {
    let current = anchor.parentElement;
    while (current) {
      if (visible(current) && isBusinessLike(current)) {
        target = current;
        break;
      }
      current = current.parentElement;
    }
  } else {
    let sibling = anchor.nextElementSibling;
    const candidates = [];
    while (sibling) {
      candidates.push(sibling);
      sibling = sibling.nextElementSibling;
    }
    target = pickVisible(candidates);
  }

  if (!target) {
    return {
      found: false,
      reason: 'target_not_found',
      anchorTag: (anchor.tagName || '').toLowerCase(),
    };
  }

  const refined = pickVisible(Array.from(target.querySelectorAll('.dc-content,.page-content,.content,.content-wrapper')));
  const finalTarget = refined || target;
  finalTarget.setAttribute('data-ui-scan-root-id', marker);
  return {
    found: true,
    anchorTag: (anchor.tagName || '').toLowerCase(),
    targetTag: (target.tagName || '').toLowerCase(),
    targetClass: target.className || '',
    finalTag: (finalTarget.tagName || '').toLowerCase(),
    finalClass: finalTarget.className || '',
    refined: refined ? '1' : '0',
  };
};
