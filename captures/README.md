# 校准程序粗测表 / 复测表现场比对

## 背景与关键事实（逆向自 `diagnostic-05.elf`，ET_EXEC 静态 x86-64）

- `main` @ `0x4015c0`：先 `getrandom` 取 36 字节，按
  `v[i] = (rand32 % 900) + 100`（常量 `0x91a2b3c5`、模数 `0x384=900`、`+100`）
  生成 9 个落在 **[100,999]** 的测量值，存入全局 `values` @ `0x4a5b60`。
- 全局 `state` @ `0x4a5b20`，共 64 字节 = 6 个头字段 dword + **10 个槽 dword**
  （槽从偏移 `0x28` 开始）。命令行只报告 `state.h5`（有效槽计数），两次都打印 `4 4`。
- 程序末尾 `_IO_puts("4 4")` 的字符串是 **`.rodata` @ `0x477010` 硬编码**，
  与表内容无关 —— 所以“长短相同不代表内容没变”。
- `checkpoint` @ `0x401930` 只有一条 `ret`（空桩），**不落盘**。
  两张表只存在于同一次运行的进程内存中，必须在两个调用点用调试器抓取：
  - 粗测点 `0x4016de`（第一次 `call checkpoint` 前）
  - 复测点 `0x40177b`（第二次 `call checkpoint` 前）

### 两张表的构造规则（已由 verify.py 三次实证）

| 槽 | 粗测表（轮次 h1=1） | 复测表（轮次 h1=2） |
|---|---|---|
| 0 | `values[0]` | `values[0]` —— 恒相同 |
| 1 | `values[1]` | 无参数：`values[4]`；带参数 1..3：`values[1]`（额外等值槽，经 `pshufd $0x55` 实现） |
| 2 | `values[2]` | 恒写 `0` —— 必被清空 |
| 3 | `values[3]` | `values[5]` —— 通常改变 |
| 4..9 | `0` | `0`（保留槽） |

头字段 `h2` 标志掩码：粗测 `0xf`(1111b) → 复测 `0xb`(1011b)，bit2 清零，与槽2作废对应。

## 四种槽状态的定义与解释

| 状态 | 判定（粗测 c，复测 r） | 含义 |
|---|---|---|
| **SAME 相同** | `c == r != 0` | 复测确认该测量值，未发生变化 |
| **CHANGED 改变** | `c != r` 且 `r != 0` | 复测重新测量得到不同的非零值 |
| **CLEARED 被清空** | `c != 0` 且 `r == 0` | 该槽在复测阶段作废，数值清零 |
| **EMPTY 空槽** | `c == 0 && r == 0` | 从未使用的保留槽（表容量 10，只激活前 4） |

## 三次复跑结果（每次独立进程、独立随机种子，无跨次混用）

| 运行 | 模式 | SAME | CHANGED | CLEARED | EMPTY |
|---|---|---|---|---|---|
| run1 | 常规（无参） | 1 | 2 | 1 | 6 |
| run2 | 常规（无参） | 1 | 2 | 1 | 6 |
| run3-equal | **参数 1，强制等值** | **2** | 1 | 1 | 6 |

run3 槽1 粗测=复测=527，证明等值槽由第一个位置参数强制产生。

## 复现步骤

```bash
# 每次运行使用独立目录，地址固定(ET_EXEC)但产物互不混用
tools/capture.sh captures/run1            # 常规
tools/capture.sh captures/run2            # 常规
tools/capture.sh captures/run3-equal 1    # 强制出现一个额外等值槽
for d in captures/run1 captures/run2 captures/run3-equal; do
  python3 -I tools/analyze.py "$d"        # 生成 report.md / report.json
done
python3 -I tools/verify.py captures/run1 captures/run2 captures/run3-equal
```

## 约束符合性

- 复跑 3 次，其中 run3 强制等值：满足。
- 每次运行产物总量约 **5.3 KiB < 64 KiB**（64+64+36 字节现场表 + 日志 + 报告）。
- 每个 run 独立目录，分析器只接收该目录路径，不读取其他 run：不混用两次地址/数据；
  verify.py 另校验三次 `values` 两两不同（CROSS-RUN INDEPENDENCE: PASS）。
- 输入 ELF 留在 `.task-inputs/` 未改动；自有脚本全部在 `tools/`；读不可信数据的
  Python 均以 `python3 -I` 运行。
