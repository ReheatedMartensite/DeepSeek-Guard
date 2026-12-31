#!/usr/bin/env python3
"""阈值校准：两组已标注材料跑同一套统计，看指标能否分开。

用法：
    python calibrate.py <人写目录> <AI 写目录> [--lang zh|en]

每组 3–5 篇同类材料（.md / .txt）。分不开的指标不写进配额，留作预警或换指标。
"""

import argparse
import importlib.util
import statistics
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "text_stats.py"
SUFFIXES = {".md", ".txt", ".markdown"}


def load_module():
    spec = importlib.util.spec_from_file_location("text_stats", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def metrics(ts, path, lang):
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    resolved = ts.detect_lang(ts.preprocess(raw), lang)
    sections, paragraphs, units = ts.build_units(raw, resolved)
    if not units:
        return None
    lengths = [ts.sent_length(u["text"], resolved) for u in units]
    lengths = [x for x in lengths if x > 0] or [0]
    mean = sum(lengths) / len(lengths)
    std = (sum((x - mean) ** 2 for x in lengths) / len(lengths)) ** 0.5
    counts = [len(p["sentences"]) for p in paragraphs]
    pmean = sum(counts) / len(counts)
    return {
        "file": path.name,
        "std": round(std, 2),
        "cv": round(std / mean if mean else 0.0, 2),
        "para_rom": round((max(counts) - min(counts)) / pmean if pmean else 0.0, 2),
        "same_count_run": ts.longest_run(counts)[0],
        "first_family_run": ts.longest_run(
            [ts.family_key(p["sentences"][0], "first", resolved) for p in paragraphs])[0],
        "last_family_run": ts.longest_run(
            [ts.family_key(p["sentences"][-1], "last", resolved) for p in paragraphs])[0],
    }


def best_split(human, ai, key):
    """在单指标上找最佳分界点与方向，返回（分界值，正确率，ai 是否偏高）。"""
    values = sorted({round(v[key], 2) for v in human + ai})
    if len(values) < 2:
        return None, 0.0, True
    cuts = [(values[i] + values[i + 1]) / 2 for i in range(len(values) - 1)]
    best = (None, -1.0, True)
    for cut in cuts:
        for ai_higher in (True, False):
            if ai_higher:
                acc = (sum(1 for v in human if v[key] < cut)
                       + sum(1 for v in ai if v[key] >= cut))
            else:
                acc = (sum(1 for v in human if v[key] >= cut)
                       + sum(1 for v in ai if v[key] < cut))
            acc /= (len(human) + len(ai))
            if acc > best[1]:
                best = (round(cut, 2), acc, ai_higher)
    return best


def summarize(name, rows, key):
    values = [r[key] for r in rows]
    if not values:
        return f"{name}: —"
    return (f"{name}: 均值 {statistics.mean(values):.2f}  "
            f"范围 {min(values):.2f}–{max(values):.2f}")


def main():
    parser = argparse.ArgumentParser(description="第 21 条阈值校准")
    parser.add_argument("human_dir", help="已确认人写的材料目录")
    parser.add_argument("ai_dir", help="已确认 AI 写的材料目录")
    parser.add_argument("--lang", choices=["zh", "en", "auto"], default="auto")
    args = parser.parse_args()

    ts = load_module()
    groups = {}
    for label, directory in (("人写", args.human_dir), ("AI 写", args.ai_dir)):
        root = Path(directory)
        if not root.is_dir():
            print(f"错误：目录不存在：{directory}", file=sys.stderr)
            return 2
        rows = []
        for path in sorted(root.iterdir()):
            if path.suffix.lower() in SUFFIXES:
                one = metrics(ts, path, args.lang)
                if one:
                    rows.append(one)
        if not rows:
            print(f"错误：{directory} 下没有可统计的 .md / .txt", file=sys.stderr)
            return 2
        groups[label] = rows

    human, ai = groups["人写"], groups["AI 写"]
    keys = [("std", "句长标准差"), ("cv", "句长变异系数"),
            ("para_rom", "段长极差/均值"), ("same_count_run", "连续同句数"),
            ("first_family_run", "段首同族连续"), ("last_family_run", "段尾同族连续")]

    print(f"样本：人写 {len(human)} 篇，AI 写 {len(ai)} 篇")
    for key, label in keys:
        print()
        print(f"[{label}]")
        print("  " + summarize("人写", human, key))
        print("  " + summarize("AI 写", ai, key))
        cut, acc, ai_higher = best_split(human, ai, key)
        if cut is None:
            print("  两组取值重合，无法分开")
            continue
        verdict = "可分" if acc >= 0.9 else ("勉强" if acc >= 0.75 else "不可分")
        direction = "AI 写偏高" if ai_higher else "AI 写偏低"
        print(f"  最佳分界 {cut}（{direction}），正确率 {acc:.0%} → {verdict}")
        if verdict != "可分":
            print("  该指标不要写成配额判据；留作预警信号，或换指标。")

    print()
    print("逐篇明细")
    for label in ("人写", "AI 写"):
        for row in groups[label]:
            print(f"  {label:<4} {row['file']:<24} σ={row['std']:<6} cv={row['cv']:<5} "
                  f"段={row['para_rom']:<5} 同句数={row['same_count_run']} "
                  f"首族={row['first_family_run']} 尾族={row['last_family_run']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())