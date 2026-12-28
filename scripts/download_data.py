#!/usr/bin/env python3
"""下载官方数据源，记录 SHA-256，生成 data/provenance.json 与 NOTICE.txt。

数据源（只从官方地址下载，见 mars.md 第三节）：
  1. Unicode Unihan          -> 异体字 / kMandarin 谐音 / kHanyuPinlu 字频
  2. Unicode confusables.txt -> 易混字符（补充源）
  3. chise/ids (git clone)   -> IDS 字形结构
  4. Noto Sans CJK SC OTF    -> 本地字形渲染（不分发）
  5. Unicode License v3 / GPL-3.0 / SIL OFL 许可文本

幂等：目标文件已存在则复用（跳过下载），SHA-256 照记。
"""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
UNIHAN_DIR = RAW / "Unihan"
FONTS = DATA / "fonts"
IDS_DIR = DATA / "ids"
LIC = DATA / "licenses"

HEADERS = {"User-Agent": "zang-ai-sans/1.0 (official data acquisition)"}

UNIHAN_URLS = [
    "https://www.unicode.org/Public/18.0.0/ucd/Unihan.zip",
    "https://www.unicode.org/Public/zipped/latest/Unihan.zip",
]
UNIHAN_MEMBERS = ["Unihan_Readings.txt", "Unihan_Variants.txt"]
CONFUSABLES_URLS = ["https://www.unicode.org/Public/security/latest/confusables.txt"]
CLDR_COMMIT = "3d0650797424d10f79250c6b951fcd1d748c3835"
CLDR_ZH_URLS = [
    f"https://raw.githubusercontent.com/unicode-org/cldr/{CLDR_COMMIT}/common/annotations/zh.xml",
    "https://raw.githubusercontent.com/unicode-org/cldr/main/common/annotations/zh.xml",
]
UNICODE_LICENSE_URLS = ["https://www.unicode.org/license.txt"]
GPL3_URLS = ["https://www.gnu.org/licenses/gpl-3.0.txt"]
OFL_URLS = [
    "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanssc/OFL.txt",
    "https://openfontlicense.org/documents/OFL-1.1.txt",
]

IDS_REPO = "https://github.com/chise/ids.git"
NOTO_PATH = "Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf"
NOTO_RAW = "https://raw.githubusercontent.com/notofonts/noto-cjk/{ref}/" + NOTO_PATH
NOTO_COMMIT_API = (
    "https://api.github.com/repos/notofonts/noto-cjk/commits"
    f"?path={NOTO_PATH}&per_page=1"
)
GF_NOTO_SC = (
    "https://raw.githubusercontent.com/google/fonts/main/"
    "ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf"
)

records: list[dict] = []
PREV_URLS: dict[str, str] = {}


def _load_prev_urls() -> None:
    """读取已有 provenance.json 的真实下载地址，避免重跑后退化成 'cached'。"""
    path = DATA / "provenance.json"
    if not path.exists():
        return
    try:
        for r in json.loads(path.read_text(encoding="utf-8")).get("sources", []):
            url = r.get("url") or ""
            if url and url != "cached":
                PREV_URLS[r.get("file", "")] = url
    except Exception:  # noqa: BLE001 - 解析失败则回退到主地址
        pass


_load_prev_urls()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out, 1 << 20)


def fetch_first(urls: list[str], dest: Path) -> tuple[str, bool]:
    """依次尝试 urls，返回 (实际 URL, 是否复用了已存在文件)。"""
    if dest.exists() and dest.stat().st_size > 0:
        rel = dest.relative_to(ROOT).as_posix()
        return (PREV_URLS.get(rel, urls[0]), True)
    last_err: Exception | None = None
    for url in urls:
        try:
            print(f"  downloading {url}")
            fetch(url, dest)
            return (url, False)
        except Exception as e:  # noqa: BLE001 - 逐个回退
            last_err = e
            print(f"    failed: {e}")
    raise SystemExit(f"所有地址均失败: {urls} ({last_err})")


def record(source_id: str, title: str, purpose: str, url: str, version: str,
           file: Path, license_name: str, license_file: str = "",
           copyright_line: str = "", notes: str = "") -> None:
    rel = file.relative_to(ROOT).as_posix() if file.is_relative_to(ROOT) else str(file)
    rec = {
        "id": source_id,
        "title": title,
        "purpose": purpose,
        "url": url,
        "version": version,
        "file": rel,
        "sha256": sha256_file(file) if file.exists() else None,
        "bytes": file.stat().st_size if file.exists() else None,
        "license": license_name,
        "license_file": license_file,
        "copyright": copyright_line,
        "notes": notes,
    }
    records.append(rec)
    print(f"  [{source_id}] sha256={str(rec['sha256'])[:16]}… ({rec['bytes']} bytes)")


def run_git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=IDS_DIR, capture_output=True,
                         text=True, check=True, encoding="utf-8")
    return out.stdout.strip()


def acquire_ids() -> tuple[str, str]:
    """克隆 chise/ids，返回 (commit, 声明许可证的文件)。"""
    if (IDS_DIR / ".git").exists():
        print("  data/ids already cloned, reusing")
    else:
        print(f"  cloning {IDS_REPO}")
        subprocess.run(["git", "clone", "--depth", "1", IDS_REPO, str(IDS_DIR)],
                       check=True, capture_output=True, text=True)
    commit = run_git("rev-parse", "HEAD")
    # 许可证声明文件（不同版本布局可能不同）
    lic_file = ""
    for name in ("COPYING", "LICENSE", "README.md", "README"):
        if (IDS_DIR / name).exists():
            lic_file = name
            break
    if lic_file:
        shutil.copyfile(IDS_DIR / lic_file, LIC / f"chise-{lic_file}")
    return commit, lic_file


def resolve_noto_ref() -> str:
    try:
        req = urllib.request.Request(NOTO_COMMIT_API, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
        sha = data[0]["sha"]
        print(f"  noto-cjk pinned commit: {sha}")
        return sha
    except Exception as e:  # noqa: BLE001 - 回退 main 分支
        print(f"    commit resolve failed ({e}), fallback to main")
        return "main"


def font_info(path: Path) -> str:
    try:
        from fontTools.ttLib import TTFont
        with TTFont(str(path), lazy=True) as f:
            name = f["name"].getDebugName(4) or f["name"].getDebugName(1) or "?"
            ver = f["name"].getDebugName(5) or ""
        return f"{name} {ver}".strip()
    except Exception as e:  # noqa: BLE001
        return f"(name table unreadable: {e})"


def build_notice(prov: dict) -> str:
    by_id = {r["id"]: r for r in prov["sources"]}

    def block(num: int, sid: str) -> str:
        r = by_id.get(sid)
        if not r:
            return ""
        lines = [
            f"[{num}] {r['title']}",
            f"     用途    : {r['purpose']}",
            f"     地址    : {r['url']}",
            f"     版本    : {r['version']}",
            f"     文件    : {r['file']}",
            f"     SHA-256 : {r['sha256']}",
        ]
        if r["license_file"]:
            lines.append(f"     许可    : {r['license']}（全文见 {r['license_file']}）")
        else:
            lines.append(f"     许可    : {r['license']}")
        if r["copyright"]:
            lines.append(f"     版权    : {r['copyright']}")
        if r["notes"]:
            lines.append(f"     备注    : {r['notes']}")
        return "\n".join(lines) + "\n"

    extra = "".join(block(i, sid) for i, sid in
                    enumerate(["unihan", "confusables", "cldr-zh", "ids", "noto-font",
                               "unicode-license", "gpl3", "ofl"], 1))
    env = prov.get("environment", {})
    return f"""\
========================================================================
zang-ai-sans 火星文字库 — 数据来源与许可声明 (NOTICE)
========================================================================
本词库以 GPL-3.0-or-later 发布（许可文本见 LICENSE）。
生成词库所用的第三方数据均从官方地址下载；文件摘要（SHA-256）记录于
data/provenance.json，可随时复核。

{extra}
------------------------------------------------------------------------
[运行环境] {env.get('python', '')} / Pillow {env.get('pillow', '')} /
           numpy {env.get('numpy', '')} / fontTools {env.get('fonttools', '')}
           （字形渲染结果依赖渲染库版本，复现时请保持一致）

------------------------------------------------------------------------
来源约束声明
- 本词库不读取、不参考、不复制任何现成火星文字表 / 词典 / 转换库
  （禁用清单见 mars.md 第三节），不与其"交叉验证"，不凭记忆默写旧表。
- 人工精筛只能从候选池（candidates/*.tsv）中取舍，不添加池外字符。
- 每条映射的来源类型与数据出处记录于 own_dictionary_sources.tsv。
========================================================================
"""


def main() -> None:
    for d in (RAW, UNIHAN_DIR, FONTS, IDS_DIR, LIC):
        d.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print("==1/5 Unicode Unihan ==")
    unihan_url, _ = fetch_first(UNIHAN_URLS, RAW / "Unihan.zip")
    with zipfile.ZipFile(RAW / "Unihan.zip") as zf:
        for member in UNIHAN_MEMBERS:
            target = UNIHAN_DIR / member
            with zf.open(member) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
    record("unihan", "Unicode Unihan 数据",
           "异体字/繁简变体、谐音(kMandarin)、字频(kHanyuPinlu)",
           unihan_url, "18.0.0（Unihan.zip 内文件另行记录摘要）",
           RAW / "Unihan.zip", "Unicode License v3",
           license_file="data/licenses/unicode-license.txt",
           copyright_line="Copyright © 1991-2024 Unicode, Inc.（以许可文本为准）",
           notes="解压文件: " + ", ".join(
               f"data/raw/Unihan/{m} ({sha256_file(UNIHAN_DIR / m)[:16]}…)"
               for m in UNIHAN_MEMBERS))

    print("== 2/6 confusables ==")
    url, _ = fetch_first(CONFUSABLES_URLS, RAW / "confusables.txt")
    record("confusables", "Unicode confusables.txt", "易混字符（补充源）",
           url, "latest（内容摘要为准）", RAW / "confusables.txt",
           "Unicode License v3",
           license_file="data/licenses/unicode-license.txt",
           copyright_line="Copyright © 1991-2024 Unicode, Inc.（以许可文本为准）")

    print("== 3/6 Unicode CLDR zh.xml (Emoji 中文标注) ==")
    cldr_url, _ = fetch_first(CLDR_ZH_URLS, RAW / "cldr_annotations_zh.xml")
    record("cldr-zh", "Unicode CLDR 中文 Emoji 标注", "象形 Emoji 词库（emoji_dictionary.tsv）",
           cldr_url, f"commit {CLDR_COMMIT}", RAW / "cldr_annotations_zh.xml",
           "Unicode License v3",
           license_file="data/licenses/unicode-license.txt",
           copyright_line="Copyright © 1991-2026 Unicode, Inc.（以许可文本为准）")

    print("== 3/5 chise/ids ==")
    commit, lic_file = acquire_ids()
    ids_probe = IDS_DIR / "IDS-UCS-Basic.txt"
    if not ids_probe.exists():
        raise SystemExit(f"IDS-UCS-Basic.txt 不在预期位置: {list(IDS_DIR.glob('IDS*'))[:5]}")
    record("ids", "CHISE IDS（表意文字描述序列）",
           "字形结构反查（加偏旁/换偏旁）",
           IDS_REPO, f"commit {commit}", ids_probe,
           "GPL-2.0-or-later",
           license_file=f"data/licenses/chise-{lic_file}" if lic_file else "",
           copyright_line="CHISE 项目作者及各数据文件内声明",
           notes="完整仓库克隆于 data/ids/（不入库）")

    print("== 4/5 渲染字体 Noto Sans CJK ==")
    font_path = FONTS / "NotoSansCJKsc-Regular.otf"
    if font_path.exists() and font_path.stat().st_size > 0:
        rel = font_path.relative_to(ROOT).as_posix()
        font_url = PREV_URLS.get(rel, NOTO_RAW.format(ref="main"))
    else:
        font_url = ""
        ref = resolve_noto_ref()
        for candidate in (NOTO_RAW.format(ref=ref), NOTO_RAW.format(ref="main"),
                          GF_NOTO_SC):
            try:
                print(f"  downloading {candidate}")
                fetch(candidate, font_path)
                font_url = candidate
                break
            except Exception as e:  # noqa: BLE001
                print(f"    failed: {e}")
        if not font_url:
            raise SystemExit("字体下载全部失败")
    record("noto-font", "Noto Sans CJK SC Regular（渲染字体）",
           "本地字形渲染与视觉相似度计算（不分发）",
           font_url, font_info(font_path), font_path,
           "SIL Open Font License 1.1",
           license_file="data/licenses/OFL-1.1.txt" if (LIC / "OFL-1.1.txt").exists() else "",
           notes="字体仅用于渲染；词库只含计算得出的字符映射，不分发字体文件或字形轮廓")

    print("== 5/5 许可文本 ==")
    url, _ = fetch_first(UNICODE_LICENSE_URLS, LIC / "unicode-license.txt")
    record("unicode-license", "Unicode License v3 文本", "Unihan/confusables 许可",
           url, "latest", LIC / "unicode-license.txt", "Unicode License v3")
    url, _ = fetch_first(GPL3_URLS, LIC / "gpl-3.0.txt")
    record("gpl3", "GNU GPL-3.0 许可文本", "本项目 LICENSE",
           url, "3.0", LIC / "gpl-3.0.txt", "GPL-3.0-or-later")
    shutil.copyfile(LIC / "gpl-3.0.txt", ROOT / "LICENSE")
    try:
        url, _ = fetch_first(OFL_URLS, LIC / "OFL-1.1.txt")
        record("ofl", "SIL OFL 1.1 许可文本", "渲染字体许可",
               url, "1.1", LIC / "OFL-1.1.txt", "OFL-1.1")
    except SystemExit:
        print("  OFL 文本获取失败（不影响主流程，NOTICE 中以字体自带许可为准）")

    env = {
        "python": platform.python_version(),
        "pillow": _version("PIL"),
        "numpy": _version("numpy"),
        "fonttools": _version("fontTools"),
    }
    prov = {
        "project": "zang-ai-sans",
        "generated_at": started,
        "generator": "scripts/download_data.py",
        "sources": records,
        "environment": env,
    }
    (DATA / "provenance.json").write_text(
        json.dumps(prov, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    (ROOT / "NOTICE.txt").write_text(build_notice(prov), encoding="utf-8", newline="\n")
    print("\nwritten: data/provenance.json, NOTICE.txt, LICENSE")
    for r in records:
        print(f"  {r['id']:16s} {str(r['sha256'])[:16]}…  {r['file']}")


def _version(mod: str) -> str:
    try:
        m = __import__(mod)
        return getattr(m, "__version__", getattr(m, "version", "?"))
    except Exception:  # noqa: BLE001
        return "?"


if __name__ == "__main__":
    main()
