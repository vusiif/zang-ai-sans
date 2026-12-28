# 交接文档（HANDOVER.md）

> 面向对象：接手本仓库的工程师 / AI agent
> 更新：2026-12-29 ｜ 当前状态：main @ v1.4.3 ｜ 共 **10 份独立词库 + 下游契约**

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
| 写法总数 / 种类 | **7771 / 7198** |
| 每字写法数 | 1 个:245 ｜ 2 个:2986 ｜ 3 个:518 |
| 写法复用 | 1 字独占:6673 ｜ 2 字:477 ｜ 3 字:48 ｜ **>3: 0**（主/扩展合并 ≤3；前 500 高频字首写法全局独占） |
| 来源类型 | 形近2706 / 异体1868 / 加偏旁1690 / 换偏旁787 / 谐音720 |
| 生僻分级（按种类） | GB2312 区外 6439 / 二级字 759 / **一级字 0**（每行区外均排在二级字前） |
| 导出 | opencc 3749 行 ｜ json 3749 键 ｜ rime 7951 条目 ｜ sogou/baidu 7759 条 |
| 还原性（`reversibility_report.py`） | 写法唯一还原 92.71%（歧义 7.29%）｜ 条目唯一 85.87% ｜ 平均扇出 1.160 ｜ Top200 首选无歧义 100.00% |
| 独立风格扩展层（互不冲突） | 扩展非一级字 350 ｜ 谚文 1601 ｜ 宽召回异体 2286（2915 对） ｜ 拆字 2562 ｜ 合字 38 ｜ 假名 66+`々` ｜ Emoji 854 ｜ 谐音空耳 565（345 词+220 字） ｜ 拼音缩写 80+3755 首字母 ｜ `export/manifest.json` + `export/reverse_index.json` + 搜狗/百度短语 |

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
4. **单字红线**：一换一；拆字（好→女子）和词组谐音（什么→神马）暂不入库。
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

## 9. 已知限制

- **66 字跳过**（无合格池内候选）：b04 跳 34、b05 跳 31、b06 跳 1。
  查看：`set(chars_level1) - set(词库原字)`。
- **575 字只有 1 个写法**（宁缺毋滥的结果，可二审补第 2 个）。
- **1011 个一级字无 kHanyuPinlu 字频** → `review_sheet` 把它们排在最后，
  不代表字不常用。
- 视觉维全量打分 ~10 分钟（可做分块/降采样优化）。
- 谚文候选 `candidates/visual_hangul.tsv`（3755×10）**闲置未用**。
- 词组级火星文（什么→神马）mars.md 明确"暂不处理"，需要时另立文件。
- **与旧表的重合度检查明确不做**——由 Mojibox 项目单独负责（保持零参考）。

---

## 10. 路线图（按优先级）

**一、收尾（已完成）**
1. ✅ `README.md` —— 仓库门面（简介/格式/重建步骤/合规摘要）
2. ✅ `CHANGELOG.md` + `git tag -a v1.0.0` —— 版本契约
3. ✅ GitHub Actions（`.github/workflows/ci.yml`）—— push/PR 自动跑 `validate_dictionary` + `scripts/check_exports.py`（OpenCC/JSON/Rime 一致性）+ Python 语法检查；池内校验需 `candidates/`，已写入 `README.md` 本地步骤

**二、质量二审（已完成，已发 v1.1.0）**
4. ✅ 66 跳过字扩池重捞：修复 `ids_io.py`/`dim_ids.py` 换偏旁“保核心部件”评分 + `--top 20` 扩池，救回 **60/66** 字（仅余 6 字宁缺毋滥跳过），并同步替换了 32 条老 IDS 低质写法
5. ✅ 575 单写法字复核补第 2 个：4 路并行精筛 + 码点/池内/复用交叉校验，补齐 **479** 字（单写法字降至 96）
6. ✅ Top200 高频字“千禧味”定向扩池：新增 `visual_symbols.tsv`（1441 个 Windows 可显示跨语种/符号软 IoU 池），为 26 个高频核心字升级独占借形符号
7. ✅ 还原性报告：新增 `scripts/reversibility_report.py`（反向索引 + 写法/条目/字频加权歧义率量化）与 `scripts/sync_sources.py`（来源表自动同步）

**三、功能扩展（按需）**
8. ✅ 谚文单独词典（`pipeline/build_hangul.py` → `hangul_dictionary.tsv` 1601 字 / 2060 谚文，`scripts/validate_hangul.py`）
9. ✅ 静态预览网页（`scripts/build_preview.py` → `export/preview.html`，单文件零外链）
10. ✅ 搜狗/百度输入法格式（`scripts/build_downstream_exports.py` → `export/sogou_phrases.ini`、`export/baidu_phrases.txt`）
11. ✅ 词组级火星文新管线（`pun_dictionary.tsv` 已扩至 345 词组 + 220 单字，`abbrev_dictionary.tsv` 80 词组）
12. ✅ 现代高频非一级字扩展词库（`pipeline/build_ext_dict.py` → `own_dictionary_ext.tsv` 350 字 / 1043 写法，`scripts/validate_ext_dict.py`）
13. ✅ 宽召回官方异体/部首/兼容字对照表（`pipeline/build_wide_variants.py` → `wide_variants.tsv` 2286 字 / 2915 对，`scripts/validate_wide_variants.py`）
14. ✅ 下游消费标准契约（`export/manifest.json` + 预构建全词库分层反向索引 `export/reverse_index.json`，`scripts/validate_downstream.py`）
12. ✅ 分级拆字词库（`pipeline/build_split.py` → `split_dictionary.tsv` 2562 条：1175 纯字 + 1387 偏旁，`scripts/validate_split.py` 校验，独立不污染主词库）
13. ✅ Unicode 字符花纹引擎与组合 CLI（`pipeline/decorations.py` + `scripts/convert.py`，15 种 Windows 字体实测花纹 + 10 种饰框 + 7 种组合预设，支持单字/拆字/Emoji/花纹自由叠加，花纹自动跳过 Emoji 防错位）
14. ✅ 象形 Emoji 词库（`pipeline/build_emoji.py` 基于 Unicode CLDR `zh.xml` 官方标注 → `emoji_dictionary.tsv` 854 条：762 词组 + 92 单字，叠词如 `星星→⭐⭐`，`scripts/validate_emoji.py` 校验）
15. ✅ 合字词库与语义反转防呆（`pipeline/dim_ids.py` 屏蔽含否定部件的加偏旁反转；主词库修复 `好→恏 䒵 㚥`；新增 `pipeline/build_compound.py` → `compound_dictionary.tsv` 38 条如 `不好→孬`、`不要→嫑`、`不用→甭`）
16. ✅ 和风假名 & 叠字 `々` 风格层（`pipeline/build_kana.py` → `kana_dictionary.tsv` 66 条：助词直通 `的→の`、草书借形 `好→ぬ`、万叶假名字源 + 动态叠字 `々`，风格层独立不与主词库冲突）
17. ✅ 谐音梗 / 中英空耳 / 数字密码词库（`pipeline/build_pun.py` → `pun_dictionary.tsv` 335 条：32 空耳如 `大步流星→W星`、`看看你的→cancanneed` + 49 口语 + 34 数字 + 220 Unihan 单字音译，`scripts/validate_pun.py`）
18. ✅ 拼音首字母缩写词库（`pipeline/build_abbrev.py` → `abbrev_dictionary.tsv` 80 词组 + 3755 全量一级字首字母表，Unihan 核验，`scripts/validate_abbrev.py`）
19. ✅ 文本特效与包装引擎（`pipeline/text_fx.py` + `scripts/test_text_fx.py`：Typoglycemia 汉字乱序、6 套 Unicode 英数花体、12 款 Windows 实测颜文字、8 款对称网名饰框与宽间距，全部接入 `convert.py` 与 `export/preview.html`）

---

## 11. 附录

**主词库行示例**

```
# own_dictionary.tsv —— 注释行以 # 开头
的	啲 菂 旳
一	⼀ ー ㄧ
了	孑 瞭 ７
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
