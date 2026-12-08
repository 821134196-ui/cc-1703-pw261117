#!/usr/bin/env bash
# capture.sh — 抓取同一次运行的粗测表(coarse)与复测表(retest)现场内存。
# 用法: capture.sh <run_dir> [arg]
#   <run_dir> 该次运行专属目录；两次运行的地址/产物绝不混用。
#   [arg]     传给诊断程序的第一个位置参数（1..3 强制等值槽；省略为常规）。
set -euo pipefail

BIN=/workspace/.task-inputs/diagnostic-05.elf
RUN_DIR="$1"
ARG="${2:-}"

if [[ -z "${RUN_DIR}" || ! -d "${RUN_DIR}" ]]; then
  echo "bad run dir: ${RUN_DIR}" >&2; exit 2
fi

# 固定（ET_EXEC，非 PIE）虚拟地址 —— 每次运行地址相同，但产物按 run 目录隔离。
BP_COARSE=0x4016de   # 第一次 call checkpoint 之前
BP_RETEST=0x40177b   # 第二次 call checkpoint 之前
STATE=0x4a5b20       # 64 字节：6 头字段 + 10 槽
VALUES=0x4a5b60      # 36 字节：9 个随机派生测量值

GDB_CMD=$(mktemp "${RUN_DIR}/.gdb-cmd.XXXXXX")
cat > "${GDB_CMD}" <<EOF
set pagination off
set confirm off
set print repeats 0
break *${BP_COARSE}
commands
silent
echo \n===COARSE checkpoint hit===\n
dump binary memory ${RUN_DIR}/coarse.state.bin ${STATE} ${STATE}+64
dump binary memory ${RUN_DIR}/values.bin ${VALUES} ${VALUES}+36
x/16xw ${STATE}
x/9xw ${VALUES}
continue
end
break *${BP_RETEST}
commands
silent
echo \n===RETEST checkpoint hit===\n
dump binary memory ${RUN_DIR}/retest.state.bin ${STATE} ${STATE}+64
x/16xw ${STATE}
continue
end
run ${ARG}
quit
EOF

# 保存该次运行的 stdout（程序自身只打印 "4 4"）
gdb -q -batch -x "${GDB_CMD}" --args "${BIN}" ${ARG} \
    > "${RUN_DIR}/gdb.log" 2>&1 || true
rm -f "${GDB_CMD}"

ls -l "${RUN_DIR}"
