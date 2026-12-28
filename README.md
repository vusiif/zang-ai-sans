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
| 人 | `⼈` `亻` `λ` | 形近 / 跨语种符号 |
| 中 | `Ф` `Φ` `㕜` | 跨语种符号 / 形近 |
| 说 | `說` `説` `涚` | 异体 / 形近 |

---

## 词库指标（v1.1.0）

| 指标 | 数值 |
| :--- | :--- |
| 覆盖原字 | **3749 / 3755**（GB2312 一级字，覆盖率 99.84%，跳过 6 字） |
| 写法总数 / 去重种类 | **8064 / 7314** |
| 每字写法数 | 1 个：96 ｜ 2 个：2991 ｜ 3 个：662 |
| 写法复用控制 | 独占：6623 ｜ 2 字共用：632 ｜ 3 字共用：59 ｜ **>3：0** |
| 写法级唯一还原率 | **90.55%**（歧义率 9.45%；字频加权首选 94.18%） |
| 来源类型（按写法） | 形近 2825 / 异体 2017 / 加偏旁 1678 / 换偏旁 800 / 谐音 744 |
| 生僻分级（按种类） | GB2312 区外 6445 / 二级字 869 / **一级字 0** |

---

## 交付文件与使用

| 文件 | 格式与说明 | 规模 |
| :--- | :--- | :--- |
| [`own_dictionary.tsv`](own_dictionary.tsv) | **主词库**（UTF-8 无 BOM，`原字<TAB>写法1 写法2`，`#` 开头为注释） | 3749 行 |
| [`own_dictionary_sources.tsv`](own_dictionary_sources.tsv) | **逐条溯源表**（`原字<TAB>写法<TAB>来源类型<TAB>数据来源及版本`） | 8064 行 |
| [`export/opencc_dict.txt`](export/opencc_dict.txt) | **OpenCC 文本词典**（无注释，与主词库逐行一致） | 3749 行 |
| [`export/dictionary.json`](export/dictionary.json) | **JSON 映射表**（`{"原字": ["写法1", ...]}`，UTF-8 原文） | 3749 键 |
| [`export/zang_ai_sans.dict.yaml`](export/zang_ai_sans.dict.yaml) | **Rime 输入法词典**（原字无调拼音 + 推荐度权重，支持多音字） | 8257 条目 |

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
python scripts/check_exports.py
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
├── own_dictionary_sources.tsv  # 逐条来源记录（8064 条）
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
