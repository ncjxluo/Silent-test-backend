/*
 * 在浏览器页面上下文中执行 DOM 提取。
 *
 * 为什么这段逻辑必须是 JS：
 * - 需要直接访问 document / window / getComputedStyle / getBoundingClientRect
 * - 这些浏览器原生对象只能在 page.evaluate(...) 的页面上下文里使用
 *
 * 输入：
 * - rootSelector: Python 侧解析出的扫描根，限定只在主业务区域内抽取结构
 *
 * 输出：
 * - 适合后端落库的原始语义结构 JSON
 * - 当前仍偏“事实采集”，后续再做结构整理和动作语义增强
 */
(rootSelector) => {
  const containerSelector = [
    'main',
    'section',
    'form',
    'table',
    '[role="region"]',
    '[role="tabpanel"]',
    '[role="dialog"]',
    '[role="tablist"]',
    'aside',
    'nav',
    '.el-tabs',
    '.ant-tabs',
    '.el-table',
    '.ant-table',
    '.el-form',
    '.ant-form',
    '.el-card',
    '.ant-card',
    '.el-drawer',
    '.el-dialog',
    '.ant-modal',
    '.ant-drawer',
  ].join(',');
  const elementSelector = [
    'button',
    'a',
    'input',
    'textarea',
    'select',
    '[role="button"]',
    '[role="tab"]',
    '[data-testid]',
    'nz-select',
    'nz-tree-select',
    '.el-select',
    '.ant-select',
  ].join(',');
  const overlaySelector = 'dialog,[role="dialog"],.el-drawer,.el-dialog,.ant-drawer,.ant-modal';

  const visible = (el) => {
    const style = window.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    return style.display !== 'none'
      && style.visibility !== 'hidden'
      && rect.width > 0
      && rect.height > 0;
  };

  const normalizeText = (text) => (text || '').replace(/\s+/g, ' ').trim();
  const getText = (el) => normalizeText(el.innerText || el.textContent || '').slice(0, 120);
  const getTestId = (el) => el.getAttribute('data-testid') || '';
  const getName = (el, fallback = '') => normalizeText(
    el.getAttribute('aria-label')
    || el.getAttribute('placeholder')
    || el.getAttribute('title')
    || getTestId(el)
    || getText(el)
    || fallback
  ).slice(0, 120);
  const getTag = (el) => (el.tagName || '').toLowerCase();
  const getRole = (el) => el.getAttribute('role') || '';
  const nearestContainerParent = (el) => el.parentElement ? el.parentElement.closest(containerSelector) : null;

  const classifyContainer = (el) => {
    if (el.matches('[role="tablist"], .el-tabs, .ant-tabs')) return 'tab-group';
    if (el.matches('table, .el-table, .ant-table')) return 'table';
    if (el.matches('form, .el-form, .ant-form')) return 'form';
    if (el.matches('[role="dialog"], .el-dialog, .ant-modal, .el-drawer, .ant-drawer')) return 'overlay';
    if (el.matches('nav')) return 'nav';
    if (el.matches('aside')) return 'aside';
    if (el.matches('main')) return 'main';
    if (el.matches('section')) return 'section';
    if (el.matches('[role="tabpanel"]')) return 'tab-panel';
    return getRole(el) || getTag(el) || 'section';
  };

  const getContainerName = (el, index) => {
    const heading = el.querySelector('h1,h2,h3,h4,h5,legend,.ant-form-item-label,label,.el-form-item__label');
    const headingText = heading ? getText(heading) : '';
    const fallback = `${classifyContainer(el)}-${index + 1}`;
    return getName(el, headingText || fallback) || fallback;
  };

  const getElementType = (el) => {
    const role = getRole(el);
    const tag = getTag(el);
    if (role === 'tab') return 'tab';
    if (role === 'button') return 'button';
    if (['input', 'textarea'].includes(tag)) return 'input';
    if (tag === 'a') return 'link';
    return tag || role || 'element';
  };

  const getDirectContainers = (root) => {
    return Array.from(root.querySelectorAll(containerSelector))
      .filter((el) => visible(el))
      .filter((el) => {
        const nearest = nearestContainerParent(el);
        if (root === document.body) return nearest === null;
        return nearest === root;
      });
  };

  const getDirectElements = (root, childContainers) => {
    return Array.from(root.querySelectorAll(elementSelector))
      .filter((el) => visible(el))
      .filter((el) => !childContainers.some((container) => container.contains(el)))
      .filter((el) => {
        if (root === document.body) return nearestContainerParent(el) === null;
        return nearestContainerParent(el) === root;
      });
  };

  const dedupeByKey = (items, keyFn) => {
    const cache = new Set();
    return items.filter((item) => {
      const key = keyFn(item);
      if (!key || cache.has(key)) return false;
      cache.add(key);
      return true;
    });
  };

  const buildElement = (el, index, semanticPath) => {
    const text = getText(el);
    const testId = getTestId(el);
    const role = getRole(el);
    const tagName = getTag(el);
    const semanticName = getName(el, `${getElementType(el)}-${index + 1}`);
    return {
      node_type: 'element',
      element_id: testId || `element-${index}`,
      element_type: getElementType(el),
      semantic_name: semanticName,
      text,
      test_id: testId,
      role,
      tag_name: tagName,
      semantic_path: [...semanticPath, semanticName],
    };
  };

  const buildTabItems = (root, semanticPath) => {
    const rawTabs = Array.from(root.querySelectorAll('[role="tab"], .el-tabs__item, .ant-tabs-tab'))
      .filter((el) => visible(el));
    return dedupeByKey(
      rawTabs.map((el, index) => ({
        node_type: 'tab',
        tab_id: getTestId(el) || `tab-${index}`,
        tab_name: getName(el, `tab-${index + 1}`),
        is_active: el.getAttribute('aria-selected') === 'true'
          || el.classList.contains('is-active')
          || el.classList.contains('ant-tabs-tab-active'),
        semantic_path: [...semanticPath, getName(el, `tab-${index + 1}`)],
      })),
      (item) => `${item.tab_name}-${item.semantic_path.join('/')}`
    );
  };

  const buildTableMeta = (root) => {
    const columns = dedupeByKey(
      Array.from(root.querySelectorAll('th,[role="columnheader"],.ant-table-cell'))
        .filter((el) => visible(el))
        .map((el) => getText(el))
        .filter(Boolean),
      (item) => item
    );
    return columns.slice(0, 20);
  };

  const buildContainer = (el, index, semanticPath = [], depth = 0) => {
    const containerName = getContainerName(el, index);
    const nextPath = [...semanticPath, containerName];
    const childContainers = depth >= 4 ? [] : getDirectContainers(el).slice(0, 12);
    const directElements = getDirectElements(el, childContainers).slice(0, 30);
    const tabs = buildTabItems(el, nextPath).slice(0, 12);
    const tableColumns = buildTableMeta(el);

    return {
      node_type: 'container',
      container_id: getTestId(el) || `container-${depth}-${index}`,
      container_name: containerName,
      container_type: classifyContainer(el),
      tag_name: getTag(el),
      role: getRole(el),
      semantic_path: nextPath,
      tabs,
      table_columns: tableColumns,
      elements: directElements.map((item, itemIndex) => buildElement(item, itemIndex, nextPath)),
      children: childContainers.map((child, childIndex) => buildContainer(child, childIndex, nextPath, depth + 1)),
    };
  };

  const flattenContainers = (nodes, acc) => {
    nodes.forEach((node) => {
      acc.regions.push({
        region_id: node.container_id,
        region_name: node.container_name,
        region_type: node.container_type,
        semantic_path: node.semantic_path,
      });
      node.elements.forEach((element) => acc.elements.push(element));
      flattenContainers(node.children || [], acc);
    });
  };

  const scopedRoot = rootSelector ? document.querySelector(rootSelector) : null;
  const mainNode = document.querySelector('main');
  const root = scopedRoot && visible(scopedRoot)
    ? scopedRoot
    : (mainNode && visible(mainNode) ? mainNode : document.body);
  const topSections = getDirectContainers(root).slice(0, 16);
  const sections = topSections.length
    ? topSections.map((el, index) => buildContainer(el, index, []))
    : [buildContainer(root, 0, [], 0)];
  const overlays = Array.from(document.querySelectorAll(overlaySelector))
    .filter((el) => visible(el))
    .map((el, index) => ({
      node_type: 'overlay',
      overlay_id: getTestId(el) || `overlay-${index}`,
      overlay_name: getName(el, `overlay-${index + 1}`),
      overlay_type: getRole(el) || getTag(el),
      opened_by: '',
    }));
  const flat = { regions: [], elements: [] };
  flattenContainers(sections, flat);

  return {
    page: {
      page_title: document.title || '',
      page_name: '',
    },
    summary: {
      section_count: sections.length,
      region_count: flat.regions.length,
      element_count: flat.elements.length,
      overlay_count: overlays.length,
    },
    sections,
    regions: flat.regions,
    elements: flat.elements,
    overlays,
  };
};
