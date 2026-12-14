# 诊断版 loader 设计说明 — 三处盲区修复

日期 2026-12-14。用 `source/loader/src/filehook.rs` + `kernel_hook.rs` 的**当前源码**逐行核对（非记忆）。
背景：`docs/runtime-replay-evidence.md` §9.2。用户已在游戏内完成银行开户任务测试确认「无双播，音色正常」，
故本项优先级最低：**不实际替换运行实例**，只编译到 `work_diag/mandy-voice-diag.asi` 并做静态验证，
冒烟步骤与风险写在 `docs/loader-diag-report.md`，等用户确认后再决定是否部署。

## 0. 先行核对（改前事实）

| 事项 | 结果 |
|---|---|
| 现役 asi（`mod/mandy-voice.asi` 与归档 `mandy-totalReplace-delivery/mod/mandy-voice.asi`，两个文件 md5 均为 `18112bd690d297c15d3e0fa8a3b8653a`，字节数 7,398,895） | 已按指示复制到 `work_diag/mandy-voice.asi.bak-diag`（**只复制，不替换**）。空间账：E 盘可用 93 GB；本次只新增约 7 MB，不生成任何整归档。 |
| 现源码 == 现役 asi? | 是。未改源码新编基准版 `target/release/mandy_voice.dll` 为 7,398,862 B，与现役只差 33 B（`.pdb`/PDB 路径字符串）。所以源码里 `capture_line`/`capture_dump` 的 `caller_rva` 已在现役里。 |
| `game_scarlett_master.exe` 导入表（我解析了原 EXE，563 个导入函数） | 对文件 API 只导入 `CreateFileW` / `ReadFile` / `SetFilePointerEx`（均来自 `api-ms-win-core-file-l1-1-0`）。**没有 `CreateFile2`，也没有 `NtCreateFile`**。全树 DLL 扫描：`CreateFile2` 只在 `Bink2Scarlett.dll`（视频）、`D3D12Core.dll`、以及 nvidia 的 `dlssg_sm86.dll`/`sm86_backend.dll` 里；`NtCreateFile` 只在 `vodka-launcher.exe`。 |
| 现役日志 `mandy-voice.log` | `kernel32 hook: 271356 opens seen, 6 redirected` —— detour 看到了 27 万次打开，但 `note_read` 里不在 `FILES` 表的句柄直接 `return`，read 侧丢弃。所以语音读确实**不在** `FILES` 表里被记录过。 |

结论：§9.2 说「`CreateFile2` 没有 IAT 槽、句柄不进 `FILES` 表，`note_read` 直接 return，语音读被静默丢弃」——
机制成立，但「语音走 `CreateFile2`」这句归因为**臆测**（证据文档 §8 也只说「最可能」）。
硬证据是：(a) EXE 不导入 CreateFile2；(b) 27 万次 kernel32-detour 打开全部没有进 FILES 表。
真正的缺口是 **kernel32 detour 与 FILES 表没接线**，且/或语音读走的是 LARP HLE 的缓存地址（不经过 EXE 的 IAT）。

## 1. 三处改法的取舍（按风险排序）

### 1.1 overlapped 读记真 offset —— 安全、低风险、确定正确

- **位置**：`filehook.rs:749`（`read_file` 入口处 `let pos = position_of(handle)`）、`filehook.rs:753-756`（读后 `note_seek(handle, pos)` 把指针钉回）。
- **问题**：若调用方传了 `OVERLAPPED*`，读的起始偏移是 `OVERLAPPED.Offset/OffsetHigh`，旧代码却把「调用前文件指针」当作读偏移，并在读完后把文件指针「还原」回调用前，异步读时 offset 全漂。
- **改法**：`overlapped` 非空时，读它的 `Offset`/`OffsetHigh` 两字段（64 位小端）拼成 `pos`；`get` 之后**不要**调用 `note_seek` 钉回——overlapped 读本就不会改变文件指针。仅在 `overlapped` 为空时才按 `position_of()` 走旧路径（同步读推进指针，再更新 `pos + got`）。不改 `Open` 结构，不增字段。
- **`OVERLAPPED` 结构在 windows-sys 0.61.2**：`windows_sys::Win32::System::Overlapped::OVERLAPPED`。注意它在 **GNU target 上不存在**——`Win32_System_Overlapped` 模块未被当前 crate features 引入，且该模块在 GNU target 下整体不可用（已验证）。直接读裸内存（`u32` + `u32`）绕开了类型系统，`unsafe` 只在一处。
- **风险**：仅在数据写入/读取路径上换一个值；不碰任何句柄、不写游戏内存。
- **回退**：ini 的 `capture=0`/`capture_dump=0` 时只是少写几行日志；代码本身与 redirect 路径无耦合。

### 1.2 句柄进表 —— 这是真正的缺口，且原方案（给游戏 EXE 补 `CreateFile2` IAT 槽）无效

- **问题复述**：`note_read()`（`filehook.rs:540`）对不在表里的句柄静默丢弃。`install` 重试时 `CreateFile2` 永远 `SLOT_RVAS[CREATE2]=0` 且游戏不导入它，所以它不可能进表。
- **无效方案**：给游戏 EXE 的 `CreateFile2` 补 IAT 槽 —— EXE **根本不导入** `CreateFile2`，LARP HLE 给它补的也是 `CreateFileW`/`ReadFile` 的 HLE 实现；补个永远不存在的槽只会留下一行日志。
- **有效方案 A（取）**：让 [`kernel_hook.rs` 的 detour] 把它看到的打开也写进 `FILES` 表（复用 `note_open`）。逻辑：
  1. detour 里拿到 handle 后，若 `redirect` 关或 `hook_files` 关，就只走原路径（与现行一致）。
  2. 否则调 `crate::filehook::note_open_detour_open(h, &title_path, rebuilt)` 填表，path 用调用方原路径（标题路径），`rebuilt` 标志只在 detour 自己重定向了的时候才为真。
  3. **同一句柄不重复进表**：`note_open` 本就是 `map.insert(handle, ...)`，重注册会覆盖。detour 在 HLE 路径（未走 EXE IAT）时该句柄不在表里，insert 无副作用。若某错误地双路径同一句柄出现，覆盖成「这次打开的归属」，read 仍走同一句柄，所以语义更对。
- **为什么不在 detour 里 redirect 后返回**：detour 已经在重定向宿主路径了，只是没记 `pos`/`logged`。要的只是「进表」这件事。
- **方案 B（备选，不取）**：对所有模块的 `CreateFile2` 做 IAT 补丁 —— 需要 hook `Bink2Scarlett.dll`/`D3D12Core.dll` 的槽，风险和范围都比 A 大一个量级，且 Bink 视频不是本次目标（只是噪声源）。
- **风险**：detour 在 worker 线程装机时 `FILES` 可能还是 `None`；`note_open` 在表未初始化时写空 Map 的 insert（`get_or_insert_with`）会自建表，所以早期打开不丢。`log` 在 detour 里**不能**调（会再走 CreateFileW 去开日志文件 → 重入递归/死锁），这一点 detour 现有注释已经写了；`note_open` 内部调 `crate::log` 的那行也要警惕——`note_open` 里 `if enabled && (audio||verbose)` 会打日志，detour 调用时可能触发从 detour 里再开一次日志文件的重入。**这条是刻意赌注**：现有 `kernel_hook::detour` 是故意只用柜台不打日志的。把 detour 直接调用 `note_open` 会引入重入风险，见下方变体。
- **变体 A′（安全但弱）**：`note_open_from_detour` 只填表、不打日志（绕开 `log` 调用），且只在 `capture` 或 `capture_dump` 开启时填。这样默认行为与现役逐字节一致，诊断开关打开时句柄才进表。缺点：默认没打开 capture 的旧打法直接关了句柄表。
- **取舍**：诊断版**优先 A′（只在 `ini::capture()` 或 `ini::capture_dump()` 开时才登记 detour 句柄）**，以零运行时风险为代价牺牲一点覆盖；若日后确认句柄表污染了默认 redirect 行为，再升档为 A。

### 1.3 `capture_dump` 加 speech 区间白名单 —— 安全、省配额

- **位置**：`filehook.rs:572-575`（`note_read` 里调用 `capture_dump` 的那段）与 `capture_dump` 本体（`filehook.rs:625`）。
- **改法**：
  1. 把 §9.2 的 10 条区间（偏移/大小）写成常量 `SPEECH_RANGES: [(u64, u64); 10]`，注释标明出处与对应 entry 名（spelling 是 `story000_entries.jsonl` 的 `audio/sfx/story000.speech.*` / `story000.script`）。我已从 `work_replay/story000_entries.jsonl` 逐条重算：**文档的 10 条与条目 index 完全一致**（偏移 0x00011C1E8000 等；总量 7.6 GB，不是 9.4 GB）。
  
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
  
  2. `capture_dump` 只在 `in_speech(pos)` 时落盘；越界（比如调用点 RVA 0x314186 的 Bink 视频流）直接返回。
  3. **判断触发方式**：区间只描述 `story000.rpf` 内的绝对偏移。`pos` 是 `FILES` 表记录的 read 起始位置；若文件是 `audio.rpf`/`story000.rpf` 等非 story 容器，偏移恰好落在白名单概率也不大，但会误判。把检查做成：`path` 里包含 `story000.rpf`（大小写不敏感）**且** `pos` 落在区间内，两者缺一则不落盘，而且 `path` 检查必须在 `note_read` 里做（它有 `path`），不能塞进 `capture_dump`（它不带 path 参数）。
- **`dump_max_mb` 2048**：speech 全量 7.6 GB（而非 §9.2 的 9.4 GB），仍然是配额管理的问题；512 MB 的 `dump_max_mb` 建议保持，白名单只解决「别被 .bk2 吃光」。
- **风险**：只收紧写盘，redirect/播放路径不动。
- **回退**：`capture_dump=0` 即完全回到现役行为。

## 2. 是否引入 ini 新开关

- 不新增开关（`ini.rs` 的 `summary()`/parser 都多一个 key 是一堆噪音）。三处行为均以已有 ini 为准：
  - **修复 1（overlapped offset）**：无条件应用；仅影响日志/manifest 里记的 `pos`，不改变任何 redirect 决策。
  - **修复 2A′（detour 句柄进表）**：以现有开关为门：`crate::ini::capture() || crate::ini::capture_dump()` 都为假时，detour 完全不改动原路径。用户为「现役正常」而关了 capture 时，行为与现役逐字节等效。
  - **修复 3（白名单）**：`capture_dump` 内部直接生效（reg 层加白名单），`capture`（CSV manifest）记录所有读，不限白名单。
- `log_reads` 沿用现役上限 200（`ini.rs` 的 1,000,000 上限），§9.3 的 500,000 不必进代码，属配置层。

## 3. 编译与工具链

```powershell
# 一次性：补上 build.ps1 假定的 dlltool shim（E:\GAME\GTA6\_downloads\_toolchain\bin 已不存在）
zig cc -O2 -o dlltool.exe tools/dlltool_shim.c   # zig = Python313/site-packages/ziglang/zig.exe 0.17.1
# PATH = ~/.cargo/bin + work_diag/toolchain + 现有 PATH，ZIG_EXE 指向 zig.exe
cargo build --release                            # = source/loader/build.ps1 的核心
```

已验证：target `x86_64-pc-windows-gnu`（rustup 已装）；`cargo 1.100.1`；
基准版未改源码新编 7,398,862 B，与现役 7,398,895 B 差 33 B，证明工具链与源码版本对齐。

产物命名：`mandy_voice.dll` 直接复制为 `work_diag/mandy-voice-diag.asi`（.asi 与 .dll 在 vodka/LARP 里同为 PE DLL，`DllMain` 入口无差别）。不覆盖运行实例。

## 4. 失败回退

| 情况 | 回退 |
|---|---|
| 改动后崩溃/死锁（预期风险 1.2 的 detour 写表） | 删掉 `mandy-voice-diag.asi`，把 `work_diag/mandy-voice.asi.bak-diag` 拷回 mods（即现役原件）。或者关掉 `capture/capture_dump` 立刻失去 1.2/1.3 的写盘行为，1.1 只是 offset 改正、不改变 redirect。 |
| detour 写表引起 FILES 污染 | `capture`/`capture_dump` 都关时修复 2A′ 自动短路，无写表。 |
| 白名单漏切语音（容器名命中但偏移没对上重建后的 story000） | 白名单只影响 dump 落盘，不影响 CSV 记录；改 `SPEECH_RANGES` 或直接 `capture_dump=0`。注意：重建 story000 的 entry 偏移与原版**相同**（条目 index 用的是文件内偏移，不是重建的虚拟偏移）。 |
| overlapped 读改造 | `OVERLAPPED*` 非空分支只取偏移、不调用 seek；出错只是 log offset 漂，回退到旧文件即可。 |
| 未经冒烟就部署（不做，本项明确不替换） | 不部署。 |

## 5. 冒烟步骤（只写下，本次不执行）

见 `docs/loader-diag-report.md` §冒烟。核心约束：冒烟必须关 `story_redirect` 或走 VOFX-only，避免碰现行 mod 的故事线；进游戏只到标题画面（不进存档）、看 `mandy-voice.log` 前 60 s 无 crash/dump，然后立刻换回现役 asi。修复 2 的 log 重入风险在静态验证里无法证伪，冒烟是唯一证伪手段。

## 6. 剩余不确定性

1. **语音到底走哪条路**，仍是三条可能性：(a) LARP HLE → `kernel32!CreateFileW`（内存里缓存的 RVA）→ KernelBase；(b) DirectStorage（`CreateFile2`）；(c) Vodka 自带的 `NtCreateFile`/`NtReadFile`。detour 是 (a) 的唯一观测面。本项直接测全了 (a)，b/c 仍无观测手段——但 EXE 不导入 CreateFile2、`Bink2Scarlett` 导入它而它显然不是语音容器，让 (b) 的优先级大幅下降。
2. **重建 story000 里的 entry 偏移**：`story000_entries.jsonl` 的 offset 是文件内物理偏移（本工程 story000 的重建按原偏移对齐），白名单按这个取。如果日后换了 archive writer 导致偏移移动，白名单要同步更新。
3. **`in_speech`** 只判断读起始 `pos`；若一次读跨越白名单边界（前面部分在内、后面部分在外），会整块落盘或整块丢弃，不做部分切分；读块通常 64–128 KB，边界命中率低。
4. **冒烟前不要把 diag asi 放进 mods 覆盖现役**；即便只跑标题画面，detour 的 log 重入（若出现）也可能把启动期日志文件卡住。
