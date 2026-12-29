#!/usr/bin/env python3
# ruff: noqa: RUF001, RUF002, D415
"""把译文优化提案 JSON 生成为可批注的 translation_review.html（自包含审阅页）。

用法：
  python localization/zh_Hans/tools/build_translation_review.py
  python localization/zh_Hans/tools/build_translation_review.py \
      --proposals localization/zh_Hans/reviews/translation-proposals-2026-12-25.json \
      -o localization/zh_Hans/translation_review.html
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

LOCALIZATION_DIR = Path(__file__).resolve().parents[1]
DEFAULT_PROPOSALS = (
    LOCALIZATION_DIR / 'reviews' / 'translation-pending-review-2026-12-25.json'
)
DEFAULT_HTML = LOCALIZATION_DIR / 'translation_review.html'

TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root {
    --bg: #f5f6f8; --panel: #fff; --ink: #1f2937; --muted: #5b6472; --line: #d8dee6;
    --accent: #1d6f5f; --accent-soft: #e8f4f1;
    --ok-bg: #e7f6ec; --ok-ink: #1c6b3a;
    --diff-bg: #fff4de; --diff-ink: #8a5600;
    --revise-bg: #e9f0ff; --revise-ink: #2857a8;
    --new-bg: #eef8f2; --new-ink: #14532d;
    --old-bg: #f6f7f9; --old-ink: #4b5563;
    --cat1-bg: #e9f0ff; --cat1-ink: #2857a8;
    --cat2-bg: #f3ecff; --cat2-ink: #5b34a6;
    --cat3-bg: #fdeaea; --cat3-ink: #a12b2b;
    --cat4-bg: #e7f6ec; --cat4-ink: #1c6b3a;
    --cat5-bg: #edf0f4; --cat5-ink: #4b5563;
    --radius: 10px;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB",
      "Microsoft YaHei", "Noto Sans SC", "Segoe UI", sans-serif; font-size: 14.5px; line-height: 1.55; }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 0 18px 60px; }
  header.hero { padding: 24px 18px 10px; max-width: 1180px; margin: 0 auto; }
  header.hero h1 { margin: 0 0 6px; font-size: 23px; }
  .subtitle { color: var(--muted); font-size: 13px; }
  .intro { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius);
    padding: 13px 18px; margin: 12px 0 8px; font-size: 13.5px; }
  .intro ul { margin: 6px 0 0; padding-left: 20px; }
  .intro li { margin: 3px 0; }
  .legend { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 9px; align-items: center; }
  .toolbar { position: sticky; top: 0; z-index: 20; background: rgba(245,246,248,.94);
    backdrop-filter: blur(6px); border-bottom: 1px solid var(--line); padding: 9px 0; margin-bottom: 6px; }
  .toolbar-inner { max-width: 1180px; margin: 0 auto; padding: 0 18px;
    display: flex; flex-wrap: wrap; gap: 7px 9px; align-items: center; }
  .toolbar input[type="search"] { flex: 1 1 220px; min-width: 170px; padding: 7px 10px;
    border: 1px solid var(--line); border-radius: 7px; font-size: 14px; background: #fff; }
  .toolbar select { padding: 7px 8px; border: 1px solid var(--line); border-radius: 7px; font-size: 13px; background: #fff; }
  .toolbar label.chk { font-size: 13px; display: inline-flex; gap: 4px; align-items: center; user-select: none; }
  button { font: inherit; font-size: 13px; padding: 7px 10px; border-radius: 7px;
    border: 1px solid var(--line); background: #fff; color: var(--ink); cursor: pointer; }
  button:hover { border-color: #b7c0ca; }
  button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
  button.primary:hover { filter: brightness(1.06); }
  button.ghost { background: transparent; }
  .progress { font-size: 13px; color: var(--muted); white-space: nowrap; }
  .saved { font-size: 12px; color: #7a8491; }
  section.category { margin-top: 20px; }
  section.category > h2 { font-size: 16.5px; margin: 0 0 6px; padding: 5px 0 5px 10px; border-left: 4px solid var(--accent); }
  .card { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius);
    padding: 12px 15px 9px; margin: 8px 0; box-shadow: 0 1px 2px rgba(15,23,42,.03); }
  .card.decided { border-left: 4px solid var(--accent); }
  .card[data-decision="defer"] { border-left: 4px solid #b08a2e; }
  .card-head { display: flex; flex-wrap: wrap; gap: 6px 8px; align-items: center; margin-bottom: 5px; }
  .tid { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11.5px; color: var(--muted); }
  .badge { display: inline-block; font-size: 11.5px; line-height: 1.5; padding: 1px 7px; border-radius: 999px; white-space: nowrap; }
  .c-both { background: #e9f0ff; color: #2857a8; }
  .c-frontend { background: #e8f4f1; color: #1d6f5f; }
  .c-backend { background: #fff1dc; color: #8a5600; }
  .cat-术语统一 { background: var(--cat1-bg); color: var(--cat1-ink); }
  .cat-前后端统一 { background: var(--cat2-bg); color: var(--cat2-ink); }
  .cat-补充未翻译 { background: var(--cat3-bg); color: var(--cat3-ink); }
  .cat-补充翻译 { background: var(--cat4-bg); color: var(--cat4-ink); }
  .cat-排版统一 { background: var(--cat5-bg); color: var(--cat5-ink); }
  .msgid { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12.5px; background: #f7f8fa; border: 1px solid #e6eaf0; border-radius: 6px;
    padding: 4px 8px; word-break: break-word; margin: 4px 0 6px; }
  .diff-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 6px 0; }
  .diff-box { border-radius: 7px; padding: 5px 9px; font-size: 14px; word-break: break-word; }
  .diff-box .k { display: block; font-size: 11.5px; color: var(--muted); }
  .old { background: var(--old-bg); color: var(--old-ink); border: 1px solid #e3e8ee; }
  .new { background: var(--new-bg); color: var(--new-ink); border: 1px solid #cfe8d9; font-weight: 600; }
  .meta-line { color: var(--muted); font-size: 12.5px; margin: 4px 0; }
  .refs { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; color: #7a8491; word-break: break-all; }
  .review-row { margin-top: 6px; padding-top: 8px; border-top: 1px dashed #dde3ea;
    display: flex; flex-wrap: wrap; gap: 5px 12px; align-items: center; }
  .review-row .opts { display: flex; flex-wrap: wrap; gap: 3px 11px; }
  .review-row label.opt { display: inline-flex; gap: 4px; align-items: center; font-size: 13px; cursor: pointer; }
  input[type="text"].custom { padding: 4px 7px; border: 1px solid var(--line); border-radius: 6px; font-size: 13.5px; min-width: 200px; }
  input[type="text"].custom:disabled { background: #f1f3f5; color: #9aa3ad; }
  textarea.comment { width: 100%; margin-top: 5px; min-height: 30px; resize: vertical;
    border: 1px solid var(--line); border-radius: 6px; padding: 5px 8px; font: inherit; font-size: 13px; background: #fff; }
  .global-note { margin-top: 24px; background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 13px 18px; }
  .global-note h2 { font-size: 15.5px; margin: 0 0 6px; }
  .global-note textarea { width: 100%; min-height: 80px; border: 1px solid var(--line); border-radius: 7px; padding: 8px; font: inherit; font-size: 14px; }
  .footer { color: var(--muted); font-size: 12px; margin-top: 22px; }
  .empty-hint { color: var(--muted); padding: 20px 4px; }
  .toast { position: fixed; right: 18px; bottom: 18px; z-index: 50; background: #1f2937; color: #fff;
    padding: 9px 13px; border-radius: 8px; font-size: 13px; opacity: 0; transition: opacity .2s; pointer-events: none; }
  .toast.show { opacity: .92; }
  @media (max-width: 720px) { .diff-grid { grid-template-columns: 1fr; } header.hero h1 { font-size: 19px; } }
  @media print {
    .toolbar, .toast { display: none !important; }
    body { background: #fff; }
    .card { break-inside: avoid; box-shadow: none; }
    input, textarea { border: 1px solid #999 !important; }
  }
</style>
</head>
<body>
<header class="hero">
  <h1>__TITLE__</h1>
  <div class="subtitle">基于 <code>i18n/zh-hans-local</code>（InvenTree 1.7.8）· 术语表 v2（75 项全部采纳）· 共 __COUNT__ 条提案 · 数据版本 __VERSION__ · 生成于 __GENERATED_AT__</div>
  <div class="intro">
    <strong>这页是什么：</strong>按已定稿的术语表 v2 与统一排版规范，对前后端 <code>zh_Hans</code> PO 生成的<b>译文增改提案</b>；目前<b>尚未写入 PO</b>，你审阅确认后才执行 <code>zh_overrides.py apply</code> 并提交。
    <ul>
      <li>每条展示：英文原文（msgid）、旧译文、新译文、修订类别与说明（含源码位置）。</li>
      <li>每条选择：<strong>采纳建议</strong> / <strong>维持现状</strong> / <strong>自定义译文</strong> / <strong>暂缓讨论</strong>，需要说明就写批注。</li>
      <li>批注自动保存在当前浏览器（localStorage），刷新不丢失；审完点右上角 <strong>导出审阅结果 (JSON)</strong> 发回即可（也可导出 TSV）。</li>
      <li>「当前筛选未审项全部标为采纳」会先弹出确认，只影响当前筛选出的未审条目。</li>
    </ul>
    <div class="legend">
      <span class="badge cat-术语统一">术语统一</span>
      <span class="badge cat-前后端统一">前后端统一</span>
      <span class="badge cat-补充未翻译">补充未翻译</span>
      <span class="badge cat-补充翻译">补充翻译</span>
      <span class="badge cat-排版统一">排版统一</span>
      <span class="badge c-both">双端</span>
      <span class="badge c-frontend">前端</span>
      <span class="badge c-backend">后端</span>
    </div>
  </div>
</header>

<div class="toolbar">
  <div class="toolbar-inner">
    <input id="search" type="search" placeholder="搜索：msgid / 旧译文 / 新译文 / 说明（如 库位、配送单、Pending）">
    <select id="filter-category" aria-label="类别"></select>
    <select id="filter-catalog" aria-label="目录">
      <option value="">全部目录</option>
      <option value="both">双端（both）</option>
      <option value="frontend">前端（messages.po）</option>
      <option value="backend">后端（django.po）</option>
    </select>
    <label class="chk"><input id="only-unreviewed" type="checkbox"> 只看未审</label>
    <span id="progress" class="progress"></span>
    <button id="btn-bulk-accept" type="button" title="仅把当前筛选出的未审条目标为采纳（会弹窗确认）">筛选结果标为采纳</button>
    <button id="btn-export-json" class="primary" type="button">导出审阅结果 (JSON)</button>
    <button id="btn-export-tsv" type="button">导出 TSV</button>
    <button id="btn-import" type="button">导入 JSON</button>
    <input id="file-import" type="file" accept=".json,application/json" hidden>
    <button id="btn-print" type="button">打印</button>
    <button id="btn-reset" class="ghost" type="button">清空批注</button>
    <span id="saved" class="saved"></span>
  </div>
</div>

<div class="wrap">
  <main id="app"></main>
  <div class="global-note">
    <h2>整体意见 / 未覆盖的问题</h2>
    <textarea id="global-note" placeholder="例如：某类译文的统一风格、希望进一步检查的页面/模块等"></textarea>
  </div>
  <div class="footer">
    数据来源：<code>localization/zh_Hans/overrides.tsv</code> · 提案档案：<code>localization/zh_Hans/reviews/translation-proposals-2026-12-25.json</code> · 生成脚本：<code>localization/zh_Hans/tools/build_translation_review.py</code>
  </div>
</div>
<div id="toast" class="toast"></div>

<script id="proposal-data" type="application/json">__DATA_JSON__</script>
<script>
(function () {
  'use strict';
  var DATA = JSON.parse(document.getElementById('proposal-data').textContent);
  var ITEMS = DATA.entries || [];
  var STORAGE_KEY = 'inventree-zh-translation-review::' + DATA.version;
  var CATS = ['术语统一', '前后端统一', '补充未翻译', '补充翻译', '排版统一'];
  var CAT_LABEL = {
    '术语统一': '术语统一（按术语表 v2 替换用词）',
    '前后端统一': '前后端统一（同一 msgid 译成同一中文）',
    '补充未翻译': '补充未翻译（原 msgstr 为空）',
    '补充翻译': '补充翻译（语言名称等）',
    '排版统一': '排版统一（标点、括号、空格、错字）'
  };
  var CATALOG_LABEL = { both: '双端', frontend: '前端', backend: '后端' };
  var state = { items: {}, globalNote: '' };
  var toastTimer = null;

  function $(sel) { return document.querySelector(sel); }
  function $all(sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(msg) {
    var el = $('#toast'); el.textContent = msg; el.classList.add('show');
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { el.classList.remove('show'); }, 1800);
  }
  function loadState() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object') {
          state.items = parsed.items || {};
          state.globalNote = parsed.globalNote || '';
          return true;
        }
      }
    } catch (e) { console.warn('读取本地批注失败', e); }
    return false;
  }
  function saveState() {
    state.globalNote = $('#global-note').value;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        savedAt: new Date().toISOString(), globalNote: state.globalNote, items: state.items
      }));
      var el = $('#saved');
      if (el) el.textContent = '已自动保存 ' + new Date().toLocaleTimeString('zh-CN', { hour12: false });
    } catch (e) { console.warn('写入本地批注失败', e); }
  }
  function hasSavedState() {
    return Object.keys(state.items).length > 0 || !!state.globalNote ||
      $all('textarea.comment, input.custom, input[type="radio"]:checked').length > 0;
  }
  function itemState(id) {
    if (!state.items[id]) state.items[id] = { decision: '', custom: '', comment: '' };
    return state.items[id];
  }
  function oldBlock(t) {
    var fe = t.old_fe, be = t.old_be;
    function show(v) { return (v === null || v === undefined || v === '') ? '（空）' : v; }
    if (fe !== null && fe !== undefined && be !== null && be !== undefined && fe !== be) {
      return '<div class="old diff-box"><span class="k">旧译文（前端）</span>' + esc(show(fe)) +
        '</div><div class="old diff-box"><span class="k">旧译文（后端）</span>' + esc(show(be)) + '</div>';
    }
    var v = (fe !== null && fe !== undefined) ? fe : be;
    return '<div class="old diff-box"><span class="k">旧译文</span>' + esc(show(v)) + '</div>';
  }
  function cardHtml(t) {
    var st = state.items[t.id] || { decision: '', custom: '', comment: '' };
    var checked = function (v) { return st.decision === v ? ' checked' : ''; };
    var customDisabled = st.decision === 'custom' ? '' : ' disabled';
    var hasTwoOld = t.old_fe !== null && t.old_fe !== undefined && t.old_be !== null && t.old_be !== undefined && t.old_fe !== t.old_be;
    return '' +
      '<article class="card' + (st.decision ? ' decided' : '') + '" id="card-' + esc(t.id) + '"' +
        ' data-id="' + esc(t.id) + '" data-category="' + esc(t.category) + '"' +
        ' data-catalog="' + esc(t.catalog) + '" data-decision="' + esc(st.decision || '') + '">' +
        '<div class="card-head">' +
          '<span class="tid">' + esc(t.id) + '</span>' +
          '<span class="badge c-' + esc(t.catalog) + '">' + esc(CATALOG_LABEL[t.catalog] || t.catalog) + '</span>' +
          '<span class="badge cat-' + esc(t.category) + '">' + esc(t.category) + '</span>' +
        '</div>' +
        '<div class="msgid">' + esc(t.msgid) + '</div>' +
        '<div class="diff-grid' + (hasTwoOld ? ' three' : '') + '">' + oldBlock(t) +
          '<div class="new diff-box"><span class="k">建议新译文</span>' + esc(t.new) + '</div>' +
        '</div>' +
        '<div class="meta-line"><strong>说明：</strong>' + esc(t.note) + '</div>' +
        (t.refs && t.refs.length ? '<div class="refs">源码：' + esc(t.refs.join(' · ')) + '</div>' : '') +
        '<div class="review-row">' +
          '<div class="opts">' +
            '<label class="opt"><input type="radio" name="decision-' + esc(t.id) + '" value="accept"' + checked('accept') + '> 采纳建议</label>' +
            '<label class="opt"><input type="radio" name="decision-' + esc(t.id) + '" value="keep"' + checked('keep') + '> 维持现状</label>' +
            '<label class="opt"><input type="radio" name="decision-' + esc(t.id) + '" value="custom"' + checked('custom') + '> 自定义译文</label>' +
            '<label class="opt"><input type="radio" name="decision-' + esc(t.id) + '" value="defer"' + checked('defer') + '> 暂缓讨论</label>' +
          '</div>' +
          '<input type="text" class="custom" data-id="' + esc(t.id) + '" placeholder="自定义译文（选择“自定义译文”后填写）"' +
            ' value="' + esc(st.custom) + '"' + customDisabled + '>' +
        '</div>' +
        '<textarea class="comment" data-id="' + esc(t.id) + '" placeholder="批注（可选）">' + esc(st.comment) + '</textarea>' +
      '</article>';
  }
  function render() {
    var app = $('#app');
    var html = '';
    var cats = [];
    ITEMS.forEach(function (t) { if (cats.indexOf(t.category) === -1) cats.push(t.category); });
    cats.sort(function (a, b) { return CATS.indexOf(a) - CATS.indexOf(b); });
    cats.forEach(function (cat) {
      var list = ITEMS.filter(function (t) { return t.category === cat; });
      html += '<section class="category" data-category="' + esc(cat) + '">' +
        '<h2>' + esc(CAT_LABEL[cat] || cat) + ' <span style="font-weight:400;font-size:13px;color:#5b6472">（' + list.length + ' 条）</span></h2>';
      list.forEach(function (t) { html += cardHtml(t); });
      html += '</section>';
    });
    app.innerHTML = html;
    var sel = $('#filter-category');
    var opts = '<option value="">全部类别</option>';
    cats.forEach(function (cat) { opts += '<option value="' + esc(cat) + '">' + esc(cat) + '</option>'; });
    sel.innerHTML = opts;
    $('#global-note').value = state.globalNote || '';
    updateProgress();
    applyFilters();
  }
  function updateProgress() {
    var decided = 0;
    ITEMS.forEach(function (t) { var st = state.items[t.id]; if (st && st.decision) decided += 1; });
    var el = $('#progress'); if (el) el.textContent = '已审 ' + decided + ' / ' + ITEMS.length;
  }
  function updateCardUI(id) {
    var card = document.getElementById('card-' + id);
    if (!card) return;
    var st = state.items[id] || {};
    card.classList.toggle('decided', !!st.decision);
    card.setAttribute('data-decision', st.decision || '');
    var custom = card.querySelector('input.custom');
    if (custom) custom.disabled = st.decision !== 'custom';
  }
  function visibleItems() {
    return ITEMS.filter(function (t) {
      var card = document.getElementById('card-' + t.id);
      return card && !card.hidden;
    });
  }
  function applyFilters() {
    var q = ($('#search').value || '').trim().toLowerCase();
    var cat = $('#filter-category').value;
    var catl = $('#filter-catalog').value;
    var onlyUnreviewed = $('#only-unreviewed').checked;
    var visible = 0;
    ITEMS.forEach(function (t) {
      var card = document.getElementById('card-' + t.id);
      if (!card) return;
      var st = state.items[t.id] || {};
      var hay = [t.id, t.msgid, t.old_fe || '', t.old_be || '', t.new, t.note, t.category, t.catalog, (t.refs || []).join(' ')]
        .join(' ').toLowerCase();
      var match = true;
      if (q && hay.indexOf(q) === -1) match = false;
      if (cat && t.category !== cat) match = false;
      if (catl && t.catalog !== catl) match = false;
      if (onlyUnreviewed && st.decision) match = false;
      card.hidden = !match;
      if (match) visible += 1;
    });
    $all('section.category').forEach(function (sec) {
      var any = Array.prototype.slice.call(sec.querySelectorAll('.card')).some(function (c) { return !c.hidden; });
      sec.hidden = !any;
    });
    var hint = $('#empty-hint');
    if (visible === 0) {
      if (!hint) {
        hint = document.createElement('div'); hint.id = 'empty-hint'; hint.className = 'empty-hint';
        hint.textContent = '没有符合当前筛选条件的条目。'; $('#app').appendChild(hint);
      }
    } else if (hint) { hint.remove(); }
  }
  function finalTranslation(t, st) {
    if (!st) return '';
    if (st.decision === 'accept') return t.new;
    if (st.decision === 'custom') return st.custom || '';
    if (st.decision === 'keep') {
      if (t.old_fe !== null && t.old_fe !== undefined) return t.old_fe;
      return t.old_be || '';
    }
    return '';
  }
  var DECISION_LABEL = { accept: '采纳建议', keep: '维持现状', custom: '自定义译文', defer: '暂缓讨论', unreviewed: '未审' };
  function buildExport() {
    var items = ITEMS.map(function (t) {
      var st = state.items[t.id] || {};
      return {
        id: t.id, catalog: t.catalog, category: t.category, msgid: t.msgid,
        old_fe: t.old_fe, old_be: t.old_be, new: t.new, note: t.note,
        decision: st.decision || 'unreviewed',
        decision_label: DECISION_LABEL[st.decision || 'unreviewed'],
        custom: st.custom || '', comment: st.comment || '',
        final: finalTranslation(t, st)
      };
    });
    var decided = items.filter(function (i) { return i.decision !== 'unreviewed'; }).length;
    return {
      proposalVersion: DATA.version,
      source: 'localization/zh_Hans/reviews/translation-proposals-2026-12-25.json',
      exportedAt: new Date().toISOString(),
      summary: { total: items.length, decided: decided },
      globalNote: $('#global-note').value || '',
      items: items
    };
  }
  function download(filename, text, mime) {
    var blob = new Blob([text], { type: mime + ';charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a'); a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }
  function stamp() {
    var d = new Date(); function p(n) { return String(n).padStart(2, '0'); }
    return d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '-' + p(d.getHours()) + p(d.getMinutes()) + p(d.getSeconds());
  }
  function exportJson() {
    download('zh_Hans_translation_review_' + stamp() + '.json', JSON.stringify(buildExport(), null, 2), 'application/json');
    toast('已导出 JSON 审阅结果');
  }
  function exportTsv() {
    var data = buildExport();
    function clean(v) { return String(v == null ? '' : v).replace(/\t/g, ' ').replace(/\r?\n/g, ' '); }
    var lines = ['id\tcatalog\tcategory\tmsgid\told\tnew\tdecision\tfinal\tcomment'];
    data.items.forEach(function (i) {
      var old = (i.old_fe !== null && i.old_fe !== undefined) ? i.old_fe : (i.old_be || '');
      lines.push([i.id, i.catalog, i.category, i.msgid, old, i.new, i.decision_label, i.final, i.comment].map(clean).join('\t'));
    });
    download('zh_Hans_translation_review_' + stamp() + '.tsv', lines.join('\n') + '\n', 'text/tab-separated-values');
    toast('已导出 TSV 审阅结果');
  }
  function importJsonFile(file) {
    var reader = new FileReader();
    reader.onload = function () {
      try {
        var parsed = JSON.parse(String(reader.result));
        if (!parsed.items) throw new Error('缺少 items 字段');
        if (hasSavedState() && !confirm('导入会覆盖当前浏览器里已保存的批注，是否继续？')) return;
        var next = {};
        var list = Array.isArray(parsed.items) ? parsed.items : Object.keys(parsed.items).map(function (k) {
          return Object.assign({ id: k }, parsed.items[k]);
        });
        list.forEach(function (it) {
          if (!it || !it.id) return;
          next[it.id] = { decision: it.decision === 'unreviewed' ? '' : (it.decision || ''), custom: it.custom || '', comment: it.comment || '' };
        });
        state.items = next; state.globalNote = parsed.globalNote || '';
        render(); saveState();
        toast('已导入 ' + list.length + ' 条审阅记录');
      } catch (e) { alert('导入失败：' + e.message); }
    };
    reader.readAsText(file, 'utf-8');
  }
  function bindEvents() {
    document.addEventListener('change', function (ev) {
      var el = ev.target; if (!el) return;
      if (el.type === 'radio' && el.name && el.name.indexOf('decision-') === 0) {
        var id = el.name.slice('decision-'.length);
        itemState(id).decision = el.value;
        updateCardUI(id);
        if (el.value === 'custom') { var input = document.querySelector('input.custom[data-id="' + id + '"]'); if (input) input.focus(); }
        saveState(); updateProgress(); applyFilters();
      } else if (el.id === 'file-import' && el.files && el.files[0]) {
        importJsonFile(el.files[0]); el.value = '';
      } else if (el.id === 'filter-category' || el.id === 'filter-catalog' || el.id === 'only-unreviewed') {
        applyFilters();
      }
    });
    document.addEventListener('input', function (ev) {
      var el = ev.target; if (!el) return;
      if (el.classList && el.classList.contains('custom')) {
        var id = el.getAttribute('data-id'); var st = itemState(id); st.custom = el.value;
        if (el.value && st.decision !== 'custom') {
          var radio = document.querySelector('input[name="decision-' + id + '"][value="custom"]');
          if (radio) { radio.checked = true; st.decision = 'custom'; updateCardUI(id); updateProgress(); }
        }
        saveState();
      } else if (el.classList && el.classList.contains('comment')) {
        itemState(el.getAttribute('data-id')).comment = el.value; saveState();
      } else if (el.id === 'search') { applyFilters(); }
      else if (el.id === 'global-note') { state.globalNote = el.value; saveState(); }
    });
    $('#btn-bulk-accept').addEventListener('click', function () {
      var targets = visibleItems().filter(function (t) { var st = state.items[t.id]; return !(st && st.decision); });
      if (!targets.length) { toast('当前筛选结果里没有未审条目'); return; }
      if (!confirm('将把当前筛选出的 ' + targets.length + ' 条未审记录全部标为“采纳建议”，是否继续？')) return;
      targets.forEach(function (t) { itemState(t.id).decision = 'accept'; });
      render(); saveState();
      toast('已标为采纳 ' + targets.length + ' 条');
    });
    $('#btn-export-json').addEventListener('click', exportJson);
    $('#btn-export-tsv').addEventListener('click', exportTsv);
    $('#btn-import').addEventListener('click', function () { $('#file-import').click(); });
    $('#btn-print').addEventListener('click', function () { window.print(); });
    $('#btn-reset').addEventListener('click', function () {
      if (!hasSavedState()) { toast('当前没有可清空的批注'); return; }
      if (!confirm('确定清空当前浏览器中保存的全部译文审阅批注吗？此操作不可恢复。')) return;
      state.items = {}; state.globalNote = '';
      try { localStorage.removeItem(STORAGE_KEY); } catch (e) { /* ignore */ }
      render(); toast('已清空本页批注');
    });
  }
  var hadSaved = loadState();
  render();
  bindEvents();
  $('#saved').textContent = hadSaved ? '已恢复本浏览器保存的批注' : '批注自动保存在本浏览器（localStorage）';
})();
</script>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    """命令行入口：读取提案 JSON，生成译文审阅单文件 HTML。"""
    parser = argparse.ArgumentParser(
        description='translation-proposals JSON -> translation_review.html'
    )
    parser.add_argument('--proposals', type=Path, default=DEFAULT_PROPOSALS)
    parser.add_argument('-o', '--output', type=Path, default=DEFAULT_HTML)
    parser.add_argument(
        '--title', default='InvenTree 简体中文译文待确认项（2026-12-25）'
    )
    args = parser.parse_args(argv)

    data = json.loads(args.proposals.read_text(encoding='utf-8'))
    if 'entries' not in data:
        raise SystemExit(f'{args.proposals}: 缺少 entries')
    entries = data['entries']
    version = hashlib.sha1(
        json.dumps(entries, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()[:10]
    payload = {
        'version': version,
        'generatedAt': datetime.now().isoformat(timespec='seconds'),
        'entries': entries,
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')
    html = (
        TEMPLATE
        .replace('__TITLE__', args.title)
        .replace('__COUNT__', str(len(entries)))
        .replace('__VERSION__', version)
        .replace('__GENERATED_AT__', datetime.now().strftime('%Y-%m-%d %H:%M'))
        .replace('__DATA_JSON__', data_json)
    )
    args.output.write_text(html, encoding='utf-8')
    print(f'已生成 {args.output}（{len(entries)} 条提案，数据版本 {version}）')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
