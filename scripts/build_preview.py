#!/usr/bin/env python3
"""生成纯本地、零外链单文件 HTML 火星文 10 层组合工坊（export/preview.html）。

从仓库单一信源自动打包全部 10 大独立风格层（各层互不冲突，自由叠加）:
  - export/dictionary.json           单字一对一词库
  - export/split_dictionary.json     分级拆字词库
  - export/compound_dictionary.json  合字词库
  - export/kana_dictionary.json      和风假名 & 叠字 々
  - export/emoji_dictionary.json     CLDR 象形 Emoji
  - export/pun_dictionary.json       谐音梗 / 中英空耳 / 数字密码 / Unihan 单字音译
  - export/abbrev_dictionary.json    Unihan 拼音首字母短语缩写 & 全量单字首字母
  - pipeline/decorations.py          Unicode 字符花纹、饰框、分隔符与 12 套组合预设
  - pipeline/text_fx.py              Typoglycemia 汉字乱序、6 套英数花体、颜文字与对称网名框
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
from pipeline.text_fx import export_js_tables  # noqa: E402

HTML_TEMPLATE = r"""<!DOCTYPE html>
<!--
  Design Constraint Brief (Workflow B):
  - Primary: Live source input, large rendered Martian-text stage (with font-stack switcher), and single primary action (Copy Result).
  - Secondary: 12 quick combo presets + organized collapsible style-layer panels covering all 10 independent non-conflicting layers.
  - Tertiary: Per-token transformation trace pills and dictionary metadata badges.
  - Palette: Warm paper neutral (#F7F5F0 / #FFFFFF / #1C1917 / #57534E / #78716C), vermilion ink accent (#B91C1C / #991B1B), 4px scale, WCAG AA contrast >= 4.5:1.
-->
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>zang-ai-sans · 火星文 10 层组合工坊</title>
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
    --stage-font: "Microsoft YaHei", "Segoe UI Emoji", "Segoe UI", "Segoe UI Symbol", sans-serif;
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
    max-width: 1180px;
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
    flex-wrap: wrap;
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
    gap: 6px;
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
    grid-template-columns: minmax(0, 1.3fr) minmax(320px, 1fr);
    gap: 24px;
    align-items: start;
  }

  @media (max-width: 900px) {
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

  .quick-samples, .presets-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 10px;
  }
  .presets-bar { margin-top: 0; }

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
    min-height: 132px;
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
    padding: 5px 10px;
    font-size: 12px;
    font-family: inherit;
    max-width: 210px;
  }

  details.layer-panel {
    border-top: 1px solid var(--border-default);
    padding-top: 12px;
  }

  details.layer-panel:first-of-type {
    border-top: none;
    padding-top: 0;
  }

  details.layer-panel summary {
    list-style: none;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 12px;
    font-weight: 600;
    color: var(--text-secondary);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 10px;
    user-select: none;
  }

  details.layer-panel summary::-webkit-details-marker { display: none; }
  details.layer-panel summary::after {
    content: "▾";
    font-size: 12px;
    color: var(--text-muted);
    transition: transform 0.15s ease;
  }
  details.layer-panel:not([open]) summary::after { transform: rotate(-90deg); }
  details.layer-panel:not([open]) summary { margin-bottom: 0; }

  .control-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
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
    padding: 4px 9px;
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;
    font-family: inherit;
  }
  .seg button + button { border-left: 1px solid var(--border-default); }
  .seg button.active {
    background: var(--bg-surface);
    color: var(--accent-hover);
    font-weight: 600;
  }

  .range-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 145px;
  }

  input[type="range"] {
    accent-color: var(--accent);
    width: 105px;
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
    margin-top: 4px;
    margin-bottom: 12px;
  }

  .deco-item {
    border: 1px solid var(--border-default);
    background: var(--bg-surface);
    border-radius: var(--radius-sm);
    padding: 5px 4px 4px;
    cursor: pointer;
    text-align: center;
    font-family: inherit;
  }
  .deco-item:hover { border-color: var(--border-strong); }
  .deco-item.active {
    background: var(--accent-soft);
    border-color: var(--accent);
  }
  .deco-glyph {
    display: block;
    font-family: var(--stage-font);
    font-size: 16px;
    line-height: 1.45;
    color: var(--text-primary);
  }
  .deco-name {
    display: block;
    font-size: 11px;
    color: var(--text-secondary);
  }

  .trace-box {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    max-height: 185px;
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
  .trace-tag.pun { color: #1d4ed8; border-color: #bfdbfe; background: #eff6ff; }
  .trace-tag.abbrev { color: #166534; border-color: #bbf7d0; background: #f0fdf4; }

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
      <h1>zang-ai-sans 火星文 10 层组合工坊</h1>
      <span class="subtitle">单字 · 拆字 · 合字 · 和风假名 · Emoji · 谐音空耳 · 拼音缩写 · 乱序 · 英数花体 · 花纹包装</span>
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
        <textarea id="sourceInput" placeholder="输入任意中文，自由叠加 10 种风格层实时预览…">大步流星，看看你的，笑死我了，我爱你一生一世，好想和你一起看星星</textarea>
        <div class="quick-samples" id="quickSamples"></div>
      </div>

      <div class="card">
        <div class="section-label">
          <span>实时渲染舞台</span>
          <select id="fontSelect" class="font-select" aria-label="切换预览字体">
            <option value="yahei">微软雅黑 + Segoe Emoji/Symbol</option>
            <option value="simsun">宋体 + Segoe Emoji/Symbol</option>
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
          <span>逐项转换溯源</span>
          <span id="traceSummary"></span>
        </div>
        <div id="traceBox" class="trace-box"></div>
      </div>
    </section>

    <aside class="card stack" style="gap: 14px;">
      <div>
        <div class="section-label"><span>一键组合预设（12 套）</span></div>
        <div class="presets-bar" id="presetsBar"></div>
      </div>

      <details class="layer-panel" open>
        <summary>1. 谐音梗 / 中英空耳 &amp; 拼音缩写</summary>
        <div class="control-row">
          <label>谐音梗</label>
          <div class="seg" id="punModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="phrase">词组空耳</button>
            <button type="button" data-val="all">含单字音译</button>
          </div>
        </div>
        <div class="control-row">
          <label for="punRate">谐音密度</label>
          <div class="range-wrap">
            <input id="punRate" type="range" min="0" max="100" step="5" value="100" />
            <span class="val-tag" id="punRateVal">100%</span>
          </div>
        </div>
        <div class="control-row">
          <label>拼音缩写</label>
          <div class="seg" id="abbrevModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="phrase">热梗词组</button>
            <button type="button" data-val="all">含单字首字母</button>
          </div>
        </div>
        <div class="control-row">
          <label for="abbrevRate">缩写密度</label>
          <div class="range-wrap">
            <input id="abbrevRate" type="range" min="0" max="100" step="5" value="100" />
            <span class="val-tag" id="abbrevRateVal">100%</span>
          </div>
        </div>
      </details>

      <details class="layer-panel" open>
        <summary>2. 单字替换 · 拆字 · 合字</summary>
        <div class="control-row">
          <label>单字替换</label>
          <div class="seg" id="singleModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="primary">首选</button>
            <button type="button" data-val="random">多选</button>
          </div>
        </div>
        <div class="control-row">
          <label for="singleRate">单字密度</label>
          <div class="range-wrap">
            <input id="singleRate" type="range" min="0" max="100" step="5" value="45" />
            <span class="val-tag" id="singleRateVal">45%</span>
          </div>
        </div>
        <div class="control-row">
          <label>分级拆字</label>
          <div class="seg" id="splitModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="pure">纯独立字</button>
            <button type="button" data-val="all">含偏旁</button>
          </div>
        </div>
        <div class="control-row">
          <label for="splitRate">拆字密度</label>
          <div class="range-wrap">
            <input id="splitRate" type="range" min="0" max="100" step="5" value="0" />
            <span class="val-tag" id="splitRateVal">0%</span>
          </div>
        </div>
        <div class="control-row">
          <label class="check-inline">
            <input id="compoundCheck" type="checkbox" checked />
            <span>合字（不好→孬、不要→嫑、不用→甭）</span>
          </label>
        </div>
        <div class="control-row">
          <label class="check-inline">
            <input id="cascadeCheck" type="checkbox" />
            <span>拆字后再叠加单字替换（级联）</span>
          </label>
        </div>
      </details>

      <details class="layer-panel" open>
        <summary>3. 和风假名 &amp; 象形 Emoji</summary>
        <div class="control-row">
          <label>和风假名</label>
          <div class="seg" id="kanaModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="particle">の/ぬ/助词</button>
            <button type="button" data-val="all">含万叶字源</button>
          </div>
        </div>
        <div class="control-row">
          <label for="kanaRate">假名密度</label>
          <div class="range-wrap">
            <input id="kanaRate" type="range" min="0" max="100" step="5" value="0" />
            <span class="val-tag" id="kanaRateVal">0%</span>
          </div>
        </div>
        <div class="control-row">
          <label class="check-inline">
            <input id="iterMarkCheck" type="checkbox" />
            <span>和风叠字 々（慢慢→慢々、天天→天々）</span>
          </label>
        </div>
        <div class="control-row">
          <label>象形 Emoji</label>
          <div class="seg" id="emojiModeSeg">
            <button type="button" data-val="off">关闭</button>
            <button type="button" data-val="phrase">词组(星星→⭐⭐)</button>
            <button type="button" data-val="all">词组+单字</button>
          </div>
        </div>
        <div class="control-row">
          <label for="emojiRate">Emoji 密度</label>
          <div class="range-wrap">
            <input id="emojiRate" type="range" min="0" max="100" step="5" value="100" />
            <span class="val-tag" id="emojiRateVal">100%</span>
          </div>
        </div>
      </details>

      <details class="layer-panel" open>
        <summary>4. 乱序可读体 · 英数花体 · 颜文字包装</summary>
        <div class="control-row">
          <label class="check-inline">
            <input id="scrambleCheck" type="checkbox" />
            <span>Typoglycemia 汉字乱序（保首尾换中间）</span>
          </label>
        </div>
        <div class="control-row">
          <label for="scrambleRate">乱序概率</label>
          <div class="range-wrap">
            <input id="scrambleRate" type="range" min="0" max="100" step="5" value="45" />
            <span class="val-tag" id="scrambleRateVal">45%</span>
          </div>
        </div>
        <div class="control-row">
          <label for="fancySelect">英数花体</label>
          <select id="fancySelect" class="font-select"></select>
        </div>
        <div class="control-row">
          <label for="kaomojiSelect">行尾颜文字</label>
          <select id="kaomojiSelect" class="font-select"></select>
        </div>
        <div class="control-row">
          <label for="wrapSelect">对称网名框</label>
          <select id="wrapSelect" class="font-select"></select>
        </div>
        <div class="control-row">
          <label class="check-inline">
            <input id="wideSpaceCheck" type="checkbox" />
            <span>宽间距网名模式（保留花纹与叠 Emoji）</span>
          </label>
        </div>
      </details>

      <details class="layer-panel">
        <summary>5. 字符花纹（15 种）&amp; 行饰框</summary>
        <div class="deco-grid" id="decoGrid"></div>
        <div class="control-row">
          <label for="decoRate">花纹密度</label>
          <div class="range-wrap">
            <input id="decoRate" type="range" min="0" max="100" step="5" value="100" />
            <span class="val-tag" id="decoRateVal">100%</span>
          </div>
        </div>
        <div class="control-row">
          <label for="frameSelect">经典饰框</label>
          <select id="frameSelect" class="font-select"></select>
        </div>
        <div class="control-row">
          <label for="sepSelect">字间点缀</label>
          <select id="sepSelect" class="font-select"></select>
        </div>
      </details>
    </aside>
  </main>

  <footer>
    <span>GPL-3.0-or-later · 全程可溯源 · 10 大风格层独立不冲突、纯本地零外链</span>
    <span>提示：点击左侧预设或展开右侧任意风格层自由混搭</span>
  </footer>
</div>

<script>
const PAYLOAD = __PAYLOAD_JSON__;

const SAMPLES = [
  "大步流星，看看你的，笑死我了，我爱你一生一世，好想和你一起看星星",
  "研究表明，汉字的顺序并不一定能够影响阅读",
  "不要再说不好了，不用解释我都明白，慢慢走也好啊",
  "世界这么大，永远的神天天看看月亮和樱花呢，好吗"
];

const FONT_STACKS = {
  yahei: '"Microsoft YaHei", "Segoe UI Emoji", "Segoe UI", "Segoe UI Symbol", "Arial", sans-serif',
  simsun: '"SimSun", "NSimSun", "Segoe UI Emoji", "Segoe UI", "Segoe UI Symbol", serif',
  system: 'system-ui, -apple-system, "Segoe UI Emoji", "Segoe UI", "Segoe UI Symbol", sans-serif'
};

const state = {
  preset: "pun_meme",
  single: "primary",
  singleRate: 0.45,
  split: "off",
  splitRate: 0.0,
  compound: true,
  kana: "off",
  kanaRate: 0.0,
  iterMark: false,
  emoji: "phrase",
  emojiRate: 1.0,
  pun: "phrase",
  punRate: 1.0,
  abbrev: "phrase",
  abbrevRate: 1.0,
  scramble: false,
  scrambleRate: 0.45,
  fancy: "script",
  cascade: false,
  deco: "none",
  decoRate: 1.0,
  frame: "none",
  sep: "none",
  kaomoji: "cat_star",
  wrap: "none",
  wideSpace: false,
  seed: 42
};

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
  if (/[\p{P}\p{C}\p{Z}\p{M}]/u.test(ch)) return false;
  return true;
}

function scrambleHanzi(text, rate, seed) {
  if (!text || rate <= 0) return text;
  return text.replace(/[\u4e00-\u9fff]{4,}/g, (match, offset) => {
    const arr = Array.from(match);
    const limit = arr.length - 2;
    let i = 1;
    while (i < limit) {
      const r = detFloat(seed, offset + i, arr[i].codePointAt(0) ^ arr[i + 1].codePointAt(0), "sc");
      if (r < rate) {
        const tmp = arr[i];
        arr[i] = arr[i + 1];
        arr[i + 1] = tmp;
        i += 2;
      } else {
        i += 1;
      }
    }
    return arr.join("");
  });
}

function stylizeAlnum(text, style) {
  const spec = PAYLOAD.textFx.fancyFonts[style];
  if (!spec || style === "none" || !text) return text;
  const mp = spec.map;
  return Array.from(text).map(c => mp[c] || c).join("");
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

function applyWideSpace(line) {
  const chars = Array.from(line);
  const clusters = [];
  let i = 0;
  while (i < chars.length) {
    const ch = chars[i];
    if (/^\p{M}$/u.test(ch) || ch === "\ufe0e" || ch === "\ufe0f" || ch === "\u200d") {
      clusters.push({ text: ch, base: ch, vis: false });
      i++;
      continue;
    }
    let buf = ch;
    let j = i + 1;
    while (j < chars.length) {
      const nxt = chars[j];
      if (/^\p{M}$/u.test(nxt) || nxt === "\ufe0e" || nxt === "\ufe0f") {
        buf += nxt;
        j++;
      } else if (nxt === "\u200d" && j + 1 < chars.length) {
        buf += nxt + chars[j + 1];
        j += 2;
      } else {
        break;
      }
    }
    const vis = !/^\s$/.test(ch);
    clusters.push({ text: buf, base: ch, vis });
    i = j;
  }
  let out = "";
  for (let k = 0; k < clusters.length; k++) {
    out += clusters[k].text;
    if (k + 1 < clusters.length && clusters[k].vis && clusters[k + 1].vis) {
      if (!(isEmojiChar(clusters[k].base) && clusters[k].base === clusters[k + 1].base)) {
        out += " ";
      }
    }
  }
  return out;
}

function convertText(text) {
  const work = state.scramble ? scrambleHanzi(text, state.scrambleRate, state.seed) : text;
  const sdict = PAYLOAD.single;
  const pureSplit = PAYLOAD.split.pure;
  const radSplit = PAYLOAD.split.radical;
  const compMap = state.compound ? PAYLOAD.compound.map : {};

  const activeKana = {};
  if (state.kana === "particle" || state.kana === "all") {
    Object.assign(activeKana, PAYLOAD.kana.particle, PAYLOAD.kana.cursive);
  }
  if (state.kana === "all") {
    for (const [k, v] of Object.entries(PAYLOAD.kana.etymology)) {
      if (!activeKana[k]) activeKana[k] = v;
    }
  }

  const phrasePun = {};
  if (state.pun === "phrase" || state.pun === "all") {
    for (const cat of ["chinglish", "num", "slang"]) {
      for (const [k, v] of Object.entries(PAYLOAD.pun[cat] || {})) {
        if (!phrasePun[k]) phrasePun[k] = v;
      }
    }
  }
  const charPun = state.pun === "all" ? (PAYLOAD.pun.char_phonetic || {}) : {};
  const phraseAbbrev = (state.abbrev === "phrase" || state.abbrev === "all") ? (PAYLOAD.abbrev.phrase || {}) : {};
  const charInitial = state.abbrev === "all" ? (PAYLOAD.abbrev.initial || {}) : {};
  const phraseEmoji = (state.emoji === "phrase" || state.emoji === "all") ? PAYLOAD.emoji.phrase : {};
  const charEmoji = state.emoji === "all" ? PAYLOAD.emoji.char : {};
  const maxGlobalLen = PAYLOAD.maxPhraseLen || 6;
  const traces = [];

  function replaceSingle(ch, idx, salt) {
    if (state.single === "off") return { out: ch, kind: "keep" };
    const cands = sdict[ch];
    if (!cands || cands.length === 0) return { out: ch, kind: "keep" };
    if (detFloat(state.seed, idx, ch.codePointAt(0), salt) >= state.singleRate) return { out: ch, kind: "keep" };
    if (state.single === "primary") return { out: cands[0], kind: "single" };
    const pick = detHash(state.seed, idx, ch.codePointAt(0), salt + "_p") % cands.length;
    return { out: cands[pick], kind: "single" };
  }

  function replaceKana(ch, idx) {
    const cands = activeKana[ch];
    if (!cands || cands.length === 0) return null;
    if (detFloat(state.seed, idx, ch.codePointAt(0), "kana") >= state.kanaRate) return null;
    if (state.single !== "random") return cands[0];
    return cands[detHash(state.seed, idx, ch.codePointAt(0), "kpick") % cands.length];
  }

  const lines = work.split(/\r?\n/);
  const [_, leftF, rightF] = PAYLOAD.frames[state.frame] || ["", "", ""];
  const [__, sepCh] = PAYLOAD.separators[state.sep] || ["", ""];
  const [___, kaoStr] = PAYLOAD.textFx.kaomojis[state.kaomoji] || ["", ""];
  const [____, leftW, rightW] = PAYLOAD.textFx.nicknameWraps[state.wrap] || ["", "", ""];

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
      let hitText = null;
      let hitLen = 0;
      let hitKind = "";
      let hitNote = "";
      const lim = Math.min(maxGlobalLen, chars.length - i);
      for (let len = lim; len >= 2; len--) {
        const sub = chars.slice(i, i + len).join("");
        if (phrasePun[sub] && detFloat(state.seed, gIdx, sub.codePointAt(0), "pun") < state.punRate) {
          const cands = phrasePun[sub];
          hitText = state.single !== "random" ? cands[0] : cands[detHash(state.seed, gIdx, sub.codePointAt(0), "ppick") % cands.length];
          hitLen = len; hitKind = "pun"; hitNote = "谐音";
          break;
        }
        if (phraseAbbrev[sub] && (state.abbrev === "all" || detFloat(state.seed, gIdx, sub.codePointAt(0), "abbrev") < state.abbrevRate)) {
          hitText = phraseAbbrev[sub];
          hitLen = len; hitKind = "abbrev"; hitNote = "缩写";
          break;
        }
        if (compMap[sub]) {
          hitText = compMap[sub];
          hitLen = len; hitKind = "compound"; hitNote = "合字";
          break;
        }
        if (phraseEmoji[sub] && detFloat(state.seed, gIdx, sub.codePointAt(0), "emoji") < state.emojiRate) {
          const cands = phraseEmoji[sub];
          hitText = state.single !== "random" ? cands[0] : cands[detHash(state.seed, gIdx, sub.codePointAt(0), "epick") % cands.length];
          hitLen = len; hitKind = "emoji"; hitNote = "象形词";
          break;
        }
      }
      if (hitText !== null) {
        const sub = chars.slice(i, i + hitLen).join("");
        const stylized = stylizeAlnum(hitText, state.fancy);
        traces.push({ orig: sub, out: stylized, kind: hitKind, note: hitNote });
        for (const u of Array.from(stylized)) rawUnits.push(u);
        i += hitLen;
        continue;
      }

      const ch = chars[i];
      if (state.iterMark && i + 1 < chars.length && chars[i + 1] === ch && ch >= "\u4e00" && ch <= "\u9fff") {
        const first = replaceKana(ch, gIdx) || replaceSingle(ch, gIdx, "iter").out;
        traces.push({ orig: ch + ch, out: first + "\u3005", kind: "kana", note: "叠字" });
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
      if (charPun[ch] && detFloat(state.seed, gIdx, ch.codePointAt(0), "pun_c") < state.punRate) {
        const pOut = stylizeAlnum(charPun[ch][0], state.fancy);
        traces.push({ orig: ch, out: pOut, kind: "pun", note: "音译" });
        for (const u of Array.from(pOut)) rawUnits.push(u);
        i++;
        continue;
      }
      if (charInitial[ch] && detFloat(state.seed, gIdx, ch.codePointAt(0), "ab_c") < state.abbrevRate) {
        const aOut = stylizeAlnum(charInitial[ch], state.fancy);
        traces.push({ orig: ch, out: aOut, kind: "abbrev", note: "首字母" });
        for (const u of Array.from(aOut)) rawUnits.push(u);
        i++;
        continue;
      }

      let splitOut = null;
      let splitTier = null;
      if (state.split === "pure" && pureSplit[ch]) {
        splitOut = pureSplit[ch]; splitTier = "pure";
      } else if (state.split === "all" && (pureSplit[ch] || radSplit[ch])) {
        splitOut = pureSplit[ch] || radSplit[ch]; splitTier = pureSplit[ch] ? "pure" : "radical";
      }
      if (splitOut && detFloat(state.seed, gIdx, ch.codePointAt(0), "split") < state.splitRate) {
        const subChars = Array.from(splitOut).map((p, j) =>
          (state.cascade && state.single !== "off") ? replaceSingle(p, gIdx * 10 + j, "cascade").out : p
        );
        traces.push({ orig: ch, out: subChars.join(""), kind: "split", note: splitTier === "pure" ? "纯拆" : "偏旁拆" });
        for (const sc of subChars) rawUnits.push(sc);
      } else {
        const res = replaceSingle(ch, gIdx, "single");
        const finalOut = stylizeAlnum(res.out, state.fancy);
        if (res.kind === "single") traces.push({ orig: ch, out: finalOut, kind: "single", note: "单字" });
        for (const u of Array.from(finalOut)) rawUnits.push(u);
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
        rawUnits[k] !== "\ufe0f" && rawUnits[k + 1] !== "\ufe0f" &&
        rawUnits[k] !== "\u200d" && rawUnits[k + 1] !== "\u200d" &&
        (isDecoratable(rawUnits[k]) || isEmojiChar(rawUnits[k])) &&
        (isDecoratable(rawUnits[k + 1]) || isEmojiChar(rawUnits[k + 1])) &&
        !(isEmojiChar(rawUnits[k]) && rawUnits[k] === rawUnits[k + 1])
      ) {
        body += sepCh;
      }
    }
    let lineOut = `${leftF}${body}${rightF}`;
    if (state.wideSpace) lineOut = applyWideSpace(lineOut);
    if (kaoStr) lineOut = `${lineOut} ${kaoStr}`;
    if (leftW || rightW) lineOut = `${leftW}${lineOut}${rightW}`;
    outLines.push(lineOut);
  }

  return { text: outLines.join("\n"), traces };
}

function syncControls() {
  document.querySelectorAll("#presetsBar .chip-btn").forEach(b => b.classList.toggle("active", b.dataset.val === state.preset));
  document.querySelectorAll("#singleModeSeg button").forEach(b => b.classList.toggle("active", b.dataset.val === state.single));
  document.querySelectorAll("#splitModeSeg button").forEach(b => b.classList.toggle("active", b.dataset.val === state.split));
  document.querySelectorAll("#kanaModeSeg button").forEach(b => b.classList.toggle("active", b.dataset.val === state.kana));
  document.querySelectorAll("#emojiModeSeg button").forEach(b => b.classList.toggle("active", b.dataset.val === state.emoji));
  document.querySelectorAll("#punModeSeg button").forEach(b => b.classList.toggle("active", b.dataset.val === state.pun));
  document.querySelectorAll("#abbrevModeSeg button").forEach(b => b.classList.toggle("active", b.dataset.val === state.abbrev));
  document.querySelectorAll("#decoGrid .deco-item").forEach(b => b.classList.toggle("active", b.dataset.val === state.deco));

  const setR = (id, v) => {
    const pct = Math.round(v * 100);
    document.getElementById(id).value = pct;
    document.getElementById(id + "Val").textContent = `${pct}%`;
  };
  setR("singleRate", state.singleRate);
  setR("splitRate", state.splitRate);
  setR("kanaRate", state.kanaRate);
  setR("emojiRate", state.emojiRate);
  setR("punRate", state.punRate);
  setR("abbrevRate", state.abbrevRate);
  setR("scrambleRate", state.scrambleRate);
  setR("decoRate", state.decoRate);

  document.getElementById("compoundCheck").checked = state.compound;
  document.getElementById("cascadeCheck").checked = state.cascade;
  document.getElementById("iterMarkCheck").checked = state.iterMark;
  document.getElementById("scrambleCheck").checked = state.scramble;
  document.getElementById("wideSpaceCheck").checked = state.wideSpace;
  document.getElementById("fancySelect").value = state.fancy;
  document.getElementById("kaomojiSelect").value = state.kaomoji;
  document.getElementById("wrapSelect").value = state.wrap;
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
    stage.innerHTML = '<span class="stage-empty">输入任意中文即可实时组合 10 种火星文风格层。</span>';
    traceBox.innerHTML = "";
    traceSummary.textContent = "";
    return;
  }

  const { text, traces } = convertText(src);
  stage.textContent = text;
  const counts = {};
  for (const t of traces) counts[t.kind] = (counts[t.kind] || 0) + 1;
  const labels = [
    ["pun", "谐音"], ["abbrev", "缩写"], ["compound", "合字"],
    ["emoji", "象形"], ["kana", "假名"], ["split", "拆字"], ["single", "单字"]
  ].filter(([k]) => counts[k]).map(([k, n]) => `${n} ${counts[k]}`);
  if (state.scramble) labels.unshift("乱序开");
  traceSummary.textContent = (labels.length ? labels.join(" · ") + " · " : "") + `种子 #${state.seed}`;

  traceBox.textContent = "";
  for (const t of traces.slice(0, 64)) {
    const el = document.createElement("span");
    el.className = "trace-pill";
    const sOrig = document.createElement("span");
    sOrig.className = "trace-orig";
    sOrig.textContent = t.orig;
    const sArrow = document.createElement("span");
    sArrow.textContent = "→";
    const sOut = document.createElement("span");
    sOut.className = "trace-out";
    sOut.textContent = t.out;
    const sTag = document.createElement("span");
    sTag.className = `trace-tag ${t.kind}`;
    sTag.textContent = t.note;
    el.append(sOrig, sArrow, sOut, sTag);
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
  state.kanaRate = p.kana_rate ?? 0.0;
  state.iterMark = Boolean(p.iter_mark);
  state.emoji = p.emoji || "off";
  state.emojiRate = p.emoji_rate ?? 0.0;
  state.pun = p.pun || "off";
  state.punRate = p.pun_rate ?? 0.0;
  state.abbrev = p.abbrev || "off";
  state.abbrevRate = p.abbrev_rate ?? 0.0;
  state.scramble = Boolean(p.scramble);
  state.scrambleRate = p.scramble_rate ?? 0.45;
  state.fancy = p.fancy || "none";
  state.cascade = Boolean(p.cascade);
  state.deco = p.deco || "none";
  state.decoRate = p.deco_rate ?? 1.0;
  state.frame = p.frame || "none";
  state.sep = p.sep || "none";
  state.kaomoji = p.kaomoji || "none";
  state.wrap = p.wrap || "none";
  state.wideSpace = Boolean(p.wide_space);
  syncControls();
  render();
}

function init() {
  const badges = document.getElementById("metaBadges");
  const nSingle = Object.keys(PAYLOAD.single).length;
  const nSplit = Object.keys(PAYLOAD.split.pure).length + Object.keys(PAYLOAD.split.radical).length;
  const nComp = Object.keys(PAYLOAD.compound.map).length;
  const nKana = Object.keys(PAYLOAD.kana.particle).length + Object.keys(PAYLOAD.kana.cursive).length + Object.keys(PAYLOAD.kana.etymology).length;
  const nEmoji = Object.keys(PAYLOAD.emoji.phrase).length + Object.keys(PAYLOAD.emoji.char).length;
  const nPun = Object.keys(PAYLOAD.pun.chinglish).length + Object.keys(PAYLOAD.pun.slang).length + Object.keys(PAYLOAD.pun.num).length + Object.keys(PAYLOAD.pun.char_phonetic).length;
  const nAb = Object.keys(PAYLOAD.abbrev.phrase).length;
  badges.innerHTML = [
    `<span class="badge">单字 ${nSingle}</span>`,
    `<span class="badge">拆字 ${nSplit}</span>`,
    `<span class="badge">合字 ${nComp}</span>`,
    `<span class="badge">假名 ${nKana}+々</span>`,
    `<span class="badge">象形 ${nEmoji}</span>`,
    `<span class="badge">谐音 ${nPun}</span>`,
    `<span class="badge">缩写 ${nAb}+全字</span>`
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
    b.innerHTML = `<span class="deco-glyph">${decorateChar("爱", k, 42, 1)}</span><span class="deco-name">${spec.name}</span>`;
    b.addEventListener("click", () => { state.preset = ""; state.deco = k; syncControls(); render(); });
    decoGrid.appendChild(b);
  });

  const fillSelect = (id, entries, fmt) => {
    const sel = document.getElementById(id);
    for (const [k, v] of entries) {
      const opt = document.createElement("option");
      opt.value = k;
      opt.textContent = fmt(k, v);
      sel.appendChild(opt);
    }
    return sel;
  };

  const fancySel = fillSelect("fancySelect", Object.entries(PAYLOAD.textFx.fancyFonts),
    (k, v) => k === "none" ? v.name : `${v.name} (${stylizeAlnum("Abc520", k)})`);
  const kaoSel = fillSelect("kaomojiSelect", Object.entries(PAYLOAD.textFx.kaomojis),
    (k, [name, s]) => k === "none" ? name : `${name}  ${s}`);
  const wrapSel = fillSelect("wrapSelect", Object.entries(PAYLOAD.textFx.nicknameWraps),
    (k, [name, l, r]) => k === "none" ? name : `${name}  ${l}字${r}`);
  const frameSel = fillSelect("frameSelect", Object.entries(PAYLOAD.frames),
    (k, [name, l, r]) => k === "none" ? name : `${name}  ${l}字${r}`);
  const sepSel = fillSelect("sepSelect", Object.entries(PAYLOAD.separators),
    (k, [name, ch]) => k === "none" ? name : `${name}（${ch}）`);

  const bindSeg = (id, key) => {
    document.querySelectorAll(`#${id} button`).forEach(btn => {
      btn.addEventListener("click", () => { state.preset = ""; state[key] = btn.dataset.val; syncControls(); render(); });
    });
  };
  bindSeg("singleModeSeg", "single");
  bindSeg("splitModeSeg", "split");
  bindSeg("kanaModeSeg", "kana");
  bindSeg("emojiModeSeg", "emoji");
  bindSeg("punModeSeg", "pun");
  bindSeg("abbrevModeSeg", "abbrev");

  const bindRange = (id, key) => {
    document.getElementById(id).addEventListener("input", e => {
      state.preset = ""; state[key] = Number(e.target.value) / 100; syncControls(); render();
    });
  };
  bindRange("singleRate", "singleRate");
  bindRange("splitRate", "splitRate");
  bindRange("kanaRate", "kanaRate");
  bindRange("emojiRate", "emojiRate");
  bindRange("punRate", "punRate");
  bindRange("abbrevRate", "abbrevRate");
  bindRange("scrambleRate", "scrambleRate");
  bindRange("decoRate", "decoRate");

  const bindCheck = (id, key) => {
    document.getElementById(id).addEventListener("change", e => {
      state.preset = ""; state[key] = e.target.checked; syncControls(); render();
    });
  };
  bindCheck("compoundCheck", "compound");
  bindCheck("cascadeCheck", "cascade");
  bindCheck("iterMarkCheck", "iterMark");
  bindCheck("scrambleCheck", "scramble");
  bindCheck("wideSpaceCheck", "wideSpace");

  const bindSel = (sel, key) => {
    sel.addEventListener("change", e => { state.preset = ""; state[key] = e.target.value; syncControls(); render(); });
  };
  bindSel(fancySel, "fancy");
  bindSel(kaoSel, "kaomoji");
  bindSel(wrapSel, "wrap");
  bindSel(frameSel, "frame");
  bindSel(sepSel, "sep");

  document.getElementById("sourceInput").addEventListener("input", render);
  document.getElementById("fontSelect").addEventListener("change", e => {
    document.documentElement.style.setProperty("--stage-font", FONT_STACKS[e.target.value] || FONT_STACKS.yahei);
  });
  document.getElementById("rerollBtn").addEventListener("click", () => {
    state.seed = (state.seed * 1664525 + 1013904223) % 99991;
    render();
  });
  document.getElementById("resetBtn").addEventListener("click", () => {
    state.seed = 42;
    applyPreset("pun_meme");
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

  applyPreset("pun_meme");
}

init();
</script>
</body>
</html>
"""


def main() -> None:
    single = json.loads((ROOT / "export" / "dictionary.json").read_text(encoding="utf-8"))
    ext_path = ROOT / "export" / "dictionary_ext.json"
    if ext_path.exists():
        ext_d = json.loads(ext_path.read_text(encoding="utf-8"))
        for k, v in ext_d.items():
            single.setdefault(k, v)
    split = json.loads((ROOT / "export" / "split_dictionary.json").read_text(encoding="utf-8"))
    compound = json.loads((ROOT / "export" / "compound_dictionary.json").read_text(encoding="utf-8"))
    kana = json.loads((ROOT / "export" / "kana_dictionary.json").read_text(encoding="utf-8"))
    emoji = json.loads((ROOT / "export" / "emoji_dictionary.json").read_text(encoding="utf-8"))
    pun = json.loads((ROOT / "export" / "pun_dictionary.json").read_text(encoding="utf-8"))
    abbrev = json.loads((ROOT / "export" / "abbrev_dictionary.json").read_text(encoding="utf-8"))

    all_phrase_keys = (
        list(compound)
        + list(emoji.get("phrase", {}))
        + list(abbrev.get("phrase", {}))
        + list(pun.get("chinglish", {}))
        + list(pun.get("slang", {}))
        + list(pun.get("num", {}))
    )
    max_phrase_len = max((len(k) for k in all_phrase_keys), default=6)

    payload = {
        "single": single,
        "split": split,
        "compound": {"map": compound},
        "kana": kana,
        "emoji": {
            "phrase": emoji.get("phrase", {}),
            "char": emoji.get("char", {}),
        },
        "pun": pun,
        "abbrev": abbrev,
        "maxPhraseLen": max_phrase_len,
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
        "textFx": export_js_tables(),
    }

    json_blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    json_blob = json_blob.replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", json_blob)

    out = ROOT / "export" / "preview.html"
    out.write_text(html, encoding="utf-8", newline="\n")
    size_kb = out.stat().st_size / 1024
    print(f"wrote {out.relative_to(ROOT)} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
