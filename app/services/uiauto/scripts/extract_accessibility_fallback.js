/*
 * 当 Playwright 当前版本/运行环境拿不到原生 accessibility snapshot 时，
 * 在浏览器上下文里退化抽取一棵可见 DOM 树，至少保留 role / name / children。
 *
 * 这不是标准无障碍树，只是用于：
 * - 调试当前扫描根是否正确
 * - 给后续自愈/LLM 分析提供弱语义上下文
 */
(rootSelector) => {
  const visible = (el) => {
    const style = window.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    return style.display !== 'none'
      && style.visibility !== 'hidden'
      && rect.width > 0
      && rect.height > 0;
  };

  const collect = (root) => {
    const children = Array.from(root.children || [])
      .filter((el) => visible(el))
      .slice(0, 50)
      .map((el) => collect(el))
      .filter(Boolean);

    const name = (
      root.getAttribute?.('aria-label')
      || root.getAttribute?.('placeholder')
      || root.getAttribute?.('title')
      || root.getAttribute?.('alt')
      || root.innerText
      || root.textContent
      || ''
    ).trim().replace(/\s+/g, ' ').slice(0, 120);

    return {
      role: root.getAttribute?.('role') || root.tagName?.toLowerCase() || '',
      name,
      testId: root.getAttribute?.('data-testid') || '',
      children,
    };
  };

  const root = rootSelector ? document.querySelector(rootSelector) : document.body;
  return collect(root || document.body);
};
