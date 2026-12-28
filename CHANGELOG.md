# Changelog

本项目遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/) 与 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 规范。

## [1.4.3] - 2026-12-29

复查深度清洗与高频独占加固版本：彻底消除跨字视觉同形、他字繁体、粗俗不雅写法以及前 500 高频字首写法跨字撞车，写法级唯一还原率提升至 **92.71%**，Top200 高频字首选全表无歧义率达到 **100.00%**。

### Fixed

- **清除 37 对跨字视觉同形**：从 `own_dictionary.tsv` 移除全部与另一常用字同形的部首/兼容/普通字写法（如 `大→⽝`、`卡→⼗`、`帝→⻙`、`较→㬵`、`革→⾞`、`局→⾺`、`恩→⾵` 等）。
- **清除 118 对他字繁体写法**：从 `own_dictionary.tsv`（102 对）与 `own_dictionary_ext.tsv`（16 对，含 `嘹→瞭`）移除全部落入另一常用字繁体的写法（如 `收→敗`、`雪→雲`、`清→溝`、`们→門`、`陛→陸/陞` 等），避免阅读歧义与繁体误还原。
- **清除 4 对粗俗/不雅写法**：从主词库移除 `肉→肏`、`吊→屌`、`膛→膣`，从扩展词库移除 `腌→膣`（保留正常异体 `奸→姦`）。
- **消除前 500 高频字首写法撞车（83 对）**：对 `own_dictionary.tsv`（59 对，含 `哟→啲`）与 `own_dictionary_ext.tsv`（24 对）做不动点清理，使前 500 高频字第一写法在主/扩展两库全局独占。

### Added

- **离线繁转简防回归基表**：新增 `data/trad_to_simp.tsv`（1511 条，源于 `Unihan 18.0.0` + 13 条港台常见繁转简），确保 GitHub Actions CI 在无 `data/raw/` 环境下离线执行同等门禁。
- **新增 3 道 CI 硬门禁**：在 `pipeline/rarity.py`、`scripts/validate_dictionary.py` 与 `scripts/validate_ext_dict.py` 中强制拦截跨字同形、他字繁体、粗俗字黑名单（`VULGAR_CHARS`）以及前 500 高频字首写法复用。

### Changed

- **仅补齐清空条目（4 字）**：按质量优先原则不再为单写法硬补，仅从官方安全候选池补齐被清空的 `翔→祤 絴`、`吏→怘`、`陛→䧖 狴`（主词库）与 `哏→珢 硍`（扩展词库）。
- **同步重建全部导出与下游契约**：主词库 `3749 字 / 7771 写法 / 7198 种`（写法唯一还原率 **92.71%**，条目唯一 **85.87%**，平均扇出 `1.160`），扩展词库 `350 字 / 1001 写法`，Rime `7951 条`，搜狗/百度 `7759 条`，`export/reverse_index.json`（`single=11059 / phrase=3855 / compound=38`），`export/manifest.json`（`v1.4.3`）与 `export/preview.html`。

## [1.4.2] - 2026-12-28

主词库与扩展词库质量加固版本：面向下游生成与破译场景，全面清除同形假替换、跨库原字碰撞、语义反转、非 NFC 兼容字与跨库高频复用，并补齐防回归校验门禁。

### Fixed

- **清除 157 对同形假替换**：从 `own_dictionary.tsv` 移除全部康熙部首、部首补充、兼容表意及视觉同形假替换（如 `一→⼀`、`人→⼈`、`礼→礼`、`户→⼾`、`胶→㬵`）；`wide_variants.tsv` 保持不变以保留破译召回。
- **清除 124 对跨主/扩展词库原字碰撞**：从 `own_dictionary.tsv` 移除落入 `own_dictionary_ext.tsv` 原字集的全部碰撞写法，确保两份单字核心词库原字与写法严格互斥。
- **修复语义反转**：从主词库移除 `有→冇`，并将 `好→孬` 与 `有→冇` 共同纳入反义黑名单。
- **修复 2 对非 NFC 兼容字**：将 `季→秊 (U+F995)` 替换为 `秊 (U+79CA)`，移除 `礼→礼 (U+FA18)`，确保主/扩展词库全部写法满足 `NFC(w) == w`。
- **消除跨主/扩展词库合并复用 > 3**：从 `own_dictionary_ext.tsv` 移除 `哏→呡`、`哽→㹴`、`骼→䀩`（每字仍保留 2 个独占写法），使主/扩展两库合并后最大复用严格 ≤ 3。

### Changed

- **安全候选池补齐**：补齐清空条目（`吠→吙 㺴`、`有→㤢 㤫 㦽`）及全部 183 个因清理退化为单写法的原字，共补入 **186 个安全写法**（主词库 3749 字 / 7967 写法 / 7248 种，写法级唯一还原率提升至 **90.87%**）。
- **GB2312 区外优先重排**：保留 GB2312 二级字写法，对主词库 336 行及扩展词库执行稳定重排，确保每行内区外生僻写法一律排在二级字之前。
- **新增 4 道防回归守卫**：在 `pipeline/rarity.py`、`pipeline/dim_visual.py`、`scripts/validate_dictionary.py` 与 `scripts/validate_ext_dict.py` 中强制校验无同形替换、无主/扩展原字碰撞、强制 NFC 稳定及跨库合并复用 ≤ 3。
- **同步重建全部导出与下游契约**：更新 `own_dictionary_sources.tsv`、`own_dictionary_ext_sources.tsv`、`export/opencc_dict.txt`、`export/dictionary.json`、`export/dictionary_ext.json`、`export/zang_ai_sans.dict.yaml`（8153 条）、`export/sogou_phrases.ini` / `export/baidu_phrases.txt`（7924 条）、`export/reverse_index.json`（11,066 单字键 + 3,855 词组键 + 38 合字键）、`export/manifest.json`（`v1.4.2`）与 `export/preview.html`。

## [1.4.1] - 2026-12-28

### Fixed

- 修复 `scripts/validate_wide_variants.py` 在 Python 3.12（Unicode 15.1）CI 环境下将 Unihan 18.0 新分配汉字误判为控制字符（`Cn`）的问题。
- 统一 `data/provenance.json`、`NOTICE.txt` 与 `scripts/download_data.py` 输出为 LF 换行，确保 Windows 与 Linux 环境下 `export/manifest.json` 的字节数与 SHA-256 完全一致。

## [1.4.0] - 2026-12-28

GPL-3.0 开源火星文词库底座扩容与下游消费契约版本：面向 Mojibox 等上游生成与破译还原项目，补齐现代高频非一级字、韩文谚文形近、官方宽召回异体表、345 条系统化谐音词组，并提供机器可读 `manifest.json`、预构建全词库分层反向索引 `reverse_index.json` 与搜狗/百度输入法短语导出。

### Added

- **现代高频非一级字扩展单字词库**：新增 `pipeline/build_ext_dict.py`、`scripts/validate_ext_dict.py`、`own_dictionary_ext.tsv`、`own_dictionary_ext_sources.tsv` 与 `export/dictionary_ext.json`，覆盖 **350 字 / 1043 写法**（全部 100% 独占零歧义，补齐 `嗯、囧、怼、喵、嗨、靓、飙` 等高频非一级简体字）。
- **韩文谚文形近词库**：新增 `pipeline/build_hangul.py`、`scripts/validate_hangul.py`、`hangul_dictionary.tsv` 与 `export/hangul_dictionary.json`，覆盖 **1601 字 / 2060 种谚文**（Noto Sans CJK IoU ≥ 0.40，复用上限 ≤ 3，标注需韩文字体回退环境）。
- **宽召回官方异体 / 部首 / 兼容字对照表（破译专用）**：新增 `pipeline/build_wide_variants.py`、`scripts/validate_wide_variants.py`、`wide_variants.tsv` 与 `export/wide_variants.json`，汇总 Unihan 全量变体、`confusables.txt` 与 Unicode 官方 NFKC 康熙部首/兼容表意等价映射，覆盖 **2286 字 / 2915 变体对**。
- **下游消费标准契约与输入法导出**：新增 `scripts/build_downstream_exports.py` 与 `scripts/validate_downstream.py`，输出：
  - `export/manifest.json`：机器可读总目录（覆盖全部 **10 份独立词库 + 6 份导出** 的路径、方向、条数、字节数与 SHA-256）；
  - `export/reverse_index.json`：预构建全词库分层反向索引（**11,021 单字键 + 3,855 词组/拆字/空耳键 + 38 合字键**），按层级置信度与字频排序，供上游破译器 `O(1)` 查表；
  - `export/sogou_phrases.ini` & `export/baidu_phrases.txt`：各 **8020 条**搜狗与百度输入法自定义短语。

### Changed

- **词组级谐音 / 空耳 / 数字密码大幅扩容**：`pipeline/build_pun.py` 与 `pun_dictionary.tsv` 词组条目由 115 条扩至 **345 条**（中英空耳 72 + 口语谐音 183 + 数字密码 90，含 220 条 Unihan 单字音译共 **565 条**），同步重建 `export/preview.html`。
- **CI 校验扩展至 16 道门禁**：`.github/workflows/ci.yml` 新增扩展单字、谚文、宽召回异体与下游消费契约校验。

## [1.3.0] - 2026-12-28

10 层全能火星文组合工坊版本：新增谐音空耳、拼音首字母缩写、汉字乱序可读体、Unicode 英数花体与颜文字/对称网名包装 5 大独立风格层，并将组合转换器与纯本地离线 HTML 工坊升级至 **10 大风格层 × 12 套预设**。

### Added

- **谐音梗 / 中英空耳 / 数字密码词库**：新增 `pipeline/build_pun.py`、`scripts/validate_pun.py`、`pun_dictionary.tsv` 与 `export/pun_dictionary.json`，共 **335 条**（32 条中英空耳如 `大步流星→W星`、`看看你的→cancanneed`、`加油→+U`、`谢谢→3Q`，49 条口语谐音如 `不要→表`、`这样子→酱紫`、`什么→神马`，34 条数字密码如 `我爱你→520`、`一生一世→1314`、`一起→17`，以及 **220 条**基于 `Unihan 18.0.0 kMandarin` 自动生成的单字字母/数字音译）。
- **拼音首字母黑话缩写 & 全量一级字首字母表**：新增 `pipeline/build_abbrev.py`、`scripts/validate_abbrev.py`、`abbrev_dictionary.tsv` 与 `export/abbrev_dictionary.json`，包含 **80 条**经 Unihan 逐字核验的高频词组缩写（`笑死我了→xswl`、`永远的神→yyds`、`啊我死了→awsl`、`有一说一→u1s1` 等）与 **3755 / 3755** 全量 GB2312 一级字首字母表。
- **文本特效与包装引擎**：新增 `pipeline/text_fx.py` 与 `scripts/test_text_fx.py`，提供：
  - **Typoglycemia 汉字乱序可读体**（保首尾、不重复交换内部相邻字，如“研表究明，汉字的序顺并不定一能影阅响读”）；
  - **6 套 Unicode 英数花体**（原样 / 数学花体 / 哥特黑体 / 双线体 / 带圈体 / 全角复古，完整处理 BMP 特殊码点并通过 `unicodedata` 校验）；
  - **12 款颜文字 + 8 款对称网名框 + 宽间距模式**（全量经 Windows 核心字体 cmap 实测零缺字，宽间距保护组合花纹与重叠 Emoji）。

### Changed

- **统一 10 层组合转换器与 12 套预设**：升级 `pipeline/decorations.py` 与 `scripts/convert.py`，词组级改为全局最长匹配（长词优先于短词），新增 `pun_meme`（抽象谐音梗）、`typo_chaos`（汉字乱序体）、`pinyin_code`（黑话缩写）与 `millennium_nick`（千禧网名）4 套一键预设。
- **离线 HTML 交互工坊升级**：更新 `scripts/build_preview.py` → `export/preview.html`（单文件零外链），支持可折叠分组面板实时调节全部 10 大风格层与 12 套预设。
- **扩展 CI 自动化门禁**：`.github/workflows/ci.yml` 新增 `validate_pun.py`、`validate_abbrev.py`、`test_text_fx.py` 与新预设 CLI 冒烟测试。

## [1.2.0] - 2026-12-28

多样化火星文生态大版本：建立**风格层隔离、互不冲突**的多层扩展架构，新增拆字、合字、和风假名 & 叠字 `々`、Unicode CLDR 象形 Emoji、字符花纹装饰引擎与纯本地零外链 HTML 组合工坊，同时修复单字主词库中 `好 → 孬` 的语义反转问题并从管线源头加装护栏。

### Added

- **分级拆字词库（1 → 2~3 字）**：新增 `pipeline/build_split.py`、`scripts/validate_split.py`、`split_dictionary.tsv` 与 `export/split_dictionary.json`（基于 CHISE IDS，共 **2562 条**，含 **1175 条**纯一级独立成字如 `好→女子`、`明→日月`、`想→相心` 及 **1387 条**可读偏旁拆字如 `他→亻也`、`说→讠兑`）。
- **合字词库（2~3 字 → 1 个合体字）**：新增 `pipeline/build_compound.py`、`scripts/validate_compound.py`、`compound_dictionary.tsv` 与 `export/compound_dictionary.json`（基于 CHISE IDS 结构核验，共 **38 条**，如 `不好→孬`、`不要→嫑`、`不用→甭`、`不大→奀`、`不正→歪`、`明白→㿢`、`火火火→焱`）。
- **和风假名风格层 & 叠字 `々`**：新增 `pipeline/build_kana.py`、`scripts/validate_kana.py`、`kana_dictionary.tsv` 与 `export/kana_dictionary.json`（共 **66 条**：9 条日语助词直通如 `的→の`/`也→も`/`吗→か`/`呢→ね`、1 条草书视觉借形 `好→ぬ`、56 条万叶假名正统字源），并支持动态和风叠字 `々`（如 `慢慢→慢々`、`天天→天々`）。不同风格层彼此独立，允许跨层重叠而不构成冲突。
- **象形 Emoji 词库（Unicode CLDR 官方标注）**：在 `scripts/download_data.py` 接入 `unicode-org/cldr` 官方 `zh.xml`（记录 SHA-256 至 `data/provenance.json` 与 `NOTICE.txt`），新增 `pipeline/build_emoji.py`、`scripts/validate_emoji.py`、`emoji_dictionary.tsv` 与 `export/emoji_dictionary.json`（共 **854 条**：**762 条**词组如 `星星→⭐⭐`、`月亮→🌙`、`樱花→🌸` 与 **92 条**具象单字）。
- **Unicode 字符花纹装饰引擎与组合 CLI**：新增 `pipeline/decorations.py` 与 `scripts/convert.py`，提供 **15 种**经 Windows 系统字体实测的字符花纹（菊花 `U+0489`、光环、删线、斜杠、双线、波浪、顶星芒、泡泡、闪电、菱形/圆圈/方框套字、轻/中度可控故障）、**10 种**饰框、**6 种**字间点缀与 **8 套**一键组合预设；花纹自动跳过彩色 Emoji 防止渲染错位。
- **纯本地离线 HTML 交互工坊**：新增 `scripts/build_preview.py` → `export/preview.html`（单文件零外链），支持全部风格层实时叠加、字体栈切换、逐字溯源查看与一键复制。

### Fixed

- **修复单字词库 `好 → 孬` 语义反转 Bug**：在 `pipeline/dim_ids.py` 新增否定部件（`不/无/無/非/勿/莫`）防反转过滤，避免“否定字 + 原字”合体字再进入单字加偏旁候选池；将 `own_dictionary.tsv` 中 `好` 修正为 `恏 䒵 㚥`（全部 100% 独占零歧义，`不好 → 孬` 归入合字词库），同步更新来源表与 OpenCC / JSON / Rime（`version: "1.2"`）导出。
- **扩展 CI 自动化校验**：`.github/workflows/ci.yml` 新增拆字、合字、Emoji、和风假名词库校验及多预设 CLI 冒烟测试。

## [1.1.0] - 2026-12-28

质量二审版本：优化换偏旁与符号视觉候选池，一级字覆盖率提升至 **99.84%**（3749 / 3755），大幅补齐单写法字并升级 Top200 高频字跨语种借形符号，同时保持唯一还原率稳中有升。

### Added

- **跳过字扩池重捞（+60 原字）**：覆盖数由 3689 增至 **3749 / 3755**，跳过字由 66 缩减至 6（`矗 寡 乒 乓 凸 疫`）。
- **单写法字复核补齐（+479 条第 2 写法）**：单写法原字由 575 降至 **96**（≥2 写法覆盖率 97.44%），写法总量由 7434 增至 **8064**（去重 **7314** 种）。
- **非 CJK 符号与跨语种软 IoU 视觉维度（`symbols`）**：新增 `candidates/visual_symbols.tsv`（1441 个 Windows 可显示字符，2px 膨胀软 F1+IoU 并过滤实心块干扰），为 26 个 Top200 高频字升级独占借形符号（如 `人→λ`、`中→Ф/Φ`、`二→ニ`、`无→え`、`本→ホ`、`水→⺢/ж`、`力→ㄌ`、`又→ㄡ/ヌ`）。
- **新增二审工具脚本**：
  - `scripts/reversibility_report.py`：构建 `写法 → 原字` 反向索引并量化写法级（90.55%）、条目级（82.13%）与字频加权（94.18%）唯一还原率。
  - `scripts/sync_sources.py`：自动同步 `own_dictionary_sources.tsv`。

### Changed

- **修复 IDS 换偏旁排序缺陷**：`pipeline/ids_io.py` 与 `pipeline/dim_ids.py` 按部件频次区分“保稀有主部件换形旁”与“保大众偏旁换主体”，默认候选池容量由 `--top 10` 扩至 `--top 20`，并替换了初版因此混入主词库的 **32 条**低可读性旧写法。
- **独立视觉池缓存键**：`pipeline/render.py` 缓存文件名加入池大小与内容摘要，避免 `visual` / `symbols` / `hangul` 互相覆盖缓存。
- **同步更新全部导出产物**：OpenCC（3749 行）、JSON（3749 键）、Rime（8257 条目，`version: "1.1"`）。

## [1.0.0] - 2026-12-28

首个正式版本发布：完成 GB2312 一级常用字到生僻火星文写法的全量可溯源构建、逐字精筛、三重校验与多格式导出。

### Added

- **主词库与逐条溯源**：
  - 发布 [`own_dictionary.tsv`](own_dictionary.tsv)：覆盖 **3689 / 3755** 个 GB2312 一级常用字（跳过 66 字），共 **7434** 条写法（去重 **6740** 种），每字 1–3 个候选，同一写法最多被 3 个原字共用（超过 3 字为 0）。
  - 发布 [`own_dictionary_sources.tsv`](own_dictionary_sources.tsv)：完整记录全部 7434 条写法的来源类型（形近 2528 / 异体 1980 / 加偏旁 1616 / 谐音 682 / 换偏旁 628）及数据出处版本。
- **多格式导出（`export/`）**：
  - OpenCC 文本词典 [`export/opencc_dict.txt`](export/opencc_dict.txt)（3689 行）。
  - JSON 映射 [`export/dictionary.json`](export/dictionary.json)（3689 键）。
  - Rime 输入法词典 [`export/zang_ai_sans.dict.yaml`](export/zang_ai_sans.dict.yaml)（7619 条目，含多音字与推荐度权重）。
- **可复现构建与校验管线**：
  - 数据源自动下载与摘要溯源脚本（`scripts/download_data.py`、`data/provenance.json`、`NOTICE.txt`、`LICENSE`）。
  - GB2312 一级/二级字表生成与四维候选池管线（`pipeline/`：异体变体、CHISE IDS 加/换偏旁、本地渲染 IoU 形近、Unihan 谐音）。
  - 精筛工作表、分片合并、池内硬校验、格式与来源校验及导出一致性校验脚本（`scripts/`）。
- **项目文档与自动化 CI**：
  - 新增 [`README.md`](README.md)、[`CHANGELOG.md`](CHANGELOG.md)、[`HANDOVER.md`](HANDOVER.md)、[`PROGRESS.md`](PROGRESS.md) 与 [`mars.md`](mars.md)。
  - 新增 GitHub Actions CI 工作流（`.github/workflows/ci.yml`），在推送与 PR 时自动校验词库格式、来源表完整性、导出产物一致性与脚本语法。

### Known Limitations

- 66 个 GB2312 一级字因候选池内暂无合格生僻写法而跳过；575 个原字当前仅有 1 个写法。
- 仅包含单字一对一替换，不含拆字（如“好→女子”）或词组级谐音（如“什么→神马”）。
- 韩文谚文形近候选因 Windows 默认中文字体不含谚文字形，未纳入主词库（独立保留于本地可生成的 `candidates/visual_hangul.tsv`）。
