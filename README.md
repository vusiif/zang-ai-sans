# zang-ai-sans（葬爱体 / 火星文字库）

从零构建、**全程可溯源**、兼容 **GPL-3.0-or-later** 的单字火星文映射词库：将 GB2312 一级常用字（3755 字）一对一替换为**生僻但可辨认原字**的写法，不参考、不比对任何现成火星文字表。

---

## 效果示例

以下示例直接取自主词库 [`own_dictionary.tsv`](own_dictionary.tsv)（每个原字按推荐度提供 1–3 个候选写法）：

| 原字 | 火星文候选 | 来源维度 |
| :---: | :---: | :--- |
| 的 | `啲` `菂` `旳` | 加偏旁 / 异体 |
| 我 | `㧴` `䄉` `䂺` | 加偏旁 / 谐音 |
| 你 | `伱` `沵` `㩘` | 异体 / 形近 / 谐音 |
| 人 | `λ` `亻` | 跨语种符号 / 形近 |
| 中 | `Ф` `Φ` `㕜` | 跨语种符号 / 形近 |
| 说 | `說` `説` `涚` | 异体 / 形近 |

---

## 词库指标（v1.5.0）

| 指标 | 数值 |
| :--- | :--- |
| 覆盖原字 | **3749 / 3755**（GB2312 一级字，覆盖率 99.84%，跳过 6 字） |
| 写法总数 / 去重种类 | **7705 / 7145** |
| 每字写法数 | 1 个：284 ｜ 2 个：2974 ｜ 3 个：491 |
| 写法复用控制 | 独占：6633 ｜ 2 字共用：464 ｜ 3 字共用：48 ｜ **>3：0**（主/扩展两库合并 ≤ 3；前 500 高频字首写法全局独占） |
| 写法级唯一还原率 | **92.83%**（歧义率 7.17%；条目唯一 86.09%；Top200 首选无歧义 100.00%） |
| 来源类型（按写法） | 形近 2680 / 异体 1864 / 加偏旁 1672 / 换偏旁 775 / 谐音 714 |
| 生僻分级（按种类） | GB2312 区外 6387 / 二级字 758 / **一级字 0**（每行区外写法均排在二级字前） |
| 独立风格扩展层（互不冲突） | 扩展非一级字 **350** ｜ 韩文谚文 **1601** ｜ 宽召回异体 **2268**（2853 对） ｜ 拆字 **2554** ｜ 合字 **31** ｜ 假名 **66**+`々` ｜ Emoji **832** ｜ 谐音空耳 **543**（323 词+220 字） ｜ 拼音缩写 **80**+3755 首字母 ｜ 乱序体 / 英数花体 / 花纹 / 颜文字 |

---

## 交付文件与使用

| 文件 | 格式与说明 | 规模 |
| :--- | :--- | :--- |
| [`own_dictionary.tsv`](own_dictionary.tsv) | **主词库**（UTF-8 无 BOM，`原字<TAB>写法1 写法2`，`#` 开头为注释） | 3749 行 |
| [`own_dictionary_sources.tsv`](own_dictionary_sources.tsv) | **逐条溯源表**（`原字<TAB>写法<TAB>来源类型<TAB>数据来源及版本`） | 7705 行 |
| [`own_dictionary_ext.tsv`](own_dictionary_ext.tsv) | **现代高频非一级字扩展词库**（含 `own_dictionary_ext_sources.tsv` 与 `export/dictionary_ext.json`，补齐 `嗯、囧、怼、喵、嗨、靓、飙` 等） | 350 行 / 991 写法 |
| [`hangul_dictionary.tsv`](hangul_dictionary.tsv) | **韩文谚文形近词库**（`export/hangul_dictionary.json`，Noto IoU≥0.40，需韩文字体环境） | 1601 行 / 2060 谚文 |
| [`wide_variants.tsv`](wide_variants.tsv) | **宽召回官方异体 / 部首 / 兼容字对照表**（`export/wide_variants.json`，专供下游破译还原提召回） | 2268 行 / 2853 变体对 |
| [`export/manifest.json`](export/manifest.json) | **机器可读总契约清单**（全部 10 份词库与 6 份导出路径、方向、条数与 SHA-256，供下游程序一键加载校验） | 总索引 JSON |
| [`export/reverse_index.json`](export/reverse_index.json) | **全词库分层预构建反向索引**（`schema_version: 1.1`，含 `decoding_profiles` 安全层/可选层分级，专供破译还原 O(1) 查表） | 反向索引 JSON |
| [`export/opencc_dict.txt`](export/opencc_dict.txt) | **OpenCC 文本词典**（无注释，与主词库逐行一致） | 3749 行 |
| [`export/dictionary.json`](export/dictionary.json) | **JSON 映射表**（`{"原字": ["写法1", ...]}`，UTF-8 原文） | 3749 键 |
| [`export/zang_ai_sans.dict.yaml`](export/zang_ai_sans.dict.yaml) | **Rime 输入法词典**（原字无调拼音 + 推荐度/字频权重，已去重） | 7693 条目 |
| [`export/sogou_phrases.ini`](export/sogou_phrases.ini) / [`export/baidu_phrases.txt`](export/baidu_phrases.txt) | **搜狗 / 百度输入法自定义短语**（按字频权重递增排位，零位次碰撞） | 7693 条 |
| [`split_dictionary.tsv`](split_dictionary.tsv) | **分级拆字词库**（1 → 2~3 字，独立于单字主词库，基于 CHISE IDS） | 2554 条（1174 纯字 + 1380 偏旁） |
| [`export/split_dictionary.json`](export/split_dictionary.json) | **拆字 JSON 映射**（`{"pure": ..., "radical": ...}`） | 2554 键 |
| [`compound_dictionary.tsv`](compound_dictionary.tsv) | **合字词库**（2~3 字 → 1 个合体字，如 `不好→孬`、`不要→嫑`、`不用→甭`） | 31 条 |
| [`export/compound_dictionary.json`](export/compound_dictionary.json) | **合字 JSON 映射**（`{"不好": "孬", ...}`） | 31 键 |
| [`kana_dictionary.tsv`](kana_dictionary.tsv) | **和风假名风格词库**（日语助词如 `的→の`、草书借形如 `好→ぬ`、万叶假名字源） | 66 条（9 助词 + 1 草书 + 56 字源） |
| [`export/kana_dictionary.json`](export/kana_dictionary.json) | **和风假名 JSON 映射**（`{"particle": ..., "cursive": ..., "etymology": ...}`） | 66 键 |
| [`emoji_dictionary.tsv`](emoji_dictionary.tsv) | **象形 Emoji 词库**（基于 Unicode CLDR 官方中文标注，如 `星星→⭐⭐`、`月亮→🌙`） | 832 条（740 词组 + 92 单字） |
| [`export/emoji_dictionary.json`](export/emoji_dictionary.json) | **象形 Emoji JSON 映射**（`{"phrase": ..., "char": ...}`） | 832 键 |
| [`pun_dictionary.tsv`](pun_dictionary.tsv) | **谐音梗 / 中英空耳 / 数字密码词库**（如 `大步流星→W星`、`看看你的→cancanneed`、`我爱你→520` + Unihan 单字音译） | 543 条（323 词组 + 220 单字） |
| [`export/pun_dictionary.json`](export/pun_dictionary.json) | **谐音梗 JSON 映射**（`chinglish` / `slang` / `num` / `char_phonetic`） | 565 键 |
| [`abbrev_dictionary.tsv`](abbrev_dictionary.tsv) | **拼音首字母黑话缩写词库**（Unihan 核验，如 `笑死我了→xswl`、`永远的神→yyds`） | 80 词组 |
| [`export/abbrev_dictionary.json`](export/abbrev_dictionary.json) | **拼音缩写 JSON 映射**（80 词组 + 全量 3755 一级字首字母表） | 80 词 + 3755 字 |
| [`export/preview.html`](export/preview.html) | **本地单文件交互预览工坊**（零外链，支持全部 10 大风格层与 12 套预设实时自由组合） | 单文件离线 HTML |

> **风格层隔离原则**：单字主词库、拆字、合字、和风假名、象形 Emoji 与花纹各自属于独立风格层；不同风格层允许包含相同的目标字符或覆盖同一原字，互不构成冲突，按需自由组合开启。

### 快速使用示例

**Python（读取 JSON 映射）**

```python
import json
from pathlib import Path

mapping = json.loads(Path("export/dictionary.json").read_text(encoding="utf-8"))
text = "我和你说"
converted = "".join(mapping.get(ch, [ch])[0] for ch in text)
print(converted)  # 㧴咊伱說
```

**OpenCC**

可使用 `opencc_dict` 将 `export/opencc_dict.txt` 编译为 `.ocd2` 后，在 OpenCC 配置文件中引用。

**Rime（中州韵 / 小狼毫 / 鼠须管）**

将 `export/zang_ai_sans.dict.yaml` 放入 Rime 用户目录，在自定义方案或词库配置中通过 `import_tables` 引入 `zang_ai_sans`，重新部署即可。

**多样化组合转换（10 大独立风格层自由叠加）**

```bash
# 查看全部 12 套组合预设、6 套英数花体、15 种花纹、12 款颜文字与 8 款对称网名框
python scripts/convert.py --list-presets

# 抽象谐音梗（大步流星→W星、看看你的→cancanneed、笑死我了→xswl + 数学花体 + 颜文字）
python scripts/convert.py "大步流星，看看你的，笑死我了，我爱你一生一世" --preset pun_meme

# Typoglycemia 汉字乱序可读体
python scripts/convert.py "研究表明，汉字的顺序并不一定能够影响阅读" --preset typo_chaos

# 千禧非主流网名（合字 + 和风助词 + 菊花花纹 + 宽间距 + 流星羽翼包装）
python scripts/convert.py "不要说不好，好想和你一起看星星" --preset millennium_nick
```

也可以直接用浏览器打开 [`export/preview.html`](export/preview.html)（纯本地离线单文件），实时调节全部 10 大风格层并一键复制结果。

---

## 构建方法与合规声明

本词库严格遵循**零参考外部火星文字表**的洁净室（clean-room）原则（详见 [`mars.md`](mars.md) 第三节）：

1. **四维自动化候选池**：
   - **异体 / 变体**：Unicode Unihan 18.0.0（`kTraditionalVariant`、`kZVariant`、`kSemanticVariant`）+ Unicode `confusables.txt`
   - **加偏旁 / 换偏旁**：CHISE IDS（`github.com/chise/ids`）结构反查
   - **视觉形近**：使用 Noto Sans CJK SC 2.004 本地渲染 64×64 二值字形，经外接框对齐后暴力计算精确 IoU，并用 Windows 默认中文字体 cmap 过滤不可显示字符
   - **谐音**：Unicode Unihan `kMandarin` 同音筛选
2. **生僻方向与人工精筛**：硬过滤所有 GB2312 一级字候选（确保只做“一级字 → 生僻字”），人工/分身精筛严格限制在候选池内取舍，禁止凭记忆添加池外字。
3. **全程可溯源**：每个第三方文件的官方下载地址、版本/提交号与 SHA-256 均记录在 [`data/provenance.json`](data/provenance.json) 和 [`NOTICE.txt`](NOTICE.txt)；每条映射的来源记录在 [`own_dictionary_sources.tsv`](own_dictionary_sources.tsv)。

---

## 本地校验与从零重建

### 日常校验与还原性报告（仅依赖仓库已提交文件，CI 同步运行）

```bash
python scripts/validate_dictionary.py own_dictionary.tsv --sources own_dictionary_sources.tsv
python scripts/validate_ext_dict.py
python scripts/validate_hangul.py
python scripts/validate_wide_variants.py
python scripts/check_exports.py
python scripts/validate_split.py
python scripts/validate_compound.py
python scripts/validate_emoji.py
python scripts/validate_kana.py
python scripts/validate_pun.py
python scripts/validate_abbrev.py
python scripts/test_text_fx.py
python scripts/validate_downstream.py
python scripts/reversibility_report.py
```

### 从零重建候选池与导出

大体积第三方数据源与中间产物（`data/raw/`、`data/ids/`、`data/fonts/`、`data/cache/`、`candidates/`）未提交至 Git，可按以下步骤在本地复现（Python 3.12+，开发与基准渲染环境为 Python 3.15）：

```bash
# 1. 安装依赖
pip install fonttools numpy pillow

# 2. 下载官方数据源并更新 provenance.json / NOTICE.txt（约 50MB）
python scripts/download_data.py

# 3. 生成 GB2312 一级/二级字表
python gen_chars.py
python scripts/gen_common_chars.py

# 4. 构建四维候选池（视觉维首次渲染约 10 分钟，后续复用 data/cache/）
python -m pipeline.build_candidates

# 5. 运行池内硬校验（确认每条写法均来自候选池）
python scripts/check_pool.py

# 6. 重新生成导出格式并校验
python scripts/export_formats.py
python scripts/validate_dictionary.py own_dictionary.tsv --sources own_dictionary_sources.tsv
python scripts/check_exports.py
```

---

## 仓库结构

```text
zang-ai-sans/
├── own_dictionary.tsv          # 主词库（3749 条）
├── own_dictionary_sources.tsv  # 逐条来源记录（7705 条）
├── export/                     # OpenCC / JSON / Rime 导出产物
├── pipeline/                   # 四维候选池与初选分配管线
├── scripts/                    # 下载、字表、精筛工作表、合并、校验与导出脚本
├── data/
│   ├── provenance.json         # 数据源官方地址、版本与 SHA-256
│   └── licenses/               # 第三方数据源许可证原文
├── chars_level1.txt            # GB2312 一级字（3755）
├── chars_level2.txt            # GB2312 二级字（3008）
├── common_chars.tsv            # 常用字分级表
├── char_freq.tsv               # Unihan kHanyuPinlu 字频表
├── mars.md                     # 构建方案、合规规则与设计说明
├── HANDOVER.md                 # 工程交接文档与路线图
├── PROGRESS.md                 # 精筛过程与统计记录
├── CHANGELOG.md                # 版本变更记录
├── NOTICE.txt                  # 第三方版权与许可声明
└── LICENSE                     # GNU GPL-3.0-or-later
```

---

## 许可证

- 本项目词库与脚本以 **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)** 发布，完整许可文本见 [`LICENSE`](LICENSE)。
- 所用第三方数据源（Unicode Unihan / confusables、CHISE IDS、Noto Sans CJK SC 渲染字体）的版权、版本与许可说明见 [`NOTICE.txt`](NOTICE.txt) 与 [`data/licenses/`](data/licenses/)。
