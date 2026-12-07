'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const icon = name => `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`;
const states = {waiting:'待分配',assigned:'待接单',working:'处理中',confirm:'待确认',completed:'已完成',cancelled:'已取消'};
const categories = ['水电','网络','家具','空调','其他'];
const priorities = {normal:'普通',high:'优先',urgent:'紧急'};
const roles = {student:'学生',admin:'后勤管理员',worker:'维修人员'};
const actionNames = {create:'提交报修',assign:'分配维修人员',accept:'维修接单',finish:'提交维修结果',confirm:'确认完成',reopen:'反馈未解决',cancel:'取消报修',note:'补充记录',classify:'调整工单信息',attachment:'添加现场图片'};
let csrf = '', user = null, currentTicket = null, listPage = 1, listFilter = {}, pendingAction = '';
const freshKey = () => crypto.randomUUID();
const date = value => value ? new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(value)) : '—';
function toast(message) { const element = $('#toast'); element.textContent = message; element.classList.add('visible'); setTimeout(() => element.classList.remove('visible'),4000); }
async function api(path, options = {}) {
  const {data, key, ...rest} = options;
  const headers = {'X-CSRF-Token':csrf, ...(options.headers || {})};
  let body;
  if (data instanceof FormData) body = data;
  else if (data !== undefined) { headers['Content-Type']='application/json'; body=JSON.stringify(data); }
  if (key) headers['Idempotency-Key']=key;
  let response;
  try { response = await fetch('/api/v1'+path, {...rest,headers,body,credentials:'same-origin',cache:'no-store'}); }
  catch (_) { throw new Error('网络连接失败，请检查后重试，已填写内容会保留。'); }
  let payload;
  try { payload = await response.json(); } catch (_) { throw new Error('服务暂时不可用，请稍后重试。'); }
  if (!response.ok) { if (response.status===401 && user) location.href='/login'; throw new Error(payload.error?.message || '请求失败，请重试'); }
  return payload.data;
}
function options(values, selected='') { return Object.entries(Array.isArray(values)?Object.fromEntries(values.map(x=>[x,x])):values).map(([key,label])=>`<option value="${esc(key)}" ${key===selected?'selected':''}>${esc(label)}</option>`).join(''); }
function badge(status) { return `<span class="badge ${esc(status)}">${esc(states[status])}</span>`; }
function errorPanel(error) { return `<section class="panel empty-state">${icon('help')}<strong>暂时无法加载</strong><p>${esc(error.message)}</p><button class="button secondary" data-action="retry">重新加载</button></section>`; }
function heading(title, subtitle = '') {
 $('#page-heading').textContent = title;
 $('#breadcrumb').textContent = title;
 const subtitleElement = $('#page-subtitle');
 subtitleElement.textContent = subtitle;
 subtitleElement.hidden = !subtitle;
}

const roleWorkspaces = {
 student: {
  heading: '我的工作台', headline: '报修与进度查询',
  description: '宿舍、教学楼或公共区域的设施出了问题？在这里提交报修并查看处理进度。',
  action: ['发起报修', '/tickets/new'],
  stats: [['我的报修', '', 'ticket'], ['处理中', 'working', 'tool'], ['待我确认', 'confirm', 'clock'], ['已完成', 'completed', 'check']],
 },
 admin: {
  heading: '后勤工作台', headline: '工单调度与跟进',
  description: '查看待分配工单、安排维修人员，并跟进处理结果。',
  action: ['查看待分配工单', '/tickets?status=waiting'],
  stats: [['全部工单', '', 'ticket'], ['待分配', 'waiting', 'clock'], ['处理中', 'working', 'tool'], ['已完成', 'completed', 'check']],
 },
 worker: {
  heading: '维修工作台', headline: '接单与维修记录',
  description: '查看获派的任务，记录现场检查和处理结果。',
  action: ['查看待接单任务', '/tickets?status=assigned'],
  stats: [['获派任务', '', 'ticket'], ['待接单', 'assigned', 'clock'], ['处理中', 'working', 'tool'], ['待学生确认', 'confirm', 'check']],
 },
};

function statsCards(stats) {
 return `<div class="stats-grid">${roleWorkspaces[user.role].stats.map(([label, state, symbol]) => {
  const path = state ? `/tickets?status=${state}` : '/tickets';
  const count = state ? stats.by_status[state] : stats.total;
  return `<a class="stat-card" href="${path}">
   <span class="stat-label">${label}</span><span class="stat-icon">${icon(symbol)}</span>
   <span class="stat-number">${count}</span>
  </a>`;
 }).join('')}</div>`;
}

function ticketNumber(id) {
 return `#BX${String(id).padStart(5, '0')}`;
}

function table(items) {
 if (!items.length) return `<div class="empty-state">${icon('ticket')}<strong>暂无工单</strong><p>${user.role === 'student' ? '可以调整筛选，或发起新的报修。' : '可以调整筛选条件后再查看。'}</p></div>`;
 return `<div class="table-wrap"><table class="ticket-table" aria-label="工单列表">
  <thead><tr><th scope="col">报修事项</th><th scope="col">状态</th><th scope="col">分类</th><th scope="col">优先级</th><th scope="col">提交时间</th><th scope="col"><span class="sr-only">详情</span></th></tr></thead>
  <tbody>${items.map(ticket => `<tr>
   <td class="ticket-main">
    <span class="ticket-number">${ticketNumber(ticket.id)}</span>
    <a class="ticket-title" href="/tickets/${ticket.id}">${esc(ticket.title)}</a>
    <span class="ticket-subtitle">${icon('pin')}${esc(ticket.location)}</span>
   </td>
   <td class="ticket-state">${badge(ticket.status)}</td>
   <td class="ticket-category" data-label="分类">${esc(ticket.category)}</td>
   <td class="ticket-priority" data-label="优先级"><span class="priority ${esc(ticket.priority)}">${esc(priorities[ticket.priority])}</span></td>
   <td class="ticket-time" data-label="提交">${date(ticket.created_at)}</td>
   <td class="ticket-link"><a class="icon-button" href="/tickets/${ticket.id}" aria-label="查看工单 ${ticketNumber(ticket.id)}">${icon('arrow')}</a></td>
  </tr>`).join('')}</tbody>
 </table></div>`;
}

function toolbar() { return `<form id="filter-form" class="toolbar"><div class="search-field">${icon('search')}<input name="q" placeholder="搜索工单标题、地点或编号" maxlength="100" value="${esc(listFilter.q || '')}" aria-label="搜索工单"></div><select name="status" aria-label="工单状态"><option value="">全部状态</option>${options(states,listFilter.status)}</select><select name="category" aria-label="故障分类"><option value="">全部分类</option>${options(categories,listFilter.category)}</select><button class="button small secondary" type="submit">筛选</button><button class="link-button" type="button" data-action="clear-filter">重置</button></form>`; }
function pagination(result) { const pages=Math.max(1,Math.ceil(result.total/result.page_size)); return `<div class="table-footer"><span>共 ${result.total} 条记录 · 每页 ${result.page_size} 条</span><div class="pagination"><button data-action="previous" ${listPage<=1?'disabled':''} aria-label="上一页">‹</button><button class="current">${listPage} / ${pages}</button><button data-action="next" ${listPage>=pages?'disabled':''} aria-label="下一页">›</button></div></div>`; }
async function dashboard() {
 const config = roleWorkspaces[user.role];
 heading(config.heading);
 const [stats, result] = await Promise.all([api('/stats'), api('/tickets?page_size=5')]);
 $('#nav-count').textContent = stats.total;
 $('#page-content').innerHTML = `
  <section class="welcome-banner" aria-labelledby="welcome-heading">
   <div class="welcome-copy">
    <h2 id="welcome-heading">${config.headline}</h2><p>${config.description}</p>
    <a class="button" href="${config.action[1]}">${config.action[0]} ${icon('arrow')}</a>
   </div>
   <figure class="welcome-photo">
    <img src="/static/pku-weiming-autumn.webp" alt="未名湖湖心岛秋景与湖面倒影" width="1560" height="1170" fetchpriority="high">
    <figcaption>燕园 · 未名湖秋景</figcaption>
   </figure>
  </section>
  ${statsCards(stats)}
  <section class="panel">
   <div class="panel-heading">
    <h2>${user.role === 'worker' ? '最近维修任务' : '最近报修'}</h2>
    <a class="text-link" href="/tickets">查看全部 ${icon('arrow')}</a>
   </div>
   ${table(result.items)}
  </section>`;
}

function updateTicketFilters(filters) {
 listFilter = filters;
 listPage = 1;
 const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value));
 const search = query.toString();
 history.replaceState(null, '', '/tickets' + (search ? '?' + search : ''));
 void loadPage();
}

async function tickets() {
 heading(user.role === 'admin' ? '全部工单' : user.role === 'worker' ? '维修任务' : '我的报修');
 const params = new URLSearchParams({...listFilter, page:listPage, page_size:10});
 const result = await api('/tickets?' + params);
 $('#page-content').innerHTML = `<section class="panel">
  <div class="panel-heading"><h2>工单列表</h2><span class="muted">${result.total} 条工单</span></div>
  ${toolbar()}${table(result.items)}${pagination(result)}
 </section>`;
 $('#filter-form').addEventListener('submit', event => {
  event.preventDefault();
  updateTicketFilters(Object.fromEntries(new FormData(event.target)));
 });
}

function createPage() {
 heading('发起报修', '写明具体地点和发生的情况，便于维修人员到场处理。');
 if (user.role !== 'student') {
  $('#page-content').innerHTML = '<div class="panel empty-state">仅学生账户可发起报修，请切换至学生账户。</div>';
  return;
 }
 $('#page-content').innerHTML = `<form id="ticket-form" class="create-layout">
  <section class="form-section form-basics" aria-labelledby="report-basics">
   <h2 id="report-basics">基本信息</h2>
   <div class="form-grid">
    <label class="span-two">报修标题<input name="title" minlength="3" maxlength="100" placeholder="例如：宿舍洗手池漏水" required></label>
    <label class="span-two">具体地点<input name="location" minlength="3" maxlength="160" placeholder="楼栋、楼层和房间号" required></label>
    <label>故障分类<select name="category">${options(categories)}</select></label>
    <label>优先级<select name="priority">${options(priorities)}</select></label>
   </div>
  </section>
  <section class="form-section form-description">
   <h2>故障描述</h2>
   <label><span class="sr-only">故障描述</span>
    <textarea name="description" minlength="10" maxlength="3000" rows="6" placeholder="请描述故障现象、发现时间及影响范围。" required></textarea>
   </label>
   <p class="field-hint">10–3000 字。采用整理建议后，工单仍保留原始描述。</p>
  </section>
  <aside class="assist-panel create-assist" aria-labelledby="assist-heading">
   <div class="assist-heading">${icon('spark')}<h2 id="assist-heading">AI 报修助手</h2></div>
   <p>整理描述、建议分类，并提供补充线索和适用的报修科普。</p>
   <div class="assist-actions">
    <button type="button" class="button small" id="ai-suggest">AI 整理</button>
    <button type="button" class="button small secondary" id="rule-suggest">基础提示</button>
   </div>
   <p class="assist-label">AI 整理会将故障描述发给课程网关。具体地址请填在地点栏，描述中请勿填写姓名、学号或联系方式。</p>
   <p id="assist-status" role="status" hidden></p>
   <div id="assist-result" class="assist-result" hidden></div>
   <section id="repair-advice" class="repair-advice" aria-live="polite" hidden></section>
  </aside>
  <section class="form-section form-attachments">
   <h2>现场图片 <small>选填</small></h2>
   <label class="upload-area">${icon('upload')}选择现场图片
    <input name="file" type="file" accept="image/png,image/jpeg,image/webp">
    <small>PNG、JPEG、WebP，每张不超过 5 MB</small>
   </label>
   <p id="create-error" class="error-text" role="alert"></p>
  </section>
  <div class="form-actions"><a href="/tickets" class="button secondary">暂不提交</a><button class="button" type="submit">提交报修 ${icon('arrow')}</button></div>
 </form>`;
 const form = $('#ticket-form');
 const consultation = new URLSearchParams(location.search).get('consult');
 if (/^[a-f0-9]{32}$/.test(consultation || '')) {
   api('/logistics/prefill/' + consultation).then(draft => {
     if (form.elements.description.value || form.elements.title.value || form.elements.location.value) return;
     for (const name of ['title','location','category','description']) form.elements[name].value = draft[name];
     toast('已带入咨询内容，请核对后提交');
   }).catch(() => toast('这次咨询已失效，可以手动填写报修'));
 }
 let originalDescription;
 bindRepairAssist(form, source => { originalDescription ??= source; });
 form.addEventListener('submit', async event=>{
   event.preventDefault();const button=$('button[type=submit]',form),data=Object.fromEntries(new FormData(form)),file=data.file;delete data.file;
   if (file?.size>5*1024*1024) { $('#create-error').textContent='图片不得超过5MB';return; }
   data.original_description=originalDescription ?? data.description;button.disabled=true;button.textContent='正在提交…';form.dataset.key ||= freshKey();
   try { const result=await api('/tickets',{method:'POST',data,key:form.dataset.key});
     if(file?.size) { const files=new FormData();files.set('file',file);try{await api(`/tickets/${result.id}/attachments`,{method:'POST',data:files,key:freshKey()});}catch(error){toast('工单已创建，图片上传失败，请在详情中补充');await new Promise(resolve=>setTimeout(resolve,1500));} }
     location.href='/tickets/'+result.id;
   } catch(error) { $('#create-error').textContent=error.message;button.disabled=false;button.textContent='提交报修'; }
 });
}
function ruleSuggestion(description) {
 const hints = [];
 if (description.trim().length < 10) hints.push('请补充具体故障现象，至少 10 个字。');
 if (!/今天|昨天|上午|下午|晚上|时间|\d+[点日月天时]/.test(description)) {
  hints.push('建议补充发现时间或持续时长。');
 }
 const rules = [[/水|电灯|插座|照明|漏|排水/,'水电'], [/网|信号|连接/,'网络'],
                [/桌|椅|门|床|柜/,'家具'], [/空调|制冷|制热/,'空调']];
 const category = rules.find(([words]) => words.test(description))?.[1] ?? '其他';
 return {category, hints};
}

function matchingRepairAdvice(catalog, description) {
 const alternatives = terms => '(?:' + [...new Set(terms)]
  .sort((left, right) => right.length - left.length)
  .map(term => term.replace(/[.*+?^\u0024{}()|[\]\\]/g, '\\$&')).join('|') + ')';
 const terms = alternatives(catalog.cards.flatMap(card => card.groups.flat()));
 const negatives = new RegExp(alternatives(catalog.negative_prefixes) + terms
  + '(?:' + alternatives(catalog.negative_joiners) + terms + ')*', 'g');
 const source = description.normalize('NFKC').replace(/\s+/g, '').toLowerCase().replace(negatives, '。');
 return catalog.cards.filter(card => !card.exclude.some(term => source.includes(term))
  && card.groups.every(group => group.some(term => source.includes(term))));
}

function bindRepairAssist(form, preserveOriginal) {
 const aiButton = $('#ai-suggest');
 const ruleButton = $('#rule-suggest');
 const status = $('#assist-status');
 const result = $('#assist-result');
 const advice = $('#repair-advice');
 const description = form.elements.description;
 const adviceCatalog = fetch('/static/repair-advice.json', {cache:'no-cache'})
  .then(response => response.ok ? response.json() : null)
  .catch(() => null);
 let adviceRequest = 0;

 async function showAdvice(source, suggested, urgentOnly = false) {
  const request = ++adviceRequest;
  const catalog = await adviceCatalog;
  if (!catalog || request !== adviceRequest || description.value !== source) return;
  const matches = matchingRepairAdvice(catalog, source);
  const urgent = matches.find(card => card.urgent);
  const card = urgent || (!urgentOnly && (matches.find(card => card.id === suggested) || matches[0]));
  advice.hidden = !card;
  if (!card) return;
  advice.dataset.urgent = String(card.urgent);
  if (card.urgent) status.before(advice);
  else result.after(advice);
  advice.innerHTML = `<h4>${card.urgent ? '优先安全提示' : '报修科普与注意事项'}</h4>
   <h5>${esc(card.title)}</h5>
   <p>${esc(card.explanation)}</p>
   <ul>${card.precautions.map(item => `<li>${esc(item)}</li>`).join('')}</ul>
   <p><strong>报修时可补充</strong> ${esc(card.report_tip)}</p>
   ${card.source?.url.startsWith('https://') ? `<a class="text-link" href="${esc(card.source.url)}" target="_blank" rel="noopener noreferrer">${esc(card.source.label)}</a>` : ''}`;
 }

 description.addEventListener('input', () => {
  adviceRequest++;
  advice.hidden = true;
 });

 function showStatus(message) {
  status.textContent = message;
  status.hidden = !message;
 }

 function render(suggestion, source, fromModel) {
  const missingLocation = form.elements.location.value.trim().length < 3;
  const hints = missingLocation ? ['请补充楼栋、楼层和房间号。', ...suggestion.hints] : suggestion.hints;
  const category = suggestion.category;
  let currentDescription = source;
  result.innerHTML = `<small>${fromModel ? 'AI 建议 · 采用前请核对' : '基础提示 · 未调用 AI'}</small>
   ${fromModel ? '<h4>描述草稿</h4><p id="suggested-draft" class="assist-draft"></p><button type="button" class="button small secondary" id="use-draft">采用草稿</button>' : ''}
   <h4>建议分类 · ${esc(category)}</h4>
   <button type="button" class="button small secondary" id="use-category">采用分类</button>
   <h4>可补充的信息</h4>
   ${hints.length ? `<ul>${hints.map(hint => `<li>${esc(hint)}</li>`).join('')}</ul>` : '<p>现有信息已足够，请核对后提交。</p>'}`;
  result.hidden = false;

  function canApply() {
   if ($('button[type=submit]', form).disabled) return false;
   if (description.value === currentDescription) return true;
   result.hidden = true;
   showStatus('描述已修改，请重新生成建议。');
   return false;
  }

  if (fromModel) {
   $('#suggested-draft', result).textContent = suggestion.draft;
   const useDraft = $('#use-draft', result);
   useDraft.addEventListener('click', () => {
    if (!canApply()) return;
    preserveOriginal(source);
    description.value = currentDescription = suggestion.draft;
    useDraft.disabled = true;
    useDraft.textContent = '已采用草稿';
    description.focus();
   });
  }
  const useCategory = $('#use-category', result);
  useCategory.addEventListener('click', () => {
   if (!canApply()) return;
   form.elements.category.value = category;
   useCategory.textContent = '已采用分类';
  });
 }

 ruleButton.addEventListener('click', () => {
  showStatus('');
  const source = description.value;
  render(ruleSuggestion(source), source, false);
  void showAdvice(source);
 });

 aiButton.addEventListener('click', async () => {
  const source = description.value;
  if (source.trim().length < 10) {
   showStatus('请先填写至少 10 字的故障描述。');
   render(ruleSuggestion(source), source, false);
   void showAdvice(source);
   description.focus();
   return;
  }

  aiButton.disabled = ruleButton.disabled = true;
  aiButton.textContent = '正在整理…';
  result.hidden = true;
  showStatus('正在生成建议，表单仍可编辑。');
  try {
   await showAdvice(source, null, true);
   if (description.value !== source) {
    showStatus('描述已修改，请重新生成建议。');
    return;
   }
   const suggestion = await api('/tickets/assist', {method:'POST', data:{description:source}});
   if (description.value !== source) {
    showStatus('描述已修改，请重新生成建议。');
    return;
   }
   showStatus('建议已生成，请核对后选择采用。');
   render(suggestion, source, true);
   void showAdvice(source, suggestion.advice_topic);
  } catch (error) {
   showStatus(error.message.replace(/。$/, '') + '。以下为本地基础提示。');
   render(ruleSuggestion(description.value), description.value, false);
   void showAdvice(description.value);
  } finally {
   aiButton.disabled = ruleButton.disabled = false;
   aiButton.textContent = 'AI 整理';
  }
 });
}

function allowedActions(ticket) {
 if(['completed','cancelled'].includes(ticket.status)) return [];
 let buttons=[];
 if(user.role==='admin') {if(ticket.status==='waiting')buttons.push(['assign','分配维修人员']);buttons.push(['classify','调整分类 / 优先级']);}
 if(user.role==='worker') {if(ticket.status==='assigned')buttons.push(['accept','接单并开始处理']);if(ticket.status==='working')buttons.push(['finish','提交维修结果']);}
 if(user.role==='student') {if(['waiting','assigned'].includes(ticket.status))buttons.push(['cancel','取消报修']);if(ticket.status==='confirm')buttons.push(['confirm','确认维修完成'],['reopen','问题未解决']);}
 buttons.push(['note',user.role==='student'?'补充报修信息':'添加处理记录']);return buttons;
}
async function detailPage(id) {
 const ticket = await api('/tickets/' + id);
 currentTicket = ticket;
 heading('工单详情');
 const attachmentsOpen = !['completed', 'cancelled'].includes(ticket.status);
 const metadata = [
  ['报修地点', ticket.location], ['故障分类', ticket.category], ['优先级', priorities[ticket.priority]],
  ['报修人', ticket.owner_name], ['维修人员', ticket.assignee_name || '待分配'], ['提交时间', date(ticket.created_at)],
 ];
 $('#page-content').innerHTML = `<div class="detail-layout">
  <div class="detail-body">
   <section class="panel ticket-overview">
    <div class="panel-heading"><span class="ticket-number">${ticketNumber(id)}</span>${badge(ticket.status)}</div>
    <div class="panel-body">
     <h2 class="ticket-heading">${esc(ticket.title)}</h2>
     <p class="detail-text source-anchor" id="repair-report" tabindex="-1">${esc(ticket.description)}</p>
     ${ticket.description !== ticket.original_description ? `<details class="original-report"><summary>查看原始描述</summary><p class="detail-text">${esc(ticket.original_description)}</p></details>` : ''}
     <dl class="detail-meta">${metadata.map(([label, value]) => `<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
     <a class="text-link detail-jump" href="#ticket-actions">查看工单操作 ${icon('arrow')}</a>
    </div>
   </section>
   ${user.role === 'worker' ? timelineSummaryPanel() : ''}
   <section class="panel">
    <div class="panel-heading"><h2>现场图片</h2><span class="muted">${ticket.attachments.length} / 10</span></div>
    <div class="panel-body">
     ${ticket.attachments.length ? `<div class="attachment-grid">${ticket.attachments.map((file, index) => `<a href="/api/v1/attachments/${file.id}" target="_blank" rel="noopener"><img src="/api/v1/attachments/${file.id}" alt="现场图片 ${index + 1}" loading="lazy"></a>`).join('')}</div>` : '<p class="muted">暂未添加现场图片。</p>'}
     ${attachmentsOpen ? `<label class="upload-area">${icon('upload')}补充现场图片<input id="attachment-file" type="file" accept="image/png,image/jpeg,image/webp"><small>每张不超过 5 MB，仅工单授权人员可访问。</small></label>` : ''}
     <p id="upload-error" class="error-text" role="alert"></p>
    </div>
   </section>
   ${ticket.review ? `<section class="panel">
    <div class="panel-heading"><h2>维修评价</h2></div><div class="panel-body">
     <div class="review-stars" aria-label="评分 ${ticket.review.rating} / 5">${'★'.repeat(ticket.review.rating)}${'☆'.repeat(5 - ticket.review.rating)}</div>
     ${ticket.review.comment ? `<p class="detail-text">${esc(ticket.review.comment)}</p>` : ''}
    </div>
   </section>` : ''}
   <section class="panel">
    <div class="panel-heading"><h2>处理时间线</h2><span class="muted">${ticket.events.length} 条记录</span></div>
    <div class="panel-body timeline">${[...ticket.events].reverse().map(event => `<div class="timeline-item source-anchor" id="timeline-event-${Number(event.id)}" tabindex="-1">
     <h3>${esc(actionNames[event.action] || event.action)} <span class="muted">· ${esc(event.actor_name)}</span></h3>
     <p>${esc(event.note)}</p><small>${date(event.created_at)} ${event.before_status !== event.after_status ? ' · ' + esc(states[event.after_status]) : ''}</small>
    </div>`).join('')}</div>
   </section>
  </div>
  <aside class="detail-side">
   <section class="panel source-anchor" id="ticket-actions" tabindex="-1">
    <div class="panel-heading"><h2>工单操作</h2></div>
    <div class="panel-body detail-actions">
     ${allowedActions(ticket).map(([action, label]) => `<button type="button" class="button ${['cancel','reopen','note','classify'].includes(action) ? 'secondary' : ''}" data-action="ticket-action" data-operation="${action}">${label}</button>`).join('')}
     ${ticket.status === 'completed' && user.role === 'student' && !ticket.review ? '<button type="button" class="button" data-action="ticket-action" data-operation="review">评价本次维修</button>' : ''}
     ${!attachmentsOpen ? '<p class="muted">这张工单已结束，可查看完整处理记录。</p>' : ''}
     <a class="text-link" href="/tickets">返回工单列表</a>
    </div>
   </section>
   ${user.role === 'admin' ? duplicatePanel(ticket) : ''}
  </aside>
 </div>`;
 const timelineButton = $('#timeline-summary');
 if (timelineButton) timelineButton.addEventListener('click', () => summarizeTimeline(timelineButton, ticket));
 const duplicateButton = $('#duplicate-check');
 if (duplicateButton) duplicateButton.addEventListener('click', () => checkDuplicates(duplicateButton, ticket.id));
 $('#attachment-file')?.addEventListener('change',async event=>{const file=event.target.files[0];if(!file)return;const data=new FormData();data.set('file',file);event.target.disabled=true;try{await api(`/tickets/${id}/attachments`,{method:'POST',data,key:freshKey()});toast('图片已添加');await detailPage(id);}catch(error){$('#upload-error').textContent=error.message;event.target.disabled=false;}});
}
function timelineSummaryPanel() {
 return `<section class="assist-panel timeline-summary-panel" aria-labelledby="timeline-summary-heading">
  ${icon('spark')}
  <h3 id="timeline-summary-heading">处理时间线摘要</h3>
  <p>从原记录中查看报修现象、本轮处理要点和当前进度。</p>
  <button type="button" class="button small" id="timeline-summary">整理处理时间线</button>
  <p id="timeline-summary-status" role="status" hidden></p>
  <div id="timeline-summary-result" class="assist-result" hidden></div>
 </section>`;
}

function timelineSourceLink(entry) {
 return `<a class="text-link" href="#timeline-event-${Number(entry.event_id)}">查看${esc(actionNames[entry.kind])}原记录 <span>${esc(date(entry.created_at))}</span></a>`;
}

function timelineEvidence(entry) {
 return `<p class="evidence-quote">${esc(entry.text)}</p>${timelineSourceLink(entry)}`;
}

async function summarizeTimeline(button, ticket) {
 const status = $('#timeline-summary-status');
 const result = $('#timeline-summary-result');
 button.disabled = true;
 button.textContent = '正在整理…';
 status.hidden = false;
 status.textContent = '正在整理工单记录。';
 result.hidden = true;
 try {
  const summary = await api(`/tickets/${ticket.id}/timeline-summary`, {method:'POST', data:{}});
  if (summary.version !== ticket.version) {
   status.textContent = '工单有新记录，请刷新详情后重新查看摘要。';
   return;
  }
  const progressSource = summary.progress.source;
  const alreadyQuoted = progressSource && summary.highlights.some(entry => entry.event_id === progressSource.event_id);
  status.textContent = summary.notice || (summary.mode === 'ai' ? '已提炼要点，可跳到原记录核对。' : '已整理本地记录。');
  result.innerHTML = `<small>${summary.mode === 'ai' ? 'AI 选取 · 原文摘录' : '本地时间线 · 原文摘录'}</small>
   <h4>报修现象</h4><p class="evidence-quote">${esc(summary.report)}</p>
   <a class="text-link" href="#repair-report">查看报修描述</a>
   <h4>本轮处理要点</h4>
   ${summary.highlights.length ? `<ul class="timeline-evidence">${summary.highlights.map(entry => `<li>${timelineEvidence(entry)}</li>`).join('')}</ul>` : '<p>本轮暂未添加维修处理记录。</p>'}
   <h4>当前进度与待确认</h4><p>${esc(summary.progress.label)}</p>
   ${progressSource ? (alreadyQuoted ? timelineSourceLink(progressSource) : timelineEvidence(progressSource)) : ''}`;
  result.hidden = false;
 } catch (error) {
  status.textContent = error.message;
 } finally {
  button.disabled = false;
  button.textContent = '整理处理时间线';
 }
}

function duplicatePanel(ticket) {
 if (['completed', 'cancelled'].includes(ticket.status)) return '';
 return `<section class="assist-panel duplicate-panel" aria-labelledby="duplicate-heading">
  ${icon('spark')}
  <h3 id="duplicate-heading">疑似重复工单</h3>
  <p>核对同楼栋、同分类且提交时间相差不超过 48 小时的在办工单。</p>
  <button type="button" class="button small" id="duplicate-check">检查疑似重复</button>
  <p id="duplicate-status" role="status" hidden></p>
  <div id="duplicate-result" class="assist-result" hidden></div>
 </section>`;
}

async function checkDuplicates(button, ticketId) {
 const status = $('#duplicate-status');
 const result = $('#duplicate-result');
 button.disabled = true;
 button.textContent = '正在检查…';
 status.hidden = false;
 status.textContent = '正在比对在办工单。';
 result.hidden = true;

 try {
  const data = await api(`/tickets/${ticketId}/duplicate-check`, {method:'POST', data:{}});
  const mode = data.mode === 'ai' ? 'AI 建议' : '本地待核对候选';
  status.textContent = data.notice || `找到 ${data.items.length} 条建议核对的工单。`;
  if (!data.items.length) return;
  result.innerHTML = `<small>${mode} · 请打开原工单核对</small>
   ${data.signals.length ? `<p>当前工单线索 · ${esc(data.signals.join('、'))}</p>` : ''}
   <ul class="duplicate-list">${data.items.map(item => `<li>
    <a class="text-link" href="/tickets/${Number(item.id)}">#BX${esc(String(item.id).padStart(5,'0'))} · ${esc(item.title)}</a>
    <span>${esc(states[item.status])} · ${esc(date(item.created_at))}</span>
    <span>${esc(item.location)}</span>
    <span>${esc(item.reason)}${item.signals.length ? ` · ${esc(item.signals.join('、'))}` : ''}</span>
   </li>`).join('')}</ul>`;
  result.hidden = false;
 } catch (error) {
  status.textContent = error.message;
 } finally {
  button.disabled = false;
  button.textContent = '检查疑似重复';
 }
}

async function openAction(name) {
 pendingAction=name;const dialog=$('#action-dialog'),fields=$('#dialog-fields');$('#dialog-error').textContent='';$('#action-form').dataset.key=freshKey();$('#dialog-title').textContent=name==='review'?'评价本次维修':actionNames[name];
 if(name==='assign') { const workers=await api('/workers');fields.innerHTML=workers.length?`<label>维修人员<select name="assignee_id">${workers.map(worker=>`<option value="${worker.id}">${esc(worker.name)}</option>`).join('')}</select></label>`:'<p class="muted">还没有维修人员，请先凭邀请码注册维修账户。</p>'; }
 else if(name==='classify') fields.innerHTML=`<label>分类<select name="category">${options(categories,currentTicket.category)}</select></label><label>优先级<select name="priority">${options(priorities,currentTicket.priority)}</select></label>`;
 else if(name==='review')fields.innerHTML=`<label>满意度<select name="rating"><option value="5">5分 · 非常满意</option><option value="4">4分 · 满意</option><option value="3">3分 · 一般</option><option value="2">2分 · 不太满意</option><option value="1">1分 · 不满意</option></select></label><label>评价（选填）<textarea name="comment" maxlength="1000" placeholder="分享本次维修体验"></textarea></label>`;
 else fields.innerHTML=`<p class="muted">${name==='cancel'?'取消后工单将结束。':name==='confirm'?'确认现场问题已解决，工单将标记为已完成。':name==='accept'?'接单后进入处理中，请及时记录进展。':'请填写实际情况，内容将保存在工单时间线。'}</p><label>说明${['finish','reopen','note'].includes(name)?'（必填）':'（选填）'}<textarea name="note" maxlength="3000" ${['finish','reopen','note'].includes(name)?'required minlength="2"':''} placeholder="请输入说明"></textarea></label>`;
 dialog.showModal();
}
async function statisticsPage() {
 heading('数据概览', '统计范围与当前账户可见的工单一致。');
 const stats=await api('/stats');
 $('#page-content').innerHTML=`${statsCards(stats)}<div class="bottom-grid"><section class="panel"><div class="panel-heading"><h2>工单状态分布</h2><span class="muted">共 ${stats.total} 份</span></div><div class="panel-body">${Object.entries(states).map(([key,label])=>`<div class="chart-row"><span>${label}</span><meter class="chart-meter" min="0" max="${Math.max(stats.total,1)}" value="${stats.by_status[key]}">${stats.by_status[key]}</meter><strong>${stats.by_status[key]}</strong></div>`).join('')}</div></section><section class="panel"><div class="panel-heading"><h2>故障分类</h2></div><div class="panel-body">${stats.categories.length?stats.categories.map(row=>`<div class="chart-row"><span>${esc(row.category)}</span><meter class="chart-meter" min="0" max="${stats.total}" value="${row.count}">${row.count}</meter><strong>${row.count}</strong></div>`).join(''):'<p class="muted">暂无数据</p>'}<div class="chart-summary">${stats.average_rating??'—'}<small> / 5</small></div><p class="muted">已评价工单平均满意度</p></div></section></div>`;
}
function profilePage() { heading('个人信息');$('#page-content').innerHTML=`<section class="panel profile-card"><div class="profile-header"><span class="avatar">${esc(user.name[0])}</span><div><h2>${esc(user.name)}</h2><span class="muted">${roles[user.role]} · 已登录</span></div></div><div class="panel-body"><dl class="detail-meta">${[['用户名',user.username],['账户类型',roles[user.role]],['会话有效期','登录后8小时'],['可见范围',user.role==='student'?'仅本人报修':user.role==='worker'?'仅获派维修任务':'全部工单']].map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl></div></section>`; }
function helpPage() {
 heading('使用帮助');
 const questions = [
  ['怎样提交报修？', '学生可以在「发起报修」填写地点、故障现象和发现时间，并上传现场图片。AI 报修助手可以整理描述、建议分类和展示科普，建议由你确认后再提交。'],
  ['工单提交后怎样处理？', '管理员分配维修人员，维修人员接单并记录实际处理情况。提交维修结果后，由报修学生确认。'],
  ['维修后问题仍在怎么办？', '打开处于「待确认」的工单，选择「问题未解决」并描述现象，维修人员将继续处理。'],
  ['报修后可以取消吗？', '本人可以取消处于「待分配」或「待接单」的工单。开始维修后，可在详情中补充情况。'],
  ['如何注册账户？', '学生可以直接注册，维修人员和管理员需填写相应的邀请码。'],
  ['谁能看到报修内容？', '报修与附件仅对报修人、获派维修人员和管理员开放。图片可使用 PNG、JPEG 或 WebP，每张不超过 5 MB。'],
 ];
 $('#page-content').innerHTML = `<section class="panel help-list" aria-label="报修常见问题">
  ${questions.map(([question, answer], index) => `<details ${index === 0 ? 'open' : ''}><summary>${question}${icon('arrow')}</summary><p>${answer}</p></details>`).join('')}
 </section>`;
}

async function loadPage() {
 const view=$('#workspace');if(!view)return;const page=view.dataset.page;
 if (view.dataset.logistics) { bindLogistics(view.dataset.logistics); return; }
 $('#page-content').innerHTML='<div class="loading-state"><span class="spinner"></span>正在加载…</div>';
 try {if(page==='/')await dashboard();else if(page==='/tickets')await tickets();else if(page==='/tickets/new')createPage();else if(view.dataset.ticket)await detailPage(Number(view.dataset.ticket));else if(page==='/statistics')await statisticsPage();else if(page==='/profile')profilePage();else helpPage();}
 catch(error){$('#page-content').innerHTML=errorPanel(error);}
}
async function initialize() {
 const view=$('[data-view]');if(!view)return;
 try {const session=await api('/session');csrf=session.csrf;user=session.user;}catch(error){if($('#identity-error'))$('#identity-error').textContent=error.message;else $('#page-content').innerHTML=errorPanel(error);return;}
 if(view.dataset.view==='identity') {
  const registering=view.dataset.registering==='true';
  $('#toggle-password').addEventListener('click',()=>{const input=$('#password');input.type=input.type==='password'?'text':'password';$('#toggle-password').textContent=input.type==='password'?'显示':'隐藏';});
  $('#register-role')?.addEventListener('change',event=>{$('#invite-field').hidden=event.target.value==='student';$('#invite-field input').required=event.target.value!=='student';});
  $('#identity-form').addEventListener('submit',async event=>{event.preventDefault();const form=event.target,button=$('button[type=submit]',form);button.disabled=true;$('#identity-error').textContent='';try{const result=await api(registering?'/register':'/login',{method:'POST',data:Object.fromEntries(new FormData(form))});location.href=result.redirect;}catch(error){$('#identity-error').textContent=error.message;button.disabled=false;}});
 } else {
  $('#today').textContent=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'long',day:'numeric',weekday:'short'}).format(new Date());
  const sidebar = $('#sidebar');
  const menuButton = $('#menu-button');
  const closeButton = $('#close-menu');
  const backdrop = $('#nav-backdrop');
  const narrowScreen = matchMedia('(max-width: 920px)');
  function toggleMenu(open, returnFocus = true) {
   const wasOpen = sidebar.classList.contains('open');
   sidebar.classList.toggle('open', open);
   backdrop.hidden = !open;
   $('.main-shell').inert = open;
   document.body.classList.toggle('menu-open', open);
   menuButton.setAttribute('aria-expanded', String(open));
   if (open) closeButton.focus();
   else if (wasOpen && returnFocus) menuButton.focus();
  }
  menuButton.addEventListener('click', () => toggleMenu(true));
  closeButton.addEventListener('click', () => toggleMenu(false));
  backdrop.addEventListener('click', () => toggleMenu(false));
  document.addEventListener('keydown', event => {
   if (event.key === 'Escape' && sidebar.classList.contains('open')) toggleMenu(false);
  });
  narrowScreen.addEventListener('change', event => {
   if (!event.matches) toggleMenu(false, false);
  });
  if (view.dataset.page === '/tickets') {
   const params = new URLSearchParams(location.search);
   const state = params.get('status');
   const category = params.get('category');
   const q = (params.get('q') || '').slice(0, 100);
   listFilter = {status:Object.hasOwn(states, state) ? state : '', category:categories.includes(category) ? category : '', q};
  }
  $('#logout').addEventListener('click',async()=>{try{await api('/logout',{method:'POST'});location.href='/login';}catch(error){toast(error.message);}});
  await loadPage();
  try {const summary=await api('/stats');$('#nav-count').textContent=summary.total;}catch(_){}
 }
}
document.addEventListener('click',async event=>{const button=event.target.closest('[data-action]');if(!button)return;
 try {switch(button.dataset.action){case'retry':await loadPage();break;case'previous':listPage--;await loadPage();break;case'next':listPage++;await loadPage();break;case'clear-filter':updateTicketFilters({});break;case'ticket-action':await openAction(button.dataset.operation);break;}}
 catch(error){toast(error.message);}
});
$('#close-dialog').addEventListener('click',()=>$('#action-dialog').close());$('#cancel-dialog').addEventListener('click',()=>$('#action-dialog').close());
$('#action-form').addEventListener('submit',async event=>{event.preventDefault();const form=event.target,data=Object.fromEntries(new FormData(form)),button=$('button[type=submit]',form);data.version=currentTicket.version;if(data.assignee_id)data.assignee_id=Number(data.assignee_id);if(data.rating)data.rating=Number(data.rating);data.action=pendingAction;button.disabled=true;$('#dialog-error').textContent='';try{await api(`/tickets/${currentTicket.id}/${pendingAction==='review'?'review':'actions'}`,{method:'POST',data,key:form.dataset.key});$('#action-dialog').close();toast('操作成功，进度已更新');await detailPage(currentTicket.id);}catch(error){$('#dialog-error').textContent=error.message;}finally{button.disabled=false;}});
initialize();
