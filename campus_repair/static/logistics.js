'use strict';

function bindLogistics(section) {
 const page = $('#page-content');
 if (page.dataset.logisticsReady) return;
 page.dataset.logisticsReady = 'true';
 if (section === 'map') bindServiceMap(page);
 if (section === 'ask') bindLogisticsAsk(page);
 if (section === 'admin') bindLogisticsAdmin(page);
}

function bindServiceMap(page) {
 const locationSearch = $('#place-search', page);
 const locationGroup = $('#place-group', page);
 const controls = [...page.querySelectorAll('[data-place]')];
 const rows = [...page.querySelectorAll('.logistics-place')];
 const details = [...page.querySelectorAll('[data-place-detail]')];

 function select(identifier) {
  controls.forEach(control => control.setAttribute('aria-pressed', String(control.dataset.place === identifier)));
  details.forEach(detail => { detail.hidden = detail.dataset.placeDetail !== identifier; });
  if (identifier) history.replaceState(null, '', '#' + identifier);
 }

 function filter() {
  const search = locationSearch.value.trim().toLowerCase();
  const visible = new Set(rows.filter(row => row.dataset.search.toLowerCase().includes(search) &&
   (!locationGroup.value || row.dataset.group === locationGroup.value)).map(row => row.dataset.place));
  controls.forEach(control => { control.hidden = !visible.has(control.dataset.place); });
  details.forEach(detail => { if (!visible.has(detail.dataset.placeDetail)) detail.hidden = true; });
  $('#place-empty', page).hidden = visible.size !== 0;
 }

 locationSearch.addEventListener('input', filter);
 locationGroup.addEventListener('change', filter);
 controls.forEach(control => control.addEventListener('click', () => select(control.dataset.place)));
 const identifier = location.hash.slice(1);
 if (rows.some(row => row.dataset.place === identifier)) select(identifier);
}

function contentNode(tag, content, className) {
 const node = document.createElement(tag);
 node.textContent = content;
 if (className) node.className = className;
 return node;
}

function resultCard(name, details, href, linkLabel) {
 const card = contentNode('article', '', 'logistics-result');
 card.append(contentNode('strong', name));
 if (details) card.append(contentNode('p', details));
 const link = contentNode('a', linkLabel, 'text-link');
 link.href = href;
 card.append(link);
 return card;
}

function renderLogisticsResult(result) {
 const article = contentNode('article', '', 'logistics-answer');
 article.append(contentNode('span', result.mode === 'ai' ? '后勤助手' : '后勤服务台', 'logistics-label'));
 article.append(contentNode('p', result.message));
 result.notices.forEach(item => {
  const scope = item.building_name + ' · ' + item.starts_local.replace('T', ' ') + ' 至 ' + item.ends_local.replace('T', ' ');
  article.append(resultCard((item.demo ? '演示 · ' : '') + item.title,
   scope + '\n' + item.body, '/logistics/notices/' + item.id, '查看公告'));
 });
 result.places.forEach(item => article.append(resultCard(item.name, item.location + '\n' + item.service,
  '/logistics/map#' + item.id, '在地图上查看')));
 result.guides.forEach(item => article.append(resultCard((item.demo ? '演示 · ' : '') + item.title,
  item.excerpt, item.href, '查看出处 · ' + item.source)));
 const toolLabels = {list_active_notices:'公告查询',find_campus_place:'地点查询',unknown:'工具查询'};
 const outcomes = {success:'完成',denied:'不可用',error:'出错'};
 if (result.tools.length) article.append(contentNode('small', result.tools.map(item =>
  (toolLabels[item.name] || '工具查询') + ' · ' + outcomes[item.status]).join(' / '), 'muted'));
 if (result.repair) {
  const repair = contentNode('a', '带入内容去报修', 'text-link logistics-repair-link');
  repair.href = result.repair;
  article.append(repair);
 }
 return article;
}

function bindLogisticsAsk(page) {
 const form = $('#logistics-ask-form', page), input = form.elements.question;
 const log = $('#logistics-chat-log', page), status = $('#logistics-ask-error', page);
 const submit = $('button[type=submit]', form), reset = $('#ask-reset', page);
 let conversation = null;

 reset.addEventListener('click', () => {
  conversation = null;
  log.replaceChildren();
  status.textContent = '';
  form.reset();
  input.focus();
 });
 page.querySelectorAll('[data-prompt]').forEach(button => button.addEventListener('click', () => {
  input.value = button.dataset.prompt;
  input.focus();
 }));
 form.addEventListener('submit', async event => {
  event.preventDefault();
  const question = input.value.trim();
  const entry = contentNode('p', question, 'logistics-question-bubble');
  const waiting = contentNode('p', '正在查找资料…', 'muted');
  const data = conversation ? {question, conversation} : {question};
  log.append(entry, waiting);
  submit.disabled = true;
  reset.disabled = true;
  status.textContent = '';
  try {
   const result = await api('/logistics/ask', {method: 'POST', data});
   conversation = result.conversation;
   waiting.replaceWith(renderLogisticsResult(result));
   if (input.value.trim() === question) input.value = '';
  } catch (error) {
   entry.remove();
   waiting.remove();
   status.textContent = error.message;
  } finally {
   submit.disabled = false;
   reset.disabled = false;
  }
 });
}

function bindLogisticsAdmin(page) {
 const alert = $('#logistics-admin-error', page);
 const guideForm = $('#guide-editor', page);
 const file = $('#guide-file', page);
 page.querySelectorAll('time[data-epoch]').forEach(element => {
  element.textContent = date(Number(element.dataset.epoch) * 1000);
 });
 page.querySelectorAll('.logistics-editor').forEach(form => {
  form.addEventListener('reset', () => {
   $('[data-editor-status]', form).textContent = '';
   if (form === guideForm) $('#guide-approval', page).checked = false;
  });
  form.addEventListener('submit', async event => {
   event.preventDefault();
   const button = $('button[type=submit]', form);
   const status = $('[data-editor-status]', form);
   const data = Object.fromEntries(new FormData(form));
   const identifier = data.identifier;
   delete data.identifier;
   if (data.version) data.version = Number(data.version);
   else delete data.version;
   data.demo = Boolean(form.elements.demo?.checked);
   status.textContent = '';
   button.disabled = true;
   try {
    await api('/logistics/' + form.dataset.kind + (identifier ? '/' + identifier : ''), {method: 'POST', data});
    location.hash = form.dataset.kind === 'notices' ? 'manage-notices' : 'manage-guides';
    location.reload();
   } catch (error) { status.textContent = error.message; }
   finally { button.disabled = false; }
  });
 });

 page.querySelectorAll('[data-edit]').forEach(button => button.addEventListener('click', () => {
  const editor = document.getElementById(button.dataset.edit);
  editor.reset();
  const item = JSON.parse(button.dataset.values);
  editor.elements.identifier.value = item.id;
  editor.elements.version.value = item.version;
  for (const field of ['title','category','building','source','source_url','body']) {
   if (editor.elements[field]) editor.elements[field].value = item[field] || '';
  }
  if (editor.elements.starts) {
   editor.elements.starts.value = item.starts_local;
   editor.elements.ends.value = item.ends_local;
  }
  if (editor.elements.demo) editor.elements.demo.checked = Boolean(item.demo);
  editor.elements.title.focus();
  $('[data-editor-status]', editor).textContent = '正在编辑已保存的内容。';
 }));

 file.addEventListener('change', async () => {
  if (!file.files.length) return;
  const status = $('[data-editor-status]', guideForm);
  const data = new FormData();
  data.set('file', file.files[0]);
  try {
   status.textContent = '正在提取正文…';
   const result = await api('/logistics/guides/extract', {method: 'POST', data});
   guideForm.elements.body.value = result.body;
   $('#guide-approval', page).checked = false;
   status.textContent = '已提取正文，请核对后保存草稿。';
  } catch (error) { status.textContent = error.message; }
 });

 page.querySelectorAll('[data-publication], [data-tool-action]').forEach(button => {
  button.addEventListener('click', async () => {
   const {publication, kind, id, version, toolAction} = button.dataset;
   const approved = $('#guide-approval', page).checked;
   alert.textContent = '';
   if (kind === 'guides' && publication === 'publish' && !approved) {
    alert.textContent = '请先预览并勾选发布确认。';
    $('#guide-approval', page).focus();
    return;
   }
   const data = toolAction ? {} : {version: Number(version), approved};
   const path = toolAction ? 'tools/' + toolAction : [kind, id, publication].join('/');
   button.disabled = true;
   try {
    await api('/logistics/' + path, {method: 'POST', data});
    location.hash = toolAction ? 'manage-tools' : kind === 'guides' ? 'manage-guides' : 'manage-notices';
    location.reload();
   } catch (error) {
    alert.textContent = error.message;
    alert.scrollIntoView({block: 'nearest'});
   } finally { button.disabled = false; }
  });
 });
}
