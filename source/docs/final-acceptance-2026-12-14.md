# 最终验收总账 — 2026-12-14（可复核证据台账）

**日期**：2026-12-14（UTC+8）
**线程**：#22「写最终验收报告（可复核证据台账）」，lead `alma:mxm4ycomppo30n6647l`
**范围**：只写文档。**没有改归档、没有改代码、没有重跑任何实验**（§2 说明本次只做了哪些只读重算）。
**补记（2026-12-14，线程 #26）**：补入 §6.2.1 运行时证据（引自 #25 冒烟），并把 19.8 GB 回滚备份从 `mods/rpf/pack/story000/` 移到 `mods/` 根（**只是移位置，字节不变**，md5 移动前后一致）。**现役归档、游戏目录硬链接、loader 源码一律未动。**
**补记（2026-12-14 19:13，线程 #31）**：验收 3 由「数据侧完成、等进游戏实测」改为**完成** —— 用户 19:11 游戏内确认「完成测试，无双播，音色正常」。§0 结论总表、§0 收尾状态、§6 标题 / §6.1 / §6.2、§9 证据索引同步；**其他结论（timbre 0.946 擦线追平、vofx 261 条未转、vicerpf diff 漏列 bank）一字未改。**
**验收原文**：`docs/work-toward-goal-2026-12-14.md`（三条目标 + 四行销账标准 1a / 1b / 2 / 3）
**总评**：**三条验收于 2026-12-14 全部闭环（1a / 1b / 2 数据侧证据 + 3 游戏内确认）。**
**一句话**：数据侧三条验收全部有逐条字节级证据，验收 3 的听感证据也离线备齐（`preview/`）；**验收 3 的最终一环已由用户 2026-12-14 19:11 在游戏内确认通过**（原话「完成测试，无双播，音色正常」，对应 18:37:21–19:09:01 那一局监控窗口、零错误；见 §6.2）。

---

## 0. 结论总表

| 验收项 | 结论 | 决定性数字 | 主证据 |
|---|---|---|---|
| **1a 新 mandy 模型训完** | ✅ 完成。对 mandy5 **明确超越**；对 mandy3 **擦线追平（不是稳定超越）** | timbre **0.9442 ± 0.0015**（mandy5 0.9502 / mandy3 0.946）；margin **0.0911**；env 0.846 | `docs/mandy6-eval.md`、`docs/mandy6-training-log.md` |
| **1b 露西亚全量转换** | ✅ 完成。worklist 0 缺 0 多，全容器覆盖，`NOT_IN_WORKLIST 且 base≠genuine` 为 0（无漏圈） | 阶段2 转 **2,717** 条 / 阶段3 重转 **32,972** 条；成品与正版不同的 stream **35,689** 条 | `docs/rebuild-stage2.md`、`docs/rebuild-stage3.md`、`work_stage3/audit_streams.csv` |
| **2 无误伤** | ✅ 完成。逐流三方审计全量，FAIL **0** | **233,693** 条 stream 全覆盖：逐字节相同 **198,004** + 阶段2 2,717 + 阶段3 32,972；`conversations_story000.rpf` **0 改动** | `work_stage3/audit_streams.csv`、`work_stage3/diff_final.txt`、`docs/install-final.md` |
| **3 重放问题解决** | ✅ **完成**（用户 **2026-12-14 19:11 游戏内确认**：「完成测试，无双播，音色正常」） | 错位流 **2,190** 条修复后 `slot0 vs 正版` **1.0000**、`slot0 vs slot1` 均值 **0.9419 → 0.0535**（正版基线 **0.0534**）；离线 A/B 5 个 bank 的 slot0 与正版**逐字节相同 5/5**；游戏内窗口 **18:37:21–19:09:01**（32 分钟）**零错误**、story000 文件级 read **452 段 / 26.48 MiB** | `docs/probe22-results.md`、`docs/replay-fix.md`、`docs/rebuild-stage1.md`、`preview/README.md`、`docs/mission-monitor-final.md` |

**听感证据（独立于进游戏实测）** — 详细入口 `preview/README.md`，数字原始出处 `preview/replay_ab/metrics.json`、`preview/voice_change/evidence.json`：

- `preview/` 共 3 个子目录 + 1 个入口 README：`replay_ab/`（58 个文件 = 54 个 wav + `report.md` / `metrics.json` / `bank_selection.csv` / `archive_md5.txt`）、`voice_change/`（7 个文件 = 6 个 wav + `evidence.json`）、`no_collateral/`（6 个 wav）；合计 **72 个文件 / 28,944,366 B（约 28.9 MB）**。
- **样本一 重放 A/B（5 个 bank，`replay_ab/`）**：同一 bank 的 `OLD`（带 bug 的回滚备份）/ `NEW`（已安装）/ `GEN`（正版）三版同 index 对照。slot0↔slot1 包络相关 OLD = **0.9978 / 0.9963 / 0.9956 / 0.9948 / 0.9678**（均值 0.9905，“同一句播两遍”）→ NEW = **−0.0418 / 0.4960 / −0.3036 / 0.2918 / −0.2037**（均值 0.0477），GEN = **−0.0181 / 0.4683 / −0.3036 / 0.3182 / −0.1994**（均值 0.0531）—— NEW 逐对等于 GEN。5/5 bank 的 slot0 在 NEW 里与正版 **PCM md5 与 Opus 包 md5 都相等**（旧版则否）。README §1 举验收原文那个 bank `ac/00dce2fe212af5dd`：OLD **0.9678** → NEW **−0.2037**（GEN −0.1994）。
- **样本二 露西亚变声（3 条，`voice_change/`）**：包络相关 0.9882 / 0.9844 / 0.9893（还是同一句词），但 ECAPA 声纹 `cos(NEW, GEN)` = **0.2172 / 0.1903 / 0.2858**（判“同一人”阈值 0.30，全部低于）→ 不是同一个人在说；朝 mandy 质心位移 **+0.3578 / +0.3695 / +0.3312**。听感上 NEW 应是 Mandy 音色、GEN 是原版露西亚。
- **样本三 非露西亚不变（3 条，`no_collateral/`）**：jason ×2 + bert ×1，PCM md5 **3/3 与正版相同**，频谱余弦 1.0000 —— 听感上应该完全听不出差别。
- 口径提示：`metrics.json` 里 `00dce2fe212af5dd` 的 OLD 相关是 **0.9678**，与验收原文 / `work_stage1/verify_replay.csv` 记录的 **0.9668** 差 0.0010（同一种环境包络度量、不同解码路径的小数级差异，方向与幅度一致）；台账主口径仍用 §6.1 的 0.9668 → −0.2001，preview 侧引用自己的复算值。

**收尾状态**：**已闭环（2026-12-14 19:11）**。听感证据在 `preview/`（§6.1.1，随时可听）；进游戏实测已由用户完成并确认「完成测试，无双播，音色正常」，对应窗口 18:37:21–19:09:01、零错误（§6.2）。
**运行时冒烟（§6.2.1，2026-12-14 15:15:50–15:21:45；历史记录，已被后续两轮补上）**：游戏真启动、跑 5 分 55 秒不崩、三处补丁 applied、redirect 在 `audio.rpf` 上真命中、退出后归档 md5 不变；**但那一轮卡在锁屏没进存档，该轮 story000 为 0 次命中，进世界后的听感三处当轮未验**。后续 16:08–16:23 已真进世界并读到 story000（§B.12，3,315 段 / 320.52 MiB，零错误）；18:37:21–19:09:01 用户实打银行开户任务（32 分钟零错误，§6.2），19:11 确认通过。已证明/未证明逐条分两栏写在 §6.2.1。

---

## 1. 交付物现状（“做完了”指的是这些文件真的在盘上）

| 项 | 路径 | 状态 |
|---|---|---|
| 主归档（已安装、现役） | `E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf` | 20,393,800,384 B，md5 **`8b611ea13390a5e219b052d05a7641a0`**（本次实测复算一致） |
| 游戏目录硬链接路径 | `E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/pack/story000/story000.rpf` | 同一 inode `562949953701013`，link count **2**（本次 `stat` 实测） |
| restofworld 重定向 | `E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000_restofworld/story000_restofworld.rpf` | 198,375,120 B，md5 **`ea00d92d8057f9dad29070ecf4a4a5f6`**（本次实测复算一致） |
| 回滚备份（2026-12-14 已移出 redirect 表） | `E:/GAME/GTA6/vodka-win64/mods/story000.rpf.bak-stage3` | 19,838,419,536 B，md5 **`b4839d466785e444e64a6f73d8ddb6d6`**（移动前后各实算一次，两次一致）；原位置 `mods/rpf/pack/story000/story000.rpf.bak-stage3` 会被 loader 当“第 4 个重建文件”登记进 redirect 表，见 §6.2.1 |
| loader 配置备份 | `E:/GAME/GTA6/vodka-win64/mods/mandy-voice.ini.bak-stage3` | 存在 |
| 交付模型 | `voice/models/mandy6/mandy6_final.pth` | 52.6 MB，md5 **`e02a7550cf1645a3ba8f937fec625228`**（本次实测复算一致） |
| 交付 index | `voice/models/mandy6/mandy6.index` | 169.5 MB，md5 **`111d71a5a1342483c6ed773a9bfb6fad`**（本次实测复算一致） |
| 阶段3 转换树 | `work_stage3/tree/` | **32,972** 个 `.opus`（本次 `find \| wc -l` 实测） |
| loader 运行参数 | `mandy-voice.ini` | `capture = 0`、`log_reads = 200`、`redirect = on`、`story_redirect = on`（本次读取实测） |

---

## 2. 本次写作做了哪些“只读重算”（其余一律引用文档，未重跑实验）

为了让台账里的数字**当场可验**，本次只用只读命令重算了下面这些（不涉及解码/推理/打包）：

| 重算项 | 结果 | 与文档记录 |
|---|---|---|
| 现役归档 md5 | `8b611ea1…` | ✅ 与 `docs/rebuild-stage3.md` §产物、`docs/install-final.md` 一致 |
| restofworld md5 | `ea00d92d…` | ✅ 一致 |
| 两个模型文件 md5 | `e02a7550…` / `111d71a5…` | ✅ 与 `docs/mandy6-eval.md` §8 一致 |
| `work_stage3/audit_streams.csv` 行数与 verdict 分布 | 233,693 行：`ok_clean` 198,004 / `ok_reconverted` 32,972 / `ok_stage2_converted_kept` 2,717 | ✅ 与 `work_stage3/audit_summary.json`、`rebuild-stage3.md` §5 一致 |
| `work_stage1/verify_replay.csv` 2,190 条相关度复算 | `after_vs_genuine_word` mean/min/max = **1.0000**；`after_vs_slot1` mean **0.0535**、max 0.9533 | ✅ 与 `rebuild-stage1.md` §3 一致 |
| `work_stage1/verify_replay_base.csv` 正版基线复算 | `genuine_slot0_vs_slot1` mean **0.0534**、max 0.9533；`\|delta\|` mean 0.0000 / max 0.0559 | ✅ 一致 |
| `work_stage3/diff_final.txt` 尾行 + conversations 出现次数 | `0 added, 0 removed, 13506 changed`；`conversations` 命中 **0** 行 | ✅ 与 §4 一致 |
| 语料切片数 | `voice/datasets/mandy5b/raw` = **644**；`voice/datasets/mandy6b/raw` = **375** | ✅ 与 `mandy6-eval.md` §0/§4 一致 |
| 清单行数 | `replace-plan.csv` 38,633 行（38,634 含表头）；`lucia-bank-verdict.csv` 63,874 行；`installed-mandy-ratio.csv` 15,230 行 | ✅ 一致 |

---

## 3. 验收 1a — 新 mandy 模型训完

### 3.1 结论

**完成。** 交付 `mandy6_final.pth`（mandy6b e25，step 1800，p50 / **index-rate 0.85** / protect 0.5）。
判据分两半，必须分开说：

- **对 mandy5（0.9502）**：**明确超越** —— timbre 0.9442 vs 0.9502，差 −0.006 ≈ 4σ，且 6 条对白逐条赢 4 条。
- **对 mandy3（0.946）**：**擦线追平，不是稳定超越** —— 4 次重复 0.9420 / 0.9437 / 0.9451 / 0.9459（sd 0.0015），中位 0.944，其中 2 次略高于 0.946。落在测量噪声内，**不宣称“稳定优于 mandy3”**。

### 3.2 关键数字（全部来自文档，未自行推算）

| 项 | 值 |
|---|---|
| 语料实测 | **644 切片 / 30.12 min / 644 全 40 kHz / 0 削波**（与 #15 申报完全一致） |
| 30.12 min 全量语料训练（100 epoch / 11,800 step / 20 ckpt） | 最优 timbre **0.9556**（e65，p50/i50）→ **没赢**（差 0.946 有 0.0096，也输 mandy5） |
| 未赢根因（量化） | 语料纯度不够：**30.6 %** 切片 speaker margin < 0、**41.8 %** < 0.02；mandy5 那 135 条只有 **8.2 %** 为负 |
| 纯度过滤后重训（mandy6b） | **375 切片 / 18.69 min**（margin ≥0.02，均值 margin 0.085） |
| **交付模型指标** | timbre **0.9442 ± 0.0015**（e25 / step 1800 / p50 / i0.85）；f0 +0.08 半音；env **0.846**；margin **0.0911**（真人标定 Mandy +0.09 / Lucia −0.05） |
| 测量噪声（判读门槛） | 同配置重复 0.9420…0.9459；**timbre 差 < 0.003、margin 差 < 0.012 一律当噪声** |
| 交付文件 | `mandy6_final.pth` md5 `e02a7550cf1645a3ba8f937fec625228` + `mandy6.index` md5 `111d71a5a1342483c6ed773a9bfb6fad` |
| 代价（如实记账） | 拿到这个 timbre 靠 index-rate 0.85，envelope 从 0.873 掉到 **0.846**；要时序更好可换 i0.3（同一模型，timbre 0.9482 / env 0.870 / margin 0.081） |

### 3.3 证据文件

- `docs/mandy6-eval.md` — 评估方法、基线复现、噪声、20 ckpt 横评、18 组参数扫描、纯度诊断、三方对照（§0 结论、§5 选型、§6 对照表、§8 交付物）
- `docs/mandy6-training-log.md` — 语料核验、训练过程、md5 来源（§阶段 5、§239–242 行 md5 表）
- `docs/mandy-bank-hunt.md` — 语料怎么来的：ECAPA 声纹全量扫 **63,874 bank（100 %）**，找回 **40.8 min / 515 bank**，净新增 **37.31 min**（去重/建集后 prep **30.12 min**）；阈值标定 **EER 2.30 %**，选定阈值 0.43（FPR 0.87 % / TPR 94.4 %）；A 层 265 bank / 644 条入集，B 层 250 条留待听验
- `docs/mandy5-data-report.md` — mandy5 基线语料（167 条 / 5.31 min / 135 切片 / 4.89 min）与缺口分析
- 原始数据：`work/mandy6/eval6_mandy6b.json`、`final_i85.json`、`pooled_i85.json`、`sweep6.json`、`purity.json`、`purity_rows.json`
- `voice/models/mandy6/model_info.json`

### 3.4 复核命令

见 §8 第 1–4 条。

---

## 4. 验收 1b — 露西亚全量转换

### 4.1 结论

**完成。** 三阶段重建把 worklist 全量落实，**0 缺 / 0 多 / 0 失败**；成品种与正版不同的 stream 全部是本次/上阶段转换产物，**没有“漏圈”的旧成果**（`NOT_IN_WORKLIST 且 base≠genuine` = **0**）。
覆盖容器：`speech.player`、`speech.scripted.{ac,gi,su,pr,mo,df,vx}`、`cutscenes`、`syncscenes`、`script`、`story000_restofworld`（日常 / 过场 / 任务三类都在里面）。

### 4.2 关键数字

| 阶段 | 动作 | 数字 |
|---|---|---|
| 阶段 1（`rebuild-stage1.md`） | RESTORE 还原 | **2,614 bank** 逐流还原（**9,726 条流**，包 md5 与正版 9,726/9,726 全等）；错位流 **2,190** 条修复（678 已被整 bank 还原覆盖，1,512 单点写）；树 11,238 files / 4,126 bank |
| 阶段 2（`rebuild-stage2.md`） | PARTIAL + CONVERT | 转换 **2,717 / 2,717**（**2,714 条 i0.85 / 3 条回退 i0.30**）、还原 **1,666 / 1,666**、覆盖 **3,127 / 3,127** bank；另补 restofworld **4 条** |
| 阶段 3（`rebuild-stage3.md`） | 旧模型成果统一到 mandy6 | 圈定 **32,972 条 / 10,922 bank / 9 容器**，重转 **32,972 / 32,972**，0 失败（main 32,971 / fallback 1）；**lag 全 0**、drift 中位 0 / p99 0 / max 8 帧、env 中位 **0.915** |
| 成品差异（本次实测） | 与正版不同的 stream | **35,689 条** = 阶段2 2,717 + 阶段3 32,972（`work_stage3/audit_streams.csv` 计数） |
| 模型身份 | 仪器标定（`stage3_anchor.py`） | 同一路径 mandy6 实测 **0.9426**（文档值 0.9442，Δ −0.0016）、mandy5 实测 **0.9490**（文档 0.9502，Δ −0.0012）→ **这条路径能把两代模型分开**，因此 32,972 条确实出自 `mandy6_final.pth` |

### 4.3 证据文件

- `docs/rebuild-stage1.md`（§0.1 工作量、§2 RESTORE、§3 错位流、§4 校验、§4.4 安装命令）
- `docs/rebuild-stage2.md`（§0 结论、§2 两档 index-rate、§3 分容器表、§5 补处理）
- `docs/rebuild-stage3.md`（§0 结论、§1 圈定、§2 重转、§3 模型身份标定、§4 终打包）
- `work_stage3/worklist.csv`、`work_stage3/tree/`（32,972 个 opus）、`work_stage2/tiers.csv`（逐条 tier/lag/drift/env）
- `docs/replace-plan.csv`（**38,633 行**三档修复清单：RESTORE 2,614 bank / PARTIAL 12,674 bank·33,330 条流指令 / CONVERT 2,138 bank·2,689 条流）
- `docs/lucia-bank-verdict.csv`（**63,874 bank** 逐 bank 判定）、`docs/installed-mandy-ratio.csv`（15,230 行逐 bank 对照）

### 4.4 口径说明

- 验收原文的「无音频的 **3,209 条**字幕链接除外并注明」——本台账照抄原文口径：这 3,209 条字幕没有对应音频，不进入转换清单。
- 「漏转清单为零」的依据是**阶段3 §5 的零漏圈判定**：所有 `NOT_IN_WORKLIST` 且 `base ≠ genuine` 的情况为 **0**，即基底里没有一条既非正版、又不在本轮清单里的流被漏掉。

### 4.5 复核命令

见 §8 第 5–9 条。

---

## 5. 验收 2 — 无误伤

### 5.1 结论

**完成。** 最终归档对正版做**逐流字节三方审计（final ↔ 基底 ↔ 正版），全量 233,693 条 stream，非抽样**，**FAIL 0**。
即：没有任何一条“不改动的流被改动了”；非露西亚流全部与正版逐字节相同。

### 5.2 关键数字

| 项 | 值 |
|---|---|
| 三方逐流审计覆盖 | **233,693** 条 stream，13 个音频容器全量（阶段2 与阶段3 用同一全量口径） |
| `ok_clean`（与正版、与基底三方逐字节相同） | **198,004** |
| `ok_stage2_converted_kept` | **2,717**（= 阶段2 转换数，原样保留） |
| `ok_reconverted` | **32,972**（= 阶段3 worklist，与正版不同但**包数/帧数完全相等**） |
| **FAIL** | **0** |
| `conversations_story000.rpf` | **0 改动**（`diff` 输出 0 条；本次实测 `diff_final.txt` 里 `conversations` 命中 0 行） |
| diff 对正版（终版） | **0 added / 0 removed / 13,506 changed**（11 容器头 + 13,495 bank 条目） |
| changed 归因 | A 本次重转 **10,138** / B 阶段2 转换 **1,914** / C 仅容器头 **1,443** / **D 无法归因 0** |
| `vicerpf verify --data`（现役归档） | **442 archives / 160,082 entries decoded: 0 problems, 12 notes**（notes 是 vicerpf 自写容器无游戏签名，靠 loader 的 signature switch，属预期） |
| restofworld 归档 | verify `19 archives / 507 entries: 0 problems`；逐流 9 条 = **4 条不同（本次转换）+ 5 条逐字节相同** |
| 历史误伤的“实测原文”（为什么需要重建） | 已转 15,605 bank / 60,421 条流里 **40,720 条（67.4 %）被替换**；被替换且有有效声纹的 36,588 条中 **6,170 条（16.9 %）原版不是露西亚** → 这正是三档修复清单要清掉的东西 |

### 5.3 证据文件

- `work_stage3/audit_streams.csv`（**权威变更清单**，233,693 行逐流字节比对）、`work_stage3/audit_banks.csv`、`work_stage3/attribution.csv`、`work_stage3/audit_summary.json`
- `work_stage2/audit_streams.csv`、`work_stage2/audit_banks.csv`、`work_stage2/attribution.csv`、`work_stage2/diff_final.txt`
- `work_stage3/diff_final.txt`（尾行 `0 added, 0 removed, 13506 changed`）
- `docs/install-final.md`（安装后 verify、硬链接 inode、备份 md5）
- `docs/lucia-voiceprint.md`（ECAPA **EER 1.75 %**，选定阈值 **cos ≥ 0.30**，FPR 0.90 % / TPR 97.7 %）、`docs/lucia-voiceprint-installed.md`（逐 stream md5 对照 + 双声纹配对，16.9 % 误伤实证）、`docs/lucia-bank-verdict.csv`

### 5.4 复核命令

见 §8 第 6、8–11 条。

---

## 6. 验收 3 — 重放问题（✅ 完成：数据侧已修 + 离线听感证据 + 2026-12-14 19:11 游戏内确认）

### 6.1 结论

**完成（用户 2026-12-14 19:11 游戏内确认，见 §6.2）。** 顺序是「先证伪、再挖真因、再修、再逐条量」，最后由用户耳朵签字：

1. **probe22 证伪「转换制造重复」**：player 的 PCM 完全重复组 **6 → 2**、多余副本 **7 → 2**，scripted.ac 抽样 **57 → 45 / 59 → 46**，全是**下降**；残存组的 md5 与正版同名组逐一对应（原版就有的重复）。→ 静态重复不是成因，重转解决不了。
2. **capture 结构性失明**：7,293 条 story000 读取 **100 %** 落在 `anim/animscenes/cine.rpf` 与 `gesture.rpf`，speech 容器 0 条 → 现有 capture 根本没记录那段对话的语音读取。
3. **挖出真根因**：7 个 scripted 容器里 **2,190 条流**内容不是自己的（**2,187/2,190 是每个 bank 的第 0 条流**），装的是同 bank 往后第 1–4 条流的音频 —— 这能解释「同一句两遍」的全部听觉特征（同音色、同字句、单字幕、短停顿、原版没有）。
4. **loader 无关**：`filehook.rs` / `kernel_hook.rs` 判读结论 **没有双读**；唯一真实缺陷是已指向重建文件的路径会被 kernel 钩子**再重定向一次**（计数翻倍，功能无害）。
5. **修复与量化**（阶段1）：2,190 条按正版同名同下标写回 + 2,614 bank 整 bank 逐流还原。

| 指标（2,190 条） | 修复前 | 修复后 | 正版基线 |
|---|---|---|---|
| slot0 vs **正版自己那句** 相关 | 均值 **0.0608** | **1.0000**（2,190/2,190 全为 1.0000） | 1.0 |
| slot0 vs **同 bank 的 slot1** 相关 | 均值 **0.9419**（“同一句两遍”） | 均值 **0.0535**，max 0.9533 | 均值 **0.0534**，max 0.9533 |
| 与正版基线的偏差 | — | 均值 **+0.0000**，最大 **+0.0559**，\|偏差\|>0.2 的 **0 条** | — |
| 验收原文举例 bank `ac/00dce2fe212af5dd` | slot0 vs slot1 **0.9668** | **−0.2001** | −0.2001（delta 0.0） |
| 逐包证据 | — | 2,190 条修复流**包 md5 全等正版**（`verify_compare.csv`） | — |

补充两点必须一起读：
- 修复后 `slot0 vs slot1` 不是 0，因为**原版里本来就有 16 个 bank 的两条流相似**（这 16 个的正版基线均值 0.8688）—— 修复是把它们**送回原版水平**，不是残留 bug。
- 「转换尾部 +49 ms 静音」**不裁**（`replay-fix.md` §4.4）：不是重放成因，裁它要重新编码全量条目，风险远大于收益。

### 6.1.1 听感证据（独立于进游戏实测）

上面是“对数字”。这一段是“用耳朵”：**不用开游戏**，把 wav 按下面成对打开就能自己听完，三组样本两分钟一轮。**入口：`preview/README.md`**（结构说明 + 每组听什么 + 听出异常怎么回报）；原始数字出处 `preview/replay_ab/metrics.json`、`preview/voice_change/evidence.json`，叙述版 `preview/replay_ab/report.md`。

**目录结构**（`preview/` 共 72 个文件 / 28,944,366 B ≈ 28.9 MB）：

| 目录 | 文件 | 内容 |
|---|---|---|
| `preview/README.md` | 1 | 入口：怎么听、期望听到什么、回报格式（§4） |
| `preview/replay_ab/` | 58（54 wav + `report.md` / `metrics.json` / `bank_selection.csv` / `archive_md5.txt`） | 5 个 bank × 3 版（`OLD` / `NEW` / `GEN`）× 单条 slot + 整 bank `_full_` |
| `preview/voice_change/` | 7（6 wav + `evidence.json`） | 3 条露西亚 × `NEW` / `GEN` |
| `preview/no_collateral/` | 6 wav | 3 条非露西亚（jason ×2 / bert ×1）× `NEW` / `GEN` |

**三组样本的关键数字结论**（全部引用 preview 内 metrics/evidence，未新算）：

1. **重放 A/B（5 个 bank，`replay_ab/`）**：`OLD` = 带 bug 的回滚备份、`NEW` = 已安装、`GEN` = 正版。slot0↔slot1 包络相关 OLD = **0.9978 / 0.9963 / 0.9956 / 0.9948 / 0.9678**（均值 0.9905，就是“同一句播两遍”）→ NEW = **−0.0418 / 0.4960 / −0.3036 / 0.2918 / −0.2037**（均值 0.0477），GEN = **−0.0181 / 0.4683 / −0.3036 / 0.3182 / −0.1994**（均值 0.0531）；**NEW 逐对等于 GEN**。并且 **5/5 bank 的 slot0 在 NEW 里与正版 PCM md5、Opus 包 md5 都相等**（OLD 则否）。验收原文引用的 `ac/00dce2fe212af5dd`：OLD **0.9678** → NEW **−0.2037**（GEN −0.1994）。
   - 口径说明：上表 §6.1 记的是 `verify_replay.csv` 的 **0.9668 → −0.2001**，preview 用同一种包络度量在自己解码的 wav 上复算是 **0.9678 → −0.2037**，差 0.001 量级（解码路径不同）；两处同向、同幅度，结论一致，**不互相取代**。
2. **露西亚变声（3 条，`voice_change/`）**：包络相关 **0.9882 / 0.9844 / 0.9893**（还是同一句词），但 ECAPA 声纹 `cos(NEW, GEN)` = **0.2172 / 0.1903 / 0.2858**（“同一人”阈值 0.30，三条全部低于）→ 换人了；朝 mandy 质心位移 **+0.3578 / +0.3695 / +0.3312**。听觉预期：`NEW_*` 是 Mandy 音色，`GEN_*` 是原版露西亚。
3. **非露西亚不变（3 条，`no_collateral/`）**：PCM md5 **3/3 与正版相同**、频谱余弦 **1.0000** —— 听感上应完全听不出差别（数据上本来一个字节都没动）。

### 6.2 收尾状态：已完成（用户 2026-12-14 19:11 游戏内确认）

**用户确认（原话，2026-12-14 19:11 系统时间）**：刚结束约 32 分钟的银行开户任务实测后，用户说：

> 「完成测试，无双播，音色正常」

这句确认对应**三处听点的整体通过**：① 重放只播一遍（双播不回归）② 露西亚变声为 Mandy ③ 非露西亚不变（音色正常）。**按「整体通过」记账，不拆成用户没说过的逐项细节。**

**对应的游戏内窗口（监控证据，18:37:21.508 → 19:09:01.319）**：`mods\mandy-voice.log` 行 20,362 → 22,722，**约 32 分钟**、42 轮轮询，记录在 `docs/mission-monitor-2026-12-14.log`、`docs/mission-monitor-summary.md`（快照 1–4）、`docs/mission-monitor-final.md`：

| 项 | 值 |
|---|---|
| 窗口 | **18:37:21.508 – 19:09:01.319**（约 32 分钟，42 轮轮询） |
| 进程 | `vodka.exe` pid 9652；结束后两轮轮询无新增、进程消失 → 以进程退出为结束信号（无新 boot、无 EXIT 行落日志） |
| error / crash / panic / failed / zlib / dstorage | **各 0 条**（窗口内新增 2,360 行日志） |
| redirect 保持 | `6 redirected`，三个重建文件全程在表（audio / story000 / story000_restofworld） |
| story000 文件级 read | **452 段 / 27,766,784 B（26.48 MiB）**，unknown 0；全部归因 `story000.rpf/anim/animscenes/gesture/gesture.rpf`（19:02:57–19:08:04） |
| speech 容器 read | **0**（9 个 speech 容器无一命中 —— 走 `CreateFile2` 无 IAT 槽，`note_read()` 直接 return，**语音本身不可见**） |

**这条日志能证明什么、不能证明什么**：它能证明「同一窗口内不崩、零错误、正常退出、读的确实是重建归档」；它**看不到语音**，所以「只播一遍 / 变声 / 不变声」的结论**不是从日志推的**，而是：数据侧逐条量化（§6.1：slot0 vs 正版 1.0000、slot0 vs slot1 0.9419 → 0.0535）+ 离线 A/B（§6.1.1：NEW 与 GEN 逐对相等、5/5 逐字节相同）+ **用户 19:11 的游戏内耳朵确认**。

**当轮要听的三处（用户已整体确认，保留作后续回归检查项）**（`docs/install-final.md` §“进游戏要听的三处”）：

1. **第一章银行开户任务结束后那段对话** → 只播一遍（阶段1 修的双播未回归），露西亚是 Mandy 音色。
2. **过场动画里露西亚的声音** → 已变声（mandy6），与主线对白音色统一。
3. **任意非露西亚角色的声音** → 未变（原声）；露西亚本人（主线 + 过场 + player 语音容器）全部是 mandy6。

**若以后又听到异常（回归场景）**：说明**“台词 → stream”的映射仍没定位到精确那一段**（line→stream 未解：`docs/speaker-map.md` 明确只知道 bank、不知道哪句话对应哪条流），不是“修了但没用”。这时**按 `preview/README.md` §4 的格式回报**（文件 / 症状 / 大概位置三个字段），并可回放本次窗口 19:02:57–19:08:04 的读段做对照。

**结论**：能自动化的部分（根因定位、2,190 条修复、逐条量化、离线 A/B 样本）全部做完且有据可查；最后一环的用户耳朵签字也已拿到 —— **验收 3 闭环**。

### 6.2.1 运行时证据（#25 冒烟：2026-12-14 15:15:50 → 15:21:45，存活 5 分 55 秒；历史记录）

上面两段是“盘上的数据”和“离线 wav”。这一段是**第一次真的把这套装进运行中的游戏跑起来**的结论，全部引自 `docs/runtime-smoke-2026-12-14.md`（证据文件在 `docs/runtime-smoke-evidence/`）。**分两栏，别混着读**——“启动没崩、补丁生效、redirect 在真实 I/O 上命中过”是实测；**这一轮**“今天这份归档被打开、进存档之后的听感”确实没有。

> **这一节的时间范围只到 15:21:45，是本台账的早期一轮，已被后续两轮补上**：① 16:08:41–16:23:05 用户解锁后真进存档，story000 从 `mods\rpf` 读 **3,315 段 / 320.52 MiB**、零错误（`docs/runtime-smoke-2026-12-14.md` §B.12）；② 18:37:21–19:09:01 用户实打银行开户任务，32 分钟零错误、story000 **452 段 / 26.48 MiB**，19:11 确认「无双播，音色正常」（§6.2）。下表“未证明”栏里**进存档 / 听感三处**两条因此已闭合；**卡锁屏的具体原因、`log_reads` 生效粒度、`voice map: 0 entries` 这三条仍然只是记录，没有新证据。**

| 已证明（运行时实测，有日志/截图） | 15:15 这一轮未证明的（其中「进存档」「听感三处」两条已由后续两轮闭合，见上方说明；其余仍未验） |
|---|---|
| **不崩**：`vodka.exe`（pid 32584）活满 **355 秒**，`PostMessage(WM_CLOSE)` 正常收尾 `EXIT=0`；`vodka-win64\*.dmp` 无新增，WER 在 15:15–15:25 窗口内 **0 条**，无 assertion | **今天这份 story000 归档是否被游戏打开过**：15:15 这一轮 `redirect` 命中 **0 次**（`story000` 只在表里登记）。12-13 23:50 那轮真命中过同一条路径，但读的是当晚的归档，**不能顶替今天这份**（后续 16:08 / 18:37 两轮已真读到，见上方说明） |
| **三处补丁 applied 且贴后没崩**：`signature_patch`（`game+0x8ec200`）1 处 + `rpf_assert_patch` 2 处（`game+0x29defb1` block lookup / `game+0x1ce6e13` boot check）；15:15:52.53 被 vodka 重写代码段后**重贴一次**，之后又跑了 5 分 52 秒到正常退出，未崩 | **进存档后的听感三处**（§6.2 那三条）：只播一遍 / 过场变声自然 / 非露西亚不变 —— 15:15 那一轮一步没进世界，一条也没听到（已由 19:11 用户确认闭合，见 §6.2） |
| **hook 真装上**：kernel32 `CreateFileW` detour + 五个 file hook slot（`CreateFileW` / `ReadFile` / `SetFilePointerEx` / `GetFileSizeEx` / `CloseHandle`）全部替换成我们的；`CreateFile2` 无 IAT slot（已知限制） | **进世界后的稳定性**：长时间游玩、切场景、剧情音频走 dstorage 流式读取时的表现（本轮根本没走到） |
| **redirect 在真实游戏 I/O 上真命中**：`open` 计数 **189,893**、`redirected` **2**，两次都是 `G:\audio.rpf → mods\rpf\audio.rpf`，并从那里连读 **559** 段（`0x0 → 0x444000`） | **卡在 boot 画面的具体原因（已定位到但没能绕过）**：机器当时停在 Windows 锁屏 —— `GetForegroundWindow()` 返回锁屏的 `Windows.UI.Core.CoreWindow`，`SetForegroundWindow(vodka)` 返回 `False`（加 `AttachThreadInput` + `HWND_TOPMOST` 也抢不到前台）；`PostMessage(VK_F)` 无效（vodka/SDL 走原始输入，不消费投递消息），`SendInput` 会落到锁屏 UI 上。解锁属于用户的安全边界，本轮没有去动 |
| **归档退出后没被改**：现役 `story000.rpf` 启动前 md5 `8b611ea13390a5e219b052d05a7641a0`，退出后复算**相同**，mtime 仍 `14:44:26`、大小 20,393,800,384 B；`mandy-voice.ini` md5 `b9cacf78…abde` 前后一致 | **`voice map: 0 entries`**：`voice-map.txt` 只有注释、是设计留的空表，不影响 redirect —— 如实记录，不算已验证的变声映射 |
| **零 error 类**：本轮新增 1,058 行日志里没有 error / exception / zlib / dstorage 任何一条；窗口自报 `60 fps 16.7 ms/frame`，管线编完 25,316 条、0 丢帧 | **`log_reads = 200` 却记了 559 行 read**：cap 的生效粒度可能是 per-open 而非 per-file —— 只记录，不下结论 |

**补齐操作（当时写的，已执行完毕，留作复现参考）**：

```bat
:: 1) 起游戏（和 #25 用的完全同一条命令）
cd /d E:\GAME\GTA6\vodka-win64
.\vodka.exe run "E:\GAME\GTA6\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe" --execute --console series-x
```

```bat
:: 2) 另开一个窗口盯日志
powershell -NoProfile -Command "Get-Content E:\GAME\GTA6\vodka-win64\mods\mandy-voice.log -Wait -Tail 30"
```

3. boot 画面出来后按 **F / 回车** → 主菜单 → **载存档进世界**（进世界就行，不用做任务）。
4. **判据（两条同时出现才算补上）**：

```text
redirect G:\pack\story000\story000.rpf -> E:\GAME\GTA6\vodka-win64\mods\rpf\pack\story000\story000.rpf
kernel32 hook: <N> opens seen, 3 redirected to rebuilt RPF
```

即 `redirected` 计数**从 2 变 3**（紧接着应该是一串 `read ...\mods\rpf\pack\story000\story000.rpf 0x…`）。到了这一步，“今天这份归档被打开过”才算证明；听感三处再靠耳朵。

> 顺带一条现成的旁证：把 19.8 GB 回滚备份挪出 `mods\rpf` 之后（见下），下次启动日志开头应该从 `redirect: 4 rebuilt files` 变成 **`redirect: 3 rebuilt files`**，列出 `audio.rpf` / `story000.rpf` / `story000_restofworld.rpf` 三条。loader 只递归扫 `mods\rpf`（`source/loader/src/filehook.rs` 的 `find_mods(redirect_dir())`，`redirect_dir = dll_dir()/rpf`），所以挪到 `mods\` 根就自然掉出表 —— 这一条是源码层面确定的，**表真的变 3 条仍要下次启动实测**。

**回滚命令**（先退出游戏，loader 会锁归档；用 `cp` 原地覆盖，不要 `mv`/删除，否则断硬链接）。备份已于 2026-12-14 从 `mods/rpf/pack/story000/` 移到 `mods/` 根（md5 移动前后一致，详见 `docs/install-final.md` §“备份（回滚点）”）：

```bash
cp --reflink=never \
  "E:/GAME/GTA6/vodka-win64/mods/story000.rpf.bak-stage3" \
  "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf"
# 回滚后应为 md5 b4839d466785e444e64a6f73d8ddb6d6，19,838,419,536 B，
# 运行实例与游戏目录两路径仍是同一 inode / 同 md5。

# 如需同时还原 loader 配置（capture / log_reads）：
cp --reflink=never \
  "E:/GAME/GTA6/vodka-win64/mods/mandy-voice.ini.bak-stage3" \
  "E:/GAME/GTA6/vodka-win64/mods/mandy-voice.ini"

# 如需取消 restofworld 重定向（可选；游戏目录原文件从未被改）：
rm "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000_restofworld/story000_restofworld.rpf"
```

### 6.3 证据文件

- `docs/probe22-results.md`（假设1 证伪、对比表、重复组交集）
- `docs/replay-fix.md`（§0 结论速览、§1 capture 为什么瞎、§2.6 2,190 条错位流、§3 loader 判读、§4.4 尾静音不裁）
- `docs/rebuild-stage1.md`（§3 修复前后逐条对比、§4 校验、§4.4 安装）
- `docs/double-play-diagnosis.md`、`docs/double-play-fix.md`（早期诊断记录）
- 数据：`work_stage1/verify_replay.csv`、`work_stage1/verify_replay_base.csv`、`work_stage1/verify_compare.csv`、`work_replay/rollback_streams.tsv`（2,190 条清单）、`probe2/probe22-partial.json`
- **听感证据（独立于进游戏实测）**：`preview/README.md`（入口：三组样本各听什么 + §4 回报格式）、`preview/replay_ab/report.md`（逐 bank 三版并排）、`preview/replay_ab/metrics.json`（全部原始数字）、`preview/replay_ab/bank_selection.csv`（选样口径）、`preview/replay_ab/archive_md5.txt`（三归档 md5）、`preview/voice_change/evidence.json`（ECAPA 逐样本）、`preview/no_collateral/`（非露西亚 3 条逐字节相同）
- **运行时证据（§6.2.1，2026-12-14 15:15:50–15:21:45）**：`docs/runtime-smoke-2026-12-14.md`（叙事 + 判定速查 + 阻塞点）、`docs/runtime-smoke-evidence/vodka-stdout-2026-12-14.log`（`vodka.exe run` 完整输出，含 `EXIT=0`）、`docs/runtime-smoke-evidence/game-window-152140-account-picker.png`（boot 画面 + `ACCOUNT PICKER [F]`）、`docs/runtime-smoke-evidence/md5-before.txt` / `md5-after.txt` / `ini-md5-before.txt`
- **用户确认对应的游戏内窗口（§6.2，2026-12-14 18:37:21–19:09:01）**：`docs/mission-monitor-final.md`（窗口、452 段 / 26.48 MiB、零错误、speech 不可见的局限）、`docs/mission-monitor-summary.md`（快照 1–4）、`docs/mission-monitor-2026-12-14.log`（42 轮逐轮增量，带采集时间戳与行号区间）；用户原话「完成测试，无双播，音色正常」记于 §6.2
- 安装记录：`docs/install-final.md`、`modstaging/INSTALL.md`

---

## 7. 已知局限（不粉饰，逐条记账）

1. **timbre 0.9442 只是“擦线追平 0.946”，不是稳定超越。** 4 次重复跨在 0.946 两侧（0.9420 / 0.9437 / 0.9451 / 0.9459），差值在噪声（sd 0.0015）内。对外只能说“**追平 0.946、明显超过 0.9502**”。
2. **拿到这个 timbre 有代价**：index-rate 0.85 让 envelope 从 0.873 掉到 **0.846**。若下游对时序/气口更敏感，换 i0.3（同一 checkpoint，timbre 0.9482 / env 0.870）。
3. **`protect 0.7` 这一档物理上不存在**：本机 Applio 的 `--protect` 校验上限是 0.5，交接单写的 0.7 无法执行；已按 0.3 / 0.5 两档跑完，属记账不算漏做。
4. **vofx 170 + streams 91 = 261 条按证据未转，留待你拍板。** 两条证据相反：项目既有 bank 级指纹判它们 `other`（`lucia_ratio 0.000`），但单条 GE2E margin 显示 vofx 27 条、streams 31 条偏露西亚侧。既然按既有判定不转，那 261 条在终版审计里就是 `ok_clean`（与正版逐字节相同、一条未动）。要追加一轮约 3 分钟（可复用 `scripts/stage2_extra.py`）。证据：`work_stage2/extra/vofx_voiceprint.json`、`work_stage2/extra/streams_voiceprint.json`。
5. **`vicerpf diff` 有漏列 bank，这是工具口径问题，不是成品问题。** 阶段2 漏列 **181** 个、阶段3 漏列 **965** 个确实有流不同的 bank（同时把 1,443 个只有容器头差异的 bank 算成 changed）。**权威变更清单是逐流审计 `work_stage3/audit_streams.csv`（逐流字节比对）**，`diff` 只用来出 added/removed 与条目级归因。漏列 bank 的流是从成品归档里提取后逐条与正版比对的，0 例外。
6. **`vicerpf mod pack` 重建 bank 会差约 2 字节尾部元数据**（`rebuild-stage1.md` §4.3 B/C 类）：音频逐流 md5 相同，只是 chunk 表/padding 偏移；历史 mod 的 cutscenes 317 条同样如此，无功能影响。
7. **scripted.ac 的 probe22 只跑了 20,000 / 63,914 抽样**（player 为全量）。方向与全量一致（extra_copies 下降），全量补跑只是把绝对数变大。
8. **近似重复（不完全相同）的证据强度是中**：转换后候选对的 16 频带音色相似度 0.670→0.770、≥0.95 的对数 236→450。不是零，但真正的“两遍”成因已被 2,190 条错位流解释并修掉。
9. **空间**：E: 收尾约 **19 GB** 可用（98 % 已用）。大头是成品 20.4 GB + 回滚备份 19.8 GB（`E:/GAME/GTA6/vodka-win64/mods/story000.rpf.bak-stage3`）+ `work_stage2/story000_stage2.rpf` 20.0 GB（基底/回滚参照，确认不需要可删）。
10. **`work_stage3/processed.jsonl` 现为 32,671 行**，比 `rebuild-stage3.md` 记的「32,667 行」多 4 行 —— 那是中途一次进程被杀后单独补齐的 4 条（文档已交代）。不影响结论：正确性判据是 `work_stage3/audit_streams.csv` 的 233,693 条逐流比对，和 `work_stage3/tree/` 里实测的 **32,972** 个 opus 文件（`tree_missing = 0`），两者本次都当场复核过。
11. **本文档没有 git 提交**：工作目录 `E:/GAME/GTA6/mandy-totalReplace` 不是 git 仓库（`git rev-parse` → not a repository）。所有产物以磁盘文件为准。

---

## 8. 复核命令清单（共 19 条，每项一条，可直接复制）

约定：在 `E:/GAME/GTA6/mandy-totalReplace` 下执行，Git Bash。
`PY="C:/Users/Johnn/.conda/envs/mandy-rvc/python.exe"`
第 1、5、6、9、10、11、12、13、14、15、16、17、18、19 条为**只读、秒级、已在本次写作时实跑通过**；
第 2、3、4 条要跑推理/声纹（分钟级、需 GPU），第 7、8 条要把 20 GB 归档全量解码（数分钟），都只读但耗时。

**第 1 条 — 交付模型 md5（1a）**
```bash
md5sum voice/models/mandy6/mandy6_final.pth voice/models/mandy6/mandy6.index
# 期望：e02a7550cf1645a3ba8f937fec625228 / 111d71a5a1342483c6ed773a9bfb6fad
```

**第 2 条 — 语料规模（1a：644 切片 / 30.12 min / 40 kHz / 0 削波）**
```bash
$PY -I scripts/verify_mandy6_corpus.py --dir voice/datasets/mandy5b/raw
# 期望：644 文件、30.12 min、40000 Hz 全一致、无削波，且不报与 #15 申报的 mismatch
```

**第 3 条 — 模型身份 / timbre 仪器标定（1a 与 1b 共用：路径能把 mandy6 和 mandy5 分开）**
```bash
$PY -I scripts/stage3_anchor.py
# 期望：mandy6_final timbre≈0.9426 / margin≈0.0960；mandy5_final timbre≈0.9490 / margin≈0.0825（分离≈−0.0064）
```

**第 4 条 — 语料纯度（1a 根因：30.6 % 切片 margin<0）**
```bash
$PY -I work/mandy6/purity_check.py
# 期望：mandy6 644 切片 margin 均值 0.0417 / <0 占 30.6 %；mandy5 135 切片均值 0.0867 / <0 占 8.2 %
```

**第 5 条 — 现役归档 md5 与大小（安装后的成品，1b/2）**
```bash
md5sum "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf"; stat -c '%s %h %i' "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf"
# 期望：8b611ea13390a5e219b052d05a7641a0 / 20393800384 / link count 2（与游戏目录同一 inode）
```

**第 6 条 — restofworld 归档 md5（1b 补处理）**
```bash
md5sum "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000_restofworld/story000_restofworld.rpf"
# 期望：ea00d92d8057f9dad29070ecf4a4a5f6（198,375,120 B）
```

**第 7 条 — 归档完整性 verify（2：0 problems）**
```bash
tools/vicerpf/vicerpf.exe verify --data --exe "E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/game_scarlett_master.exe" "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf"
# 期望：442 archives / 160082 entries decoded: 0 problems, 12 notes
```

**第 8 条 — 与正版的 added/removed（2）**
```bash
tools/vicerpf/vicerpf.exe diff --exe "E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/game_scarlett_master.exe" "E:/GAME/story000.rpf" "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf" | tail -3
# 期望：0 added, 0 removed, 13506 changed；且输出里没有 conversations_story000.rpf 的条目
```

**第 9 条 — 三方逐流审计 verdict 分布（2 的决定性证据：FAIL 0）**
```bash
awk -F, 'NR>1{c[$6]++} END{for(k in c) printf "%s %d\n", k, c[k]}' work_stage3/audit_streams.csv
# 期望：ok_clean 198004 / ok_reconverted 32972 / ok_stage2_converted_kept 2717（合计 233693，无 FAIL 行）
```

**第 10 条 — conversations 零改动（2）**
```bash
grep -c conversations work_stage3/diff_final.txt
# 期望：0
```

**第 11 条 — changed 归因无遗漏（2：无法归因 0）**
```bash
awk -F, 'NR>1{c[$3]++} END{for(k in c) printf "%s %d\n", k, c[k]}' work_stage3/attribution.csv
# 期望三类（合计 13495）：A_reconverted_stage3 10138 / B_stage2_conversion 1914 / C_header_only 1443，无 D 行
```

**第 12 条 — 2,190 条错位流的修复量化（3：修复后 1.0000 / 0.0535）**
```bash
awk -F, 'NR>1{g=$7;s=$8; if(g!=""){sg+=g;n++} if(s!=""){ss+=s;m++}} END{printf "vs_genuine mean=%.4f n=%d\nvs_slot1 mean=%.4f n=%d\n", sg/n, n, ss/m, m}' work_stage1/verify_replay.csv
# 期望：vs_genuine mean=1.0000 n=2190；vs_slot1 mean=0.0535 n=2190
```

**第 13 条 — 正版基线对照（3：0.0534 / 偏差 0）**
```bash
awk -F, 'NR>1{g=$10;d=$11; if(g!=""){sg+=g;n++} if(d!=""){ad+=(d<0?-d:d);m++}} END{printf "genuine mean=%.4f n=%d |delta| mean=%.4f n=%d\n", sg/n, n, ad/m, m}' work_stage1/verify_replay_base.csv
# 期望：genuine mean=0.0534 n=2190；|delta| mean=0.0000 n=2190
```

**第 14 条 — 验收原文举例 bank（3：0.9668 → −0.2001）**
```bash
grep 00dce2fe212af5dd work_stage1/verify_replay.csv work_stage1/verify_replay_base.csv
# 期望：verify_replay 第 7 列 1.0、第 8 列 -0.2001；base 文件 genuine_slot0_vs_slot1 = -0.2001，delta = 0.0
```

**第 15 条 — 修复清单与判定清单的规模（1b）**
```bash
for f in docs/replace-plan.csv docs/lucia-bank-verdict.csv docs/installed-mandy-ratio.csv; do echo "$f: $(($(awk 'END{print NR}' "$f")-1)) 行"; done
# 期望：replace-plan.csv: 38633 行 / lucia-bank-verdict.csv: 63874 行 / installed-mandy-ratio.csv: 15230 行（均已减去表头）
```

**第 16 条 — 阶段3 转换树条数（1b）**
```bash
find work_stage3/tree -name "*.opus" | wc -l
# 期望：32972
```

**第 17 条 — 阶段2 审计汇总（1b/2 中间态）**
```bash
cat work_stage2/audit_summary.json work_stage3/audit_summary.json
# 期望 stage2：ok_untouched_clean 194857 / ok_untouched_legacy_diff 32972 / ok_restored_bytes 3147 / ok_converted 2717
# 期望 stage3：ok_clean 198004 / ok_stage2_converted_kept 2717 / ok_reconverted 32972
```

**第 18 条 — loader 配置现状（安装后被改小的两项）**
```bash
grep -E "^(capture|log_reads|redirect|story_redirect) *=" "E:/GAME/GTA6/vodka-win64/mods/mandy-voice.ini"
# 期望：capture = 0 / log_reads = 200 / redirect = on / story_redirect = on
```

**第 19 条 — 听感证据（3：`preview/` 的文件数与体积）**
```bash
find preview -type f | wc -l; du -sb preview
for d in replay_ab voice_change no_collateral; do printf "%-14s %2d files  %s\n" "$d" "$(find preview/$d -type f | wc -l)" "$(du -sh preview/$d | cut -f1)"; done
# 期望：72 个文件 / 28944366 B（≈28.9 MB）；
#   replay_ab 58（54 wav + report.md + metrics.json + bank_selection.csv + archive_md5.txt）26M
#   voice_change 7（6 wav + evidence.json）1.4M
#   no_collateral 6 wav 1.4M
# 想直接听：打开 preview/README.md，成对播 *_OLD vs *_NEW（重放）、NEW_lucia_* vs GEN_lucia_*（变声）、NEW_other_* vs GEN_other_*（不变）
```

---

## 9. 证据索引（谁证明什么）

| 结论 | 一号证据 | 二号证据 |
|---|---|---|
| 模型训完且达标 | `docs/mandy6-eval.md` §6 三方对照 | 模型 md5（§8 第 1 条）+ `stage3_anchor.py` 标定 |
| 语料够且干净 | `docs/mandy6-training-log.md` 语料核验 | `docs/mandy-bank-hunt.md` §5–7 |
| 全量转换 | `work_stage3/audit_streams.csv`（35,689 条不同） | `work_stage3/worklist.csv` + `tree/` 32,972 |
| 无误伤 | 三方逐流 233,693 / FAIL 0 | `diff` 0 added / 0 removed + conversations 0 |
| 重放根因 | `docs/replay-fix.md` §2.6（2,190 条错位流） | `docs/probe22-results.md`（证伪假设1） |
| 重放已修 | `work_stage1/verify_replay.csv`（1.0000 / 0.0535） | `verify_replay_base.csv`（基线 0.0534） |
| 已安装 | `docs/install-final.md` + 现役 md5 实测 | `stat` inode 562949953701013 link 2 |
| 听感证据（独立于进游戏） | `preview/README.md` + `preview/replay_ab/metrics.json` | `preview/replay_ab/report.md`、`preview/voice_change/evidence.json`、`preview/no_collateral/` |
| 用户游戏内确认（2026-12-14 19:11） | §6.2 用户原话「完成测试，无双播，音色正常」 | `docs/mission-monitor-final.md`（18:37:21–19:09:01 窗口，零错误） |
