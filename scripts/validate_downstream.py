#!/usr/bin/env python3
"""下游消费契约校验（仅依赖仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. export/manifest.json 为 UTF-8 无 BOM 合法 JSON，且声明的每个文件均存在、字节数与 SHA-256 100% 匹配
  2. export/reverse_index.json 结构完整、统计字段一致，且抽样关键反向映射命中（如 㧴->我、女子->好、孬->不好、の->的、cancanneed->看看你的、⭐⭐->星星）
  3. export/sogou_phrases.ini 与 export/baidu_phrases.txt 为 UTF-8 无 BOM、格式合法且条数一致
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT / "export"

SOGOU_RE = re.compile(r"^([a-z]+),([1-9]\d*)=(.+)$")
BAIDU_RE = re.compile(r"^([1-9]\d*),([a-z]+)=(.+)$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_no_bom(path: Path, errors: list[str]) -> str | None:
    if not path.exists():
        errors.append(f"文件不存在: {path.relative_to(ROOT)}")
        return None
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"文件带 UTF-8 BOM: {path.relative_to(ROOT)}")
    if b"\r" in raw:
        errors.append(f"文件含 CR/CRLF 换行（要求纯 LF）: {path.relative_to(ROOT)}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"非 UTF-8 编码 ({path.relative_to(ROOT)}): {exc}")
        return None


def verify_file_meta(meta: dict, errors: list[str]) -> None:
    rel = meta.get("path", "")
    p = ROOT / rel
    if not p.exists():
        errors.append(f"manifest 声明文件不存在: {rel}")
        return
    if p.stat().st_size != meta.get("bytes"):
        errors.append(f"manifest 字节数不匹配 ({rel}): 实际 {p.stat().st_size}, 记录 {meta.get('bytes')}")
    got = sha256_file(p)
    if got != meta.get("sha256"):
        errors.append(f"manifest SHA-256 不匹配 ({rel}): 实际 {got[:12]}, 记录 {str(meta.get('sha256'))[:12]}")


def main() -> int:
    errors: list[str] = []

    # 1. Check manifest.json
    mtxt = read_no_bom(EXPORT / "manifest.json", errors)
    n_dicts = n_exports = 0
    if mtxt is not None:
        m = json.loads(mtxt)
        for key in ("license_file", "provenance", "notice", "trad_to_simp"):
            if key in m:
                verify_file_meta(m[key], errors)
        # 校验 Rime 词典头版本号与 manifest 版本一致
        rime_txt = read_no_bom(EXPORT / "zang_ai_sans.dict.yaml", errors)
        if rime_txt is not None:
            want_ver = f'version: "{m.get("version")}"'
            if want_ver not in rime_txt.splitlines()[:10]:
                errors.append(f"zang_ai_sans.dict.yaml 头部版本号与 manifest ({m.get('version')}) 不一致")
        for d in m.get("dictionaries", []):
            n_dicts += 1
            for fk in ("tsv", "sources", "json"):
                if fk in d:
                    verify_file_meta(d[fk], errors)
        for e in m.get("exports", []):
            n_exports += 1
            if "file" in e:
                verify_file_meta(e["file"], errors)

    # 2. Check reverse_index.json
    rtxt = read_no_bom(EXPORT / "reverse_index.json", errors)
    rev_stats = {}
    if rtxt is not None:
        rev = json.loads(rtxt)
        rev_stats = rev.get("stats", {})
        if rev_stats.get("single_keys") != len(rev.get("single", {})):
            errors.append("reverse_index.json stats.single_keys 与实际不符")
        if rev_stats.get("phrase_keys") != len(rev.get("phrase", {})):
            errors.append("reverse_index.json stats.phrase_keys 与实际不符")
        if rev_stats.get("compound_keys") != len(rev.get("compound", {})):
            errors.append("reverse_index.json stats.compound_keys 与实际不符")

        if not rev.get("decoding_profiles", {}).get("safe_default_layers"):
            errors.append("reverse_index.json 缺失 decoding_profiles.safe_default_layers")

        # 关键解码烟雾断言（含小写混合别名与单码点 Emoji 归桶校验）
        checks = [
            ("single", "㧴", "我"),
            ("single", "の", "的"),
            ("single", "ぬ", "好"),
            ("single", "🌙", "月亮"),
            ("phrase", "女子", "好"),
            ("phrase", "cancanneed", "看看你的"),
            ("phrase", "W星", "大步流星"),
            ("phrase", "w星", "大步流星"),
            ("phrase", "栓q", "谢谢你"),
            ("phrase", "⭐⭐", "星星"),
            ("phrase", "xswl", "笑死我了"),
            ("compound", "孬", "不好"),
            ("compound", "嫑", "不要"),
        ]
        for bucket, k, expected_orig in checks:
            recs = rev.get(bucket, {}).get(k, [])
            if not any(r.get("orig") == expected_orig for r in recs):
                errors.append(f"reverse_index 缺失关键反向映射: {bucket}[{k!r}] -> {expected_orig!r}")

    # 3. Check sogou & baidu IME exports
    stxt = read_no_bom(EXPORT / "sogou_phrases.ini", errors)
    btxt = read_no_bom(EXPORT / "baidu_phrases.txt", errors)
    n_sogou = n_baidu = 0
    sogou_seen: set[tuple[str, str]] = set()
    baidu_seen: set[tuple[str, str]] = set()
    if stxt is not None:
        for i, ln in enumerate(stxt.splitlines(), 1):
            if not ln or ln.startswith(";"):
                continue
            n_sogou += 1
            m_s = SOGOU_RE.match(ln)
            if not m_s:
                errors.append(f"sogou_phrases.ini L{i} 格式非法: {ln!r}")
                break
            rk = (m_s.group(1), m_s.group(2))
            if rk in sogou_seen:
                errors.append(f"sogou_phrases.ini L{i} 拼音位次碰撞: {rk}")
                break
            sogou_seen.add(rk)
    if btxt is not None:
        for i, ln in enumerate(btxt.splitlines(), 1):
            if not ln or ln.startswith(";"):
                continue
            n_baidu += 1
            m_b = BAIDU_RE.match(ln)
            if not m_b:
                errors.append(f"baidu_phrases.txt L{i} 格式非法: {ln!r}")
                break
            rk = (m_b.group(2), m_b.group(1))
            if rk in baidu_seen:
                errors.append(f"baidu_phrases.txt L{i} 拼音位次碰撞: {rk}")
                break
            baidu_seen.add(rk)
    if n_sogou != n_baidu or n_sogou == 0:
        errors.append(f"搜狗/百度短语条数不一致或为空: sogou={n_sogou}, baidu={n_baidu}")

    print("=" * 60)
    print(f"manifest.json     : {n_dicts} 词库 / {n_exports} 导出")
    print(
        f"reverse_index.json: single={rev_stats.get('single_keys', 0)}, "
        f"phrase={rev_stats.get('phrase_keys', 0)}, compound={rev_stats.get('compound_keys', 0)}"
    )
    print(f"IME 导出          : sogou={n_sogou}, baidu={n_baidu}")
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 下游消费契约（manifest / reverse_index / IME）校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
