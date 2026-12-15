'use strict';
const $ = (id) => document.getElementById(id);
const state = {token: '', settings: {}, providers: {}, codexStatus: {}, codexRuntime: {}, history: [], result: null, detailCache: new Map(), detail: 'concise', busy: false, tab: 'all'};
const part = (text, role, label, explanation, children = []) => ({text, role, label, explanation, children});
const demos = [
  {
    sentence: 'The book that you recommended is very useful.',
    translation: '你推荐的那本书非常有用。', literal_translation: '那本书——你推荐的——是非常有用的。',
    pattern: '主语＋系动词＋表语', skeleton: 'The book is very useful.', skeleton_translation: '这本书非常有用。',
    parts: [part('The book that you recommended ', 'subject', '主语', '整个名词短语作主语；中心词是 book，后面的定语从句说明是哪本书。', [part('The book ', 'subject', '主语中心部分', 'the 表示特指；book 是主语的中心名词。'), part('that you recommended ', 'attribute', '定语从句', '修饰 book，意思是“你推荐的”。that 指代 book，在从句中作宾语。', [part('that ', 'object', '关系代词 / 宾语', '指代 book，作 recommended 的宾语。陈述其基本语序可理解为 you recommended the book。'), part('you ', 'subject', '从句主语', '推荐这本书的人是“你”。'), part('recommended ', 'predicate', '从句谓语', 'recommend 的过去式，表示过去的推荐行为。')])]), part('is ', 'predicate', '系动词', '连接主语与表语；主语 book 为单数，使用 is。'), part('very useful.', 'predicative', '表语', '说明这本书的性质，意思是“非常有用”。very 修饰形容词 useful。')],
    grammar_points: [{title: '定语从句：说明“哪一本书”', quote: 'the book that you recommended', explanation: 'that 引导限制性定语从句，紧跟被修饰的名词 book。先读懂“这本书很有用”，再补上“是你推荐的那本书”。'}, {title: '关系代词作宾语时可以省略', quote: 'that you recommended', explanation: 'that 在这里作 recommended 的宾语，因此也可以说 The book you recommended is very useful. 如果关系代词在从句中作主语，一般不能这样省略。'}, {title: '一般现在时与一般过去时', quote: 'recommended / is', explanation: 'recommended 描述过去发生的推荐行为；is 描述现在对这本书的评价。主句与从句可以因表达的时间不同而使用不同时态。'}],
    reading_steps: ['先找到主干 The book is very useful，理解为“这本书非常有用”。', '识别 that you recommended 修饰 book，补充“是你推荐的那本书”。', '中文通常把这类修饰语放到名词前，所以译为“你推荐的那本书非常有用”。'], ambiguities: [], model: '人工编写的离线示例', demo: true
  },
  {
    sentence: 'Although the experiment was difficult, the students who worked together managed to finish it on time.',
    translation: '尽管实验很困难，那些一起合作的学生还是设法按时完成了它。', literal_translation: '尽管实验是困难的，那些一起合作的学生设法完成了它，按时。',
    pattern: '让步状语从句＋主句（含定语从句）', skeleton: 'The students managed to finish it.', skeleton_translation: '学生们设法完成了它。',
    parts: [part('Although the experiment was difficult, ', 'adverbial', '让步状语从句', '说明“虽然有困难”，与主句的“仍然完成”形成让步关系。', [part('Although ', 'connective', '从属连词', '意为“尽管”，引导让步状语从句。'), part('the experiment ', 'subject', '从句主语', '表示“这个实验”。'), part('was ', 'predicate', '从句系动词', 'be 的过去式，与单数主语 experiment 对应。'), part('difficult, ', 'predicative', '从句表语', '说明实验的性质：困难。')]), part('the students who worked together ', 'subject', '主句主语', '中心词 students 被定语从句 who worked together 修饰。', [part('the students ', 'subject', '主语中心部分', '表示特定的那些学生。'), part('who worked together ', 'attribute', '定语从句', '修饰 students，说明是“一起合作的”那些学生。', [part('who ', 'subject', '关系代词 / 从句主语', '指代 students，在从句中作主语，不能省略。'), part('worked ', 'predicate', '从句谓语', '一般过去时，表示合作的行为。'), part('together ', 'adverbial', '方式状语', '修饰 worked，说明大家一起工作。')])]), part('managed ', 'predicate', '主句谓语动词', 'manage 在这里表示“设法做成”，后接 to do 不定式。'), part('to finish it on time.', 'object', '不定式短语 / 宾语', '作 managed 的宾语，说明设法完成的事情。', [part('to finish ', 'other', '不定式核心', 'to＋动词原形；这是非谓语结构，不是另一个独立句子的谓语。'), part('it ', 'object', '不定式中的宾语', '作 finish 的宾语，指代前面的 experiment。'), part('on time.', 'adverbial', '时间状语', '意为“按时”，说明完成的时间符合要求。')])],
    grammar_points: [{title: 'Although：引导让步关系', quote: 'Although the experiment was difficult,', explanation: 'although 表示“尽管”。中文翻译可以加上“还是”使语意自然；英语原句中通常不再配 but。'}, {title: 'who 在定语从句中作主语', quote: 'the students who worked together', explanation: 'who 指代人，在 worked 前承担主语的作用。它既连接从句，也在从句中充当成分。'}, {title: 'manage to do：设法成功做成某事', quote: 'managed to finish it', explanation: '这里不是“管理”。managed 后接 to finish it 作宾语，表示克服困难后完成了实验。'}, {title: 'on time：按时', quote: 'on time', explanation: '表示按规定或约定的时间完成。in time 常表示“及时、来得及”，含义有所区别。'}],
    reading_steps: ['先找主句的核心：the students managed to finish it，即“学生们设法完成了它”。', '补上主语的修饰 who worked together，明确是“一起合作的那些学生”。', '补上 on time，得到“按时完成”。', '最后连接句首的让步状语从句：尽管实验困难，学生们还是完成了。中文保留“尽管……还是……”的关系即可。'], ambiguities: [], model: '人工编写的离线示例', demo: true
  }
];

function el(tag, className, text) { const node = document.createElement(tag); if (className) node.className = className; if (text !== undefined) node.textContent = text; return node; }
function toast(message) { $('toast').textContent = message; $('toast').hidden = false; clearTimeout(toast.timer); toast.timer = setTimeout(() => $('toast').hidden = true, 3300); }
function showError(message) { $('error').textContent = message; $('error').hidden = !message; }
async function api(path, data) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 285000);
  try {
    const response = await fetch(path, {method: data === undefined ? 'GET' : 'POST', headers: {'Content-Type': 'application/json', 'X-App-Token': state.token}, body: data === undefined ? undefined : JSON.stringify(data), signal: controller.signal});
    let json;
    try { json = await response.json(); } catch { throw new Error('本地服务响应异常，请重新启动程序并刷新页面。'); }
    if (!response.ok) throw new Error(json.error || '请求失败，请重试。');
    return json;
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('等待解析超时，请稍后检查学习记录；已提交的请求可能已使用额度。');
    if (error instanceof TypeError) throw new Error('本地服务连接失败，请确认启动窗口仍然打开。');
    throw error;
  } finally { clearTimeout(timer); }
}
function updateCount() { $('char-count').textContent = `${$('sentence').value.length} / 4000`; }
function setBusy(busy, expanding = false) {
  state.busy = busy; $('loading').hidden = !busy;
  $('analyze').disabled = busy; $('sentence').disabled = busy; $('new-analysis').disabled = busy;
  document.querySelectorAll('[data-example], [data-detail], .history-item, #expand-result, #collapse-result, #delete-result').forEach(button => button.disabled = busy);
  if (busy) {
    $('loading-title').textContent = expanding ? '正在补充详细讲解…' : '正在读懂这个句子…';
    const start = Date.now(); $('loading-text').textContent = '识别主干、修饰关系与关键语法';
    setBusy.timer = setInterval(() => { const seconds = Math.floor((Date.now() - start) / 1000); const source = state.settings.provider === 'codex' ? 'Codex' : 'AI 接口'; $('loading-text').textContent = seconds < 15 ? `识别主干、修饰关系与关键语法 · ${seconds} 秒` : `正在等待 ${source} 返回解析，请稍候 · ${seconds} 秒`; }, 1000);
  } else clearInterval(setBusy.timer);
}
function openSettings() {
  const s = state.settings;
  $('provider').value = s.provider || 'codex'; $('base-url').value = s.base_url || ''; $('model').value = s.model || '';
  $('api-key').value = ''; $('clear-key').checked = false; $('remember-key').checked = Boolean(s.remember); $('json-mode').checked = s.json_mode !== false;
  $('settings-error').hidden = true;
  $('key-hint').textContent = s.has_key ? '已有密钥。留空保留；更换服务商或地址时需重新填写。' : '密钥只用于向你设置的接口发送请求。';
  updateProtocol(); $('settings-dialog').showModal();
}
function updateProtocol() {
  const isCodex = $('provider').value === 'codex';
  $('codex-panel').hidden = !isCodex; $('api-fields').hidden = isCodex;
  $('api-fields').querySelectorAll('input').forEach(input => input.disabled = isCodex);
  $('codex-status').textContent = codexStatusText();
  const isOpenAI = $('provider').value === 'openai';
  $('protocol-hint').textContent = isOpenAI ? '使用 OpenAI Responses 协议，程序自动补全 /responses。' : '使用 Chat Completions 协议，程序自动补全 /chat/completions。';
  $('json-mode-row').hidden = isOpenAI;
}
function updateSettingsStatus() {
  const s = state.settings;
  if (s.provider === 'codex') {
    const status = state.codexStatus;
    $('settings-dot').classList.toggle('ready', Boolean(status.ready)); $('connection-dot').classList.toggle('ready', Boolean(status.ready));
    $('settings-open').title = status.message || '检查本机 Codex 登录';
    const runtime = state.codexRuntime;
    $('connection-note').textContent = status.ready ? `Codex 会员模式 · ${runtime.running ? '常驻服务已就绪' : runtime.warming ? '正在预热常驻服务…' : '已登录，提交时建立常驻连接'} · 无需 API Key` : (status.message || '请在连接设置中检查本机 Codex 登录。');
    return;
  }
  let local = false; try { local = ['localhost', '127.0.0.1', '[::1]'].includes(new URL(s.base_url).hostname); } catch {}
  const configured = s.has_key || (s.provider === 'custom' && local && s.model);
  $('settings-dot').classList.toggle('ready', Boolean(configured));
  $('connection-dot').classList.toggle('ready', Boolean(configured));
  $('connection-note').textContent = configured ? '当前使用 API / 本机模型模式，额度以所选服务商为准。' : '当前为 API 模式，请在连接设置中填写接口信息；也可选择 Codex 会员登录。';
  $('settings-open').title = configured ? '已填写接口配置（尚不代表连接成功）' : '请先填写 AI 接口';
}
function codexStatusText() {
  const base = state.codexStatus.message || '点击「重新检查登录」确认本机 Codex 是否可用。';
  const runtime = state.codexRuntime;
  return base + (runtime.running ? ' 常驻服务已就绪，后续句子复用连接。' : runtime.warming ? ' 正在预热常驻服务。' : runtime.last_error ? ` ${runtime.last_error}` : ' 首次解析时自动连接常驻服务。');
}
async function pollRuntime(attempt = 0) {
  clearTimeout(pollRuntime.timer);
  if (state.settings.provider !== 'codex') return;
  try {
    state.codexRuntime = await api('/api/codex/runtime'); updateSettingsStatus();
    $('codex-status').textContent = codexStatusText();
    if (state.codexRuntime.warming && attempt < 15) pollRuntime.timer = setTimeout(() => pollRuntime(attempt + 1), 2000);
  } catch { /* 状态提示失败不影响提交解析。 */ }
}
async function checkCodex() {
  $('codex-check').disabled = true; $('codex-status').textContent = '正在检查本机 Codex 登录…';
  try { state.codexStatus = await api('/api/codex/status'); state.codexRuntime = state.codexStatus.runtime || {}; $('codex-status').textContent = codexStatusText(); updateSettingsStatus(); }
  catch (error) { $('codex-status').textContent = error.message; }
  finally { $('codex-check').disabled = false; }
}
async function refreshHistory() { state.history = await api('/api/history'); renderHistory(); }
function renderHistory() {
  const list = $('history-list'); list.replaceChildren(); $('history-count').textContent = String(state.history.length);
  const term = $('history-search').value.trim().toLowerCase();
  const rows = state.history.filter(row => `${row.sentence} ${row.translation}`.toLowerCase().includes(term));
  if (!rows.length) list.append(el('p', 'history-empty', term ? '没有找到相关句子。' : '解析过的句子会保存在这里，\n方便下次回来复习。'));
  for (const row of rows) {
    const button = el('button', 'history-item' + (state.result?.id === row.id ? ' selected' : '')); button.disabled = state.busy;
    button.title = row.sentence; button.append(el('strong', '', row.sentence), el('small', '', row.translation));
    button.addEventListener('click', async () => { if (state.busy) return; try { const result = await api(`/api/history/${encodeURIComponent(row.id)}`); $('sentence').value = result.sentence; updateCount(); showError(''); renderResult(result); } catch (error) { showError(error.message); } });
    list.append(button);
  }
}
function renderPart(item) {
  const node = el('div', `part ${item.role}`), top = el('div', 'part-top');
  top.append(el('span', 'part-label', item.label), el('span', 'part-text', item.text)); node.append(top, el('p', '', item.explanation));
  if (item.children?.length) { const children = el('div', 'part-children'); item.children.forEach(child => children.append(renderPart(child))); node.append(children); }
  return node;
}
function selectTab(tab) {
  state.tab = tab;
  document.querySelectorAll('[data-tab]').forEach(button => { const selected = button.dataset.tab === tab; button.classList.toggle('selected', selected); button.setAttribute('aria-selected', String(selected)); });
  $('panel-structure').hidden = tab === 'learning'; $('panel-learning').hidden = tab === 'structure';
}
function renderResult(result) {
  state.result = result;
  const concise = result.detail === 'concise';
  if (result.concise_version && result.id) state.detailCache.set(result.id, result);
  $('empty-state').hidden = true; $('result').hidden = false;
  $('result-badge').textContent = result.demo ? '离线示例预览' : concise ? '快速解析' : '详细讲解';
  for (const [id, value] of Object.entries({original: result.sentence, translation: result.translation, literal: result.literal_translation, pattern: result.pattern, skeleton: result.skeleton, 'skeleton-translation': result.skeleton_translation})) $(id).textContent = value;
  $('literal-details').hidden = !result.literal_translation;
  $('skeleton-translation').hidden = !result.skeleton_translation;
  $('reading-card').hidden = !result.reading_steps.length;
  $('expand-result').hidden = !concise || !result.id || Boolean(result.demo);
  $('collapse-result').hidden = !result.concise_version;
  $('detail-action').hidden = $('expand-result').hidden && $('collapse-result').hidden;
  $('expand-result').textContent = '展开详细讲解';
  $('detail-action-title').textContent = concise ? '还想理解得更深入？' : '已补充详细讲解';
  const blocks = $('sentence-blocks'), tree = $('parts-tree'); blocks.replaceChildren(); tree.replaceChildren();
  for (const item of result.parts) {
    const block = el('div', `sentence-block ${item.role}`); block.append(el('strong', '', item.text), el('small', '', item.label)); blocks.append(block); tree.append(renderPart(item));
  }
  const points = $('grammar-points'); points.replaceChildren();
  for (const point of result.grammar_points) { const node = el('section', 'grammar-point'); node.append(el('h3', '', point.title), el('blockquote', '', point.quote), el('p', '', point.explanation)); points.append(node); }
  if (!result.grammar_points.length) points.append(el('p', 'muted', '本句没有需要额外展开的语法要点。'));
  const steps = $('reading-steps'); steps.replaceChildren(); result.reading_steps.forEach(step => steps.append(el('li', '', step)));
  const ambiguities = $('ambiguities'); ambiguities.replaceChildren(); result.ambiguities.forEach(note => ambiguities.append(el('li', '', note)));
  $('ambiguity-card').hidden = !result.ambiguities.length;
  $('delete-result').hidden = !result.id;
  let timing = '';
  if (result.timings && [result.timings.total_seconds, result.timings.connection_seconds, result.timings.generation_seconds].every(Number.isFinite)) {
    const t = result.timings;
    timing = ` · 总耗时 ${t.total_seconds.toFixed(1)} 秒（连接准备 ${t.connection_seconds.toFixed(2)} 秒，生成与等待 ${t.generation_seconds.toFixed(1)} 秒） · ${t.reused_service ? '复用常驻服务' : '新建服务连接'}`;
    if (['low', 'high'].includes(t.reasoning_effort)) timing += ` · 推理档位 ${t.reasoning_effort}`;
  }
  $('result-footnote').textContent = result.demo ? '人工编写的示例，仅供预览；修改句子后请点击「开始解析」。' : `由 ${result.model} 生成 · ${new Date(result.created_at).toLocaleString('zh-CN')}${timing} · AI 解析请结合语境核对`;
  selectTab('all'); renderHistory();
}
async function analyze() {
  if (state.busy) return;
  const sentence = $('sentence').value.trim();
  if (!sentence) { showError('先输入一句你想读懂的英文。'); $('sentence').focus(); return; }
  if (state.settings.provider !== 'codex' && !state.settings.has_key) {
    let local = false; try { local = ['localhost', '127.0.0.1', '[::1]'].includes(new URL(state.settings.base_url).hostname); } catch {}
    if (!local) { showError('自动解析需要先配置 AI 接口。你也可以点击「定语从句」或「长难句」预览示例。'); openSettings(); return; }
  }
  showError(''); $('result').hidden = true; $('empty-state').hidden = true; setBusy(true);
  let result;
  try { result = await api('/api/analyze', {sentence, detail: state.detail}); renderResult(result); }
  catch (error) { showError(error.message); if (state.result) $('result').hidden = false; else $('empty-state').hidden = false; }
  finally { setBusy(false); if (state.settings.provider === 'codex') pollRuntime(); }
  if (result) { try { await refreshHistory(); } catch { toast('解析成功，记录列表暂时未能刷新。'); } }
}
async function expandAnalysis() {
  if (state.busy || !state.result?.id || state.result.demo || state.result.detail !== 'concise') return;
  const original = state.result;
  const cached = state.detailCache.get(original.id);
  if (cached) { renderResult(cached); showError(''); return; }
  showError(''); setBusy(true, true); $('expand-result').textContent = '正在补充详细讲解…';
  let expanded;
  try { expanded = await api('/api/expand', {id: original.id}); renderResult(expanded); }
  catch (error) { showError(`详细讲解未完成，快速解析已保留。${error.message}`); toast('详细讲解未完成，快速结果已保留'); }
  finally { setBusy(false); $('expand-result').textContent = '展开详细讲解'; if (state.settings.provider === 'codex') pollRuntime(); }
  if (expanded) { try { await refreshHistory(); } catch { toast('详细讲解已保存，记录列表暂时未能刷新。'); } }
}
function markdown(result) {
  const lines = ['# 英文句子解析', '', `> ${result.sentence}`, '', '## 翻译', '', result.translation, ''];
  if (result.literal_translation) lines.push(`直译：${result.literal_translation}`, '');
  lines.push('## 句子主干', '', `句型：${result.pattern}`, '', result.skeleton, '');
  if (result.skeleton_translation) lines.push(result.skeleton_translation, '');
  lines.push('## 分层拆解', '');
  function addPart(item, depth = 0) { lines.push(`${'  '.repeat(depth)}- **${item.label}**：${item.text.trim()} — ${item.explanation}`); item.children?.forEach(child => addPart(child, depth + 1)); }
  result.parts.forEach(item => addPart(item)); lines.push('', '## 关键语法与表达', '');
  result.grammar_points.forEach(point => lines.push(`### ${point.title}`, '', `> ${point.quote}`, '', point.explanation, ''));
  if (result.reading_steps.length) { lines.push('## 理解与翻译顺序', ''); result.reading_steps.forEach((step, index) => lines.push(`${index + 1}. ${step}`)); }
  if (result.ambiguities.length) { lines.push('', '## 需要留意', ''); result.ambiguities.forEach(note => lines.push(`- ${note}`)); }
  lines.push('', '---', result.demo ? '人工编写的离线示例预览。' : `由 ${result.model} 生成于 ${result.created_at}。AI 解析请结合语境核对。`, '');
  return lines.join('\n');
}
async function copy(text) {
  // 部分内嵌浏览器的 Clipboard Promise 会一直挂起，先在点击手势内尝试同步复制。
  const buffer = el('textarea', 'clipboard-buffer'); buffer.value = text; buffer.readOnly = true;
  buffer.setAttribute('aria-label', '待复制的学习笔记'); document.body.append(buffer); buffer.select();
  let copied = false;
  try { copied = document.execCommand('copy'); } catch {}
  buffer.remove();
  if (copied) { toast('已复制到剪贴板'); return; }
  let timer;
  try {
    await Promise.race([navigator.clipboard.writeText(text), new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('timeout')), 2000); })]);
    toast('已复制到剪贴板');
  } catch { toast('复制未成功，请使用「导出笔记」保存。'); }
  finally { clearTimeout(timer); }
}
function newAnalysis() { if (state.busy) return; state.result = null; $('result').hidden = true; $('empty-state').hidden = false; $('sentence').value = ''; updateCount(); showError(''); renderHistory(); $('sentence').focus(); }
function initEvents() {
  $('sentence').addEventListener('input', updateCount); $('analyze').addEventListener('click', analyze); $('new-analysis').addEventListener('click', newAnalysis);
  document.addEventListener('keydown', (event) => {
    const inDialog = document.querySelector('dialog[open]');
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && !inDialog) { event.preventDefault(); analyze(); }
    if (event.key.toLowerCase() === 'n' && !event.ctrlKey && !event.altKey && !event.metaKey && !inDialog && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) newAnalysis();
  });
  document.querySelectorAll('[data-detail]').forEach(button => button.addEventListener('click', () => { state.detail = button.dataset.detail; document.querySelectorAll('[data-detail]').forEach(other => { other.classList.toggle('selected', other === button); other.setAttribute('aria-pressed', String(other === button)); }); }));
  document.querySelectorAll('[data-example]').forEach(button => button.addEventListener('click', () => {
    if (state.busy) return;
    const result = structuredClone(demos[Number(button.dataset.example)]); result.detail = state.detail;
    if (state.detail === 'concise') {
      result.literal_translation = ''; result.skeleton_translation = ''; result.reading_steps = []; result.grammar_points = result.grammar_points.slice(0, 2);
      const shorten = items => items.forEach(item => { item.explanation = item.explanation.split('。')[0] + '。'; shorten(item.children || []); }); shorten(result.parts);
    }
    $('sentence').value = result.sentence; updateCount(); showError(''); renderResult(result);
  }));
  document.querySelectorAll('[data-tab]').forEach(button => button.addEventListener('click', () => selectTab(button.dataset.tab)));
  $('history-search').addEventListener('input', renderHistory);
  $('history-toggle').addEventListener('click', () => { const open = document.querySelector('.sidebar').classList.toggle('show-history'); $('history-toggle').setAttribute('aria-expanded', String(open)); });
  $('settings-open').addEventListener('click', openSettings); $('help-open').addEventListener('click', () => $('help-dialog').showModal());
  $('codex-check').addEventListener('click', checkCodex);
  document.querySelectorAll('.close-dialog').forEach(button => button.addEventListener('click', () => button.closest('dialog').close()));
  document.querySelectorAll('dialog').forEach(dialog => dialog.addEventListener('click', event => { if (event.target === dialog) { const r = dialog.getBoundingClientRect(); if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close(); } }));
  $('provider').addEventListener('change', () => { const defaults = state.providers[$('provider').value]; $('base-url').value = defaults.base_url; $('model').value = defaults.model; $('api-key').value = ''; $('clear-key').checked = false; updateProtocol(); if ($('provider').value === 'codex') checkCodex(); });
  $('settings-form').addEventListener('submit', async event => {
    event.preventDefault(); $('settings-error').hidden = true; $('save-settings').disabled = true;
    try {
      state.settings = await api('/api/settings', {provider: $('provider').value, base_url: $('base-url').value, model: $('model').value, api_key: $('api-key').value, remember: $('remember-key').checked, clear_key: $('clear-key').checked, json_mode: $('json-mode').checked});
      if (state.settings.codex_status) state.codexStatus = state.settings.codex_status;
      state.codexRuntime = state.settings.codex_runtime || {};
      $('api-key').value = ''; $('settings-dialog').close(); updateSettingsStatus(); showError(''); toast('设置已保存，可以开始解析了');
      if (state.settings.provider === 'codex') pollRuntime();
    } catch (error) { $('settings-error').textContent = error.message; $('settings-error').hidden = false; }
    finally { $('save-settings').disabled = false; }
  });
  $('copy-result').addEventListener('click', () => state.result && copy(markdown(state.result)));
  $('expand-result').addEventListener('click', expandAnalysis);
  $('collapse-result').addEventListener('click', () => { if (state.result?.concise_version && !state.busy) { renderResult(state.result.concise_version); showError(''); } });
  $('export-result').addEventListener('click', () => {
    if (!state.result) return;
    const url = URL.createObjectURL(new Blob([markdown(state.result)], {type: 'text/markdown;charset=utf-8'}));
    const anchor = el('a'); anchor.href = url; anchor.download = `语析_${state.result.sentence.slice(0, 35).replace(/[<>:"/\\|?*\x00-\x1f]/g, '').trim() || '笔记'}.md`; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); toast('学习笔记已导出');
  });
  $('delete-result').addEventListener('click', async () => { if (!state.result?.id || !confirm('删除这条学习记录？删除后无法恢复。')) return; try { await api('/api/history/delete', {id: state.result.id}); state.detailCache.delete(state.result.id); newAnalysis(); await refreshHistory(); toast('学习记录已删除'); } catch (error) { showError(error.message); } });
  $('copy-prompt').addEventListener('click', () => { const sentence = $('sentence').value.trim(); if (!sentence) { toast('请先在输入框中填写英文句子'); return; } copy(`请用简体中文分析下面的英文句子，适合英语基础薄弱的大学生学习。依次提供：1.自然准确的整句翻译；2.主语、谓语、宾语或表语组成的主干和句型；3.用缩进逐层拆解各部分，说明从句内部成分及修饰、指代关系；4.关键语法和搭配；5.理解顺序与中文语序调整。存在歧义或语法问题时明确指出，不要默默改写原文。\n\n${sentence}`); });
}
async function boot() {
  $('analyze').disabled = true;
  try { const data = await api('/api/bootstrap'); state.token = data.token; state.settings = data.settings; state.providers = data.providers; state.codexStatus = data.settings.codex_status || {}; state.codexRuntime = data.settings.codex_runtime || {}; initEvents(); updateSettingsStatus(); $('analyze').disabled = false; if (state.settings.provider === 'codex') pollRuntime(); await refreshHistory(); }
  catch (error) { showError(error.message + ' 请刷新页面重试。'); }
}
boot();
