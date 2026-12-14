# 诊断版 loader 完成报告 — 三处改动、产物、冒烟（未执行）、回滚

日期 2026-12-14。背景 `docs/runtime-replay-evidence.md` §9.2 与任务书 #28。
**约束遵守**：用户已在游戏内完成银行开户任务测试确认「无双播，音色正常」，故本轮只做源码分析 + 设计
（`docs/loader-diag-design.md`）+ 编译 + 静态验证；**没有启停游戏、没有替换运行实例的 asi**。

## 一、三处改动（逐条代码位置）

### 修复 1 — overlapped 记真 offset
- 文件 `source/loader/src/filehook.rs`，`read_file`（原 749 行起，现 797 行起）。
- 改前：`let pos = position_of(handle)`，且读后 `note_seek(handle, pos)` 把文件指针「还原」回调用前；
  overlapped 读的真实位置（`OVERLAPPED.Offset/OffsetHigh`）被丢弃，导致观测 offset 漂。
- 改后：`overlapped` 非空时裸读 `Offset`（偏移 0 的 u32）与 `OffsetHigh`（偏移 4 的 u32）拼成 `pos`；
  读完后把 `FILES` 里跟踪的文件指针恢复成调用前值（`tracked_before`），overlapped 读本来就不推进文件指针。
  不修改 `Open` 结构，不增字段；同步读路径（`overlapped` 空）与旧行为逐字节相同。
- 为什么不用 `windows_sys::Win32::System::Overlapped::OVERLAPPED`：该模块在 GNU target 上不存在
  （windows-sys 0.61.2 的这一模块未导出，且 crate features 没引入 `Win32_System_Overlapped`）
  ——已用构建验证：直接裸读内存绕开类型系统，`unsafe` 只在一处。

### 修复 2 — detour 句柄进表（**不是**给游戏 EXE 补 `CreateFile2` 槽）
- 关键核对：`game_scarlett_master.exe` 导入表只有 `CreateFileW`/`ReadFile`/`SetFilePointerEx`
  （我解析了原 EXE，563 个导入函数）。**EXE 不导入 `CreateFile2`**，也没有 `NtCreateFile`。
  全树 DLL 扫描：`CreateFile2` 只在 `Bink2Scarlett.dll`（视频）、`D3D12Core.dll`、
  nvidia 的 `dlssg_sm86.dll`/`sm86_backend.dll`；`NtCreateFile` 只在 `vodka-launcher.exe`。
  → §9.2 的「给 CreateFile2 补 IAT 槽」无作用对象；真正的缺口是 **kernel32 detour 与 FILES 表没接线**。
- 现役日志佐证：`kernel32 hook: 271356 opens seen, 6 redirected` —— detour 看到 27 万次打开，
  但 `note_read` 对不在表里的句柄直接 `return`，read 侧丢弃。这才是「语音读 0 条」的直接机制。
- 改法：`kernel_hook.rs` 的 detour 现在在拿到句柄后调
  `crate::filehook::note_open_detour(h, &host_path, rebuilt)`（新增，`filehook.rs` 526 行起）。
  - `note_open_detour` **刻意不打日志**：`crate::log` 会再走 `CreateFileW` 开日志文件 →
    detour 重入递归/死锁（detour 已有注释）。计数照旧由 worker 线程打印。
  - detour 双路径都登记：重定向打开登记 `rebuilt=true`，直通打开登记 `rebuilt=false`。
  - **门控**：只在 `ini::capture() || ini::capture_dump()` 时登记。两个开关都关时行为与现役逐字节等效；
    `note_read` 里已有 `!enabled() || (!audio && !rebuilt)` 的短路。同一句柄重复登记是 insert 覆盖，
    与 IAT 路径登记无冲突（同一种 path）。
- 残余不确定性：若语音走的是 DirectStorage（`CreateFile2`，只有 Bink/D3D 导入）或 Vodka 直调
  `NtCreateFile`（只有 vodka-launcher.exe 导入），本修复仍然看不见——但 EXE 导入表排除了这两条的主要嫌疑，
  detour 是唯一可测的面。

### 修复 3 — `capture_dump` speech 区间白名单
- 文件 `source/loader/src/filehook.rs`：
  - `note_read`（原 ~572 行）：调用条件从 `capture_dump()` 改为
    `capture_dump() && path_is_story000(&path) && in_speech(pos)`。
  - 新增 `path_is_story000`（ASCII 大小写不敏感子串 `story000.rpf`）与常量 `SPEECH_RANGES`（10 条）
    + `in_speech`（区间命中判断）。
  - 10 条区间（偏移, stored 大小）我已从 `work_replay/story000_entries.jsonl` 逐条重算，
    **与 §9.2 的数值逐字节一致**（§9.2 说的 9.4 GB 是其中 9 个 speech 之和——实为 7.6 GB；
    incl. `story000.script` 共 10 条，总量 7.6 GB）。

  | entry | offset | size(stored) |
  |---|---|---|
  | story000.script | 0x00041C320000 | 0x003491310 |
  | story000.speech.player | 0x00037BD3E000 | 0x0A05DACD0 |
  | story000.speech.scripted.ac | 0x0002F0967000 | 0x08B3D6970 |
  | story000.speech.scripted.df | 0x00047E5FF000 | 0x012CB0790 |
  | story000.speech.scripted.gi | 0x00041F7C0000 | 0x0522F22F0 |
  | story000.speech.scripted.mo | 0x0004912B0000 | 0x00D4B4250 |
  | story000.speech.scripted.pr | 0x000276B20000 | 0x00DD7F1F0 |
  | story000.speech.scripted.su | 0x000471AB4000 | 0x00CB4A4C0 |
  | story000.speech.scripted.vx | 0x0002848A0000 | 0x00904E7B0 |
  | story000.speech.vofx | 0x00011C1E8000 | 0x0002EC880 |
  
  - 作用：`capture_dump` 只对 speech 容器落盘，跳过 `.bk2` 视频流
    （调用点 RVA `0x314186` 的大块顺序流式读，历史上把 512 MB 配额吃光）。
  - `capture_line`（CSV）仍记录所有读，不做白名单过滤——白名单只管落盘不写配额。
  - 边界：一次读跨边界时整块决定落或不落（不做部分切分）；读块一般 64–128 KB，命中率可接受。

## 二、编译命令与产物

```powershell
# 一次性补 dlltool shim（build.ps1 假定的 E:\GAME\GTA6\_downloads\_toolchain\bin 已不存在）
& "C:\Users\Johnn\AppData\Roaming\Python\Python313\site-packages\ziglang\zig.exe" cc -O2 -o dlltool.exe tools/dlltool_shim.c
# PATH 前置 ~/.cargo/bin 与 work_diag/toolchain，ZIG_EXE 指向 zig.exe
cargo build --release   # 工具链：x86_64-pc-windows-gnu（rustup 已装），cargo/rustc 1.100.1
```

| 产物 | 路径（相对工程根） | 字节 | md5 |
|---|---|---|---|
| 诊断版 asi | `work_diag/mandy-voice-diag.asi` | 7,423,293 | `50f8ba8d4af4e9f8373cdb5fb719a02f` |
| 现役原件备份 | `work_diag/mandy-voice.asi.bak-diag` | 7,398,895 | `18112bd690d297c15d3e0fa8a3b8653a` |
| 改动前源码快照 | `work_diag/filehook.rs.orig` / `kernel_hook.rs.orig` / `ini.rs.orig` | — | 见文件 |
| 未改源码基准（证明工具链与现役对齐） | `source/loader/target/release/mandy_voice.dll` | 7,398,862 | 与现役差 33 B（PDB 路径字符串） |

空间账：E 盘可用 93 GB；本次只新增约 7 MB + 快照，不再生成整归档。

## 三、静态验证（已做，均通过）

- **导出表**：现役与 diag 均为 5 个导出，完全一致
  （`DllMain`, `mandy_voice_selftest`, `mandy_voice_selftest_at`, `mandy_voice_test_install`, `mandy_voice_test_verify`）。
- **导入表**：两者 import DLL 集完全一致（`KERNEL32.dll`(104) / `kernel32.dll`(34) / `msvcrt.dll`(18) /
  `WS2_32.dll`(25) / `ntdll.dll`(7) / `api-ms-win-core-synch-l1-2-0.dll`(3) /
  `bcryptprimitives.dll`(1) / `USERENV.dll`(1)）；逐条 named import diff：**无新增、无删除**（193 条完全相等）；
  machine 0x8664、chars 0x2026、x64 一致。
- **字符串**：`CreateFile2`（1 处，与现役相同）、`has no known IAT slot`（1）均在；
  新增 `note_open_detour`（3 处：函数体 + 2 处调用点）确在二进制里；`story000.rpf` 字面量被内联（case-insensitive 扫描常量），
  以调用点路径存在。`NtCreateFile` 3 处在两个二进制里数量相同，是 Mingw CRT 导入残留、非源码，与本改动无关。
- **构建警告**：0 warning 0 error（release，`debug=true` 故含 PDB `/4,/19,...` 段，与现役一致）。
- **现役未动**：运行中实例的 `mod/mandy-voice.asi` md5 仍是 `18112bd6…`，未被本次替换
  （核验时刻：进程只见 `vodka-launcher.exe`，未启动游戏）。

## 四、冒烟（未实际执行，按更新指示只写步骤与风险）

设计要点：冒烟必须在**不进存档、不走银行任务**、且不让诊断版改到 `story_redirect` 的前提下完成。
流程：
1. 备份现役 ini 关键项（`mandy-voice.ini.bak-*` 已有习惯），关闭诊断 ini 的 `capture/capture_dump` 后放诊断 asi 进 mods。
   （或者把诊断 asi 临时改名与现役同名放进 mods——两个 asi 同时加载会被 DllMain 的单实例互斥挡掉一个，没意义。）
2. 用 `launch-and-check.bat` 相同的方式启动到标题画面（不进存档）：
   若 detour 写表有 log 重入问题（`note_open_detour` 已避开日志，但 `FILES` 锁竞争仍可能
   在 detour 高频调用下与 worker 线程的 `log` 抢同一把 `Mutex`——`FILES` 与 `LOG_LOCK` 是两把不同的锁，
   理论上不直接死锁，但锁等待可能拖慢打开路径），60 s 内看日志是否有卡死/无响应。
3. 确认 `mandy-voice.log` 里出现了 `file hook: ... slot ...` 的安装行、`kernel32 hook:` 的打开计数持续走，
   且**没有**因 capture 开关引入的异常刷屏（`capture=0` 时修复 2 自动短路）。
4. 进程稳定 60 s 无崩 + 日志正常 → 立刻把 `work_diag/mandy-voice.asi.bak-diag` 拷回 mods（换回现役）；退出游戏。

风险分档：
- **低**：overlay offset（修复 1）与 speech 白名单（修复 3）——只改日志/dump 触发条件，不改 redirect 与播放路径。
- **中**：修复 2——detour 已避开打日志，但热路径新增 Mutex 操作；271k 次打开的规模下若有锁争用，标题画面可能迟滞。
  （冒烟时可只开 `capture=1`、`capture_dump=0` 验证 detour 写表，再关回。）
- **高（不做）**：任何给游戏 EXE 补 CreateFile2 IAT 槽、或 hook Bink/D3D 导入的方案——本轮已排除。

## 五、回滚方法（一分钟）

1. **换回现役 asi**：把 `work_diag/mandy-voice.asi.bak-diag`
   拷到 `E:\GAME\GTA6\vodka-win64\mods\mandy-voice.asi`（覆盖），重启游戏即可。现役 ini 无需改动。
2. **只关诊断新行为**（不想换 asi）：`mandy-voice.ini` 里 `capture = 0` 且 `capture_dump = 0`
   → 修复 2 的 detour 写表自动短路，修复 3 的 dump 自动不落盘，修复 1 只是把日志 offset 记对。
3. **源码回退**：`work_diag/filehook.rs.orig` / `kernel_hook.rs.orig` 覆盖回 `source/loader/src/` 重编。

## 六、用户下次进游戏时要配合的最小步骤（仅当决定部署时）

1. 把 `work_diag/mandy-voice-diag.asi` 拷到 `vodka-win64\mods\mandy-voice.asi`（先确认 `.bak-diag` 已在手边）。
2. 改 `mandy-voice.ini`：
   ```ini
   capture = 1
   capture_dump = 1
   capture_max_mb = 512
   dump_max_mb = 2048
   log_reads = 500000
   ```
   （`kernel_hook = on`、`hook_files = 1` 维持现役值。`log_reads=500000` 是 §9.3 的配置，本次未改代码上限。）
3. 进游戏走到**已知对白场景**并记下大致时刻（手机秒表即可，不必精确到秒），退出游戏。
4. 把 `vodka-win64\mods\capture\manifest.csv` 与 speech 的 `.bin` 交给脚本侧按判据 A′/B′/C′ 分析
   （`caller_game_rva` 已在 CSV 里，用 `0x314186` 过滤 Bink 大块读取）。

## 七、我的建议（不替用户决定）

建议**先不部署，也不必再跑一轮**，除非用户明确想给「只播一遍」留一份进程内硬证据：
- 用户已经在游戏里听感 + 银行任务确认了「无双播，音色正常」，且 `verify_replay.csv` 的内容侧证据
  （2,190/2,190 与正版逐字一致、邻居相似度降到 0.05）已经把静态复制侧排除；
  这项诊断能补的只是「播放侧有没有二次解码同一段」这一块，而它的主要价值场景是
  「用户耳朵上仍觉得重复、但内容侧已证明无复制」时，用 stream 序列坐实到底是台本相似还是真双播。
- 若日后用户在游戏里又遇到一段疑似重复的台词、且想坐实是「播两遍」而非「写得像」，
  再按 §六 三步部署一次即可（diag asi 已编好、哈希已记，静态面上与现役同构、导入/导出完全一致）。
- 特别注意：修复 2 是本轮唯一在热路径上新增 Mutex 操作的改动，冒烟里如果出现标题画面变慢，
  先关 `capture` 试，而不是硬挺——那是开关短路而不是 asi 坏了。
