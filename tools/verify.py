#!/usr/bin/env python3
# verify.py — 用 main 反汇编得到的构造规则，独立校验每个 run 的现场表；
# 并检查各 run 的随机种子互不相同（证明没有跨次混用数据）。
# 运行: python3 -I verify.py <run_dir>...
import struct
import sys
from pathlib import Path


def dw(path, n):
    return struct.unpack(f"<{n}I", Path(path).read_bytes())


def check(run_dir: Path):
    v = dw(run_dir / "values.bin", 9)
    c = dw(run_dir / "coarse.state.bin", 16)[6:]   # 10 个粗测槽
    r = dw(run_dir / "retest.state.bin", 16)[6:]   # 10 个复测槽
    errs = []

    # 规则 1：粗测槽 0..3 = values[0..3]，槽 4..9 = 0
    if list(c[:4]) != list(v[:4]):
        errs.append(f"粗测前4槽 {c[:4]} != values[0:4] {v[:4]}")
    if any(c[4:]):
        errs.append(f"粗测保留槽非零: {c[4:]}")

    # 规则 2：复测槽 0=v0, 槽2=0, 槽3=v5，槽4..9=0
    if r[0] != v[0] or r[2] != 0 or r[3] != v[5] or any(r[4:]):
        errs.append(f"复测固定槽异常: {r} vs v0={v[0]} v5={v[5]}")

    # 规则 3：复测槽1 只能是 v1(强制等值, arg>=1) 或 v4(常规)
    if r[1] == v[1]:
        mode = "forced-equal(arg>=1)"
    elif r[1] == v[4]:
        mode = "normal(no arg)"
    else:
        mode = "??"
        errs.append(f"复测槽1={r[1]} 既非 v1={v[1]} 也非 v4={v[4]}")

    # 规则 4：状态机解释 —— 槽0 必相同，槽2 必清空
    if c[0] != r[0]:
        errs.append("槽0 应当始终 SAME")
    if c[2] != 0 or r[2] != 0 or c[2] == r[2] and c[2] == 0 and v[2] != 0:
        pass  # 槽2 粗测非零、复测零才叫 CLEARED
    if not (c[2] == v[2] and r[2] == 0 and v[2] != 0):
        errs.append("槽2 应当 CLEARED（粗测 v2 非零 → 复测 0）")

    return mode, v, errs


def main():
    seen = {}
    ok = True
    for d in sys.argv[1:]:
        run = Path(d).resolve()
        mode, v, errs = check(run)
        seen[run.name] = v
        status = "PASS" if not errs else "FAIL"
        print(f"[{run.name}] mode={mode} {status}")
        for e in errs:
            ok = False
            print("   !", e)
    # 跨次独立性：三次 values 必须两两不同
    names = list(seen)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if seen[names[i]] == seen[names[j]]:
                ok = False
                print(f"! {names[i]} 与 {names[j]} 随机值相同，疑似跨次混用")
    print("CROSS-RUN INDEPENDENCE:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
