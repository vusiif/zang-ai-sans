# Changelog

本项目遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/) 与 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 规范。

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
