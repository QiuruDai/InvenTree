#!/usr/bin/env python3
# ruff: noqa: RUF001, RUF002, RUF003, D415
"""把 glossary.tsv 生成为可批注、可导出审阅结果的单文件 glossary.html。

用法：
  python localization/zh_Hans/tools/build_glossary_html.py
  python localization/zh_Hans/tools/build_glossary_html.py --tsv custom.tsv -o custom.html
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

LOCALIZATION_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TSV = LOCALIZATION_DIR / 'glossary.tsv'
DEFAULT_HTML = LOCALIZATION_DIR / 'glossary.html'
COLUMNS = [
    'id',
    'category',
    'en',
    'current_fe',
    'current_be',
    'context',
    'proposal',
    'rationale',
    'alt',
    'priority',
    'change_note',
]

TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root {
    --bg: #f5f6f8;
    --panel: #ffffff;
    --ink: #1f2937;
    --muted: #5b6472;
    --line: #d8dee6;
    --accent: #1d6f5f;
    --accent-soft: #e8f4f1;
    --ok-bg: #e7f6ec; --ok-ink: #1c6b3a;
    --diff-bg: #fff4de; --diff-ink: #8a5600;
    --revise-bg: #e9f0ff; --revise-ink: #2857a8;
    --miss-bg: #fdeaea; --miss-ink: #a12b2b;
    --hi-bg: #fde8e8; --hi-ink: #a32424;
    --mid-bg: #fff1dc; --mid-ink: #8a5600;
    --lo-bg: #edf0f4; --lo-ink: #4b5563;
    --radius: 10px;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB",
      "Microsoft YaHei", "Noto Sans SC", "Segoe UI", sans-serif;
    font-size: 15px;
    line-height: 1.6;
  }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 0 18px 60px; }
  header.hero {
    padding: 26px 18px 12px;
    max-width: 1180px;
    margin: 0 auto;
  }
  header.hero h1 { margin: 0 0 6px; font-size: 24px; letter-spacing: .01em; }
  .subtitle { color: var(--muted); font-size: 13.5px; }
  .intro {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 14px 18px;
    margin: 14px 0 10px;
    font-size: 13.5px;
  }
  .intro ul { margin: 6px 0 0; padding-left: 20px; }
  .intro li { margin: 3px 0; }
  .legend { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; align-items: center; }
  .toolbar {
    position: sticky; top: 0; z-index: 20;
    background: rgba(245, 246, 248, .94);
    backdrop-filter: blur(6px);
    border-bottom: 1px solid var(--line);
    padding: 10px 0;
    margin-bottom: 8px;
  }
  .toolbar-inner {
    max-width: 1180px; margin: 0 auto; padding: 0 18px;
    display: flex; flex-wrap: wrap; gap: 8px 10px; align-items: center;
  }
  .toolbar input[type="search"] {
    flex: 1 1 220px; min-width: 180px;
    padding: 7px 10px; border: 1px solid var(--line); border-radius: 7px;
    font-size: 14px; background: #fff;
  }
  .toolbar select {
    padding: 7px 8px; border: 1px solid var(--line); border-radius: 7px;
    font-size: 13.5px; background: #fff;
  }
  .toolbar label.chk { font-size: 13px; display: inline-flex; gap: 4px; align-items: center; user-select: none; }
  button {
    font: inherit; font-size: 13.5px;
    padding: 7px 11px; border-radius: 7px;
    border: 1px solid var(--line); background: #fff; color: var(--ink);
    cursor: pointer;
  }
  button:hover { border-color: #b7c0ca; }
  button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
  button.primary:hover { filter: brightness(1.06); }
  button.ghost { background: transparent; }
  .progress { font-size: 13px; color: var(--muted); white-space: nowrap; }
  .saved { font-size: 12px; color: #7a8491; }
  section.category { margin-top: 22px; }
  section.category > h2 {
    font-size: 17px; margin: 0 0 8px; padding: 6px 0 6px 10px;
    border-left: 4px solid var(--accent);
  }
  .term-card {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 16px 18px 12px;
    margin: 10px 0;
    box-shadow: 0 1px 2px rgba(15, 23, 42, .03);
  }
  .term-card.decided { border-left: 4px solid var(--accent); }
  .term-card[data-decision="defer"] { border-left: 4px solid #b08a2e; }
  .term-card.needs-review { border-left: 4px solid #c2571a; }
  .term-card.needs-review.decided { border-left: 4px solid var(--accent); }
  .review-banner {
    background: #fff8ee; border: 1px solid #f0d6ad; border-radius: var(--radius);
    padding: 11px 14px; margin: 12px 0 4px; font-size: 13.5px;
  }
  .review-banner .banner-title { font-weight: 600; margin-bottom: 6px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .review-banner .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip {
    display: inline-block; text-decoration: none; color: #6b3200;
    background: #ffe8d6; border: 1px solid #efc89f; border-radius: 999px;
    padding: 1px 9px; font-size: 12.5px;
  }
  .chip:hover { background: #ffdcc2; }
  .v2-help {
    background: #fff8ee; border: 1px solid #f0d6ad; border-radius: 8px;
    padding: 8px 12px; margin: 6px 0 10px; font-size: 13.5px;
  }
  .prior-box {
    background: #f7f8fa; border: 1px dashed #cfd7e0; border-radius: 7px;
    padding: 6px 10px; margin: 7px 0; font-size: 13px; color: #3f4a57;
  }
  .change-note {
    background: #fff6e8; border-left: 3px solid #d08a2e; border-radius: 4px;
    padding: 6px 10px; margin: 7px 0; font-size: 13.5px;
  }
  .review-reason { color: #9a3e00; font-size: 13px; margin: 4px 0 6px; }
  .b-needs { background: #ffe8d6; color: #9a3e00; }
  .b-confirmed { background: var(--ok-bg); color: var(--ok-ink); }
  .term-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; }
  .tid { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; color: var(--muted); }
  .en { font-weight: 700; font-size: 16.5px; }
  .badge {
    display: inline-block; font-size: 12px; line-height: 1.5;
    padding: 1px 8px; border-radius: 999px; white-space: nowrap;
  }
  .b-ok { background: var(--ok-bg); color: var(--ok-ink); }
  .b-diff { background: var(--diff-bg); color: var(--diff-ink); }
  .b-revise { background: var(--revise-bg); color: var(--revise-ink); }
  .b-miss { background: var(--miss-bg); color: var(--miss-ink); }
  .p-高 { background: var(--hi-bg); color: var(--hi-ink); }
  .p-中 { background: var(--mid-bg); color: var(--mid-ink); }
  .p-低 { background: var(--lo-bg); color: var(--lo-ink); }
  .current-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 8px 0; }
  .current-box {
    background: #f8fafb; border: 1px solid #e3e8ee; border-radius: 7px;
    padding: 6px 10px; font-size: 14px;
  }
  .current-box .k { display: block; font-size: 11.5px; color: var(--muted); }
  .kv { margin: 6px 0; }
  .kv .k { color: var(--muted); font-size: 13px; }
  .proposal {
    display: inline-block; background: var(--accent-soft); color: #134e43;
    border-radius: 6px; padding: 2px 9px; font-weight: 700; font-size: 15px;
  }
  .alt { color: var(--muted); font-size: 13px; margin-left: 8px; }
  .context { margin: 6px 0; }
  .rationale { color: #404a58; font-size: 13.5px; margin: 4px 0 8px; }
  .review-row {
    margin-top: 8px; padding-top: 10px; border-top: 1px dashed #dde3ea;
    display: flex; flex-wrap: wrap; gap: 6px 14px; align-items: center;
  }
  .review-row .opts { display: flex; flex-wrap: wrap; gap: 4px 12px; }
  .review-row label.opt { display: inline-flex; gap: 4px; align-items: center; font-size: 13.5px; cursor: pointer; }
  input[type="text"].custom { padding: 5px 8px; border: 1px solid var(--line); border-radius: 6px; font-size: 14px; min-width: 220px; }
  input[type="text"].custom:disabled { background: #f1f3f5; color: #9aa3ad; }
  textarea.comment {
    width: 100%; margin-top: 8px; min-height: 38px; resize: vertical;
    border: 1px solid var(--line); border-radius: 7px; padding: 7px 9px;
    font: inherit; font-size: 13.5px; background: #fff;
  }
  .global-note { margin-top: 26px; background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 14px 18px; }
  .global-note h2 { font-size: 16px; margin: 0 0 6px; }
  .global-note textarea { width: 100%; min-height: 90px; border: 1px solid var(--line); border-radius: 7px; padding: 8px; font: inherit; font-size: 14px; }
  .footer { color: var(--muted); font-size: 12px; margin-top: 24px; }
  .empty-hint { color: var(--muted); padding: 20px 4px; }
  .toast {
    position: fixed; right: 18px; bottom: 18px; z-index: 50;
    background: #1f2937; color: #fff; padding: 9px 13px; border-radius: 8px;
    font-size: 13px; opacity: 0; transition: opacity .2s; pointer-events: none;
  }
  .toast.show { opacity: .92; }
  @media (max-width: 720px) {
    .current-grid { grid-template-columns: 1fr; }
    header.hero h1 { font-size: 20px; }
  }
  @media print {
    .toolbar, .toast { display: none !important; }
    body { background: #fff; }
    .term-card { break-inside: avoid; box-shadow: none; }
    input, textarea { border: 1px solid #999 !important; }
  }
</style>
</head>
<body>
<header class="hero">
  <h1>__TITLE__</h1>
  <div class="subtitle">基于 <code>__BRANCH__</code>（InvenTree 1.7.8）· 共 __COUNT__ 个术语 · 数据版本 __VERSION__ · 生成于 __GENERATED_AT__<span id="review-meta"></span></div>
  <div class="intro">
    <div id="v2-help"></div>
    <strong>怎么审阅：</strong>
    <ul>
      <li>每个术语在下方选择：<strong>采纳建议</strong> / <strong>维持现状</strong> / <strong>自定义译文</strong> / <strong>暂缓讨论</strong>，需要说明就写批注。</li>
      <li>批注自动保存在当前浏览器（localStorage），刷新不丢失；全部审完点右上角 <strong>导出审阅结果 (JSON)</strong> 把文件发回即可（也可导出 TSV）。</li>
      <li><strong>现状</strong>中 <code>—</code> 表示该目录没有这个 msgid 或译文为空；显示为英文原文表示未翻译。</li>
      <li>优先级：<span class="badge p-高">高</span> 影响大/明显误译，建议先看；<span class="badge p-中">中</span> 建议修订或前后端不一致；<span class="badge p-低">低</span> 大多已一致，快速确认即可。</li>
      <li>标注 <span class="badge b-needs">本轮需复审</span> 的条目建议重点看；标注 <span class="badge b-confirmed">沿用上轮决定</span> 的条目已按你上轮审阅预填，可随时修改。</li>
      <li>本页由 <code>tools/build_glossary_html.py</code> 从 <code>glossary.tsv</code> 生成，请勿直接改 HTML；术语变更请改 TSV 后重新生成。</li>
    </ul>
    <div class="legend">
      <span class="badge b-ok">现状符合建议</span>
      <span class="badge b-diff">前后端不一致</span>
      <span class="badge b-revise">建议修订</span>
      <span class="badge b-miss">缺条目 / 未翻译</span>
    </div>
  </div>
</header>

<div class="toolbar">
  <div class="toolbar-inner">
    <input id="search" type="search" placeholder="搜索：英文 / 现状 / 建议 / 场景（如 Shipment）">
    <select id="filter-category" aria-label="分类"></select>
    <select id="filter-priority" aria-label="优先级">
      <option value="">全部优先级</option>
      <option value="高">高优先级</option>
      <option value="中">中优先级</option>
      <option value="低">低优先级</option>
    </select>
    <label class="chk"><input id="only-review" type="checkbox"> 只看本轮需复审</label>
    <label class="chk"><input id="only-unreviewed" type="checkbox"> 只看未审</label>
    <label class="chk"><input id="only-nonok" type="checkbox"> 只看非一致项</label>
    <span id="progress" class="progress"></span>
    <button id="btn-bulk-accept" type="button" title="把所有「现状符合建议」的未审项一键标为采纳">一致项标为采纳</button>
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
  <div id="review-banner" class="review-banner" hidden></div>
  <main id="app"></main>
  <div class="global-note">
    <h2>整体意见 / 术语表未覆盖的问题</h2>
    <textarea id="global-note" placeholder="例如：某个词的整体取舍、风格偏好、希望批量检查的文案类别等"></textarea>
  </div>
  <div class="footer">
    数据来源：<code>localization/zh_Hans/glossary.tsv</code> · 生成脚本：<code>localization/zh_Hans/tools/build_glossary_html.py</code>
  </div>
</div>
<div id="toast" class="toast"></div>

<script id="glossary-data" type="application/json">__DATA_JSON__</script>
<script>
(function () {
  'use strict';

  var DATA = JSON.parse(document.getElementById('glossary-data').textContent);
  var TERMS = DATA.terms || [];
  var STORAGE_KEY = 'inventree-zh-glossary-review::' + DATA.version;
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
    var el = $('#toast');
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('show'); }, 1800);
  }

  function hasSavedState() {
    return Object.keys(state.items).length > 0 || !!state.globalNote ||
      $all('textarea.comment, input.custom, input[type="radio"]:checked').length > 0;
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
    } catch (e) {
      console.warn('读取本地批注失败', e);
    }
    // 首次打开带审阅上下文的 v2 页面：对无需复审的条目预填上轮决定
    if (DATA.review && DATA.review.used) {
      TERMS.forEach(function (t) {
        if (!t.needs_review && t.prior) {
          state.items[t.id] = {
            decision: t.prior.decision || '',
            custom: t.prior.custom || '',
            comment: t.prior.comment || ''
          };
        }
      });
      if (DATA.review.globalNote) state.globalNote = DATA.review.globalNote;
      return false;
    }
    return false;
  }

  function saveState(silent) {
    state.globalNote = $('#global-note').value;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        savedAt: new Date().toISOString(),
        globalNote: state.globalNote,
        items: state.items
      }));
      var el = $('#saved');
      if (el) {
        var d = new Date();
        el.textContent = '已自动保存 ' + d.toLocaleTimeString('zh-CN', { hour12: false });
      }
    } catch (e) {
      console.warn('写入本地批注失败', e);
    }
  }

  function itemState(id) {
    if (!state.items[id]) state.items[id] = { decision: '', custom: '', comment: '' };
    return state.items[id];
  }

  function classify(t) {
    var fe = t.current_fe, be = t.current_be, prop = t.proposal;
    function missing(v) { return !v || v === '—'; }
    function untranslated(v) { return v && v === t.en; }
    if (untranslated(fe) || untranslated(be)) return { cls: 'miss', text: '未翻译' };
    if (fe === prop && be === prop) return { cls: 'ok', text: '现状符合建议' };
    if (missing(fe) || missing(be)) return { cls: 'miss', text: '缺条目 / 未翻译' };
    if (fe !== be) return { cls: 'diff', text: '前后端不一致' };
    return { cls: 'revise', text: '建议修订' };
  }

  function labels() {
    var cats = [];
    TERMS.forEach(function (t) { if (cats.indexOf(t.category) === -1) cats.push(t.category); });
    return cats;
  }

  function priorHtml(t) {
    if (!t.prior) return '';
    var d = t.prior.decision;
    var label = t.prior.decision_label || DECISION_LABEL[d] || '未审';
    if (d === 'custom') {
      label = '自定义译文「' + (t.prior.custom || '') + '」';
    } else if (d === 'keep') {
      label = '维持现状';
    } else if (d === 'accept') {
      label = '采纳建议';
    } else if (d === 'defer') {
      label = '暂缓讨论';
    }
    var parts = ['<strong>上轮审阅：</strong>' + esc(label)];
    if (t.prior.comment) parts.push('批注：' + esc(t.prior.comment));
    if (t.prior.proposal && t.prior.proposal !== t.proposal) {
      parts.push('上轮建议：' + esc(t.prior.proposal));
    }
    if (t.prior.final && t.prior.final !== t.proposal) {
      parts.push('上轮定稿：' + esc(t.prior.final));
    }
    return '<div class="prior-box">' + parts.join('；') + '</div>';
  }

  function cardHtml(t) {
    var c = classify(t);
    var st = state.items[t.id] || { decision: '', custom: '', comment: '' };
    var checked = function (v) { return st.decision === v ? ' checked' : ''; };
    var customDisabled = st.decision === 'custom' ? '' : ' disabled';
    var reviewBadge = '';
    if (DATA.review && DATA.review.used) {
      reviewBadge = t.needs_review
        ? '<span class="badge b-needs">本轮需复审</span>'
        : '<span class="badge b-confirmed">沿用上轮决定</span>';
    }
    var changeNote = '';
    if (t.change_note) {
      changeNote = '<div class="change-note"><strong>本轮修订说明：</strong>' + esc(t.change_note) + '</div>';
    }
    var reviewReason = '';
    if (t.needs_review && t.review_reason) {
      reviewReason = '<div class="review-reason"><strong>复审提示：</strong>' + esc(t.review_reason) + '</div>';
    }
    return '' +
      '<article class="term-card' + (st.decision ? ' decided' : '') + (t.needs_review ? ' needs-review' : '') + '"' +
        ' id="card-' + esc(t.id) + '"' +
        ' data-id="' + esc(t.id) + '" data-category="' + esc(t.category) + '"' +
        ' data-priority="' + esc(t.priority) + '" data-status="' + esc(c.cls) + '"' +
        ' data-needs-review="' + (t.needs_review ? '1' : '0') + '"' +
        ' data-decision="' + esc(st.decision || '') + '">' +
        '<div class="term-head">' +
          '<span class="tid">' + esc(t.id) + '</span>' +
          '<span class="en">' + esc(t.en) + '</span>' +
          '<span class="badge b-' + esc(c.cls) + '">' + esc(c.text) + '</span>' +
          '<span class="badge p-' + esc(t.priority) + '">' + esc(t.priority) + '优先级</span>' +
          reviewBadge +
        '</div>' +
        priorHtml(t) +
        changeNote +
        '<div class="current-grid">' +
          '<div class="current-box"><span class="k">前端现状（messages.po）</span>' + esc(t.current_fe) + '</div>' +
          '<div class="current-box"><span class="k">后端现状（django.po）</span>' + esc(t.current_be) + '</div>' +
        '</div>' +
        '<div class="kv context"><span class="k">使用场景：</span>' + esc(t.context) + '</div>' +
        '<div class="kv"><span class="k">建议译文：</span><span class="proposal">' + esc(t.proposal) + '</span>' +
          (t.alt && t.alt !== '—' ? '<span class="alt">备选：' + esc(t.alt) + '</span>' : '') +
        '</div>' +
        '<div class="rationale"><span class="k">理由：</span>' + esc(t.rationale) + '</div>' +
        reviewReason +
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

  function renderReviewMeta() {
    if (!DATA.review || !DATA.review.used) return;
    var reviewTerms = TERMS.filter(function (t) { return t.needs_review; });
    var confirmed = TERMS.length - reviewTerms.length;
    var meta = $('#review-meta');
    if (meta) {
      var when = (DATA.review.exportedAt || '').slice(0, 16).replace('T', ' ');
      meta.textContent = ' · 已融合 ' + when + ' 的审阅意见';
    }
    var help = $('#v2-help');
    if (help) {
      help.className = 'v2-help';
      help.innerHTML = '<strong>本轮修订稿说明：</strong>共 ' + TERMS.length + ' 项，其中 <strong>' +
        reviewTerms.length + ' 项需复审</strong>（橙色左边框 + <span class="badge b-needs">本轮需复审</span>，见下方汇总），其余 ' +
        confirmed + ' 项沿用你上轮的决定并已预填，可随时修改；无异议时直接导出即可。';
    }
    var banner = $('#review-banner');
    if (banner) {
      banner.hidden = false;
      var html = '<div class="banner-title">本轮需复审 ' + reviewTerms.length + ' 项' +
        '<button id="btn-show-review" type="button">只看本轮需复审</button></div><div class="chips">';
      reviewTerms.forEach(function (t) {
        html += '<a class="chip" href="#card-' + esc(t.id) + '" title="' + esc(t.review_reason) + '">' +
          esc(t.id) + ' · ' + esc(t.en) + '</a>';
      });
      html += '</div>';
      banner.innerHTML = html;
      var btn = $('#btn-show-review');
      if (btn) {
        btn.addEventListener('click', function () {
          $('#only-review').checked = true;
          applyFilters();
          window.scrollTo({ top: 0, behavior: 'smooth' });
        });
      }
    }
  }

  function render() {
    var app = $('#app');
    var html = '';
    labels().forEach(function (cat) {
      var list = TERMS.filter(function (t) { return t.category === cat; });
      html += '<section class="category" data-category="' + esc(cat) + '">' +
        '<h2>' + esc(cat) + ' <span class="muted" style="font-weight:400;font-size:13px;color:#5b6472">（' + list.length + ' 项）</span></h2>';
      list.forEach(function (t) { html += cardHtml(t); });
      html += '</section>';
    });
    app.innerHTML = html;
    var sel = $('#filter-category');
    var opts = '<option value="">全部分类</option>';
    labels().forEach(function (cat) { opts += '<option value="' + esc(cat) + '">' + esc(cat) + '</option>'; });
    sel.innerHTML = opts;
    $('#global-note').value = state.globalNote || '';
    renderReviewMeta();
    updateProgress();
    applyFilters();
  }

  function updateProgress() {
    var decided = 0;
    TERMS.forEach(function (t) {
      var st = state.items[t.id];
      if (st && st.decision) decided += 1;
    });
    var el = $('#progress');
    if (el) el.textContent = '已审 ' + decided + ' / ' + TERMS.length;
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

  function applyFilters() {
    var q = ($('#search').value || '').trim().toLowerCase();
    var cat = $('#filter-category').value;
    var pri = $('#filter-priority').value;
    var onlyReview = $('#only-review').checked;
    var onlyUnreviewed = $('#only-unreviewed').checked;
    var onlyNonOk = $('#only-nonok').checked;
    var visible = 0;

    TERMS.forEach(function (t) {
      var card = document.getElementById('card-' + t.id);
      if (!card) return;
      var st = state.items[t.id] || {};
      var hay = [t.id, t.en, t.current_fe, t.current_be, t.context, t.proposal, t.rationale, t.alt, t.change_note]
        .join(' ').toLowerCase();
      var match = true;
      if (q && hay.indexOf(q) === -1) match = false;
      if (cat && t.category !== cat) match = false;
      if (pri && t.priority !== pri) match = false;
      if (onlyReview && !t.needs_review) match = false;
      if (onlyUnreviewed && st.decision) match = false;
      if (onlyNonOk && card.getAttribute('data-status') === 'ok') match = false;
      card.hidden = !match;
      if (match) visible += 1;
    });

    $all('section.category').forEach(function (sec) {
      var any = Array.prototype.slice.call(sec.querySelectorAll('.term-card')).some(function (c) { return !c.hidden; });
      sec.hidden = !any;
    });
    var hint = $('#empty-hint');
    if (visible === 0) {
      if (!hint) {
        hint = document.createElement('div');
        hint.id = 'empty-hint';
        hint.className = 'empty-hint';
        hint.textContent = '没有符合当前筛选条件的术语。';
        $('#app').appendChild(hint);
      }
    } else if (hint) {
      hint.remove();
    }
  }

  function finalTranslation(t, st) {
    if (!st) return '';
    if (st.decision === 'accept') return t.proposal;
    if (st.decision === 'custom') return st.custom || '';
    if (st.decision === 'keep') return t.current_fe !== '—' ? t.current_fe : (t.current_be !== '—' ? t.current_be : '');
    return '';
  }

  var DECISION_LABEL = {
    accept: '采纳建议',
    keep: '维持现状',
    custom: '自定义译文',
    defer: '暂缓讨论',
    unreviewed: '未审'
  };

  function buildExport() {
    var items = TERMS.map(function (t) {
      var st = state.items[t.id] || {};
      return {
        id: t.id,
        category: t.category,
        priority: t.priority,
        en: t.en,
        proposal: t.proposal,
        current_fe: t.current_fe,
        current_be: t.current_be,
        decision: st.decision || 'unreviewed',
        decision_label: DECISION_LABEL[st.decision || 'unreviewed'],
        custom: st.custom || '',
        comment: st.comment || '',
        final: finalTranslation(t, st)
      };
    });
    var decided = items.filter(function (i) { return i.decision !== 'unreviewed'; }).length;
    return {
      glossaryVersion: DATA.version,
      source: 'localization/zh_Hans/glossary.tsv',
      exportedAt: new Date().toISOString(),
      summary: { total: items.length, decided: decided },
      globalNote: $('#global-note').value || '',
      items: items
    };
  }

  function download(filename, text, mime) {
    var blob = new Blob([text], { type: mime + ';charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function stamp() {
    var d = new Date();
    function p(n) { return String(n).padStart(2, '0'); }
    return d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '-' +
      p(d.getHours()) + p(d.getMinutes()) + p(d.getSeconds());
  }

  function exportJson() {
    var data = buildExport();
    download('zh_Hans_glossary_review_' + stamp() + '.json', JSON.stringify(data, null, 2), 'application/json');
    toast('已导出 JSON 审阅结果');
  }

  function exportTsv() {
    var data = buildExport();
    function clean(v) { return String(v == null ? '' : v).replace(/\t/g, ' ').replace(/\r?\n/g, ' '); }
    var lines = ['id\ten\tdecision\tfinal\tcomment'];
    data.items.forEach(function (i) {
      lines.push([i.id, i.en, i.decision_label, i.final, i.comment].map(clean).join('\t'));
    });
    download('zh_Hans_glossary_review_' + stamp() + '.tsv', lines.join('\n') + '\n', 'text/tab-separated-values');
    toast('已导出 TSV 审阅结果');
  }

  function importJsonFile(file) {
    var reader = new FileReader();
    reader.onload = function () {
      try {
        var parsed = JSON.parse(String(reader.result));
        var items = parsed.items;
        if (!items) throw new Error('缺少 items 字段');
        if (hasSavedState() && !confirm('导入会覆盖当前浏览器里已保存的批注，是否继续？')) return;
        var next = {};
        var list = Array.isArray(items) ? items : Object.keys(items).map(function (k) {
          return Object.assign({ id: k }, items[k]);
        });
        list.forEach(function (it) {
          if (!it || !it.id) return;
          next[it.id] = {
            decision: it.decision === 'unreviewed' ? '' : (it.decision || ''),
            custom: it.custom || '',
            comment: it.comment || ''
          };
        });
        state.items = next;
        state.globalNote = parsed.globalNote || '';
        render();
        saveState();
        toast('已导入 ' + list.length + ' 条审阅记录');
      } catch (e) {
        alert('导入失败：' + e.message);
      }
    };
    reader.readAsText(file, 'utf-8');
  }

  function bindEvents() {
    document.addEventListener('change', function (ev) {
      var el = ev.target;
      if (!el) return;
      if (el.type === 'radio' && el.name && el.name.indexOf('decision-') === 0) {
        var id = el.name.slice('decision-'.length);
        var st = itemState(id);
        st.decision = el.value;
        updateCardUI(id);
        if (el.value === 'custom') {
          var input = document.querySelector('input.custom[data-id="' + id + '"]');
          if (input) input.focus();
        }
        saveState();
        updateProgress();
        applyFilters();
      } else if (el.id === 'file-import' && el.files && el.files[0]) {
        importJsonFile(el.files[0]);
        el.value = '';
      } else if (el.id === 'filter-category' || el.id === 'filter-priority' ||
                 el.id === 'only-review' || el.id === 'only-unreviewed' || el.id === 'only-nonok') {
        applyFilters();
      }
    });

    document.addEventListener('input', function (ev) {
      var el = ev.target;
      if (!el) return;
      if (el.classList && el.classList.contains('custom')) {
        var id = el.getAttribute('data-id');
        var st = itemState(id);
        st.custom = el.value;
        if (el.value && st.decision !== 'custom') {
          var radio = document.querySelector('input[name="decision-' + id + '"][value="custom"]');
          if (radio) {
            radio.checked = true;
            st.decision = 'custom';
            updateCardUI(id);
            updateProgress();
          }
        }
        saveState();
      } else if (el.classList && el.classList.contains('comment')) {
        var id2 = el.getAttribute('data-id');
        itemState(id2).comment = el.value;
        saveState();
      } else if (el.id === 'search') {
        applyFilters();
      } else if (el.id === 'global-note') {
        state.globalNote = el.value;
        saveState();
      }
    });

    $('#btn-bulk-accept').addEventListener('click', function () {
      var changed = 0;
      TERMS.forEach(function (t) {
        if (classify(t).cls !== 'ok') return;
        var st = itemState(t.id);
        if (st.decision) return;
        st.decision = 'accept';
        changed += 1;
      });
      if (changed) {
        render();
        saveState();
        toast('已把 ' + changed + ' 个「现状符合建议」的术语标为采纳');
      } else {
        toast('没有可一键采纳的未审术语');
      }
    });

    $('#btn-export-json').addEventListener('click', exportJson);
    $('#btn-export-tsv').addEventListener('click', exportTsv);
    $('#btn-import').addEventListener('click', function () { $('#file-import').click(); });
    $('#btn-print').addEventListener('click', function () { window.print(); });
    $('#btn-reset').addEventListener('click', function () {
      if (!hasSavedState()) { toast('当前没有可清空的批注'); return; }
      if (!confirm('确定清空当前浏览器中保存的全部术语批注吗？此操作不可恢复。')) return;
      state.items = {};
      state.globalNote = '';
      try { localStorage.removeItem(STORAGE_KEY); } catch (e) { /* ignore */ }
      render();
      toast('已清空本页批注');
    });
  }

  var hadSaved = loadState();
  render();
  bindEvents();
  if (!hadSaved && DATA.review && DATA.review.used) {
    saveState();
  } else {
    $('#saved').textContent = '批注自动保存在本浏览器（localStorage）';
  }
})();
</script>
</body>
</html>
"""


def load_tsv(path: Path) -> list[dict[str, str]]:
    """读取 glossary.tsv 并返回术语字典列表。"""
    lines = path.read_text(encoding='utf-8').splitlines()
    header: list[str] | None = None
    terms: list[dict[str, str]] = []
    for lineno, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        parts = line.split('\t')
        if header is None:
            header = parts
            if header != COLUMNS:
                raise SystemExit(
                    f'{path}:{lineno}: 表头应为 {COLUMNS}，实际为 {header}'
                )
            continue
        # 行尾为空的 change_note 列可省略（避免行尾制表符被 pre-commit 清除）
        if len(parts) == len(COLUMNS) - 1:
            parts.append('')
        if len(parts) != len(COLUMNS):
            raise SystemExit(f'{path}:{lineno}: 列数 {len(parts)} != {len(COLUMNS)}')
        terms.append(dict(zip(COLUMNS, parts, strict=True)))
    if header is None:
        raise SystemExit(f'{path}: 空文件')
    return terms


def load_review(path: Path) -> dict:
    """读取审阅导出 JSON 并校验其包含 items 字段。"""
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or 'items' not in data:
        raise SystemExit(f'{path}: 不是有效的审阅导出 JSON（缺少 items）')
    return data


def enrich_with_prior(terms: list[dict[str, str]], review: dict | None) -> dict:
    """把上一轮审阅导出叠加到术语上，计算每项是否需要本轮复审。"""
    if not review:
        for t in terms:
            t['prior'] = None
            t['needs_review'] = False
            t['review_reason'] = ''
        return {'used': False}

    prior_items = {
        it['id']: it
        for it in review.get('items', [])
        if isinstance(it, dict) and it.get('id')
    }
    for t in terms:
        p = prior_items.get(t['id'])
        if p is None:
            t['prior'] = None
            t['needs_review'] = True
            t['review_reason'] = '新增术语，请复审'
            continue
        t['prior'] = {
            'decision': p.get('decision', 'unreviewed'),
            'decision_label': p.get('decision_label', ''),
            'custom': p.get('custom', ''),
            'comment': p.get('comment', ''),
            'final': p.get('final', ''),
            'proposal': p.get('proposal', ''),
        }
        decision = t['prior']['decision']
        prop_changed = t['proposal'] != t['prior']['proposal']
        final_differs = (t['prior']['final'] or '') != t['proposal']
        if decision in ('defer', 'unreviewed'):
            needs_review = True
            review_reason = (
                '上轮暂缓，本轮已修订方案，请复审'
                if prop_changed
                else '上轮暂缓，请复审确认（理由/备选已补充）'
            )
        elif prop_changed or final_differs:
            needs_review = True
            if decision in ('custom', 'keep') and t['proposal'] == t['prior']['final']:
                review_reason = f'已按你的意见更新为「{t["proposal"]}」，请确认'
            elif decision in ('custom', 'keep'):
                review_reason = '已按你的自定义译文并结合统一排版规范调整，请确认'
            else:
                review_reason = '建议译文有修订，请复审'
        else:
            needs_review = False
            review_reason = ''
        t['needs_review'] = needs_review
        t['review_reason'] = review_reason

    return {
        'used': True,
        'source': review.get('source', ''),
        'exportedAt': review.get('exportedAt', ''),
        'glossaryVersion': review.get('glossaryVersion', ''),
        'globalNote': review.get('globalNote', ''),
        'needsReviewCount': sum(1 for t in terms if t['needs_review']),
        'confirmedCount': sum(1 for t in terms if not t['needs_review']),
    }


def main(argv: list[str] | None = None) -> int:
    """命令行入口：读取术语表与可选审阅 JSON，生成单文件 HTML。"""
    parser = argparse.ArgumentParser(
        description='glossary.tsv -> glossary.html（自包含审阅页）'
    )
    parser.add_argument('--tsv', type=Path, default=DEFAULT_TSV)
    parser.add_argument('-o', '--output', type=Path, default=DEFAULT_HTML)
    parser.add_argument(
        '--review',
        type=Path,
        default=None,
        help='上一轮审阅导出的 JSON（如 localization/zh_Hans/reviews/glossary-review-*.json）',
    )
    parser.add_argument('--title', default='InvenTree 简体中文术语表 · 审阅稿 v2')
    parser.add_argument('--branch', default='i18n/zh-hans-local（stable 1.7.8）')
    args = parser.parse_args(argv)

    terms = load_tsv(args.tsv)
    review = load_review(args.review) if args.review else None
    review_meta = enrich_with_prior(terms, review)
    version = hashlib.sha1(args.tsv.read_bytes()).hexdigest()[:10]
    data = {
        'version': version,
        'generatedAt': datetime.now().isoformat(timespec='seconds'),
        'review': review_meta,
        'terms': terms,
    }
    data_json = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    html = (
        TEMPLATE
        .replace('__TITLE__', args.title)
        .replace('__BRANCH__', args.branch)
        .replace('__COUNT__', str(len(terms)))
        .replace('__VERSION__', version)
        .replace('__GENERATED_AT__', datetime.now().strftime('%Y-%m-%d %H:%M'))
        .replace('__DATA_JSON__', data_json)
    )
    args.output.write_text(html, encoding='utf-8')
    extra = ''
    if review_meta.get('used'):
        extra = (
            f'；需复审 {review_meta["needsReviewCount"]} 项，'
            f'沿用上轮决定 {review_meta["confirmedCount"]} 项'
        )
    print(f'已生成 {args.output}（{len(terms)} 个术语，数据版本 {version}{extra}）')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
