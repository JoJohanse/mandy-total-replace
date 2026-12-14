# 阶段 2 执行记录（mandy6 全量转换 + 归档重建）

**日期**：2026-12-14（UTC+8）
**线程**：#19「执行阶段2全量转换(PARTIAL+CONVERT)并重建归档」，lead `alma:mxm4ycomppo30n6647l`
**模型（定稿，未重训）**：`voice/models/mandy6/mandy6_final.pth`
md5 `e02a7550cf1645a3ba8f937fec625228` + `mandy6.index` md5 `111d71a5a1342483c6ed773a9bfb6fad`（开工前复核一致）
**基底**：阶段 1 staging（19,934,887,648 B，md5 `12c0149f546bc8f9e99ad46a08a312c0`）→ 现位于 `work_stage2/stage1_staging.rpf`
**产物**：`modstaging/rpf/pack/story000/story000.rpf`（19,065.2 MiB，md5 `413153219ba54450ec35fcf2e6a903ad`）
+ `modstaging/rpf/pack/story000_restofworld/story000_restofworld.rpf`（189.2 MiB）+ `modstaging/INSTALL.md`

---

## 0. 结论

| 项 | 结果 |
|---|---|
| 转换（RESTORE_TO_LUCIA） | **2,717 / 2,717** 条，0 缺失 0 多余；**2,714 条 index-rate 0.85 / 3 条回退 0.30** |
| 还原（RESTORE_TO_ORIGINAL） | **1,666 / 1,666** 条拷贝正版字节 |
| 覆盖 bank | 3,127 / 3,127（无遗漏、无重复） |
| worklist 之外补做 | restofworld **4 条**（转+打包+逐条 verify）；vofx/streams 已核查不转（§5） |
| `vicerpf verify --data` | 442 archives / 160,082 entries → **0 problems**（12 条 signature note 属 vicerpf 自写容器的正常提示） |
| diff 对正版 | **0 added / 0 removed / 14,228 changed**（11 容器 + 14,217 bank 条目），`conversations_story000.rpf` **零改动** |
| 归因 | 14,217 条 changed 全部归因：A 本次转换 1,964 / B 基底既有旧转换 10,810 / C 仅容器头 1,443 / **无法归因 0** |
| 无误伤终验 | 233,693 条 stream 逐条三方比对，**FAIL 0**（§6） |
| 空间 | 收尾 E: 可用 **42 GB**；峰值从未低于 30 GB（安全线 15 GB） |

---

## 1. 为什么换了执行器（11.7 h → 实测 ~22 min）

`scripts/stage2_run.py run` 走 `convert_streams.py`，每条流起一个 Applio 进程，且
`convert_audio()` 结尾调用 `cleanup_model()`，**每条都重新加载模型** → 15.4 s/条的固定开销
（`docs/rebuild-stage2-plan.md` §5.1），全量 11.7 h。

新增 `scripts/rvc_worker.py`：一个进程内加载一次 checkpoint + hubert + rmvpe 并常驻
（`VoiceConverter.cleanup_model` 在 worker 里置空），逐条调**同一个** `VoiceConverter.convert_audio()`
（参数、导出格式、后处理全部不变，只是进程/模型生命周期不同）：

| 路径 | 每流耗时 |
|---|---|
| Applio `core.py infer`（旧） | 15.4 s 固定 + 0.028 s/音频秒 |
| `rvc_worker.py`（新） | **0.13–0.45 s**（首条 7.4 s 含加载） |

`scripts/stage2_exec.py` 是新编排器；所有判定/写入逻辑（`tree_path`、`bank_files`、`genuine_dir`、
`encode_stream`、`PRESKIP`、postfix 链）都 import 自 `stage2_run` / `convert_streams`，两套执行器口径一致。
纯 RVC 时间从 11.7 h 降到 **约 12 min**，加解码/对齐/重编码/写树，全量实测 **约 22 min**（单卡 5070）。

---

## 2. 两档 index-rate 策略与「时序漂移」闸门

要求：主用 0.85；逐条验证帧数 Δ0 且时长差在容差内；达不到的回退 0.3 并记录。实现（`stage2_exec.py`）：

1. **帧数/时长**：`encode_stream()` 保证 `packets = 正版包数`、解码 = `frames`（打包后），
   并对 `npk / dec` 双断言（`frame_contract`）。
2. **对齐**：`align_to_source2()` 用能量包络互相关（10 ms 帧，±300 ms）求全局 lag 再平移。
   ⚠️ **换掉了** `awc_tool.align_to_source`：它的 `first_active`（首个 >2% FS 采样）在长过场流上误判——
   实测一条 178 s 过场流模型输出**本来 lag=0**，被它挪到 **−24 帧（−240 ms）**。
3. **漂移闸门**：`drift_profile()` 把有声帧切 5 段，逐段在 ±300 ms 内求 lag（只统计 ≥1 s 且相关 ≥0.5 的段），
   `max|lag| > 3 帧（30 ms）` → 该条回退 0.3。阈值依据：口型不同步从 ~40 ms 起可见；
   实测 0.3 s 窗口给出 −11…+17 帧、相关 0.46–0.88 的无意义值，故小于 1 s 的窗口不参与判定。

### 2.1 结果

| 档 | 条数 | env（能量包络相关）中位 | drift 中位 / 最大 |
|---|---|---|---|
| main（0.85） | **2,714** | 0.905 | 0 / 3 帧 |
| fallback（0.30） | **3** | 0.555 | 23 / 29 帧 → 回退后仍达标 |

3 条回退全部在 `story000.cutscenes.rpf`（`0ea966b050f4e690` ×2、`d64153a7` ×1），
main 档测得 drift 29 / 23 / 5 帧（lag 均为 0，即不是整体偏移而是**内部漂移**），正是「过场/口型同步敏感」要保守的那一类。
逐条记录：`work_stage2/tiers.csv`（含 tier / lag / drift / env / npk / dec / frames）。

### 2.2 过程中修掉的两个真问题（都会直接毁掉时序）

1. **40 kHz 当成 48 kHz**：`read_wav()` 返回 worker 自己写的 40 kHz 头，最初拿它当目标采样率 →
   输出整体快 20%（闸门显示 lag −8…−15、env 0.31–0.72）。改为以正版流的 48 kHz 为目标重采样后，
   env 回到 0.85–0.94、lag 归零。
2. **`frames % 960 == 0` 的流没有 pre-skip 可裁**（如 ac `081cfd32cac4415c/0db6f745`：42 包 / 38,400 帧）：
   我们自己的 mux 解出来已经是 `frames` 而不是 `frames−312`，被旧契约判成 `shape_drift`（首轮 40 条全属此类）。
   `encode_stream()` 现接受 `dec ∈ {frames−312, frames}`（两种都是同一批包的正确重封装），
   真正的帧数裁决交给打包后的 `verify`。修完重跑 40 个 bank，**0 失败**。

---

## 3. 执行过程（分批 checkpoint）

| 容器 | bank | 转换 | 还原 | 备注 |
|---|---|---|---|---|
| `speech.scripted.ac.rpf` | 1,475 | 1,192 | 664 | 首轮 40 条 `shape_drift` → 修契约后重跑通过 |
| `speech.player.rpf` | 41 | 452 | 0 | |
| `speech.scripted.gi.rpf` | 506 | 413 | 198 | |
| `speech.scripted.su.rpf` | 348 | 163 | 282 | |
| `speech.scripted.pr.rpf` | 326 | 156 | 289 | |
| `speech.scripted.mo.rpf` | 180 | 145 | 71 | |
| `speech.scripted.df.rpf` | 190 | 101 | 156 | |
| `cutscenes.rpf` | 17 | 51 | 0 | 48 main + **3 fallback**；51 条 = 文档里的 CONVERT 集合 |
| `speech.scripted.vx.rpf` | 35 | 31 | 6 | |
| `syncscenes.rpf` | 8 | 8 | 0 | 全部单流展平 bank |
| `script.rpf` | 1 | 5 | 0 | 单流展平 bank |
| **合计** | **3,127** | **2,717** | **1,666** | 与 worklist 完全一致（0 缺 / 0 多） |

阶段 1 的 11,238 条修复因「基底 = staging、只替换树里出现的条目」原样保留（见 §6 的 194,857 条 `ok_untouched_clean`）。

---

## 4. 归档重建

```
基底 work_stage2/basegame（staging 的硬链接，0 额外占用）
  + 树 work_stage2/tree（4,383 files / 109 MB：2,717 转换 + 1,666 还原）
  → vicerpf mod check  : 4383 files: 0 errors, 0 warnings
  → vicerpf mod pack   : 3127 files -> 19,065.2 MiB（50 s）
```

`vicerpf verify --data`：**442 archives / 160,082 entries decoded: 0 problems, 12 notes**。
12 条 note 均为 `signature does not match (TOC in the clear…)`——vicerpf 自己写的容器没有游戏签名，
需要 mod loader 的 signature switch，属预期。

---

## 5. 补处理（worklist 之外）

### 5.1 `story000_restofworld.rpf` — 4 条，已转并打包

- 提取 `audio/sfx/story000_restofworld.speech.scripted.rpf`（2 bank / 9 流）+ `.cutscenes.rpf`（54 流）。
- 声纹（`scripts/voiceprint_probe.py`，与 `work/mandy6/eval6.py` 同一套 GE2E margin；标定真人 Mandy +0.09 / 真人 Lucia −0.05）：
  - `speech.scripted`：8 条可测，中位 −0.0029，**4 条 < −0.02**（−0.0986 / −0.0804 / −0.0474 / −0.0277）→ 正是文档记的「restofworld 4 条」。
  - `cutscenes`：54 流 21 条可测，中位 +0.0312，**0 条 < −0.02** → 不动。
- 4 条用同一条管线（mandy6 / pitch 0 / rmvpe / 0.85 / protect 0.5）转换，全部 main 档：

| bank | stream | lag | drift | env | 包 / 帧（vs 正版） |
|---|---|---|---|---|---|
| `f349710cf5cea1ab` | `19095a90` | 0 | 0 | 0.860 | 76=76 / 70,400=70,400 |
| `f349710cf5cea1ab` | `0b1ad28c` | 0 | 0 | 0.903 | 146=146 / 137,600=137,600 |
| `a38b1c9221797035` | `02da95ab` | 0 | 0 | 0.887 | 57=57 / 52,800=52,800 |
| `a38b1c9221797035` | `1758d6bc` | 0 | 0 | 0.902 | 41=41 / 36,800=36,800 |

- `mod check` 4 files 0 errors → `mod pack` 2 条目替换 → 打包后重新 extract+convert：
  4/4 md5 与正版不同、包数帧数逐个相等；**其余 5 条 stream 与正版逐字节相同**（§6.3）。

### 5.2 `story000.speech.vofx.rpf`（170 流 / 8 bank）与 `story000.streams.rpf`（91 流 / 44 bank）—— 不转

两个容器都在 story000.rpf 里但**不在 worklist**；逐流比对 staging ↔ 正版：vofx 170/170、streams 91/91
**全部等于正版**（从未被替换）。是否露西亚，用项目既有判定（`docs/lucia-bank-verdict.csv`，bank 级指纹）：
vofx 8 bank、streams 44 bank **全部 `other`，`lucia_ratio 0.000`**（vofx 抽样 34 条）。

我另跑全量 GE2E margin 复核（vofx 121/170、streams 91/91 可测）：vofx 中位 **+0.0063**、streams 中位 **+0.0184**，
落在「既不像露西亚（−0.05）也不像 Mandy（+0.09）」的中间带；按 margin < −0.02 计，vofx 27 条、streams 31 条偏露西亚侧。

**处置：不转**。理由：项目对这两个容器的既有判定是 `other`（bank 级指纹 0.000），而单条 GE2E 在这些
0.6–3 s 的 VOFX 语气音与混合内容（streams 是场景混音）上不可靠；盲转 261 条会直接冲击验收 2。
两条证据都留档，是否追加一轮由 lead 决定：
`work_stage2/extra/vofx_voiceprint.json`、`work_stage2/extra/streams_voiceprint.json`。

### 5.3 文档点名过的其他「漏转」项

- **cutscene 漏转 185 条**：`story000.cutscenes.rpf` 的 51 条 CONVERT（17 bank × 3 stem）全部转完（48 main + 3 fallback）。
- **`cutscenes` 317 bank / cutscene 占 51 的 CONVERT**：与 worklist 一致；第 4 条 stem 按
  `rebuild-stage2-plan.md` §9.1 建议 (a) 未转（该文档列了 7 条「像对白」的清单）。

---

## 6. 无误伤终验（验收 2 的决定性证据）

`scripts/stage2_audit.py` 做了**三方逐流**比对：final（本轮产物）↔ staging（阶段 1 基底）↔ genuine（正版），
覆盖 story000 里全部 12 个音频容器、**233,693 条 stream**（不是抽样，是每个容器全量）。

> 为什么必须三方：worklist 只列候选流，但**基底里本来就带着旧模型转过的流**（实测 `script.rpf` 有 301 条
> 在 worklist 之外却 ≠ 正版）。只和正版比会把「基底既有」误判成「本轮误伤」（第一版脚本正是这样误报了 2,817 条）。

| 判定 | action | 条数 | 含义 |
|---|---|---|---|
| `ok_converted` | RESTORE_TO_LUCIA | **2,717** | 与正版不同，且包数/帧数与正版完全相等 |
| `ok_restored_bytes` | RESTORE_TO_ORIGINAL | 1,666 | 与正版**逐字节相同** |
| `ok_restored_bytes` | NOOP | 1,481 | 与正版**逐字节相同** |
| `ok_untouched_clean` | NOT_IN_WORKLIST | **194,857** | 与正版、与基底三方一致（未动、也没坏） |
| `ok_untouched_legacy_diff` | KEEP_MANDY | 30,155 | 与正版不同但**与基底逐字节相同**（旧模型成果，本轮未动） |
| `ok_untouched_legacy_diff` | NOT_IN_WORKLIST | 2,817 | 同上（worklist 外的旧模型成果） |
| **FAIL** | — | **0** | 无一条「本轮改动了不该动的东西」 |

结论：
1. **所有非露西亚 stream 与正版 PCM 一致**——其中 198,004 条**逐字节**相同（字节相同 ⇒ PCM 必然相同，
   比 PCM md5 更强），其余 32,972 条是基底里既有的旧转换（本轮一字未动）。
2. 露西亚 stream 与正版不同的，**全部**是本次转换（2,717 条，形状与正版相等）。
3. 出现过的「framing-only」情况（字节不同、PCM 相同）在终版里为 **0**：`mod pack` 只重写了容器头，
   没碰任何 stream 载荷。

### 6.1 归因表（diff vs 正版，14,217 个 bank 条目）

| 类别 | 条目数 | 说明 |
|---|---|---|
| A 本次转换所在 bank | **1,964** | 该 bank 内至少 1 条本次转换的露西亚流 |
| B 基底既有旧转换 | **10,810** | 本轮未动；bank 内 `staging ≠ genuine`（旧模型成果） |
| C 仅容器头差异 | **1,443** | bank 内所有 stream 与正版逐字节相同，差异只在 AWC 头/padding |
| D 无法归因 | **0** | — |

`conversations_story000.rpf`：diff 输出里 **0 条**（零改动）。产物：`work_stage2/attribution.csv`、
`work_stage2/audit_banks.csv`（14,217 行逐 bank）、`work_stage2/audit_streams.csv`（233,693 行逐流）。

### 6.2 一个工具口径要记账的地方

`vicerpf diff` 报告 14,217 个 changed bank 条目，但**有 181 个本轮确实转换过的 bank 没被它列出**
（ac 102 / gi 27 / su 19 / pr 16 / mo 15 / player 1 / df 1）。这 181 个 bank 的流在成品归档里
**确实与正版不同**（逐流复核，0 例外），所以是 `diff` 少报，不是漏打包：
diff 只比 size/digest，而 vicerpf 重建容器时对个别 bank 的 TOC 记账没有反映差异。
因此本轮的权威变更清单是 `audit_streams.csv`（逐流字节比对），`diff` 只用来出 added/removed 与条目级归因。
清单见 `work_stage2/audit_banks_not_in_diff.json`。

### 6.3 restofworld 归档的同一套检查

`diff` = 0 added / 0 removed / 3 changed（容器 + 2 bank）；逐流 9 条：**4 条不同（=本次转换）、5 条逐字节相同**。

---

## 7. 空间

| 阶段 | E: 可用 |
|---|---|
| 开工 | 61 GB |
| 转换中（模组树 + 中间件） | 最低 ~38 GB |
| 打包后（基底 + 成品 + 树） | 42 GB |
| 收尾（删掉提取/转换中间件后） | **42 GB** |

安全线 15 GB 从未触发（`--min-free-gb 15`，每 bank 检查一次）。收尾后盘上大头：
成品 `modstaging/` 19.99 GB + 基底 `work_stage2/stage1_staging.rpf` 19.93 GB（与 `basegame` 同 inode，硬链接不占额外空间）。

---

## 8. 复跑

```bash
PY="C:/Users/Johnn/.conda/envs/mandy-rvc/python.exe"
$PY -I scripts/stage2_exec.py --container all                  # 断点续跑（manifest 跳过已完成 bank）
$PY -I scripts/stage2_run.py pack                             # mod check + mod pack
$PY -I scripts/stage2_audit.py --attrib work_stage2/diff_final.txt
$PY -I scripts/stage2_extra.py --plan work_stage2/extra_plan.json --pack --verify
```

`prepbase` 需要注意：`modstaging/` 里现在是**成品**，阶段 1 基底在 `work_stage2/stage1_staging.rpf`，
重打包前把它硬链接回 `work_stage2/basegame/pack/story000/story000.rpf`（或改 `STAGING` 常量）。

---

## 9. 遗留 / 需要拍板

1. **进游戏实测**（用户侧）：第一章银行任务后那段对白只播一遍 + 无露西亚残留；过场 17 段听第 4 条 stem。
2. **vofx 170 + streams 91 要不要转**（§5.2）：两条证据相反，我按项目既有判定不转；若 lead 认为验收 1 要求覆盖，
   追加一轮约 3 分钟（可复用 `stage2_extra.py`）。
3. **基底里 32,972 条旧模型成果**（mandy3/mandy5 时代）：本轮按要求只处理 worklist，没有用 mandy6 重转它们。
   若「全量统一到 mandy6」是目标，那是下一轮（约 33k 条 / 2 h 级），不在本轮范围。
4. **`vicerpf diff` 少报 181 个 bank**（§6.2）：工具行为，已用逐流审计兜住；建议下次升级 vicerpf 后复核。
