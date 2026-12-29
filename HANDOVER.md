# 交接文档（HANDOVER.md）

> 面向对象：接手本仓库的工程师 / AI agent
> 更新：2026-12-29 ｜ 当前状态：main @ v1.5.0 ｜ 共 **10 份独立词库 + 下游契约**

---

## 1. 项目一句话

从零构建、**全程可溯源**的火星文字库：把 GB2312 一级常用字（3755）替换为
**生僻但看得出原字**的写法（一换一），不参考任何现成火星文字表，
词库以 **GPL-3.0-or-later** 发布。

---

## 2. 当前状态快照

| 指标 | 值（回归基线，改动后应与此对比） |
|---|---|
| 覆盖原字 | **3749 / 3755**（跳过 6 字：`矗 寡 乒 乓 凸 疫`） |
| 写法总数 / 种类 | **7705 / 7145** |
| 每字写法数 | 1 个:284 ｜ 2 个:2974 ｜ 3 个:491 |
| 写法复用 | 1 字独占:6633 ｜ 2 字:464 ｜ 3 字:48 ｜ **>3: 0**（主/扩展合并 ≤3；前 500 高频字首写法全局独占） |
| 来源类型 | 形近2680 / 异体1864 / 加偏旁1672 / 换偏旁775 / 谐音714 |
| 生僻分级（按种类） | GB2312 区外 6387 / 二级字 758 / **一级字 0**（每行区外均排在二级字前） |
| 导出 | opencc 3749 行 ｜ json 3749 键 ｜ rime 7693 条目 ｜ sogou/baidu 7693 条 |
| 还原性（`reversibility_report.py`） | 写法唯一还原 92.83%（歧义 7.17%）｜ 条目唯一 86.09% ｜ 平均扇出 1.158 ｜ Top200 首选无歧义 100.00% |
| 独立风格扩展层（互不冲突） | 扩展非一级字 350（991 写法） ｜ 谚文 1601 ｜ 宽召回异体 2268（2853 对） ｜ 拆字 2554 ｜ 合字 31 ｜ 假名 66+`々` ｜ Emoji 832 ｜ 谐音空耳 543（323 词+220 字） ｜ 拼音缩写 80+3755 首字母 ｜ `export/manifest.json` + `export/reverse_index.json`（v1.1） + 搜狗/百度短语 |

**核心交付**（入库）：

```
own_dictionary.tsv            主词库（UTF-8 无 BOM，原字<TAB>写法1 写法2）
own_dictionary_sources.tsv    每条写法的来源类型 + 数据源版本
export/{opencc_dict.txt, dictionary.json, zang_ai_sans.dict.yaml}
NOTICE.txt / LICENSE / data/provenance.json   溯源与许可
mars.md                       构建方案 + 合规规则 + 初选策略（权威文档）
PROGRESS.md                   时间线与最终统计
scripts/  pipeline/           全部生成与校验代码
chars_level1.txt (3755)  chars_level2.txt (3008)  common_chars.tsv  char_freq.tsv
```

**不入库**（.gitignore，可重建）：`data/raw|ids|fonts|cache/`（约 50MB 二进制）、
`candidates/`（14 万候选）、`own_batches/`（精筛分片）、`tmp/`、`draft_*`。

---

## 3. 红线（改任何东西之前先读）

1. **方向红线**：一级字 → 生僻字。`哀→衰` 这种一级字换一级字**无效**，
   写法必须不在 `chars_level1.txt` 里（校验脚本会拦）。
2. **池内红线**：词库里每个写法必须能在 `candidates/*.tsv` 找到对应的（原字, 写法）。
   **禁止凭记忆手打火星文写法**——人工/agent 精筛只能从 `review_sheet.py`
   输出的"草稿/备选"里挑。
3. **合规红线**（mars.md 第三节）：不得读取、参考、交叉验证任何现成火星文字表：
   `cnchar`、`marspeak`、`rime-shuangpin-fuzhuma`、`rime-txjx`、`eosphoros-keytao`、
   `Riddler`、`MartianText`、Niefee 的 Gist……以及**凭记忆默写见过的火星文字**。
4. **主词库单字红线**：`own_dictionary.tsv` 严格一换一；拆字（`split_dictionary.tsv`）、合字（`compound_dictionary.tsv`）、谐音（`pun_dictionary.tsv`）等全部作为独立风格层分文件交付，不污染主词库。
5. **格式红线**：UTF-8 无 BOM、TAB 两列、每字 1–3 个写法、原字不重复、
   同一写法最多被 3 个原字共用。

---

## 4. 架构与数据流

```
官方数据源（Unihan 18.0.0 / confusables / chise-ids / Noto 字体）
        │  scripts/download_data.py  →  data/provenance.json + NOTICE.txt + LICENSE
        ▼
字表：gen_chars.py(一级3755) + scripts/gen_common_chars.py(二级3008+白名单)
        ▼
四维候选池：python -m pipeline.build_candidates
        ├─ variants   Unihan 变体 + confusables      → candidates/variants.tsv
        ├─ homophone  kMandarin 同音                  → candidates/homophones.tsv
        ├─ ids        chise IDS 加/换偏旁             → candidates/ids.tsv
        ├─ visual     字形渲染 IoU 形近（Windows 可显示）→ candidates/visual.tsv
        └─ hangul     谚文形近（独立，不进主词库）      → candidates/visual_hangul.tsv
        ▼（可选）
策略初选：python -m pipeline.assign → draft_dictionary.tsv
        （字频降序 + 四层配额 + 两轮复用；仅作精筛起点）
        ▼
人工/agent 精筛：python scripts/review_sheet.py --offset N --limit 150
        → own_batches/bNN_KK.tsv（NN=批次，KK=分片；文件名字典序=字频序）
        ▼
合并：python scripts/merge_batches.py → own_dictionary.tsv
        ▼
三道质量闸门：
  1) scripts/check_pool.py           每个写法必须在候选池（需 candidates/）
  2) scripts/validate_dictionary.py  格式/方向/复用/来源（--sources 连查）
  3) export 一致性                   导出与主词库逐键比对
        ▼
导出：python scripts/export_formats.py → export/{opencc, json, rime}
```

| 模块 | 职责 | 关键点 |
|---|---|---|
| `pipeline/rarity.py` | 生僻度过滤 | level1 禁用 / level2 降权 / 区外优先 |
| `pipeline/display.py` | Windows 可显示性 | simsun.ttc+msyh.ttc cmap 并集，fontTools 判定 |
| `pipeline/unihan_io.py` | Unihan 解析 | 变体剥离 `<注记>`、kMandarin、kHanyuPinlu |
| `pipeline/ids_io.py` | IDS 反查 | 加偏旁=含原字为叶；换偏旁=同算符差一位 |
| `pipeline/render.py` | 字形 IoU | 64×64 二值化+外接框对齐+popcount，池缓存 data/cache/ |
| `pipeline/assign.py` | 策略初选 | 字频序+配额（形状≤2/结构≤2/读音≤2/弱形近≤1）+两轮复用 1→2 |
| `scripts/review_sheet.py` | 精筛工作表 | 草稿+备选按层展示，⚠=弱候选 |
| `scripts/validate_dictionary.py` | 终检 | 第 6 步要求的"检查格式并报告条数" |

---

## 5. 从零重建（fresh clone）

```powershell
# 0) 依赖
pip install fonttools numpy pillow   # Python 3.15 已验证

# 1) 下载数据（需联网，约 50MB；幂等，重跑保留真实 URL）
python scripts/download_data.py      # → data/ + NOTICE.txt + LICENSE

# 2) 字表
python gen_chars.py                  # chars_level1.txt (3755)
python scripts/gen_common_chars.py   # chars_level2.txt (3008) + common_chars.tsv

# 3) 候选池（视觉维首次渲染约 10 分钟，之后走 data/cache/ 缓存）
python -m pipeline.build_candidates  # → candidates/*.tsv + char_freq.tsv

# 4) 精筛产物（词库已提交；若要重做精筛见第 7 节）
#    python -m pipeline.assign → draft_dictionary.tsv（策略初选）
#    python scripts/review_sheet.py --offset 0 --limit 150（逐段人工过）

# 5) 校验 + 导出
python scripts/merge_batches.py                # own_batches/ → own_dictionary.tsv
python scripts/check_pool.py                   # 池内（需步骤 3）
python scripts/validate_dictionary.py own_dictionary.tsv --sources own_dictionary_sources.tsv
python scripts/export_formats.py               # → export/
```

**耗时参考**：下载 ~1 分钟；候选池 ~12 分钟（大头是 visual 打分 10 分钟）；
校验与导出均为秒级。

---

## 6. 日常校验（改词库后必跑）

```powershell
python scripts/validate_dictionary.py own_dictionary.tsv --sources own_dictionary_sources.tsv
python scripts/check_exports.py
python scripts/check_pool.py
```

通过标准（与第 2 节基线一致）：`违规=0`、`原字重复=[]`、
复用最大值 ≤3、一级字方向违规 0、sources missing=0。

---

## 7. 修改词库的正确姿势

1. **想给某字换/补写法**：先 `python scripts/review_sheet.py --offset N --limit 1`
   看该字的池内草稿与备选（N = 该字在字频序中的 offset）。
2. 只从池内挑；池内没有满意的 → 先改 `pipeline/` 扩候选池重跑该维，
   再选——**不许绕过池直接写字**。
3. 改 `own_dictionary.tsv` 后**同步改** `own_dictionary_sources.tsv`
   （来源格式：`原字<TAB>写法<TAB>来源类型<TAB>数据来源及版本`；
   可参考 `scripts/export_formats.py` 里查池取 subtype 的逻辑）。
4. 跑第 6 节两道闸门；若动了主词库，重跑 `export_formats.py` 并连带提交导出。
5. 批次文件约定：`own_batches/bNN_KK.tsv`，**字典序 = 字频序**，
   `merge_batches.py` 靠这个排序，命名别乱。

---

## 8. 关键决策记录（为什么是这样）

| 决策 | 原因 |
|---|---|
| 方向定为"一级→生僻" | 初版曾做"哀→衰"式一级互换，被否——火星文的价值在替换字本身生僻 |
| 谚文不进主词库 | 实测 11 种 Windows 默认字体（simsun/msyh/simhei/kaiti/simfang/等线/华文系…）cmap **全部不含谚文**，`한` 会显示成 □；单独存放于 `visual_hangul.tsv` |
| 精筛只能从池内挑 | 合规要求"每条结果都要有来历"；同时用 `check_pool.py` 硬校验兜底 |
| 7 批并行精筛 | 3755 字逐字判断串行太慢；**并发 2–4 安全**，首轮 6 并发曾集体停滞 |
| 生僻字转写必须核码点 | 各批次累计约 **100 处**"看走眼"（甲字打成乙字，甚至误打原字本身）；修复法 = 查池拿 `U+XXXX` 用 `chr()` 替换，**不要肉眼打字** |
| 跨批次复用冲突处理 | 分身各自选字导致 9 个写法被 >3 原字共用；修剪规则 = **保留字频序前 3**，被删空的字从池内补位 |
| draft 与 own 分离 | `draft_*` 是程序策略初选（assign.py），`own_*` 是逐字精筛终稿；前者可随时重算，后者是交付物 |
| 视觉相似度用 IoU+popcount | 暴力精确检索保证确定性（同输入同输出），不用 ANN；全量打分约 10 分钟 |

---

## 9. 已知限制（v1.5.0）

- **6 字跳过**（候选池无合格高可读写法，宁缺毋滥）：`矗 寡 乒 乓 凸 疫`。
- **284 字仅有 1 个写法**（为保证零同形、零他字繁体、零粗俗与高频首字独占而主动精简，质量优先于凑数）。
- **1011 个一级字无 kHanyuPinlu 字频**：字频表按默认 0 处理。
- **视觉维全量首次渲染约 10 分钟**（后续命中 `data/cache/` 秒级复用）。
- **与外部现成火星文表的重合度检查明确不做**：由下游项目自行评估（本仓库严格保持零参考洁净室合规）。

---

## 10. 路线图与里程碑

**一、初版收尾（v1.0.0）**
1. ✅ `README.md` / `CHANGELOG.md` / GitHub Actions CI（`.github/workflows/ci.yml`）

**二、质量二审（v1.1.0）**
2. ✅ 66 跳过字扩池救回 60 字 + 替换 32 条低质旧 IDS 写法 + 单写法补齐 + 跨语种符号软 IoU 池 + `reversibility_report.py` / `sync_sources.py`

**三、多样化 10 层风格生态与下游契约（v1.2.0 – v1.4.3）**
3. ✅ 独立风格层：拆字（`split_dictionary.tsv` 2554）、合字（`compound_dictionary.tsv` 31）、和风假名（`kana_dictionary.tsv` 66+`々`）、CLDR Emoji（`emoji_dictionary.tsv` 832）、谐音空耳（`pun_dictionary.tsv` 543）、拼音缩写（`abbrev_dictionary.tsv` 80+3755）、扩展非一级字（`own_dictionary_ext.tsv` 350/991）、韩文谚文（`hangul_dictionary.tsv` 1601）、宽召回官方异体（`wide_variants.tsv` 2268/2853）
4. ✅ 组合引擎与离线工坊：`pipeline/decorations.py`、`pipeline/text_fx.py`、`scripts/convert.py`（10 层 × 12 预设）、`export/preview.html`（单文件零外链）
5. ✅ 下游契约与全库加固（v1.4.2 – v1.5.0）：`export/manifest.json`（v1.1）、`export/reverse_index.json`（v1.1 含 `decoding_profiles` 安全层分级与字频加权排序）、Rime/搜狗/百度权重与零位次碰撞修复、离线 `data/trad_to_simp.tsv`（含日式新字体链）及全套 CI 防回归门禁

---

## 11. 附录

**主词库行示例**

```
# own_dictionary.tsv —— 注释行以 # 开头
的	啲 菂 旳
一	ー
了	瞭 ７ 孑
```

**来源表行示例**

```
的	啲	加偏旁	chise/ids @705448fa
的	旳	异体	Unihan 18.0.0 kSemanticVariant
```

**类型缩写**（review_sheet 输出）：繁=传统异体 义=语义变体 Z=Z变 混=confusable
谐=谐音 加=加偏旁 换=换偏旁 形=形近（分数=IoU×100）；⚠=草稿含 <0.50 弱候选。

**数据源版本**（详见 data/provenance.json）：Unihan 18.0.0、confusables latest、
chise/ids commit 705448fa、Noto Sans CJK SC 2.004（commit 165c01b4，仅渲染不分发）。
