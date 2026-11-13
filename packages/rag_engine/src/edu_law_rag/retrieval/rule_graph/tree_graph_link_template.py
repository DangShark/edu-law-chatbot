# ruff: noqa: E501
"""Static page of the Tree–Graph–Link explorer; ``tree_graph_link_view`` fills the payload.

Plain HTML/CSS/JS with no external resources, so the report opens offline. Colours follow
the validated categorical palette: the three regulations take slots 1–3 (all-pairs safe),
relations take the remaining slots plus a dash pattern so identity is never colour alone.
"""

PAGE_TEMPLATE = r"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tree · Graph · Link</title>
<style>
:root{color-scheme:light;
 --page:#f9f9f7;--surface:#fcfcfb;--raised:#ffffff;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;
 --grid:#e1e0d9;--axis:#c3c2b7;--ring:rgba(11,11,11,.10);--hover:rgba(11,11,11,.05);--sel:rgba(42,120,214,.12);
 --accent:#2a78d6;
 --doc0:#2a78d6;--doc1:#eb6834;--doc2:#1baf7a;
 --rel-REFERS_TO:#6250d6;--rel-EXCEPTION_TO:#e34948;--rel-LEADS_TO:#e87ba4;--rel-REQUIRES:#008300;--rel-PARAMETER_OF:#eda100;--rel-CORRESPONDS_TO:#898781;
 --concept:#52514e;--tree-edge:#c3c2b7;
 --seq1:#cde2fb;--seq2:#86b6ef;--seq3:#3987e5;--seq4:#1c5cab;--seq5:#0d366b}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;
 --page:#0d0d0d;--surface:#1a1a19;--raised:#222220;--ink:#f0efec;--ink2:#c3c2b7;--muted:#898781;
 --grid:#2c2c2a;--axis:#383835;--ring:rgba(255,255,255,.10);--hover:rgba(255,255,255,.06);--sel:rgba(57,135,229,.20);
 --accent:#3987e5;
 --doc0:#3987e5;--doc1:#d95926;--doc2:#199e70;
 --rel-REFERS_TO:#9085e9;--rel-EXCEPTION_TO:#e66767;--rel-LEADS_TO:#d55181;--rel-REQUIRES:#0ca30c;--rel-PARAMETER_OF:#c98500;--rel-CORRESPONDS_TO:#898781;
 --concept:#c3c2b7;--tree-edge:#4a4a46;
 --seq1:#184f95;--seq2:#1c5cab;--seq3:#2a78d6;--seq4:#5598e7;--seq5:#9ec5f4}}
:root[data-theme="dark"]{color-scheme:dark;
 --page:#0d0d0d;--surface:#1a1a19;--raised:#222220;--ink:#f0efec;--ink2:#c3c2b7;--muted:#898781;
 --grid:#2c2c2a;--axis:#383835;--ring:rgba(255,255,255,.10);--hover:rgba(255,255,255,.06);--sel:rgba(57,135,229,.20);
 --accent:#3987e5;
 --doc0:#3987e5;--doc1:#d95926;--doc2:#199e70;
 --rel-REFERS_TO:#9085e9;--rel-EXCEPTION_TO:#e66767;--rel-LEADS_TO:#d55181;--rel-REQUIRES:#0ca30c;--rel-PARAMETER_OF:#c98500;--rel-CORRESPONDS_TO:#898781;
 --concept:#c3c2b7;--tree-edge:#4a4a46;
 --seq1:#184f95;--seq2:#1c5cab;--seq3:#2a78d6;--seq4:#5598e7;--seq5:#9ec5f4}
*{box-sizing:border-box}
html,body{margin:0;height:100%}
body{display:flex;flex-direction:column;height:100vh;overflow:hidden}
body{background:var(--page);color:var(--ink);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
button,input,select{font:inherit;color:inherit}
a{color:var(--accent)}
.top{flex:none;z-index:20;background:var(--surface);border-bottom:1px solid var(--grid)}
.top-inner{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px;padding:10px 16px}
.brand h1{font-size:16px;margin:0;font-weight:650}
.brand p{margin:0;color:var(--muted);font-size:12px}
.tabs{display:flex;gap:2px;background:var(--page);border:1px solid var(--grid);border-radius:8px;padding:2px}
.tab{border:0;background:transparent;padding:6px 14px;border-radius:6px;cursor:pointer;color:var(--ink2)}
.tab[aria-selected="true"]{background:var(--raised);color:var(--ink);box-shadow:0 0 0 1px var(--ring);font-weight:600}
.search{position:relative;flex:1 1 260px;max-width:440px;margin-left:auto}
.search input{width:100%;padding:7px 10px;border:1px solid var(--axis);border-radius:8px;background:var(--raised)}
.results{position:absolute;top:calc(100% + 4px);left:0;right:0;max-height:60vh;overflow:auto;background:var(--raised);border:1px solid var(--grid);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.18);display:none}
.results.open{display:block}
.results button{display:block;width:100%;text-align:left;border:0;background:none;padding:7px 10px;cursor:pointer;border-bottom:1px solid var(--grid)}
.results button:hover,.results button.active{background:var(--hover)}
.results small{color:var(--muted);display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.theme{border:1px solid var(--grid);background:var(--raised);border-radius:8px;padding:6px 10px;cursor:pointer}
.layout{flex:1 1 auto;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) 420px}
.layout>main{min-width:0;min-height:0;overflow:auto}
.view{min-width:0;padding:16px}
.view[hidden]{display:none}
aside.detail{border-left:1px solid var(--grid);background:var(--surface);padding:16px;overflow:auto;min-height:0}
@media (max-width:1000px){body{display:block;height:auto;overflow:auto}.layout{display:block}.layout>main{overflow:visible}aside.detail{border-left:0;border-top:1px solid var(--grid)}}
h2{font-size:17px;margin:0 0 6px}
h3{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--ink2);margin:18px 0 8px}
.muted{color:var(--muted)}
.ink2{color:var(--ink2)}
.card{background:var(--surface);border:1px solid var(--grid);border-radius:10px;padding:14px}
.grid-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.tile .num{font-size:28px;font-weight:650;line-height:1.1}
.tile .lbl{color:var(--ink2);font-size:13px}
.tile .sub{color:var(--muted);font-size:12px;margin-top:6px}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:12px;margin-top:12px}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--grid);vertical-align:top}
th{font-size:12px;color:var(--muted);font-weight:600}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.swatch{display:inline-block;width:22px;height:0;border-top:3px solid;vertical-align:middle;margin-right:6px}
.swatch.dash{border-top-style:dashed}.swatch.dot{border-top-style:dotted}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;vertical-align:middle;margin-right:5px;box-shadow:0 0 0 2px var(--surface)}
.dot.off{background:transparent!important;box-shadow:inset 0 0 0 1.5px var(--axis)}
.bar{height:8px;border-radius:4px;background:var(--seq3)}
.chip{display:inline-flex;align-items:center;gap:4px;border:1px solid var(--grid);background:var(--raised);border-radius:999px;padding:1px 9px;font-size:12px;cursor:pointer;margin:2px 3px 2px 0;max-width:100%}
.chip:hover{border-color:var(--axis)}
.chip.stop{opacity:.6}
.chip.repair{border-style:dashed}
.chip .k{color:var(--muted);font-size:11px}
.tag{display:inline-block;font-size:11px;padding:0 6px;border-radius:4px;background:var(--page);border:1px solid var(--grid);color:var(--ink2);white-space:nowrap}
.btn{border:1px solid var(--axis);background:var(--raised);border-radius:7px;padding:5px 10px;cursor:pointer}
.btn:hover{background:var(--hover)}
.btn.primary{border-color:var(--accent);color:var(--accent)}
.toolbar{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;margin-bottom:12px}
.seg{display:inline-flex;border:1px solid var(--axis);border-radius:8px;overflow:hidden}
.seg button{border:0;background:var(--raised);padding:5px 10px;cursor:pointer;border-right:1px solid var(--grid)}
.seg button:last-child{border-right:0}
.seg button[aria-pressed="true"]{background:var(--sel);font-weight:600}
label.chk{display:inline-flex;gap:6px;align-items:center;cursor:pointer;color:var(--ink2)}
.toggle{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--grid);border-radius:999px;padding:2px 10px;background:var(--raised);cursor:pointer;font-size:12px}
.toggle[aria-pressed="false"]{opacity:.45;text-decoration:line-through}
/* tree */
.tree{font-size:13.5px}
.row{display:flex;align-items:baseline;gap:6px;padding:3px 6px;border-radius:6px;cursor:pointer;white-space:nowrap}
.row:hover{background:var(--hover)}
.row.sel{background:var(--sel)}
.row .caret{width:16px;flex:none;border:0;background:none;color:var(--muted);cursor:pointer;padding:0;text-align:center}
.row .lbl{font-weight:600;flex:none}
.row .txt{color:var(--ink2);overflow:hidden;text-overflow:ellipsis;min-width:0;flex:1 1 auto}
.row .badges{flex:none;display:flex;gap:4px}
.b{font-size:11px;border-radius:4px;padding:0 5px;border:1px solid var(--grid);color:var(--ink2);font-variant-numeric:tabular-nums}
.b.g{border-color:var(--rel-REFERS_TO)}
.b.l{border-style:dashed}
.b.zero{opacity:.35}
.docstripe{display:inline-block;width:4px;align-self:stretch;border-radius:2px;flex:none}
/* graph */
.graph-wrap{position:relative;border:1px solid var(--grid);border-radius:10px;background:var(--surface);height:calc(100vh - 230px);min-height:420px;overflow:hidden}
canvas#g{display:block;width:100%;height:100%;cursor:grab;touch-action:none}
canvas#g.dragging{cursor:grabbing}
.tip{position:absolute;pointer-events:none;background:var(--raised);border:1px solid var(--grid);border-radius:8px;padding:6px 9px;font-size:12px;max-width:360px;box-shadow:0 6px 18px rgba(0,0,0,.18);display:none;z-index:5}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:12px;color:var(--ink2);margin-top:8px;align-items:center}
.note{font-size:12px;color:var(--muted);margin-top:6px}
.overlay-msg{position:absolute;left:12px;top:10px;font-size:12px;color:var(--ink2);background:var(--raised);border:1px solid var(--grid);border-radius:6px;padding:3px 8px}
/* link */
.link-layout{display:grid;grid-template-columns:320px minmax(0,1fr);gap:14px}
@media (max-width:760px){.link-layout{grid-template-columns:1fr}}
.clist{max-height:calc(100vh - 230px);overflow:auto;border:1px solid var(--grid);border-radius:10px;background:var(--surface)}
.citem{display:flex;gap:8px;align-items:center;padding:6px 10px;border-bottom:1px solid var(--grid);cursor:pointer}
.citem:hover{background:var(--hover)}
.citem.sel{background:var(--sel)}
.citem .nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.citem .ct{font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
.cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
@media (max-width:760px){.cols{grid-template-columns:1fr}}
.col h4{margin:0 0 6px;font-size:13px;display:flex;align-items:center;gap:6px}
.art{border-top:1px solid var(--grid);padding:6px 0}
.art .ah{font-size:12.5px;cursor:pointer;color:var(--ink)}
.art .ah:hover{text-decoration:underline}
/* detail */
.crumbs{font-size:12px;color:var(--muted);margin-bottom:6px}
.crumbs a{cursor:pointer;color:var(--ink2);text-decoration:none}
.crumbs a:hover{text-decoration:underline}
.src{white-space:pre-wrap;background:var(--page);border:1px solid var(--grid);border-radius:8px;padding:10px;font-size:13px;max-height:260px;overflow:auto}
.erow{border-bottom:1px solid var(--grid);padding:7px 0;font-size:13px}
.erow .who{cursor:pointer;color:var(--accent)}
.erow .q{color:var(--ink2);font-style:italic;font-size:12px;margin-top:2px}
.erow .m{color:var(--muted);font-size:11px}
.rel{display:inline-flex;align-items:center;font-size:12px;font-weight:600;margin-right:4px}
.rule{border-left:3px solid var(--grid);padding:2px 0 2px 8px;margin:6px 0;font-size:13px}
.actions{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.empty{color:var(--muted);font-style:italic;font-size:13px}
.schema text{fill:var(--ink);font-size:12px}
.schema .t2{fill:var(--ink2);font-size:11px}
.foot{font-size:12px;color:var(--muted);margin-top:16px;word-break:break-all}
kbd{font:11px ui-monospace,monospace;border:1px solid var(--grid);border-bottom-width:2px;border-radius:4px;padding:0 4px}
</style>
</head>
<body>
<header class="top"><div class="top-inner">
 <div class="brand"><h1>Tree · Graph · Link</h1><p id="subtitle"></p></div>
 <nav class="tabs" role="tablist">
  <button class="tab" role="tab" data-tab="overview" aria-selected="true">Tổng quan</button>
  <button class="tab" role="tab" data-tab="tree" aria-selected="false">Tree</button>
  <button class="tab" role="tab" data-tab="graph" aria-selected="false">Graph</button>
  <button class="tab" role="tab" data-tab="link" aria-selected="false">Link</button>
 </nav>
 <div class="search"><input id="q" type="search" placeholder="Tìm điều khoản / khái niệm… (vd: 3626 điều 29, học lại, GPA)" autocomplete="off" aria-label="Tìm kiếm"><div class="results" id="results" role="listbox"></div></div>
 <button class="theme" id="theme" title="Đổi giao diện sáng/tối">◐</button>
</div></header>
<div class="layout">
 <main>
  <section class="view" id="view-overview"></section>
  <section class="view" id="view-tree" hidden></section>
  <section class="view" id="view-graph" hidden></section>
  <section class="view" id="view-link" hidden></section>
 </main>
 <aside class="detail" id="detail"></aside>
</div>
<script id="payload" type="application/json">__TREE_GRAPH_LINK_PAYLOAD__</script>
<script>
"use strict";
const P = JSON.parse(document.getElementById('payload').textContent);
const $ = (s, r=document) => r.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => n.toLocaleString('vi-VN');
const fold = s => String(s).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/đ/g,'d');

/* ---------- data ---------- */
const DOCS = P.documents.map((d,i) => ({...d, i, short: d.number.split('/')[0] + '/' + (d.id.match(/(\d{4})$/)||['',''])[1]}));
const N = P.nodes.map((r,i) => ({i, id:r[0], doc:r[1], type:r[2], label:r[3], parent:r[4], title:r[5], text:r[6], page:r[7],
  children:[], out:[], inn:[], rules:[], concepts:new Map(), depth:0}));
N.forEach(n => { if (n.parent >= 0) { N[n.parent].children.push(n.i); n.depth = N[n.parent].depth + 1; } });
const C = P.concepts.map((r,j) => ({j, id:r[0], label:r[1], cat:r[2], stop:r[3], aliases:r[4], nodes:new Map()}));
function addLink(n, j, via, quote){
  let o = N[n].concepts.get(j);
  if (!o) { o = {rule:0, repair:0, quote:''}; N[n].concepts.set(j, o); C[j].nodes.set(n, o); }
  o[via]++; if (quote && !o.quote) o.quote = quote;
}
const R = P.rules.map((r,k) => ({k, node:r[0], type:r[1], text:r[2], cons:r[3], about:r[4]}));
R.forEach(r => { N[r.node].rules.push(r.k); r.about.forEach(j => addLink(r.node, j, 'rule')); });
P.links.forEach(([n,j,q]) => addLink(n, j, 'repair', q));
const E = P.edges.map((r,e) => ({e, s:r[0], t:r[1], rel:r[2], method:r[3], quote:r[4], note:r[5]}));
E.forEach(x => { N[x.s].out.push(x.e); N[x.t].inn.push(x.e); });

const REL_ORDER = ['REFERS_TO','EXCEPTION_TO','LEADS_TO','REQUIRES','PARAMETER_OF','CORRESPONDS_TO'];
const REL = {
  REFERS_TO:     {vn:'Dẫn chiếu',          desc:'Nguồn nhắc rõ tới đích (“theo khoản 1 Điều 20”)', dash:[],     css:''},
  EXCEPTION_TO:  {vn:'Ngoại lệ của',       desc:'Nguồn là ngoại lệ/giới hạn làm thay đổi quy tắc ở đích', dash:[2,3], css:'dot'},
  LEADS_TO:      {vn:'Dẫn đến (hệ quả)',   desc:'Kết quả/tình trạng ở nguồn là điều kiện kích hoạt đích', dash:[],     css:''},
  REQUIRES:      {vn:'Yêu cầu (tiên quyết)', desc:'Nguồn đòi một điều kiện tiên quyết mà đích quy định', dash:[7,3], css:'dash'},
  PARAMETER_OF:  {vn:'Tham số của',        desc:'Nguồn cho ngưỡng/hệ số/bảng/công thức mà đích dùng', dash:[1,3], css:'dot'},
  CORRESPONDS_TO:{vn:'Tương ứng phiên bản', desc:'Cùng nội dung ở quy chế cũ ↔ mới', dash:[5,4], css:'dash'},
};
const METHOD = {DETERMINISTIC:'tất định (mẫu dẫn chiếu, không LLM)', IMPORTED_L4:'nhập từ lớp phiên bản L4', MODEL:'DeepSeek gán nhãn, đã verify'};
const TYPE_VN = {DOCUMENT:'Văn bản', DOCUMENT_PART:'Phần', CHAPTER:'Chương', SECTION:'Mục', ARTICLE:'Điều', CLAUSE:'Khoản', POINT:'Điểm'};
const CAT_VN = {ACTOR:'Chủ thể', ACADEMIC_STATUS:'Tình trạng học tập', PROCESS:'Quy trình', METRIC:'Chỉ số/điểm', COURSE_TYPE:'Loại học phần', PROGRAM:'Chương trình', DOCUMENT_ARTIFACT:'Giấy tờ/hồ sơ', TIME_PERIOD:'Thời gian'};
const RULE_VN = {OBLIGATION:'Nghĩa vụ', PERMISSION:'Được phép', PROHIBITION:'Cấm', CONDITION:'Điều kiện', THRESHOLD:'Ngưỡng', DEADLINE:'Thời hạn', PROCEDURE:'Thủ tục', CONSEQUENCE:'Hệ quả', DEFINITION:'Định nghĩa', COMPUTATION:'Tính toán'};

function articleOf(i){ let n = N[i]; while (n && n.type !== 'ARTICLE' && n.parent >= 0 && (n.type === 'CLAUSE' || n.type === 'POINT')) n = N[n.parent]; return n.type === 'ARTICLE' ? n.i : i; }
function inDecision(i){ let n = N[i]; while (n.parent >= 0) { if (n.type === 'DOCUMENT_PART' && /quyết định/i.test(n.label)) return true; n = N[n.parent]; } return n.type === 'DOCUMENT_PART' && /quyết định/i.test(n.label); }
function code(i){
  const parts = []; let n = N[i];
  while (n) {
    if (n.type === 'ARTICLE') parts.unshift('Đ.' + n.label.replace(/^Điều\s*/,''));
    else if (n.type === 'CLAUSE') parts.unshift('k.' + n.label.replace(/^Khoản\s*/,''));
    else if (n.type === 'POINT') parts.unshift('đ.' + n.label.replace(/^Điểm\s*/,''));
    else if (n.type === 'CHAPTER' && !parts.length) parts.unshift('Ch.' + n.label.replace(/^Chương\s*/,''));
    else if (n.type === 'DOCUMENT_PART' && !parts.length) parts.unshift(n.label);
    n = n.parent >= 0 ? N[n.parent] : null;
  }
  const pre = inDecision(i) && N[i].type !== 'DOCUMENT_PART' ? 'QĐ ' : '';
  return DOCS[N[i].doc].short.split('/')[0] + ' · ' + pre + (parts.join(' ') || 'toàn văn bản');
}
function longName(i){
  const n = N[i];
  if (n.type === 'DOCUMENT') return DOCS[n.doc].number;
  const parts = []; let m = n;
  while (m && ['ARTICLE','CLAUSE','POINT'].includes(m.type)) { parts.unshift(m.label.replace(/^Điều/,'Điều').replace(/^Khoản/,'khoản').replace(/^Điểm/,'điểm')); m = N[m.parent]; }
  const base = parts.length ? parts.join(', ') : n.label;
  return DOCS[n.doc].short + ' · ' + (inDecision(i) && parts.length ? 'Quyết định, ' : '') + base;
}
const snippet = (s, k=140) => { s = String(s||'').replace(/\s+/g,' ').replace(/\*\*/g,'').trim(); return s.length > k ? s.slice(0,k-1) + '…' : s; };
function heading(i){ const n = N[i]; return n.title || snippet(n.text, 160); }

// subtree aggregates (Graph edge-ends, Link concepts) for the Tree badges
const subG = new Int32Array(N.length), subL = new Int32Array(N.length);
for (let i = N.length - 1; i >= 0; i--) {
  subG[i] += N[i].out.length + N[i].inn.length; subL[i] += N[i].concepts.size;
  if (N[i].parent >= 0) { subG[N[i].parent] += subG[i]; subL[N[i].parent] += subL[i]; }
}
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const docColor = d => css('--doc' + d);
const relColor = r => css('--rel-' + r);
function relSwatch(r){ return `<span class="swatch ${REL[r].css}" style="border-top-color:var(--rel-${r})"></span>`; }
function docDot(d, off){ return `<span class="dot${off?' off':''}" style="background:var(--doc${d})"></span>`; }

/* ---------- state & navigation ---------- */
const state = {tab:'overview', sel:null, expanded:new Set(), treeDoc:-1, treeOnlyLinked:false,
  graphMode:'overview', graphLayout:'force', rels:new Set(REL_ORDER), docs:new Set(DOCS.map(d=>d.i)),
  hops:1, showConcepts:true, showTree:true, concept:null, cSearch:'', cCat:'', cSort:'count', cHideStop:true};
function setTab(t){
  state.tab = t;
  document.querySelectorAll('.tab').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === t)));
  for (const v of ['overview','tree','graph','link']) $('#view-' + v).hidden = v !== t;
  if (t === 'tree') renderTree(true);
  if (t === 'graph') { renderGraphControls(); buildGraph(); }
  if (t === 'link') renderLink();
  try { history.replaceState(null, '', '#' + t); } catch (e) {}
}
document.querySelectorAll('.tab').forEach(b => b.addEventListener('click', () => setTab(b.dataset.tab)));
function selectNode(i, opts={}){
  state.sel = {kind:'node', i}; renderDetail();
  if (opts.tab) setTab(opts.tab);
  else if (state.tab === 'tree') renderTree(true);
  else if (state.tab === 'graph') { if (state.graphMode === 'ego') buildGraph(); else G.draw(); }
}
function selectConcept(j, opts={}){
  state.sel = {kind:'concept', j}; state.concept = j; renderDetail();
  if (opts.tab) setTab(opts.tab);
  else if (state.tab === 'link') renderLink();
  else if (state.tab === 'graph' && state.graphMode === 'ego') buildGraph();
}
function egoOf(sel){ state.graphMode = 'ego'; state.sel = sel; renderDetail(); setTab('graph'); }
document.addEventListener('click', e => {
  const a = e.target.closest('[data-node],[data-concept],[data-go]');
  if (!a || a.closest('.tree') || a.closest('.results')) return;
  e.preventDefault();
  if (a.dataset.go) {
    const [what, arg] = a.dataset.go.split(':');
    const sel = state.sel;
    if (what === 'tree' && sel?.kind === 'node') { revealInTree(sel.i); setTab('tree'); }
    if (what === 'ego') egoOf(sel);
    if (what === 'link' && sel?.kind === 'concept') setTab('link');
    if (what === 'tab') setTab(arg);
    return;
  }
  if (a.dataset.node) selectNode(+a.dataset.node);
  else selectConcept(+a.dataset.concept);
});

/* ---------- detail panel ---------- */
function renderDetail(){
  const el = $('#detail'), s = state.sel;
  if (!s) { el.innerHTML = `<h2>Chi tiết</h2><p class="muted">Bấm một điều khoản (Tree/Graph) hoặc một khái niệm (Link) để xem văn bản gốc, quan hệ Graph và khái niệm Link của nó.</p>
    <h3>Mẹo</h3><ul class="ink2" style="padding-left:18px;margin:0"><li>Ô tìm kiếm nhận cả tiếng Việt không dấu: <kbd>dieu 29 3626</kbd>, <kbd>hoc lai</kbd>.</li><li>Trong Graph: lăn chuột để phóng to, kéo nền để di chuyển, kéo node để sắp lại, bấm đúp một Điều để xem lân cận.</li><li>Nút “Lân cận trong Graph” vẽ chung Tree (cha), Graph (quan hệ) và Link (khái niệm) quanh mục đang chọn.</li></ul>`; return; }
  el.innerHTML = s.kind === 'node' ? nodeDetail(s.i) : conceptDetail(s.j);
  el.scrollTop = 0;
}
function edgeRow(x, dir){
  const other = dir === 'out' ? x.t : x.s;
  const arrow = dir === 'out' ? '→' : '←';
  return `<div class="erow"><span class="rel">${relSwatch(x.rel)}${esc(REL[x.rel].vn)}</span> ${arrow}
    <a class="who" data-node="${other}" href="#">${esc(longName(other))}</a>
    <div class="ink2" style="font-size:12px">${esc(snippet(N[other].type === 'ARTICLE' ? heading(other) : (N[other].text || heading(other)), 150))}</div>
    <div class="q">Trích nguồn: “${esc(snippet(x.quote, 220))}”</div>
    <div class="m">${esc(METHOD[x.method] || x.method)}</div></div>`;
}
function nodeDetail(i){
  const n = N[i], chain = []; let m = n;
  while (m.parent >= 0) { m = N[m.parent]; chain.unshift(m.i); }
  const crumbs = chain.map(c => `<a data-node="${c}" href="#">${esc(N[c].type === 'DOCUMENT' ? DOCS[N[c].doc].short : N[c].label)}</a>`).join(' › ');
  let h = `<div class="crumbs">${crumbs}</div><h2>${esc(longName(i))}</h2>
   <div class="ink2" style="font-size:12px">${docDot(n.doc)}${esc(DOCS[n.doc].number)} · ${esc(TYPE_VN[n.type]||n.type)}${n.page ? ' · trang ' + n.page + ' (bản scan canonical)' : ''}</div>`;
  if (n.title) h += `<p style="margin:8px 0 4px;font-weight:600">${esc(n.title)}</p>`;
  const body = n.text && n.text !== n.title ? n.text.replace(/\*\*/g,'') : '';
  if (body && n.type !== 'DOCUMENT_PART' && n.type !== 'DOCUMENT') h += `<div class="src">${esc(body)}</div>`;
  h += `<div class="actions"><button class="btn" data-go="tree">Mở trên Tree</button><button class="btn primary" data-go="ego">Lân cận trong Graph</button></div>`;
  const outs = n.out.map(e => E[e]), ins = n.inn.map(e => E[e]);
  h += `<h3>Graph — quan hệ (${outs.length + ins.length})</h3>`;
  if (!outs.length && !ins.length) h += `<p class="empty">Node này không có cạnh Graph v3.${n.children.length && subG[i] ? ' Cây con có ' + fmt(subG[i]) + ' đầu cạnh — mở các Khoản/Điểm bên dưới.' : ''}</p>`;
  const byRel = arr => REL_ORDER.flatMap(r => arr.filter(x => x.rel === r));
  if (outs.length) h += `<div class="muted" style="font-size:12px">Đi ra (node này là nguồn)</div>` + byRel(outs).map(x => edgeRow(x,'out')).join('');
  if (ins.length) h += `<div class="muted" style="font-size:12px;margin-top:8px">Đi vào (node này là đích)</div>` + byRel(ins).map(x => edgeRow(x,'in')).join('');
  const cs = [...n.concepts.entries()].sort((a,b) => (C[a[0]].stop - C[b[0]].stop) || C[a[0]].label.localeCompare(C[b[0]].label,'vi'));
  h += `<h3>Link — khái niệm (${cs.length})</h3>`;
  h += cs.length ? cs.map(([j,o]) => conceptChip(j,o)).join('') + `<div class="note">Viền liền: qua rule card · viền đứt: GT-Link repair · mờ: khái niệm chung (stop).</div>` : `<p class="empty">Chưa có khái niệm nào được link tới node này.</p>`;
  h += `<h3>Rule cards (${n.rules.length})</h3>`;
  h += n.rules.length ? n.rules.map(k => { const r = R[k]; return `<div class="rule"><span class="tag">${esc(RULE_VN[r.type]||r.type)}</span> ${esc(r.text)}${r.cons ? `<div class="muted" style="font-size:12px">Hệ quả: ${esc(r.cons)}</div>` : ''}</div>`; }).join('') : `<p class="empty">Không có rule card.</p>`;
  if (n.children.length) h += `<h3>Cây con</h3><p class="ink2" style="margin:0;font-size:13px">${fmt(n.children.length)} node con trực tiếp · ${fmt(subG[i])} đầu cạnh Graph · ${fmt(subL[i])} liên kết khái niệm trong toàn cây con.</p>`;
  return h;
}
function conceptChip(j, o){
  const c = C[j], repairOnly = o && !o.rule && o.repair;
  return `<span class="chip${c.stop?' stop':''}${repairOnly?' repair':''}" data-concept="${j}" title="${esc(CAT_VN[c.cat]||c.cat)}${o?.quote ? ' · “' + esc(o.quote) + '”' : ''}">${esc(c.label)}</span>`;
}
function conceptDocs(j){ const s = new Set(); for (const n of C[j].nodes.keys()) s.add(N[n].doc); return s; }
function conceptDetail(j){
  const c = C[j], nodes = [...c.nodes.keys()].sort((a,b) => a-b), docs = conceptDocs(j);
  let h = `<div class="crumbs">Khái niệm · ${esc(CAT_VN[c.cat]||c.cat)}${c.stop ? ' · khái niệm chung (stop)' : ''}</div><h2>${esc(c.label)}</h2>
   <div class="muted" style="font-size:12px">${esc(c.id)}</div>
   <p class="ink2" style="margin:8px 0">${fmt(nodes.length)} điều khoản · ${DOCS.map(d => docDot(d.i, !docs.has(d.i)) + esc(d.short)).join(' ')}</p>`;
  if (c.aliases.length) h += `<h3>Tên gọi khác (alias)</h3>` + c.aliases.map(a => `<span class="tag" style="margin:2px">${esc(a)}</span>`).join(' ');
  h += `<div class="actions"><button class="btn" data-go="link">Mở trong Link</button><button class="btn primary" data-go="ego">Lân cận trong Graph</button></div>`;
  h += `<h3>Điều khoản được link (${nodes.length})</h3>`;
  h += nodes.slice(0, 80).map(n => { const o = c.nodes.get(n); return `<div class="erow"><a class="who" data-node="${n}" href="#">${esc(longName(n))}</a>${!o.rule ? ' <span class="tag">GT-Link repair</span>' : ''}<div class="ink2" style="font-size:12px">${esc(snippet(N[n].text || heading(n), 140))}</div></div>`; }).join('');
  if (nodes.length > 80) h += `<p class="note">… và ${nodes.length - 80} điều khoản khác — xem đầy đủ ở tab Link.</p>`;
  return h;
}

/* ---------- overview ---------- */
function renderOverview(){
  const types = {}; N.forEach(n => types[n.type] = (types[n.type]||0) + 1);
  const relCount = {}, relSame = {}, relCross = {}, relMethod = {};
  E.forEach(x => { relCount[x.rel] = (relCount[x.rel]||0)+1; const same = N[x.s].doc === N[x.t].doc; (same ? relSame : relCross)[x.rel] = ((same ? relSame : relCross)[x.rel]||0)+1; (relMethod[x.rel] ||= new Set()).add(x.method); });
  const maxRel = Math.max(...Object.values(relCount));
  const ruleLinks = R.reduce((a,r) => a + r.about.length, 0);
  const linkedProv = N.filter(n => n.concepts.size).length;
  const legal = N.filter(n => ['ARTICLE','CLAUSE','POINT'].includes(n.type)).length;
  const withEdge = N.filter(n => n.out.length || n.inn.length).length;
  const mat = DOCS.map(() => DOCS.map(() => 0)); E.forEach(x => mat[N[x.s].doc][N[x.t].doc]++);
  const matMax = Math.max(...mat.flat());
  const seq = v => { if (!v) return 'transparent'; const t = v / matMax; return t > .8 ? 'var(--seq5)' : t > .5 ? 'var(--seq4)' : t > .25 ? 'var(--seq3)' : t > .08 ? 'var(--seq2)' : 'var(--seq1)'; };
  const inkOn = v => v / matMax > .25 ? '#fff' : 'var(--ink)';
  const cats = {}; C.forEach(c => cats[c.cat] = (cats[c.cat]||0)+1);
  const catMax = Math.max(...Object.values(cats));
  const r = P.releases;
  $('#view-overview').innerHTML = `
  <div class="card" style="margin-bottom:12px">
   <h2>Ba lớp dữ liệu của nhánh Hierarchical RAG</h2>
   <p class="ink2" style="margin:4px 0 10px;max-width:900px"><b>Tree</b> là cấu trúc văn bản gốc (Văn bản → Chương → Điều → Khoản → Điểm).
   <b>Graph</b> nối các điều khoản với nhau bằng quan hệ có kiểu (dẫn chiếu, ngoại lệ, hệ quả, điều kiện tiên quyết, tham số, tương ứng phiên bản).
   <b>Link</b> gắn điều khoản trên Tree với <i>khái niệm</i> của Legal Rule Graph (qua rule card hoặc GT-Link repair), nhờ đó câu hỏi nói “học lại”, “GPA” tìm được đúng điều khoản.</p>
   ${schemaSvg()}
  </div>
  <div class="grid-tiles">
   <div class="card tile"><div class="lbl">Tree — node</div><div class="num">${fmt(N.length)}</div><div class="sub">${DOCS.length} văn bản · ${fmt(types.CHAPTER||0)} chương · ${fmt(types.ARTICLE||0)} điều · ${fmt(types.CLAUSE||0)} khoản · ${fmt(types.POINT||0)} điểm</div></div>
   <div class="card tile"><div class="lbl">Graph — cạnh giữa điều khoản</div><div class="num">${fmt(E.length)}</div><div class="sub">${fmt(withEdge)} / ${fmt(legal)} điều–khoản–điểm có ít nhất 1 cạnh</div></div>
   <div class="card tile"><div class="lbl">Graph — khái niệm · rule card</div><div class="num">${fmt(C.length)} · ${fmt(R.length)}</div><div class="sub">${fmt(C.filter(c=>c.stop).length)} khái niệm chung (stop) · ${fmt(C.reduce((a,c)=>a+c.aliases.length,0))} alias</div></div>
   <div class="card tile"><div class="lbl">Link — điều khoản ↔ khái niệm</div><div class="num">${fmt(ruleLinks + P.links.length)}</div><div class="sub">${fmt(ruleLinks)} qua rule card · ${fmt(P.links.length)} GT-Link repair · ${fmt(linkedProv)} điều khoản được link</div></div>
  </div>
  <div class="two">
   <div class="card"><h3 style="margin-top:0">Các loại quan hệ Graph</h3>
    <table><thead><tr><th>Quan hệ</th><th class="n">Số cạnh</th><th style="width:22%"></th><th class="n">Cùng VB</th><th class="n">Khác VB</th></tr></thead><tbody>
    ${REL_ORDER.map(k => `<tr title="${esc(REL[k].desc)}"><td>${relSwatch(k)}<b>${esc(REL[k].vn)}</b><div class="muted" style="font-size:12px">${esc(REL[k].desc)} · ${[...(relMethod[k]||[])].map(m => esc(METHOD[m]||m)).join(', ')}</div></td>
     <td class="n">${fmt(relCount[k]||0)}</td><td><div class="bar" style="width:${Math.max(2, 100*(relCount[k]||0)/maxRel)}%"></div></td><td class="n">${fmt(relSame[k]||0)}</td><td class="n">${fmt(relCross[k]||0)}</td></tr>`).join('')}
    </tbody></table></div>
   <div class="card"><h3 style="margin-top:0">Cạnh giữa các văn bản (nguồn → đích)</h3>
    <table><thead><tr><th>Nguồn \\ Đích</th>${DOCS.map(d => `<th class="n">${docDot(d.i)}${esc(d.short)}</th>`).join('')}</tr></thead><tbody>
    ${DOCS.map(a => `<tr><td>${docDot(a.i)}${esc(a.short)}</td>${DOCS.map(b => `<td class="n" style="background:${seq(mat[a.i][b.i])};color:${inkOn(mat[a.i][b.i])}" title="${esc(a.short)} → ${esc(b.short)}: ${mat[a.i][b.i]} cạnh">${fmt(mat[a.i][b.i])}</td>`).join('')}</tr>`).join('')}
    </tbody></table>
    <p class="note">Đường chéo: quan hệ trong cùng một quy chế. Ngoài đường chéo: chủ yếu “Tương ứng phiên bản” giữa 3079/2010 → 5115/2014 → 3626/2022.</p>
    <h3>Khái niệm theo nhóm</h3>
    <table><tbody>${Object.entries(cats).sort((a,b)=>b[1]-a[1]).map(([k,v]) => `<tr><td>${esc(CAT_VN[k]||k)}</td><td class="n">${fmt(v)}</td><td style="width:45%"><div class="bar" style="width:${100*v/catMax}%"></div></td></tr>`).join('')}</tbody></table>
   </div>
  </div>
  <div class="card" style="margin-top:12px"><h3 style="margin-top:0">Gợi ý xem nhanh</h3>
   <div class="actions">${quickPicks()}</div>
   <p class="note">Mỗi nút mở “Lân cận trong Graph” của một điều khoản có nhiều quan hệ nhất theo từng loại.</p></div>
  <div class="foot">Nguồn: Tree sha256 ${esc(P.treeSha256)} · LRG ${esc(r.ruleGraph)} · Graph v3 ${esc(r.graphV3)} · GT-Link ${esc(r.gtLinkRepair)} · Aliases ${esc(r.conceptAliases)}. Trang chỉ đọc, sinh tự động (0 LLM); không phải đánh giá pháp lý.</div>`;
}
function quickPicks(){
  return REL_ORDER.map(k => {
    let best = -1, bestDeg = 0;
    N.forEach(n => { const d = n.out.filter(e => E[e].rel === k).length + n.inn.filter(e => E[e].rel === k).length; if (d > bestDeg) { bestDeg = d; best = n.i; } });
    return best < 0 ? '' : `<button class="btn" data-node-ego="${best}">${relSwatch(k)}${esc(REL[k].vn)}: ${esc(code(best))} (${bestDeg})</button>`;
  }).join('');
}
document.addEventListener('click', e => { const b = e.target.closest('[data-node-ego]'); if (b) egoOf({kind:'node', i:+b.dataset.nodeEgo}); });
function schemaSvg(){
  // A hand-drawn miniature: two regulations as small trees, Graph edges between provisions, concepts linked from above.
  const W = 760, H = 250;
  const tree = (x, d, name) => `
   <g><rect x="${x-8}" y="70" width="250" height="170" rx="10" fill="none" stroke="var(--grid)"/>
   <text x="${x}" y="88" class="t2">Tree · ${name}</text>
   <circle cx="${x+110}" cy="108" r="9" fill="var(--doc${d})"/><text x="${x+124}" y="112" class="t2">Điều</text>
   <line x1="${x+110}" y1="117" x2="${x+60}" y2="150" stroke="var(--tree-edge)" stroke-width="1.5"/>
   <line x1="${x+110}" y1="117" x2="${x+160}" y2="150" stroke="var(--tree-edge)" stroke-width="1.5"/>
   <circle cx="${x+60}" cy="156" r="7" fill="var(--doc${d})"/><circle cx="${x+160}" cy="156" r="7" fill="var(--doc${d})"/>
   <text x="${x+20}" y="160" class="t2">Khoản</text>
   <line x1="${x+160}" y1="163" x2="${x+135}" y2="195" stroke="var(--tree-edge)" stroke-width="1.5"/>
   <line x1="${x+160}" y1="163" x2="${x+185}" y2="195" stroke="var(--tree-edge)" stroke-width="1.5"/>
   <circle cx="${x+135}" cy="200" r="5.5" fill="var(--doc${d})"/><circle cx="${x+185}" cy="200" r="5.5" fill="var(--doc${d})"/>
   <text x="${x+196}" y="204" class="t2">Điểm</text></g>`;
  const dia = (x, y, t) => `<path d="M${x} ${y-8} L${x+8} ${y} L${x} ${y+8} L${x-8} ${y} Z" fill="var(--concept)"/><text x="${x+12}" y="${y+4}">${t}</text>`;
  return `<svg class="schema" viewBox="0 0 ${W} ${H}" width="100%" style="max-width:${W}px;height:auto" role="img" aria-label="Sơ đồ ba lớp Tree, Graph, Link">
   <text x="10" y="18" class="t2">Khái niệm (Legal Rule Graph)</text>
   ${dia(190, 40, 'học lại')}${dia(380, 40, 'điểm TB tích lũy')}${dia(600, 40, 'cảnh báo học vụ')}
   ${tree(20, 1, '5115/2014')}${tree(470, 2, '3626/2022')}
   <line x1="190" y1="48" x2="80" y2="150" stroke="var(--concept)" stroke-dasharray="3 3"/>
   <line x1="380" y1="48" x2="180" y2="150" stroke="var(--concept)" stroke-dasharray="3 3"/>
   <line x1="380" y1="48" x2="630" y2="150" stroke="var(--concept)" stroke-dasharray="3 3"/>
   <line x1="600" y1="48" x2="655" y2="195" stroke="var(--concept)" stroke-dasharray="3 3"/>
   <text x="300" y="66" class="t2">Link</text>
   <path d="M187 156 C 320 120, 420 120, 527 156" fill="none" stroke="var(--rel-CORRESPONDS_TO)" stroke-width="2" stroke-dasharray="5 4"/>
   <text x="300" y="128" class="t2">Tương ứng phiên bản</text>
   <path d="M210 200 C 260 230, 120 235, 87 160" fill="none" stroke="var(--rel-REFERS_TO)" stroke-width="2"/>
   <text x="150" y="236" class="t2">Dẫn chiếu</text>
   <path d="M610 200 C 640 230, 690 225, 655 202" fill="none" stroke="var(--rel-LEADS_TO)" stroke-width="2"/>
   <text x="660" y="236" class="t2">Dẫn đến</text>
  </svg>`;
}

/* ---------- tree ---------- */
function revealInTree(i){ let n = N[i]; while (n.parent >= 0) { state.expanded.add(n.parent); n = N[n.parent]; } state.treeDoc = -1; }
function initExpanded(){ N.forEach(n => { if (['DOCUMENT','DOCUMENT_PART'].includes(n.type)) state.expanded.add(n.i); }); }
function renderTree(scroll){
  const v = $('#view-tree');
  if (!v.dataset.ready) {
    v.innerHTML = `<div class="toolbar">
      <div class="seg" id="tdoc"><button data-d="-1">Tất cả</button>${DOCS.map(d => `<button data-d="${d.i}">${docDot(d.i)}${esc(d.short)}</button>`).join('')}</div>
      <label class="chk"><input type="checkbox" id="tonly"> Chỉ nhánh có quan hệ Graph</label>
      <button class="btn" id="texp">Mở tới Điều</button><button class="btn" id="tcol">Thu gọn</button>
      <span class="legend" style="margin:0"><span class="b g">G n</span> đầu cạnh Graph của node · <span class="b l">L n</span> khái niệm Link · số mờ “Σ” = cộng cả cây con</span></div>
      <div class="tree" id="tree"></div>`;
    v.dataset.ready = '1';
    $('#tdoc').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { state.treeDoc = +b.dataset.d; renderTree(); } });
    $('#tonly').addEventListener('change', e => { state.treeOnlyLinked = e.target.checked; renderTree(); });
    $('#texp').addEventListener('click', () => { N.forEach(n => { if (!['ARTICLE','CLAUSE','POINT'].includes(n.type)) state.expanded.add(n.i); }); renderTree(); });
    $('#tcol').addEventListener('click', () => { state.expanded.clear(); initExpanded(); renderTree(); });
    $('#tree').addEventListener('click', e => {
      const row = e.target.closest('.row'); if (!row) return;
      const i = +row.dataset.i;
      if (e.target.closest('.caret')) { state.expanded.has(i) ? state.expanded.delete(i) : state.expanded.add(i); renderTree(); return; }
      if (N[i].children.length && !state.expanded.has(i)) state.expanded.add(i);
      selectNode(i);
    });
  }
  document.querySelectorAll('#tdoc button').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.d === state.treeDoc)));
  const out = [], selI = state.sel?.kind === 'node' ? state.sel.i : -1;
  const walk = i => {
    const n = N[i];
    if (state.treeOnlyLinked && !subG[i]) return;
    const open = state.expanded.has(i), kids = n.children.length;
    const txt = n.type === 'DOCUMENT' ? DOCS[n.doc].title : n.type === 'DOCUMENT_PART' ? '' : (n.title ? n.title.replace(/^(Điều|Chương)\s+[\w]+\.?\s*/,'') : snippet(n.text, 200));
    const g = n.out.length + n.inn.length, l = n.concepts.size;
    const badges = (kids ? `<span class="b g${subG[i]?'':' zero'}" title="Tổng đầu cạnh Graph trong cây con">ΣG ${subG[i]}</span>` : `<span class="b g${g?'':' zero'}">G ${g}</span>`) + (kids ? `<span class="b l${subL[i]?'':' zero'}" title="Tổng liên kết khái niệm trong cây con">ΣL ${subL[i]}</span>` : `<span class="b l${l?'':' zero'}">L ${l}</span>`);
    out.push(`<div class="row${i === selI ? ' sel' : ''}" data-i="${i}" style="padding-left:${6 + n.depth*18}px">
      <span class="docstripe" style="background:var(--doc${n.doc})"></span>
      <button class="caret" aria-label="${open?'Thu':'Mở'}">${kids ? (open ? '▾' : '▸') : '·'}</button>
      <span class="tag">${esc(TYPE_VN[n.type]||n.type)}</span><span class="lbl">${esc(n.type === 'DOCUMENT' ? DOCS[n.doc].number : n.label)}</span>
      <span class="txt">${esc(txt)}</span><span class="badges">${badges}</span></div>`);
    if (open) n.children.forEach(walk);
  };
  N.filter(n => n.parent < 0 && (state.treeDoc < 0 || n.doc === state.treeDoc)).forEach(n => walk(n.i));
  $('#tree').innerHTML = out.join('') || '<p class="empty">Không có node phù hợp.</p>';
  if (scroll && selI >= 0) { const r = $(`#tree .row[data-i="${selI}"]`); if (r) r.scrollIntoView({block:'center'}); }
}

/* ---------- graph ---------- */
const G = {nodes:[], links:[], k:1, tx:0, ty:0, alpha:0, hover:null, raf:0, canvas:null, ctx:null, w:0, h:0, msg:''};
function renderGraphControls(){
  const v = $('#view-graph');
  if (!v.dataset.ready) {
    v.innerHTML = `<div class="toolbar">
      <div class="seg" id="gmode"><button data-m="overview">Toàn cảnh theo Điều</button><button data-m="ego">Lân cận mục đang chọn</button></div>
      <div class="seg" id="glayout"><button data-l="force">Bố cục lực</button><button data-l="columns">Cột theo văn bản</button></div>
      <span id="egoopts"></span>
      <button class="btn" id="gfit">Vừa khung</button></div>
      <div class="toolbar" id="gfilters"></div>
      <div class="graph-wrap"><canvas id="g"></canvas><div class="tip" id="tip"></div><div class="overlay-msg" id="gmsg"></div></div>
      <div class="legend" id="glegend"></div>`;
    v.dataset.ready = '1';
    $('#gmode').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; state.graphMode = b.dataset.m; renderGraphControls(); buildGraph(); });
    $('#glayout').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; state.graphLayout = b.dataset.l; renderGraphControls(); buildGraph(); });
    $('#gfit').addEventListener('click', () => fit());
    $('#gfilters').addEventListener('click', e => {
      const b = e.target.closest('[data-rel],[data-doc]'); if (!b) return;
      const set = b.dataset.rel ? state.rels : state.docs, key = b.dataset.rel ?? +b.dataset.doc;
      set.has(key) ? set.delete(key) : set.add(key); renderGraphControls(); buildGraph();
    });
    $('#egoopts').addEventListener('change', e => {
      if (e.target.id === 'ghops') state.hops = +e.target.value;
      if (e.target.id === 'gcon') state.showConcepts = e.target.checked;
      if (e.target.id === 'gtree') state.showTree = e.target.checked;
      buildGraph();
    });
    setupCanvas();
  }
  document.querySelectorAll('#gmode button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.m === state.graphMode)));
  document.querySelectorAll('#glayout button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.l === state.graphLayout)));
  const rc = {}; E.forEach(x => rc[x.rel] = (rc[x.rel]||0)+1);
  $('#gfilters').innerHTML = REL_ORDER.map(k => `<button class="toggle" data-rel="${k}" aria-pressed="${state.rels.has(k)}" title="${esc(REL[k].desc)}">${relSwatch(k)}${esc(REL[k].vn)} <span class="muted">${fmt(rc[k]||0)}</span></button>`).join('')
    + '<span style="width:8px"></span>' + DOCS.map(d => `<button class="toggle" data-doc="${d.i}" aria-pressed="${state.docs.has(d.i)}">${docDot(d.i)}${esc(d.short)}</button>`).join('');
  $('#egoopts').innerHTML = state.graphMode === 'ego' ? `<label class="chk">Số bước <select id="ghops"><option value="1"${state.hops===1?' selected':''}>1</option><option value="2"${state.hops===2?' selected':''}>2</option></select></label>
     <label class="chk"><input type="checkbox" id="gcon"${state.showConcepts?' checked':''}> Khái niệm (Link)</label>
     <label class="chk"><input type="checkbox" id="gtree"${state.showTree?' checked':''}> Cha trên Tree</label>` : '';
  $('#glegend').innerHTML = DOCS.map(d => `<span>${docDot(d.i)}${esc(d.number)}</span>`).join('') + REL_ORDER.map(k => `<span>${relSwatch(k)}${esc(REL[k].vn)}</span>`).join('')
    + (state.graphMode === 'ego' ? `<span><svg width="14" height="14" style="vertical-align:middle"><path d="M7 1 L13 7 L7 13 L1 7Z" fill="var(--concept)"/></svg> khái niệm</span><span><span class="swatch dash" style="border-top-color:var(--tree-edge);border-top-width:2px"></span>Link / quan hệ cha–con Tree</span>` : '<span>Kích thước node ∝ số quan hệ của Điều (gộp Khoản/Điểm)</span>');
}
function edgeOn(x){ return state.rels.has(x.rel) && state.docs.has(N[x.s].doc) && state.docs.has(N[x.t].doc); }
function buildGraph(){
  if (!G.canvas) return;
  const nodes = new Map(), links = [];
  const addNode = (key, o) => { if (!nodes.has(key)) nodes.set(key, {key, x:0, y:0, vx:0, vy:0, deg:0, ...o}); return nodes.get(key); };
  G.msg = '';
  if (state.graphMode === 'overview') {
    const agg = new Map(), self = new Map();
    E.forEach(x => { if (!edgeOn(x)) return; const a = articleOf(x.s), b = articleOf(x.t);
      if (a === b) { self.set(a, (self.get(a)||0)+1); return; }
      const key = a + '|' + b + '|' + x.rel; agg.set(key, (agg.get(key)||0)+1); });
    for (const [key, w] of agg) { const [a,b,rel] = key.split('|');
      const A = addNode('n'+a, {kind:'node', i:+a}), B = addNode('n'+b, {kind:'node', i:+b});
      A.deg += w; B.deg += w; links.push({a:A, b:B, rel, w}); }
    for (const [a, w] of self) { const A = addNode('n'+a, {kind:'node', i:a}); A.deg += w; A.self = w; }
    G.msg = `${fmt(nodes.size)} Điều · ${fmt(links.length)} cạnh gộp. Bấm đúp một Điều để xem lân cận chi tiết.`;
  } else {
    const s = state.sel;
    if (!s) { G.msg = 'Chọn một điều khoản (Tree/tìm kiếm) hoặc khái niệm (Link) rồi mở lại chế độ này.'; G.nodes = []; G.links = []; G.draw(); $('#gmsg').textContent = G.msg; return; }
    let seeds = [];
    if (s.kind === 'node') seeds = subtreeOf(s.i);
    else { seeds = [...C[s.j].nodes.keys()]; const cn = addNode('c'+s.j, {kind:'concept', j:s.j, center:true}); seeds.forEach(n => links.push({a:cn, b:addNode('n'+n, {kind:'node', i:n}), rel:'LINK', w:1})); }
    const seedSet = new Set(seeds); let frontier = new Set(seeds); const seen = new Set(seeds);
    seeds.forEach(i => { const o = addNode('n'+i, {kind:'node', i}); o.seed = true; if (s.kind === 'node' && i === s.i) o.center = true; });
    for (let h = 0; h < state.hops; h++) {
      const next = new Set();
      frontier.forEach(i => [...N[i].out, ...N[i].inn].forEach(e => { const x = E[e]; if (!edgeOn(x)) return; const o = x.s === i ? x.t : x.s; if (!seen.has(o)) { seen.add(o); next.add(o); } }));
      if (seen.size > 320) { G.msg = 'Đã giới hạn ở ~320 node; bỏ bớt loại quan hệ hoặc giảm số bước.'; break; }
      frontier = next;
    }
    seen.forEach(i => addNode('n'+i, {kind:'node', i}));
    E.forEach(x => { if (!edgeOn(x)) return; const A = nodes.get('n'+x.s), B = nodes.get('n'+x.t); if (A && B) { links.push({a:A, b:B, rel:x.rel, w:1, e:x.e}); A.deg++; B.deg++; } });
    if (state.showTree) {
      [...seen].forEach(i => { const p = N[i].parent; if (p < 0 || !['ARTICLE','CLAUSE'].includes(N[p].type)) return;
        if (!nodes.has('n'+p) && !seedSet.has(i) && N[i].type === 'POINT') return; // keep context light
        const B = addNode('n'+p, {kind:'node', i:p}); links.push({a:nodes.get('n'+i), b:B, rel:'TREE', w:1}); });
    }
    if (state.showConcepts && s.kind === 'node') {
      seeds.forEach(i => N[i].concepts.forEach((o, j) => { if (C[j].stop) return; const cn = addNode('c'+j, {kind:'concept', j}); links.push({a:nodes.get('n'+i), b:cn, rel:'LINK', w:1}); }));
    }
    const nc = [...nodes.values()].filter(n => n.kind === 'node').length;
    G.msg = (G.msg ? G.msg + ' ' : '') + `${fmt(nc)} điều khoản · ${fmt([...nodes.values()].length - nc)} khái niệm · ${fmt(links.length)} cạnh. Viền đậm = mục đang chọn.`;
  }
  G.nodes = [...nodes.values()]; G.links = links;
  layout(); fit(); $('#gmsg').textContent = G.msg;
}
function subtreeOf(i){ const out = [i]; for (let k = 0; k < out.length; k++) out.push(...N[out[k]].children); return out.filter(x => ['ARTICLE','CLAUSE','POINT','CHAPTER','DOCUMENT_PART','DOCUMENT'].includes(N[x].type)).slice(0, 80); }
function radius(o){ return baseRadius(o) / G.k; }
function baseRadius(o){ if (o.kind === 'concept') return o.center ? 10 : 6.5; const base = state.graphMode === 'overview' ? 3 + Math.sqrt(o.deg) * 1.1 : (o.seed ? 7.5 : 5.5); return Math.min(base, 15); }
function layout(){
  const ns = G.nodes, W = 1000, H = 700;
  const col = d => DOCS.length > 1 ? (d / (DOCS.length - 1) - .5) * W * .8 : 0;
  if (state.graphLayout === 'columns') {
    // deterministic: x = regulation, y = reading order; concepts on a column of their own
    const byDoc = DOCS.map(() => []), cons = [];
    ns.forEach(o => o.kind === 'concept' ? cons.push(o) : byDoc[N[o.i].doc].push(o));
    byDoc.forEach((arr, d) => { arr.sort((a,b) => a.i - b.i); arr.forEach((o, k) => { o.x = col(d) * (cons.length ? .85 : 1) - (cons.length ? 60 : 0); o.y = (arr.length > 1 ? k / (arr.length - 1) - .5 : 0) * H * 1.3; }); });
    cons.forEach((o, k) => { o.x = W * .48; o.y = (cons.length > 1 ? k / (cons.length - 1) - .5 : 0) * H; });
    G.draw(); return;
  }
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  ns.forEach(o => { const d = o.kind === 'node' ? N[o.i].doc : 1; o.ax = state.graphMode === 'overview' ? col(d) : 0; o.x = o.ax + (rnd() - .5) * 300; o.y = (rnd() - .5) * 300; o.vx = o.vy = 0; });
  const idx = new Map(ns.map((o,k) => [o,k]));
  const L = G.links.map(l => [idx.get(l.a), idx.get(l.b), l.rel === 'TREE' ? 34 : l.rel === 'LINK' ? 60 : state.graphMode === 'overview' ? 70 : 90]);
  const n = ns.length, charge = state.graphMode === 'overview' ? 900 : 2600;
  for (let it = 0, alpha = 1; it < 420 && n; it++, alpha *= 0.986) {
    for (let a = 0; a < n; a++) { const A = ns[a];
      for (let b = a + 1; b < n; b++) { const B = ns[b]; let dx = A.x - B.x, dy = A.y - B.y, d2 = dx*dx + dy*dy + .01;
        if (d2 > 250000) continue; const f = charge * alpha / d2; dx *= f; dy *= f; A.vx += dx; A.vy += dy; B.vx -= dx; B.vy -= dy; } }
    for (const [a, b, len] of L) { const A = ns[a], B = ns[b]; const dx = B.x - A.x, dy = B.y - A.y, d = Math.sqrt(dx*dx + dy*dy) + .01, f = (d - len) / d * .06 * alpha; A.vx += dx*f; A.vy += dy*f; B.vx -= dx*f; B.vy -= dy*f; }
    for (const o of ns) { o.vx += (o.ax - o.x) * (state.graphMode === 'overview' ? .03 : .012) * alpha; o.vy += -o.y * .012 * alpha; o.vx *= .6; o.vy *= .6; o.x += Math.max(-40, Math.min(40, o.vx)); o.y += Math.max(-40, Math.min(40, o.vy)); }
  }
}
function setupCanvas(){
  const c = $('#g'); G.canvas = c; G.ctx = c.getContext('2d');
  G.resize = () => { const r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1; if (!r.width) return; G.w = r.width; G.h = r.height; c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr); G.ctx.setTransform(dpr,0,0,dpr,0,0); };
  new ResizeObserver(() => { G.resize(); G.draw(); }).observe(c);
  G.resize();
  const toWorld = (px, py) => [(px - G.tx) / G.k, (py - G.ty) / G.k];
  const pick = (px, py) => { const [x, y] = toWorld(px, py); let best = null, bd = 1e9; for (const o of G.nodes) { const d = Math.hypot(o.x - x, o.y - y) - radius(o) - 5 / G.k; if (d < 0 && d < bd) { bd = d; best = o; } } return best; };
  let drag = null, moved = false;
  c.addEventListener('pointerdown', e => { const r = c.getBoundingClientRect(); const o = pick(e.clientX - r.left, e.clientY - r.top); drag = {o, x:e.clientX, y:e.clientY, tx:G.tx, ty:G.ty}; moved = false; c.setPointerCapture(e.pointerId); c.classList.add('dragging'); });
  c.addEventListener('pointermove', e => {
    const r = c.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
    if (drag) { const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
      if (drag.o) { const [x, y] = toWorld(px, py); drag.o.x = x; drag.o.y = y; } else { G.tx = drag.tx + dx; G.ty = drag.ty + dy; } G.draw(); return; }
    const o = pick(px, py); if (o !== G.hover) { G.hover = o; G.draw(); }
    const tip = $('#tip');
    if (o) { tip.style.display = 'block'; tip.innerHTML = tipHtml(o); const tw = tip.offsetWidth; tip.style.left = Math.min(px + 14, G.w - tw - 6) + 'px'; tip.style.top = (py + 14) + 'px'; } else tip.style.display = 'none';
  });
  c.addEventListener('pointerup', e => { c.classList.remove('dragging'); const d = drag; drag = null; if (d && !moved && d.o) { d.o.kind === 'concept' ? selectConcept(d.o.j) : selectNode(d.o.i); } });
  c.addEventListener('pointerleave', () => { G.hover = null; $('#tip').style.display = 'none'; G.draw(); });
  c.addEventListener('dblclick', e => { const r = c.getBoundingClientRect(); const o = pick(e.clientX - r.left, e.clientY - r.top); if (o) egoOf(o.kind === 'concept' ? {kind:'concept', j:o.j} : {kind:'node', i:o.i}); });
  c.addEventListener('wheel', e => { e.preventDefault(); const r = c.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top; const f = Math.exp(-e.deltaY * .0015), k = Math.max(.08, Math.min(8, G.k * f)); G.tx = px - (px - G.tx) * k / G.k; G.ty = py - (py - G.ty) * k / G.k; G.k = k; G.draw(); }, {passive:false});
}
function tipHtml(o){
  if (o.kind === 'concept') { const c = C[o.j]; return `<b>${esc(c.label)}</b><br><span class="muted">${esc(CAT_VN[c.cat]||c.cat)} · ${c.nodes.size} điều khoản</span>`; }
  const n = N[o.i]; const rels = {}; [...n.out, ...n.inn].forEach(e => { if (edgeOn(E[e])) rels[E[e].rel] = (rels[E[e].rel]||0)+1; });
  const agg = state.graphMode === 'overview' ? `<br><span class="muted">${o.deg} quan hệ (gộp Khoản/Điểm)${o.self ? ` · ${o.self} trong nội bộ Điều` : ''}</span>` : '<br>' + Object.entries(rels).map(([k,v]) => `${relSwatch(k)}${esc(REL[k].vn)} ${v}`).join(' · ');
  return `<b>${esc(longName(o.i))}</b><br>${esc(snippet(heading(o.i), 150))}${agg}`;
}
function fit(){
  G.resize?.();
  if (!G.nodes.length) { G.k = 1; G.tx = G.w/2; G.ty = G.h/2; G.draw(); return; }
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; G.nodes.forEach(o => { x0 = Math.min(x0, o.x); y0 = Math.min(y0, o.y); x1 = Math.max(x1, o.x); y1 = Math.max(y1, o.y); });
  const pad = 60, k = Math.min((G.w - pad*2) / Math.max(x1 - x0, 1), (G.h - pad*2) / Math.max(y1 - y0, 1), 2.2);
  G.k = k; G.tx = G.w/2 - (x0 + x1)/2 * k; G.ty = G.h/2 - (y0 + y1)/2 * k; G.draw();
}
G.draw = function(){
  const ctx = G.ctx; if (!ctx) return;
  ctx.clearRect(0, 0, G.w, G.h); ctx.save(); ctx.translate(G.tx, G.ty); ctx.scale(G.k, G.k);
  const selKey = state.sel ? (state.sel.kind === 'node' ? 'n' + (state.graphMode === 'overview' ? articleOf(state.sel.i) : state.sel.i) : 'c' + state.sel.j) : null;
  const focus = G.hover || (state.graphMode === 'overview' ? G.nodes.find(o => o.key === selKey) : null) || null;
  const near = new Set(); if (focus) { near.add(focus); G.links.forEach(l => { if (l.a === focus) near.add(l.b); if (l.b === focus) near.add(l.a); }); }
  const colors = {}; REL_ORDER.forEach(r => colors[r] = relColor(r)); colors.TREE = css('--tree-edge'); colors.LINK = css('--concept');
  for (const l of G.links) {
    const hot = focus && (l.a === focus || l.b === focus);
    ctx.globalAlpha = focus ? (hot ? .95 : .12) : (l.rel === 'CORRESPONDS_TO' || l.rel === 'LINK' || l.rel === 'TREE' ? .45 : .75);
    ctx.strokeStyle = colors[l.rel]; ctx.lineWidth = (l.rel === 'TREE' ? 1.2 : 1.4 + Math.log2(l.w) * .9) / G.k;
    ctx.setLineDash(l.rel === 'LINK' || l.rel === 'TREE' ? [3/G.k, 3/G.k] : (REL[l.rel]?.dash || []).map(v => v / G.k));
    const ax = l.a.x, ay = l.a.y, bx = l.b.x, by = l.b.y, bend = state.graphLayout === 'columns' && Math.abs(ax - bx) < 1 ? .45 : .12, mx = (ax + bx)/2 - (by - ay) * bend, my = (ay + by)/2 + (bx - ax) * bend;
    ctx.beginPath(); ctx.moveTo(ax, ay); ctx.quadraticCurveTo(mx, my, bx, by); ctx.stroke();
    if (REL[l.rel]) { // arrowhead at the target
      const rb = radius(l.b) + 2 / G.k, ang = Math.atan2(by - my, bx - mx), tx = bx - Math.cos(ang) * rb, ty = by - Math.sin(ang) * rb, s = 7 / G.k;
      ctx.setLineDash([]); ctx.fillStyle = colors[l.rel]; ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(tx - Math.cos(ang - .45) * s, ty - Math.sin(ang - .45) * s); ctx.lineTo(tx - Math.cos(ang + .45) * s, ty - Math.sin(ang + .45) * s); ctx.closePath(); ctx.fill(); }
  }
  ctx.setLineDash([]); const surface = css('--surface'), ink = css('--ink'), concept = css('--concept');
  const docC = DOCS.map(d => docColor(d.i));
  for (const o of G.nodes) {
    const r = radius(o); ctx.globalAlpha = focus && !near.has(o) ? .25 : 1;
    ctx.beginPath();
    if (o.kind === 'concept') { ctx.moveTo(o.x, o.y - r); ctx.lineTo(o.x + r, o.y); ctx.lineTo(o.x, o.y + r); ctx.lineTo(o.x - r, o.y); ctx.closePath(); ctx.fillStyle = concept; }
    else { ctx.arc(o.x, o.y, r, 0, Math.PI * 2); ctx.fillStyle = docC[N[o.i].doc]; }
    ctx.fill(); ctx.lineWidth = 1.5 / G.k; ctx.strokeStyle = surface; ctx.stroke();
    if (o.key === selKey || o.center) { ctx.lineWidth = 2.5 / G.k; ctx.strokeStyle = ink; ctx.beginPath(); if (o.kind === 'concept') { ctx.moveTo(o.x, o.y - r - 3); ctx.lineTo(o.x + r + 3, o.y); ctx.lineTo(o.x, o.y + r + 3); ctx.lineTo(o.x - r - 3, o.y); ctx.closePath(); } else ctx.arc(o.x, o.y, r + 3 / G.k, 0, Math.PI*2); ctx.stroke(); }
  }
  // labels: all in small ego graphs, big nodes when zoomed, and the focus neighbourhood
  ctx.globalAlpha = 1; ctx.font = `${12 / G.k}px system-ui, sans-serif`; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
  const few = G.nodes.length <= 36;
  for (const o of G.nodes) {
    const r = radius(o); const show = few || near.has(o) || o.key === selKey || o.center || (state.graphMode === 'ego' && o.seed && G.nodes.length <= 90) || baseRadius(o) > 12 || G.k > 2.5;
    if (!show) continue;
    const text = o.kind === 'concept' ? C[o.j].label : (state.graphMode === 'overview' ? code(o.i) : code(o.i));
    ctx.lineWidth = 3 / G.k; ctx.strokeStyle = surface; ctx.strokeText(text, o.x + r + 3 / G.k, o.y); ctx.fillStyle = ink; ctx.fillText(text, o.x + r + 3 / G.k, o.y);
  }
  ctx.restore();
};

/* ---------- link ---------- */
function renderLink(){
  const v = $('#view-link');
  if (!v.dataset.ready) {
    v.innerHTML = `<div class="link-layout"><div>
       <div class="toolbar" style="margin-bottom:8px"><input id="cq" type="search" placeholder="Lọc khái niệm…" style="flex:1;padding:6px 9px;border:1px solid var(--axis);border-radius:7px;background:var(--raised)"></div>
       <div class="toolbar" style="margin-bottom:8px"><select id="ccat"><option value="">Mọi nhóm</option>${Object.keys(CAT_VN).map(k => `<option value="${k}">${esc(CAT_VN[k])}</option>`).join('')}</select>
         <select id="csort"><option value="count">Nhiều điều khoản nhất</option><option value="az">A → Z</option><option value="cross">Phủ nhiều văn bản</option></select>
         <label class="chk"><input type="checkbox" id="cstop" checked> Ẩn khái niệm chung</label></div>
       <div class="clist" id="clist"></div></div>
       <div id="cmain"></div></div>`;
    v.dataset.ready = '1';
    $('#cq').addEventListener('input', e => { state.cSearch = e.target.value; renderLinkList(); });
    $('#ccat').addEventListener('change', e => { state.cCat = e.target.value; renderLinkList(); });
    $('#csort').addEventListener('change', e => { state.cSort = e.target.value; renderLinkList(); });
    $('#cstop').addEventListener('change', e => { state.cHideStop = e.target.checked; renderLinkList(); });
    $('#clist').addEventListener('click', e => { const it = e.target.closest('.citem'); if (it) selectConcept(+it.dataset.j); });
  }
  if (state.concept === null) state.concept = C.filter(c => !c.stop).sort((a,b) => b.nodes.size - a.nodes.size)[0]?.j ?? 0;
  renderLinkList(); renderConceptMain();
}
function renderLinkList(){
  const q = fold(state.cSearch.trim());
  let list = C.filter(c => (!state.cHideStop || !c.stop) && (!state.cCat || c.cat === state.cCat) && (!q || fold(c.label + ' ' + c.aliases.join(' ') + ' ' + c.id).includes(q)));
  const cross = c => conceptDocs(c.j).size;
  list.sort(state.cSort === 'az' ? (a,b) => a.label.localeCompare(b.label,'vi') : state.cSort === 'cross' ? (a,b) => cross(b) - cross(a) || b.nodes.size - a.nodes.size : (a,b) => b.nodes.size - a.nodes.size);
  $('#clist').innerHTML = list.slice(0, 400).map(c => { const ds = conceptDocs(c.j); return `<div class="citem${c.j === state.concept ? ' sel' : ''}" data-j="${c.j}"><span class="nm" title="${esc(c.label)}">${esc(c.label)}</span><span>${DOCS.map(d => docDot(d.i, !ds.has(d.i))).join('')}</span><span class="ct">${c.nodes.size}</span></div>`; }).join('')
    + (list.length > 400 ? `<div class="note" style="padding:8px">… ${list.length - 400} khái niệm nữa, hãy lọc thêm.</div>` : '') + (!list.length ? '<p class="empty" style="padding:8px">Không có khái niệm phù hợp.</p>' : '');
  const s = $('#clist .citem.sel'); if (s) s.scrollIntoView({block:'nearest'});
}
function renderConceptMain(){
  const j = state.concept, c = C[j]; if (c === undefined) return;
  const byDoc = DOCS.map(() => new Map());
  for (const [n, o] of c.nodes) { const a = articleOf(n); const m = byDoc[N[n].doc]; if (!m.has(a)) m.set(a, []); m.get(a).push([n, o]); }
  const co = new Map(); for (const n of c.nodes.keys()) for (const k of N[n].concepts.keys()) if (k !== j && !C[k].stop) co.set(k, (co.get(k)||0)+1);
  const top = [...co.entries()].sort((a,b) => b[1]-a[1]).slice(0, 14);
  const chip = (n, o) => { const lab = n === articleOf(n) ? 'cả Điều' : code(n).split('· ')[1].replace(/^QĐ\s*/,'').split(' ').slice(1).join(' ');
    return `<span class="chip${o.rule ? '' : ' repair'}" data-node="${n}" title="${esc(snippet(N[n].text, 220))}">${esc(lab)}${o.rule ? '' : ' <span class="k">S</span>'}</span>`; };
  $('#cmain').innerHTML = `<div class="card">
    <div class="crumbs">${esc(CAT_VN[c.cat]||c.cat)}${c.stop ? ' · khái niệm chung (stop)' : ''} · <span class="muted">${esc(c.id)}</span></div>
    <h2>${esc(c.label)}</h2>
    ${c.aliases.length ? `<div style="margin:4px 0 8px">${c.aliases.map(a => `<span class="tag" style="margin:2px">${esc(a)}</span>`).join(' ')}</div>` : ''}
    <div class="actions"><button class="btn primary" data-go="ego">Lân cận trong Graph</button></div>
    <h3>Link tới Tree theo từng quy chế (${fmt(c.nodes.size)} điều khoản)</h3>
    <div class="cols">${DOCS.map(d => { const m = byDoc[d.i]; const arts = [...m.keys()].sort((a,b) => a-b);
      return `<div class="col"><h4>${docDot(d.i)}${esc(d.number)} <span class="muted" style="font-weight:400">${arts.length} điều</span></h4>${arts.length ? arts.map(a => `<div class="art"><div class="ah" data-node="${a}">${esc(N[a].title ? snippet(N[a].title, 70) : longName(a))}</div><div>${m.get(a).sort((x,y) => x[0]-y[0]).map(([n,o]) => chip(n,o)).join('')}</div></div>`).join('') : '<p class="empty">Không xuất hiện.</p>'}</div>`; }).join('')}</div>
    <p class="note">Chip viền liền: link qua rule card · viền đứt + “S”: GT-Link repair. Bấm chip để xem văn bản gốc.</p>
    <h3>Khái niệm hay đi cùng</h3>
    <div>${top.length ? top.map(([k, v]) => `<span class="chip" data-concept="${k}">${esc(C[k].label)} <span class="k">${v}</span></span>`).join('') : '<span class="empty">Không có.</span>'}</div>
  </div>`;
}

/* ---------- global search ---------- */
const searchIndex = N.map(n => fold(code(n.i) + ' ' + longName(n.i) + ' ' + (n.title || '') + ' ' + (n.text || '').slice(0, 400)));
const conceptIndex = C.map(c => fold(c.label + ' ' + c.aliases.join(' ') + ' ' + c.id));
let resultItems = [], resultActive = -1;
function runSearch(){
  const raw = $('#q').value.trim(), box = $('#results');
  if (raw.length < 2) { box.classList.remove('open'); return; }
  const terms = fold(raw).replace(/dieu/g,'d.').split(/\s+/).filter(Boolean);
  const termsPlain = fold(raw).split(/\s+/).filter(Boolean);
  const match = s => termsPlain.every(t => s.includes(t)) || terms.every(t => s.includes(t));
  const cs = []; C.forEach(c => { if (match(conceptIndex[c.j])) cs.push(c.j); });
  cs.sort((a,b) => C[b].nodes.size - C[a].nodes.size);
  const ns = []; for (let i = 0; i < N.length && ns.length < 40; i++) if (match(searchIndex[i])) ns.push(i);
  const typeRank = {ARTICLE:0, CHAPTER:1, CLAUSE:2, POINT:3}; ns.sort((a,b) => (typeRank[N[a].type] ?? 4) - (typeRank[N[b].type] ?? 4) || a - b);
  resultItems = [...cs.slice(0, 8).map(j => ({kind:'concept', j})), ...ns.slice(0, 22).map(i => ({kind:'node', i}))];
  resultActive = resultItems.length ? 0 : -1;
  box.innerHTML = resultItems.map((r, k) => r.kind === 'concept'
    ? `<button data-k="${k}" class="${k === resultActive ? 'active' : ''}"><span class="tag">Khái niệm</span> ${esc(C[r.j].label)}<small>${esc(CAT_VN[C[r.j].cat]||'')} · ${C[r.j].nodes.size} điều khoản</small></button>`
    : `<button data-k="${k}" class="${k === resultActive ? 'active' : ''}">${docDot(N[r.i].doc)}${esc(longName(r.i))}<small>${esc(snippet(heading(r.i), 120))}</small></button>`).join('') || '<div class="empty" style="padding:8px">Không tìm thấy.</div>';
  box.classList.add('open');
}
function pickResult(k){
  const r = resultItems[k]; if (!r) return; $('#results').classList.remove('open');
  if (r.kind === 'concept') selectConcept(r.j, state.tab === 'overview' || state.tab === 'tree' ? {tab:'link'} : {});
  else { revealInTree(r.i); selectNode(r.i, state.tab === 'overview' || state.tab === 'link' ? {tab:'tree'} : {}); }
}
$('#q').addEventListener('input', runSearch);
$('#q').addEventListener('keydown', e => {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); resultActive = Math.max(0, Math.min(resultItems.length - 1, resultActive + (e.key === 'ArrowDown' ? 1 : -1))); document.querySelectorAll('#results button').forEach((b,k) => b.classList.toggle('active', k === resultActive)); }
  if (e.key === 'Enter') pickResult(resultActive);
  if (e.key === 'Escape') $('#results').classList.remove('open');
});
$('#results').addEventListener('click', e => { const b = e.target.closest('button[data-k]'); if (b) pickResult(+b.dataset.k); });
document.addEventListener('click', e => { if (!e.target.closest('.search')) $('#results').classList.remove('open'); });

/* ---------- theme & boot ---------- */
$('#theme').addEventListener('click', () => {
  const root = document.documentElement, dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  root.dataset.theme = dark ? 'light' : 'dark'; try { localStorage.setItem('tgl-theme', root.dataset.theme); } catch (e) {}
  G.draw();
});
try { const t = localStorage.getItem('tgl-theme'); if (t) document.documentElement.dataset.theme = t; } catch (e) {}
matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => G.draw());
$('#subtitle').textContent = `${P.releases.graphV3} · ${DOCS.map(d => d.short).join(' · ')}`;
initExpanded(); renderOverview(); renderDetail();
const start = (location.hash || '').slice(1); setTab(['overview','tree','graph','link'].includes(start) ? start : 'overview');
</script>
</body>
</html>
"""
