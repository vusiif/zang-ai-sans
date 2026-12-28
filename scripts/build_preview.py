#!/usr/bin/env python3
"""生成纯本地、零外链单文件 HTML 火星文交互预览器（export/preview.html）。

从仓库单一信源自动打包:
  - export/dictionary.json        （单字一对一词库）
  - export/split_dictionary.json  （分级拆字词库）
  - pipeline/decorations.py       （花纹、饰框、分隔符与组合预设）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.decorations import (  # noqa: E402
    COMBO_PRESETS,
    FRAMES,
    GLYPH_DECORATIONS,
    SEPARATORS,
    _DOWN_MARKS,
    _MID_MARKS,
    _UP_MARKS,
)

HTML_TEMPLATE = r"""<!DOCTYPE html>
<!--
  Design Constraint Brief (Workflow B):
  - Primary: Live source input, large rendered Martian-text stage (with font-stack switcher), and single primary action (Copy Result).
  - Secondary: Quick combo presets and 3 composable pipeline groups (Single-char, Split-char, Glyph Decoration + Frame).
  - Tertiary: Per-character transformation inspector and dictionary metadata badges.
  - Palette: Warm paper neutral (#F7F5F0 / #FFFFFF / #1C1917 / #57534E / #78716C), vermilion ink accent (#B91C1C / #991B1B), 4px spacing scale, WCAG AA contrast >= 4.5:1.
-->
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>zang-ai-sans · 火星文组合工坊</title>
<style>
  :root {
    --bg-canvas: #f7f5f0;
    --bg-surface: #ffffff;
    --bg-subtle: #f1eee8;
    --border-default: #e2ddd4;
    --border-strong: #c9c1b4;
    --text-primary: #1c1917;
    --text-secondary: #57534e;
    --text-muted: #78716c;
    --accent: #b91c1c;
    --accent-hover: #991b1b;
    --accent-soft: #fef2f2;
    --accent-border: #fecaca;
    --radius-sm: 6px;
    --radius-md: 10px;
    --font-ui: "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", system-ui, -apple-system, sans-serif;
    --font-mono: ui-monospace, "Cascadia Code", Consolas, monospace;
    --stage-font: "Microsoft YaHei", "Segoe UI", "Segoe UI Symbol", sans-serif;
  }

  * { box-sizing: border-box; }

  body {
    margin: 0;
    background: var(--bg-canvas);
    color: var(--text-primary);
    font-family: var(--font-ui);
    font-size: 14px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }

  .page {
    max-width: 1120px;
    margin: 0 auto;
    padding: 24px 20px 48px;
  }

  header {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--border-default);
    margin-bottom: 24px;
  }

  .brand {
    display: flex;
    align-items: baseline;
    gap: 12px;
  }

  h1 {
    margin: 0;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }

  .subtitle {
    color: var(--text-secondary);
    font-size: 13px;
  }

  .meta-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    font-size: 12px;
    color: var(--text-secondary);
  }

  .badge {
    background: var(--bg-surface);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-sm);
    padding: 2px 8px;
  }

  .layout {
    display: grid;
    grid-template-columns: minmax(0, 1.35fr) minmax(300px, 0.95fr);
    gap: 24px;
    align-items: start;
  }

  @media (max-width: 860px) {
    .layout { grid-template-columns: 1fr; }
  }

  .card {
    background: var(--bg-surface);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-md);
    padding: 20px;
  }

  .stack {
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .section-label {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 0 0 10px;
    font-size: 12px;
    font-weight: 600;
    color: var(--text-secondary);
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  textarea {
    width: 100%;
    min-height: 92px;
    resize: vertical;
    border: 1px solid var(--border-default);
    border-radius: var(--radius-sm);
    padding: 12px 14px;
    font-family: var(--font-ui);
    font-size: 16px;
    line-height: 1.6;
    color: var(--text-primary);
    background: var(--bg-surface);
    transition: border-color 0.15s ease;
  }

  textarea:focus {
    outline: none;
    border-color: var(--accent);
    box-shadow: 0 0 0 3px rgba(185, 28, 28, 0.12);
  }

  .quick-samples {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 10px;
  }

  .chip-btn {
    border: 1px solid var(--border-default);
    background: var(--bg-subtle);
    color: var(--text-secondary);
    border-radius: var(--radius-sm);
    padding: 4px 10px;
    font-size: 12px;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.12s ease, border-color 0.12s ease, color 0.12s ease;
  }

  .chip-btn:hover {
    border-color: var(--border-strong);
    color: var(--text-primary);
  }

  .chip-btn.active {
    background: var(--accent-soft);
    border-color: var(--accent);
    color: var(--accent-hover);
    font-weight: 600;
  }

  .stage {
    min-height: 128px;
    padding: 20px;
    border-radius: var(--radius-sm);
    background: var(--bg-subtle);
    border: 1px solid var(--border-default);
    font-family: var(--stage-font);
    font-size: 26px;
    line-height: 1.9;
    word-break: break-word;
    white-space: pre-wrap;
    color: var(--text-primary);
    user-select: all;
  }

  .stage-empty {
    color: var(--text-muted);
    font-size: 15px;
    user-select: none;
  }

  .stage-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-top: 14px;
  }

  .btn-group {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  .btn-primary {
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #ffffff;
    border-radius: var(--radius-sm);
    padding: 8px 16px;
    font-size: 14px;
    font-weight: 600;
    font-family: inherit;
    cursor: pointer;
    transition: background 0.12s ease;
  }

  .btn-primary:hover { background: var(--accent-hover); }

  .btn-secondary {
    border: 1px solid var(--border-strong);
    background: var(--bg-surface);
    color: var(--text-primary);
    border-radius: var(--radius-sm);
    padding: 7px 12px;
    font-size: 13px;
    font-weight: 500;
    font-family: inherit;
    cursor: pointer;
  }

  .btn-secondary:hover { background: var(--bg-subtle); }

  .font-select {
    border: 1px solid var(--border-default);
    background: var(--bg-surface);
    color: var(--text-primary);
    border-radius: var(--radius-sm);
    padding: 6px 10px;
    font-size: 12px;
    font-family: inherit;
  }

  .presets-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .control-group {
    padding-top: 16px;
    border-top: 1px solid var(--border-default);
  }

  .control-group:first-child {
    padding-top: 0;
    border-top: none;
  }

  .control-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 10px;
  }

  .control-row:last-child { margin-bottom: 0; }

  .control-row label {
    color: var(--text-primary);
    font-size: 13px;
    font-weight: 500;
  }

  .seg {
    display: inline-flex;
    border: 1px solid var(--border-default);
    border-radius: var(--radius-sm);
    overflow: hidden;
    background: var(--bg-subtle);
  }

  .seg button {
    border: none;
    background: transparent;
    padding: 5px 10px;
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;
    font-family: inherit;
  }

  .seg button + button {
    border-left: 1px solid var(--border-default);
  }

  .seg button.active {
    background: var(--bg-surface);
    color: var(--accent-hover);
    font-weight: 600;
  }

  .range-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 150px;
  }

  input[type="range"] {
    accent-color: var(--accent);
    width: 110px;
  }

  .val-tag {
    font-family: var(--font-mono);
    font-size: 12px;
    color: var(--text-secondary);
    min-width: 34px;
    text-align: right;
  }

  .deco-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    margin-top: 8px;
    margin-bottom: 12px;
  }

  .deco-item {
    border: 1px solid var(--border-default);
    background: var(--bg-surface);
    border-radius: var(--radius-sm);
    padding: 6px 6px 5px;
    cursor: pointer;
    text-align: center;
    font-family: inherit;
    transition: border-color 0.12s ease, background 0.12s ease;
  }

  .deco-item:hover { border-color: var(--border-strong); }

  .deco-item.active {
    background: var(--accent-soft);
    border-color: var(--accent);
  }

  .deco-glyph {
    display: block;
    font-family: var(--stage-font);
    font-size: 17px;
    line-height: 1.5;
    color: var(--text-primary);
  }

  .deco-name {
    display: block;
    font-size: 11px;
    color: var(--text-secondary);
    margin-top: 2px;
  }

  .trace-box {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    max-height: 180px;
    overflow-y: auto;
  }

  .trace-pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 8px;
    border-radius: var(--radius-sm);
    background: var(--bg-subtle);
    border: 1px solid var(--border-default);
    font-size: 12px;
  }

  .trace-orig { color: var(--text-muted); }
  .trace-out {
    font-family: var(--stage-font);
    font-size: 14px;
    color: var(--text-primary);
  }
  .trace-tag {
    font-size: 10px;
    padding: 1px 4px;
    border-radius: 4px;
    background: var(--bg-surface);
    color: var(--text-secondary);
    border: 1px solid var(--border-default);
  }
  .trace-tag.split { color: #0f766e; border-color: #99f6e4; background: #f0fdfa; }
  .trace-tag.single { color: var(--accent-hover); border-color: var(--accent-border); background: var(--accent-soft); }
  .trace-tag.emoji { color: #9a3412; border-color: #fed7aa; background: #fff7ed; }
  .trace-tag.compound { color: #3730a3; border-color: #c7d2fe; background: #eef2ff; }
  .trace-tag.kana { color: #86198f; border-color: #f5d0fe; background: #fdf4ff; }

  .check-inline {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;
  }

  footer {
    margin-top: 28px;
    padding-top: 14px;
    border-top: 1px solid var(--border-default);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    font-size: 12px;
    color: var(--text-muted);
  }
</style>
</head>
<body>
<div class="page">
  <header>
    <div class="brand">
      <h1>zang-ai-sans 火星文组合工坊</h1>
      <span class="subtitle">单字 × 拆字/合字 × 和风假名 × Emoji × 花纹（各风格层独立不冲突）</span>
    </div>
    <div class="meta-badges" id="metaBadges"></div>
  </header>

  <main class="layout">
    <section class="stack">
      <div class="card">
        <div class="section-label">
          <span>输入原文</span>
          <span id="inputCount">0 字</span>
        </div>
        <textarea id="sourceInput" placeholder="在这里输入中文，实时预览单字替换、拆字、Emoji 与花纹效果…">好想和你一起看明天的星星，还有月亮和樱花</textarea>
        <div class="quick-samples" id="quickSamples"></div>
      </div>

      <div class="card">
        <div class="section-label">
          <span>实时渲染舞台</span>
          <select id="fontSelect" class="font-select" aria-label="切换预览字体">
            <option value="yahei">微软雅黑 + Segoe 符号（Windows 默认）</option>
            <option value="simsun">宋体 + Segoe 符号（复古锐利）</option>
            <option value="system">系统默认无衬线</option>
          </select>
        </div>
        <div id="outputStage" class="stage" aria-live="polite"></div>
        <div class="stage-actions">
          <div class="btn-group">
            <button id="copyBtn" class="btn-primary" type="button">复制结果</button>
            <button id="rerollBtn" class="btn-secondary" type="button">换一批种子</button>
            <button id="resetBtn" class="btn-secondary" type="button">重置</button>
          </div>
          <span id="statusText" class="subtitle"></span>
        </div>
      </div>

      <div class="card">
        <div class="section-label">
          <span>逐字转换溯源</span>
          <span id="traceSummary"></span>
        </div>
        <div id="traceBox" class="trace-box"></div>
      </div>
    </section>

    <aside class="card stack">
      <div class="control-group">
        <div class="section-label"><span>一键组合预设</span></div>
        <div class="presets-bar" id="presetsBar"></div>
      </div>

      <div class="control-group">
        <div class="section-label"><span>1. 单字替换（own_dictionary）</span></div>
        <div class="control-row">
          <label>替换模式</label>
          <div class="seg" id="singleModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="primary">首选</button>
            <button type="button" data-val="random">多选</button>
          </div>
        </div>
        <div class="control-row">
          <label for="singleRate">替换密度</label>
          <div class="range-wrap">
            <input id="singleRate" type="range" min="0" max="100" step="5" value="100" />
            <span class="val-tag" id="singleRateVal">100%</span>
          </div>
        </div>
      </div>

      <div class="control-group">
        <div class="section-label"><span>2. 分级拆字（CHISE IDS）</span></div>
        <div class="control-row">
          <label>拆字范围</label>
          <div class="seg" id="splitModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="pure">纯独立字</button>
            <button type="button" data-val="all">含偏旁</button>
          </div>
        </div>
        <div class="control-row">
          <label for="splitRate">拆字密度</label>
          <div class="range-wrap">
            <input id="splitRate" type="range" min="0" max="100" step="5" value="25" />
            <span class="val-tag" id="splitRateVal">25%</span>
          </div>
        </div>
        <div class="control-row">
          <label class="check-inline">
            <input id="cascadeCheck" type="checkbox" />
            <span>对拆出的部件再叠加单字替换（级联模式）</span>
          </label>
        </div>
        <div class="control-row">
          <label class="check-inline">
            <input id="compoundCheck" type="checkbox" checked />
            <span>开启合字（如 不好→孬、不要→嫑、不用→甭）</span>
          </label>
        </div>
      </div>

      <div class="control-group">
        <div class="section-label"><span>3. 和风假名 &amp; 叠字（の / ぬ / 々）</span></div>
        <div class="control-row">
          <label>假名范围</label>
          <div class="seg" id="kanaModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="particle">助词+草书</button>
            <button type="button" data-val="all">含万叶字源</button>
          </div>
        </div>
        <div class="control-row">
          <label for="kanaRate">假名密度</label>
          <div class="range-wrap">
            <input id="kanaRate" type="range" min="0" max="100" step="5" value="75" />
            <span class="val-tag" id="kanaRateVal">75%</span>
          </div>
        </div>
        <div class="control-row">
          <label class="check-inline">
            <input id="iterMarkCheck" type="checkbox" checked />
            <span>叠字用 々（如 慢慢→慢々、天天→天々）</span>
          </label>
        </div>
      </div>

      <div class="control-group">
        <div class="section-label"><span>4. 象形 Emoji（Unicode CLDR）</span></div>
        <div class="control-row">
          <label>象形范围</label>
          <div class="seg" id="emojiModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="phrase">词组</button>
            <button type="button" data-val="all">词组+单字</button>
          </div>
        </div>
        <div class="control-row">
          <label for="emojiRate">替换密度</label>
          <div class="range-wrap">
            <input id="emojiRate" type="range" min="0" max="100" step="5" value="100" />
            <span class="val-tag" id="emojiRateVal">100%</span>
          </div>
        </div>
      </div>

      <div class="control-group">
        <div class="section-label"><span>5. 字符花纹（Combining Marks）</span></div>
        <div class="deco-grid" id="decoGrid"></div>
        <div class="control-row">
          <label for="decoRate">花纹密度</label>
          <div class="range-wrap">
            <input id="decoRate" type="range" min="0" max="100" step="5" value="100" />
            <span class="val-tag" id="decoRateVal">100%</span>
          </div>
        </div>
        <div class="control-row">
          <label for="frameSelect">行饰框</label>
          <select id="frameSelect" class="font-select"></select>
        </div>
        <div class="control-row">
          <label for="sepSelect">字间点缀</label>
          <select id="sepSelect" class="font-select"></select>
        </div>
      </div>
    </aside>
  </main>

  <footer>
    <span>数据全程可溯源 · GPL-3.0-or-later · 零外部火星文字表参考</span>
    <span>注：部分组合花纹在不同操作系统的回退字体下呈现略有差异，可上方切换字体栈实测</span>
  </footer>
</div>

<script>
const PAYLOAD = __PAYLOAD_JSON__;

const SAMPLES = [
  "好想和你一起看明天的星星，慢慢走也很好啊",
  "不要再说不好了，不用解释我都明白，真心对你",
  "世界这么大，我想和你天天看看月亮和樱花呢",
  "雪花彩虹配火焰，小狗猫咪一起看星星"
];

const FONT_STACKS = {
  yahei: '"Microsoft YaHei", "Segoe UI Emoji", "Segoe UI", "Segoe UI Symbol", "Arial", sans-serif',
  simsun: '"SimSun", "NSimSun", "Segoe UI Emoji", "Segoe UI", "Segoe UI Symbol", serif',
  system: 'system-ui, -apple-system, "Segoe UI Emoji", "Segoe UI", "Segoe UI Symbol", sans-serif'
};

const state = {
  preset: "zang_ai_full",
  single: "primary",
  singleRate: 1.0,
  split: "pure",
  splitRate: 0.25,
  compound: true,
  kana: "particle",
  kanaRate: 0.75,
  iterMark: true,
  emoji: "phrase",
  emojiRate: 1.0,
  cascade: false,
  deco: "chrysanthemum",
  decoRate: 1.0,
  frame: "wing_star",
  sep: "none",
  seed: 42
};

// Lightweight deterministic 32-bit FNV-1a hash (matches reproducible UX)
function detHash(seed, index, cp, salt) {
  let h = 2166136261 >>> 0;
  const s = `${seed}:${index}:${cp}:${salt}`;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return h;
}

function detFloat(seed, index, cp, salt) {
  return (detHash(seed, index, cp, salt) % 10000) / 10000;
}

function isEmojiChar(ch) {
  if (!ch) return false;
  const cp = ch.codePointAt(0);
  if (ch === "\ufe0f" || ch === "\u200d" || cp >= 0x1f000) return true;
  if ((cp >= 0x2600 && cp <= 0x27bf) || (cp >= 0x2b00 && cp <= 0x2bff)) return true;
  return false;
}

function isDecoratable(ch) {
  if (!ch || /^\s$/.test(ch) || isEmojiChar(ch)) return false;
  // Skip ASCII & CJK punctuation/brackets
  if (/[\p{P}\p{C}\p{Z}\p{M}]/u.test(ch)) return false;
  return true;
}

function decorateChar(ch, style, seed, index) {
  const spec = PAYLOAD.decorations[style];
  if (!spec || style === "none" || !isDecoratable(ch)) return ch;
  if (!spec.dynamic) return ch + spec.marks;
  const cp = ch.codePointAt(0);
  const up = PAYLOAD.marks.up;
  const mid = PAYLOAD.marks.mid;
  const down = PAYLOAD.marks.down;
  const h1 = detHash(seed, index, cp, "u1");
  const h2 = detHash(seed, index, cp, "d1");
  if (spec.dynamic === "zalgo_light") {
    return ch + up[h1 % up.length] + down[h2 % down.length];
  }
  const h3 = detHash(seed, index, cp, "m1");
  const h4 = detHash(seed, index, cp, "u2");
  const h5 = detHash(seed, index, cp, "d2");
  const marks = [up[h1 % up.length]];
  if (h4 % 2 === 0) {
    const m2 = up[h4 % up.length];
    if (m2 !== marks[0]) marks.push(m2);
  }
  if (h3 % 3 !== 0) marks.push(mid[h3 % mid.length]);
  const d1 = down[h2 % down.length];
  marks.push(d1);
  if (h5 % 2 === 0) {
    const d2 = down[h5 % down.length];
    if (d2 !== d1) marks.push(d2);
  }
  return ch + marks.join("");
}

function convertText(text) {
  const sdict = PAYLOAD.single;
  const pureSplit = PAYLOAD.split.pure;
  const radSplit = PAYLOAD.split.radical;
  const compMap = state.compound ? PAYLOAD.compound.map : {};
  const maxCompLen = PAYLOAD.compound.maxLen || 3;
  const activeKana = {};
  if (state.kana === "particle" || state.kana === "all") {
    Object.assign(activeKana, PAYLOAD.kana.particle, PAYLOAD.kana.cursive);
  }
  if (state.kana === "all") {
    for (const [k, v] of Object.entries(PAYLOAD.kana.etymology)) {
      if (!activeKana[k]) activeKana[k] = v;
    }
  }
  const phraseEmoji = (state.emoji === "phrase" || state.emoji === "all") ? PAYLOAD.emoji.phrase : {};
  const charEmoji = state.emoji === "all" ? PAYLOAD.emoji.char : {};
  const maxPhraseLen = PAYLOAD.emoji.maxPhraseLen || 4;
  const traces = [];

  function replaceKana(ch, idx) {
    const cands = activeKana[ch];
    if (!cands || cands.length === 0) return null;
    if (detFloat(state.seed, idx, ch.codePointAt(0), "kana") >= state.kanaRate) return null;
    if (state.single !== "random") return cands[0];
    return cands[detHash(state.seed, idx, ch.codePointAt(0), "kpick") % cands.length];
  }

  function replaceSingle(ch, idx, salt) {
    if (state.single === "off") return { out: ch, kind: "keep" };
    const cands = sdict[ch];
    if (!cands || cands.length === 0) return { out: ch, kind: "keep" };
    if (detFloat(state.seed, idx, ch.codePointAt(0), salt) >= state.singleRate) {
      return { out: ch, kind: "keep" };
    }
    if (state.single === "primary") return { out: cands[0], kind: "single" };
    const pick = detHash(state.seed, idx, ch.codePointAt(0), salt + "_p") % cands.length;
    return { out: cands[pick], kind: "single" };
  }

  const lines = text.split(/\r?\n/);
  const [_, leftF, rightF] = PAYLOAD.frames[state.frame] || ["", "", ""];
  const [__, sepCh] = PAYLOAD.separators[state.sep] || ["", ""];
  const outLines = [];
  let gIdx = 0;

  for (const line of lines) {
    if (!line.trim()) {
      outLines.push(line);
      continue;
    }
    const chars = Array.from(line);
    const rawUnits = [];
    let i = 0;
    while (i < chars.length) {
      gIdx++;
      let matchedComp = null;
      let matchedCompLen = 0;
      if (state.compound) {
        const limC = Math.min(maxCompLen, chars.length - i);
        for (let len = limC; len >= 2; len--) {
          const sub = chars.slice(i, i + len).join("");
          if (compMap[sub]) {
            matchedComp = compMap[sub];
            matchedCompLen = len;
            break;
          }
        }
      }
      if (matchedComp !== null) {
        const sub = chars.slice(i, i + matchedCompLen).join("");
        traces.push({ orig: sub, out: matchedComp, kind: "compound", note: "合字" });
        rawUnits.push(matchedComp);
        i += matchedCompLen;
        continue;
      }

      let matchedEmoji = null;
      let matchedLen = 0;
      if (state.emoji === "phrase" || state.emoji === "all") {
        const lim = Math.min(maxPhraseLen, chars.length - i);
        for (let len = lim; len >= 2; len--) {
          const sub = chars.slice(i, i + len).join("");
          if (phraseEmoji[sub]) {
            if (detFloat(state.seed, gIdx, sub.codePointAt(0), "emoji") < state.emojiRate) {
              const cands = phraseEmoji[sub];
              matchedEmoji = state.single !== "random"
                ? cands[0]
                : cands[detHash(state.seed, gIdx, sub.codePointAt(0), "epick") % cands.length];
              matchedLen = len;
            }
            break;
          }
        }
      }
      if (matchedEmoji !== null) {
        const sub = chars.slice(i, i + matchedLen).join("");
        traces.push({ orig: sub, out: matchedEmoji, kind: "emoji", note: "象形词" });
        for (const u of Array.from(matchedEmoji)) rawUnits.push(u);
        i += matchedLen;
        continue;
      }

      const ch = chars[i];
      if (
        state.iterMark &&
        i + 1 < chars.length &&
        chars[i + 1] === ch &&
        ch >= "\u4e00" &&
        ch <= "\u9fff"
      ) {
        const first = replaceKana(ch, gIdx) || replaceSingle(ch, gIdx, "iter").out;
        const out = first + "\u3005";
        traces.push({ orig: ch + ch, out, kind: "kana", note: "叠字" });
        rawUnits.push(first, "\u3005");
        i += 2;
        continue;
      }

      if (state.emoji === "all" && charEmoji[ch] && detFloat(state.seed, gIdx, ch.codePointAt(0), "emoji_c") < state.emojiRate) {
        const em = charEmoji[ch][0];
        traces.push({ orig: ch, out: em, kind: "emoji", note: "象形字" });
        for (const u of Array.from(em)) rawUnits.push(u);
        i++;
        continue;
      }

      const kOut = replaceKana(ch, gIdx);
      if (kOut !== null) {
        traces.push({ orig: ch, out: kOut, kind: "kana", note: "假名" });
        rawUnits.push(kOut);
        i++;
        continue;
      }

      let splitOut = null;
      let splitTier = null;
      if (state.split === "pure" && pureSplit[ch]) {
        splitOut = pureSplit[ch];
        splitTier = "pure";
      } else if (state.split === "all" && (pureSplit[ch] || radSplit[ch])) {
        splitOut = pureSplit[ch] || radSplit[ch];
        splitTier = pureSplit[ch] ? "pure" : "radical";
      }

      if (splitOut && detFloat(state.seed, gIdx, ch.codePointAt(0), "split") < state.splitRate) {
        const subChars = Array.from(splitOut).map((p, j) => {
          if (state.cascade && state.single !== "off") {
            return replaceSingle(p, gIdx * 10 + j, "cascade").out;
          }
          return p;
        });
        const joined = subChars.join("");
        traces.push({ orig: ch, out: joined, kind: "split", note: splitTier === "pure" ? "纯拆" : "偏旁拆" });
        for (const sc of subChars) rawUnits.push(sc);
      } else {
        const res = replaceSingle(ch, gIdx, "single");
        if (res.kind === "single") {
          traces.push({ orig: ch, out: res.out, kind: "single", note: "单字" });
        }
        rawUnits.push(res.out);
      }
      i++;
    }

    const decorated = rawUnits.map((u, idx2) => {
      if (state.deco !== "none" && isDecoratable(u)) {
        if (detFloat(state.seed, gIdx + idx2 + 1, u.codePointAt(0), "dr") < state.decoRate) {
          return decorateChar(u, state.deco, state.seed, gIdx + idx2 + 1);
        }
      }
      return u;
    });

    let body = "";
    for (let k = 0; k < decorated.length; k++) {
      body += decorated[k];
      if (
        sepCh &&
        k + 1 < decorated.length &&
        rawUnits[k] !== "\ufe0f" &&
        rawUnits[k + 1] !== "\ufe0f" &&
        rawUnits[k] !== "\u200d" &&
        rawUnits[k + 1] !== "\u200d" &&
        (isDecoratable(rawUnits[k]) || isEmojiChar(rawUnits[k])) &&
        (isDecoratable(rawUnits[k + 1]) || isEmojiChar(rawUnits[k + 1])) &&
        !(isEmojiChar(rawUnits[k]) && rawUnits[k] === rawUnits[k + 1])
      ) {
        body += sepCh;
      }
    }
    outLines.push(`${leftF}${body}${rightF}`);
  }

  return { text: outLines.join("\n"), traces };
}

function syncControls() {
  document.querySelectorAll("#presetsBar .chip-btn").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.val === state.preset);
  });
  document.querySelectorAll("#singleModeSeg button").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.val === state.single);
  });
  document.querySelectorAll("#splitModeSeg button").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.val === state.split);
  });
  document.querySelectorAll("#kanaModeSeg button").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.val === state.kana);
  });
  document.querySelectorAll("#emojiModeSeg button").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.val === state.emoji);
  });
  document.querySelectorAll("#decoGrid .deco-item").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.val === state.deco);
  });
  document.getElementById("singleRate").value = Math.round(state.singleRate * 100);
  document.getElementById("singleRateVal").textContent = `${Math.round(state.singleRate * 100)}%`;
  document.getElementById("splitRate").value = Math.round(state.splitRate * 100);
  document.getElementById("splitRateVal").textContent = `${Math.round(state.splitRate * 100)}%`;
  document.getElementById("kanaRate").value = Math.round(state.kanaRate * 100);
  document.getElementById("kanaRateVal").textContent = `${Math.round(state.kanaRate * 100)}%`;
  document.getElementById("iterMarkCheck").checked = state.iterMark;
  document.getElementById("emojiRate").value = Math.round(state.emojiRate * 100);
  document.getElementById("emojiRateVal").textContent = `${Math.round(state.emojiRate * 100)}%`;
  document.getElementById("decoRate").value = Math.round(state.decoRate * 100);
  document.getElementById("decoRateVal").textContent = `${Math.round(state.decoRate * 100)}%`;
  document.getElementById("cascadeCheck").checked = state.cascade;
  document.getElementById("compoundCheck").checked = state.compound;
  document.getElementById("frameSelect").value = state.frame;
  document.getElementById("sepSelect").value = state.sep;
}

function render() {
  const src = document.getElementById("sourceInput").value;
  document.getElementById("inputCount").textContent = `${Array.from(src).length} 字`;
  const stage = document.getElementById("outputStage");
  const traceBox = document.getElementById("traceBox");
  const traceSummary = document.getElementById("traceSummary");

  if (!src.trim()) {
    stage.innerHTML = '<span class="stage-empty">在上方输入任意中文，即可实时预览火星文转换与花纹渲染效果。</span>';
    traceBox.innerHTML = "";
    traceSummary.textContent = "";
    return;
  }

  const { text, traces } = convertText(src);
  stage.textContent = text;
  const nSingle = traces.filter(t => t.kind === "single").length;
  const nSplit = traces.filter(t => t.kind === "split").length;
  const nComp = traces.filter(t => t.kind === "compound").length;
  const nKana = traces.filter(t => t.kind === "kana").length;
  const nEmoji = traces.filter(t => t.kind === "emoji").length;
  traceSummary.textContent = `单字 ${nSingle} · 拆字 ${nSplit} · 合字 ${nComp} · 假名 ${nKana} · 象形 ${nEmoji} · 种子 #${state.seed}`;

  traceBox.innerHTML = "";
  for (const t of traces.slice(0, 60)) {
    const el = document.createElement("span");
    el.className = "trace-pill";
    el.innerHTML = `<span class="trace-orig">${t.orig}</span><span>→</span><span class="trace-out">${t.out}</span><span class="trace-tag ${t.kind}">${t.note}</span>`;
    traceBox.appendChild(el);
  }
}

function applyPreset(key) {
  const p = PAYLOAD.presets[key];
  if (!p) return;
  state.preset = key;
  state.single = p.single;
  state.singleRate = p.single_rate;
  state.split = p.split;
  state.splitRate = p.split_rate;
  state.compound = p.compound !== false;
  state.kana = p.kana || "off";
  state.kanaRate = p.kana_rate ?? 1.0;
  state.iterMark = Boolean(p.iter_mark);
  state.emoji = p.emoji || "off";
  state.emojiRate = p.emoji_rate ?? 1.0;
  state.cascade = Boolean(p.cascade);
  state.deco = p.deco;
  state.decoRate = p.deco_rate;
  state.frame = p.frame;
  state.sep = p.sep;
  syncControls();
  render();
}

function init() {
  const badges = document.getElementById("metaBadges");
  const nSingle = Object.keys(PAYLOAD.single).length;
  const nPure = Object.keys(PAYLOAD.split.pure).length;
  const nRad = Object.keys(PAYLOAD.split.radical).length;
  const nComp = Object.keys(PAYLOAD.compound.map).length;
  const nKana = Object.keys(PAYLOAD.kana.particle).length + Object.keys(PAYLOAD.kana.cursive).length + Object.keys(PAYLOAD.kana.etymology).length;
  const nEmP = Object.keys(PAYLOAD.emoji.phrase).length;
  const nEmC = Object.keys(PAYLOAD.emoji.char).length;
  const nDeco = Object.keys(PAYLOAD.decorations).length - 1;
  badges.innerHTML = [
    `<span class="badge">单字 ${nSingle}</span>`,
    `<span class="badge">拆字 ${nPure}+${nRad}</span>`,
    `<span class="badge">合字 ${nComp}</span>`,
    `<span class="badge">假名 ${nKana}+々</span>`,
    `<span class="badge">象形 ${nEmP}+${nEmC}</span>`,
    `<span class="badge">花纹 ${nDeco}种</span>`
  ].join("");

  const sampleBar = document.getElementById("quickSamples");
  SAMPLES.forEach((txt, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip-btn";
    b.textContent = `示例 ${i + 1}`;
    b.addEventListener("click", () => {
      document.getElementById("sourceInput").value = txt;
      render();
    });
    sampleBar.appendChild(b);
  });

  const presetsBar = document.getElementById("presetsBar");
  Object.entries(PAYLOAD.presets).forEach(([k, v]) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip-btn";
    b.dataset.val = k;
    b.textContent = v.name;
    b.addEventListener("click", () => applyPreset(k));
    presetsBar.appendChild(b);
  });

  const decoGrid = document.getElementById("decoGrid");
  Object.entries(PAYLOAD.decorations).forEach(([k, spec]) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "deco-item";
    b.dataset.val = k;
    b.title = spec.desc;
    const sampleGlyph = decorateChar("爱", k, 42, 1);
    b.innerHTML = `<span class="deco-glyph">${sampleGlyph}</span><span class="deco-name">${spec.name}</span>`;
    b.addEventListener("click", () => {
      state.preset = "";
      state.deco = k;
      syncControls();
      render();
    });
    decoGrid.appendChild(b);
  });

  const frameSel = document.getElementById("frameSelect");
  Object.entries(PAYLOAD.frames).forEach(([k, [name, lf, rf]]) => {
    const opt = document.createElement("option");
    opt.value = k;
    opt.textContent = k === "none" ? name : `${name}  ${lf}字${rf}`;
    frameSel.appendChild(opt);
  });

  const sepSel = document.getElementById("sepSelect");
  Object.entries(PAYLOAD.separators).forEach(([k, [name, ch]]) => {
    const opt = document.createElement("option");
    opt.value = k;
    opt.textContent = k === "none" ? name : `${name}（${ch}）`;
    sepSel.appendChild(opt);
  });

  document.getElementById("sourceInput").addEventListener("input", render);

  document.querySelectorAll("#singleModeSeg button").forEach(btn => {
    btn.addEventListener("click", () => {
      state.preset = "";
      state.single = btn.dataset.val;
      syncControls();
      render();
    });
  });

  document.querySelectorAll("#splitModeSeg button").forEach(btn => {
    btn.addEventListener("click", () => {
      state.preset = "";
      state.split = btn.dataset.val;
      syncControls();
      render();
    });
  });

  document.querySelectorAll("#kanaModeSeg button").forEach(btn => {
    btn.addEventListener("click", () => {
      state.preset = "";
      state.kana = btn.dataset.val;
      syncControls();
      render();
    });
  });

  document.getElementById("kanaRate").addEventListener("input", e => {
    state.preset = "";
    state.kanaRate = Number(e.target.value) / 100;
    syncControls();
    render();
  });

  document.getElementById("iterMarkCheck").addEventListener("change", e => {
    state.preset = "";
    state.iterMark = e.target.checked;
    syncControls();
    render();
  });

  document.querySelectorAll("#emojiModeSeg button").forEach(btn => {
    btn.addEventListener("click", () => {
      state.preset = "";
      state.emoji = btn.dataset.val;
      syncControls();
      render();
    });
  });

  document.getElementById("singleRate").addEventListener("input", e => {
    state.preset = "";
    state.singleRate = Number(e.target.value) / 100;
    syncControls();
    render();
  });

  document.getElementById("splitRate").addEventListener("input", e => {
    state.preset = "";
    state.splitRate = Number(e.target.value) / 100;
    syncControls();
    render();
  });

  document.getElementById("emojiRate").addEventListener("input", e => {
    state.preset = "";
    state.emojiRate = Number(e.target.value) / 100;
    syncControls();
    render();
  });

  document.getElementById("decoRate").addEventListener("input", e => {
    state.preset = "";
    state.decoRate = Number(e.target.value) / 100;
    syncControls();
    render();
  });

  document.getElementById("cascadeCheck").addEventListener("change", e => {
    state.preset = "";
    state.cascade = e.target.checked;
    syncControls();
    render();
  });

  document.getElementById("compoundCheck").addEventListener("change", e => {
    state.preset = "";
    state.compound = e.target.checked;
    syncControls();
    render();
  });

  frameSel.addEventListener("change", e => {
    state.preset = "";
    state.frame = e.target.value;
    syncControls();
    render();
  });

  sepSel.addEventListener("change", e => {
    state.preset = "";
    state.sep = e.target.value;
    syncControls();
    render();
  });

  document.getElementById("fontSelect").addEventListener("change", e => {
    document.documentElement.style.setProperty("--stage-font", FONT_STACKS[e.target.value] || FONT_STACKS.yahei);
  });

  document.getElementById("rerollBtn").addEventListener("click", () => {
    state.seed = (state.seed * 1664525 + 1013904223) % 99991;
    render();
  });

  document.getElementById("resetBtn").addEventListener("click", () => {
    state.seed = 42;
    applyPreset("zang_ai_full");
  });

  document.getElementById("copyBtn").addEventListener("click", async () => {
    const text = document.getElementById("outputStage").textContent;
    const status = document.getElementById("statusText");
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      status.textContent = "已复制到剪贴板";
      setTimeout(() => { status.textContent = ""; }, 2000);
    } catch {
      const range = document.createRange();
      range.selectNodeContents(document.getElementById("outputStage"));
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      status.textContent = "已全选，按 Ctrl+C 复制";
    }
  });

  applyPreset("zang_ai_full");
}

init();
</script>
</body>
</html>
"""


def main() -> None:
    single = json.loads((ROOT / "export" / "dictionary.json").read_text(encoding="utf-8"))
    split = json.loads((ROOT / "export" / "split_dictionary.json").read_text(encoding="utf-8"))
    compound = json.loads((ROOT / "export" / "compound_dictionary.json").read_text(encoding="utf-8"))
    kana = json.loads((ROOT / "export" / "kana_dictionary.json").read_text(encoding="utf-8"))
    emoji = json.loads((ROOT / "export" / "emoji_dictionary.json").read_text(encoding="utf-8"))
    max_phrase_len = max((len(k) for k in emoji.get("phrase", {})), default=4)
    max_comp_len = max((len(k) for k in compound), default=3)

    payload = {
        "single": single,
        "split": split,
        "compound": {
            "map": compound,
            "maxLen": max_comp_len,
        },
        "kana": kana,
        "emoji": {
            "phrase": emoji.get("phrase", {}),
            "char": emoji.get("char", {}),
            "maxPhraseLen": max_phrase_len,
        },
        "decorations": {
            k: {
                "name": v.name,
                "desc": v.desc,
                "marks": v.marks,
                "dynamic": v.dynamic,
            }
            for k, v in GLYPH_DECORATIONS.items()
        },
        "frames": FRAMES,
        "separators": SEPARATORS,
        "presets": COMBO_PRESETS,
        "marks": {
            "up": list(_UP_MARKS),
            "mid": list(_MID_MARKS),
            "down": list(_DOWN_MARKS),
        },
    }

    json_blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # Prevent closing </script> injection inside inline JSON
    json_blob = json_blob.replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", json_blob)

    out = ROOT / "export" / "preview.html"
    out.write_text(html, encoding="utf-8", newline="\n")
    size_kb = out.stat().st_size / 1024
    print(f"wrote {out.relative_to(ROOT)} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
