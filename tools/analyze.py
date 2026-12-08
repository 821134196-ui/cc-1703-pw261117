#!/usr/bin/env python3
# analyze.py — 读取同一次运行抓取的粗测/复测现场表(二进制)，逐槽分类并解释。
# 只读本 run 目录内的三个文件，绝不跨 run 混用地址或数据。
# 运行: python3 -I analyze.py <run_dir>
import json
import struct
import sys
from pathlib import Path

STATE_DWORDS = 16          # state 共 16 个 dword = 64 字节
HEADER_DWORDS = 6          # 前 6 个是头字段，后 10 个是槽
ACTIVE_SLOTS = 4           # 程序命令行只报告前 4 个有效槽 ("4 4")
TOTAL_SLOTS = 10


def read_dwords(path: Path, count: int):
    raw = path.read_bytes()
    if len(raw) != count * 4:
        raise SystemExit(f"{path}: 期望 {count*4} 字节，实际 {len(raw)}")
    return list(struct.unpack(f"<{count}I", raw))


def classify(coarse: int, retest: int):
    if coarse == retest:
        if coarse == 0:
            return "EMPTY", "两次均为 0：未使用的保留槽（表只激活前 4 槽）"
        return "SAME", "粗测与复测数值相等：该槽复测确认，未发生变化"
    if retest == 0:
        return "CLEARED", f"粗测有值 {coarse}，复测被清零：该槽在复测阶段作废/清空"
    return "CHANGED", f"粗测 {coarse} → 复测 {retest}：重新测量得到不同值"


def main():
    run_dir = Path(sys.argv[1]).resolve()
    coarse = read_dwords(run_dir / "coarse.state.bin", STATE_DWORDS)
    retest = read_dwords(run_dir / "retest.state.bin", STATE_DWORDS)
    values = read_dwords(run_dir / "values.bin", 9)

    c_hdr, r_hdr = coarse[:HEADER_DWORDS], retest[:HEADER_DWORDS]
    c_slots = coarse[HEADER_DWORDS:]
    r_slots = retest[HEADER_DWORDS:]

    report = {
        "run_dir": str(run_dir),
        "random_derived_values": values,
        "header": {
            "coarse": c_hdr,
            "retest": r_hdr,
            "meaning": ["阶段代码", "轮次(1=粗测,2=复测)", "标志位掩码",
                        "保留0", "保留0", "有效槽计数"],
        },
        "slots": [],
        "summary": {"SAME": 0, "CHANGED": 0, "CLEARED": 0, "EMPTY": 0},
    }

    for i in range(TOTAL_SLOTS):
        status, why = classify(c_slots[i], r_slots[i])
        report["slots"].append({
            "slot": i,
            "active": i < ACTIVE_SLOTS,
            "coarse": c_slots[i],
            "retest": r_slots[i],
            "status": status,
            "explanation": why,
        })
        report["summary"][status] += 1

    out_json = run_dir / "report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2))

    lines = []
    lines.append(f"# 现场表逐槽比对 — {run_dir.name}")
    lines.append("")
    lines.append("数据来源：同一次运行内 gdb 在两个 checkpoint 调用点转储的 "
                 "state@0x4a5b20（64B），未跨运行混用。")
    lines.append("")
    lines.append("## 头字段（不参与槽计数，命令行不打印）")
    meaning = report["header"]["meaning"]
    lines.append("| 字段 | 含义 | 粗测 | 复测 |")
    lines.append("|---|---|---|---|")
    for i in range(HEADER_DWORDS):
        lines.append(f"| h{i} | {meaning[i]} | {c_hdr[i]} | {r_hdr[i]} |")
    lines.append("")
    lines.append("## 槽位（state 偏移 0x28 起，共 10 槽；前 4 槽激活）")
    lines.append("| 槽 | 粗测值 | 复测值 | 状态 | 解释 |")
    lines.append("|---|---|---|---|---|")
    for s in report["slots"]:
        tag = s["status"] + ("" if s["active"] else "（保留）")
        lines.append(f"| {s['slot']} | {s['coarse']} | {s['retest']} | "
                     f"{tag} | {s['explanation']} |")
    lines.append("")
    lines.append("## 状态计数")
    lines.append(" ".join(f"{k}={v}" for k, v in report["summary"].items()))
    (run_dir / "report.md").write_text("\n".join(lines) + "\n")

    print(f"[{run_dir.name}] " + " ".join(
        f"{k}={v}" for k, v in report["summary"].items()))


if __name__ == "__main__":
    main()
