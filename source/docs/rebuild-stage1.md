# 阶段 1：安全重建（RESTORE 2,614 bank + 2,190 条错位流）—— 执行与验收

**日期**：2026-12-14（UTC+8）
**线程**：#16「执行安全重建(RESTORE+2190错位流修复)并验证」，lead `alma:mxm4ycomppo30n6647l`
**状态**：**完成**（staging 已建、验收证据齐、未安装到运行实例）
**输入（只读）**：`docs/replace-plan.csv`（38,633 行）、`work_replay/rollback_streams.tsv`（2,190 条）、
`docs/installed-mandy-ratio.csv`、`docs/lucia-voiceprint-installed.md`、`docs/replay-fix.md`、`docs/pipeline-rebuild.md`
**正版源**：`probe2/gen_scr_conv/<x>/`（scripted 七区）、`fix-stem/xs_ogg/story000.script.rpf/`（script 容器）
**打包基底**：`E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/pack/story000/story000.rpf`（18,919.4 MiB，与现役
`vodka-win64/mods/rpf/pack/story000/story000.rpf` 是同一个 inode 的硬链接 → 基底 = 现在跑的那份**已装**归档）

---

## 0. 口径与实测确认的两条关键事实

### 0.1 工作量（`scripts/stage1_plan.py` → `work_stage1/{worklist,restore_banks,rollback_resolved}.csv`）

| 项 | 数 |
|---|---|
| RESTORE bank | **2,614**（全部解析到正版源，0 缺失） |
| — `bank_bulk_replaced_but_no_lucia` | 1,743（`n_md5_changed > 0` 全部成立 → 必须逐流还原） |
| — `no_valid_audio_default_restore`（保守默认） | 871（抽检见 §1） |
| 错位流 | **2,190**（下标 `000` 2,187 条、`003` 1 条、`004` 2 条） |
| — 落在 RESTORE bank 内（整 bank 还原已覆盖） | 678 |
| — 需要单独补的 stream 修复 | **1,512** |
| 实际写进模组树的文件 | **11,238** 个 stream / **4,126** 个 bank / **166.8 MB** |
| 单流 bank（vicerpf 展平为 `<container>/<bank>.opus`） | 585 |

每容器被改的 bank：ac 2,019 / gi 661 / su 609 / pr 295 / mo 284 / df 118 / vx 34 / script 106。

### 0.2 `vicerpf mod pack` 是**逐文件合并**，不是整 bank 重建（先实测再用）

测试 bank `scripted.ac/00dce2fe212af5dd`（4 条流），树里**只放** `000_04418681.opus`（正版）：

- `mod check` → 0 errors；`mod pack` → 48.5 s / 19,838,443,872 B；
- 从产物再取出该 bank：**4 条流全在**；`000` 的 Opus 包 md5 = 正版 `000`（`8b8c9bc288c049a4`）；
  未覆盖的 `001` 包 md5 = 安装版 `001`（`967dcd4a0bb746d0` ≠ 正版，即 Mandy 保留）。

⇒ 这是**逐 stream 还原**（#12 已证伪的「整 bank 覆盖」在这条路径上不发生）：树里没有的流由
`mod pack` 从基底归档原样带过；树里有的流按文件替换。

---

## 1. 871 条「无有效声纹证据」的保守默认条目：抽检结论

**结论：871 条全部「该恢复」，但其中 498 条恢复是幂等 no-op（本来就没被改过）。抽检未发现不该恢复的条目。**

| 分组 | 条数 | 证据 | 处置 |
|---|---|---|---|
| `installed-mandy-ratio.csv` 里 `n_md5_changed = 0` | 498 | 逐 stream md5：安装版 = 正版逐字节相同，从没被换过 | 保留（写回正版 = 幂等），**不计入修复量** |
| 不在该 CSV（单流 bank 被展平后没进矩阵） | 373 | 逐 stream **Opus 包 md5** 现测（`scripts/stage1_audit.py unknown`，373/373 取到证据）：**369 changed**、4 条是 script.rpf 变体 C（见 §1.2，容器级已验） | 全部保留 RESTORE |
| 其余（`bank_bulk_replaced_but_no_lucia`） | 1,743 | `n_md5_changed > 0` 全部成立 | RESTORE |

### 1.1 20 条声学抽检（`work_stage1/audit_acoustic.csv`，26 条流 / 10 个 bank）

分层随机 20 个 bank（`random.seed(20261214)`；ac 10 / gi 5 / su 2 / pr 1 / mo 1 / df 1；vx 组 4 条全是单流 bank、
抽样落 0；script.rpf 是 0xFF21 变体 C，单独按容器验）。48 kHz mono 同一解码路径下对比安装版与正版同名流：

| 流 | n | PCM md5 相同 | 相关 | 时长 装/正 | 时长差 | 谱质心 装/正 | 语音带 装/正 |
|---|---|---|---|---|---|---|---|
| **`000`（被换掉的槽）** | 10 | **0/10** | **0.008**（−0.094…0.135） | 568.0 / 459.0 ms | **+109 ms** | 2,506 / 2,532 Hz | 0.651 / 0.625 |
| 同 bank 兄弟流 | 16 | 6/16 | 0.378（10 条 md5 不同） | — | — | — | — |

读法：`000` 槽没有一条与正版相同、相关≈0（内容根本不是同一句），且安装版更长（换声 + 转换流水线统一补尾静音），
说明这些 bank 确实被写进了别人的音频；而且不少 bank **不止一条流**不同（16 条兄弟流里 10 条 md5 不同）→
所以处置是**整 bank 逐流还原**，不是只修 `000`。

### 1.2 script.rpf 4 条变体 C

0xFF21 per-line 变体，`awc_tool.py` 只读头不读 chunk 表（本轮顺手修了单流 bank 的解析，见 §6），
这 4 条不走进位解析，改用「新归档 vs `fix-stem/xs_ogg` 正版同 bank 同流 Opus 包 md5」核对：
script 容器 106 个 RESTORE bank / **3,530 条流全部包 md5 与正版相同**（§4.2），即这 4 条同样被正确还原。

---

## 2. RESTORE 执行结果

- 方式：逐 stream 写回正版同 hash 的文件（`scripts/stage1_build.py` → `modstaging/tree`），
  **不是**整 bank 覆盖；单流 bank 按 vicerpf 的展平命名写成 `<container>/<bank>.opus`。
- 覆盖：**2,614 / 2,614** bank，**9,726** 条 stream（= 树里 bank_full 部分；其余 1,512 是错位流单点修复）。
- 内容核对（§4.2）：2,614 个 bank 的**每一条流**的 Ogg 文件 md5 都与正版**完全一致**（2,614/2,614 bank 全等），
  0 条不一致、0 条缺失。

---

## 3. 2,190 条错位流：修复与前后对比

修复方式：把这 2,190 条 stream 换成正版**同名同下标**的流（其中 678 条所在 bank 已被 §2 整 bank 还原覆盖，
1,512 条单独写）。修复后逐条用 32-bin 包络相关（与 `work_replay/content_check.py` 同一度量）复核：

| 指标（2,190 条） | 修复前 | 修复后 | 正版基线（同 bank 自己的 slot0 vs slot1） |
|---|---|---|---|
| slot0 vs **正版自己那句** 相关 | 均值 **0.0608**（min −0.6655） | **1.0000**（min 1.0000，全部 2,190 条） | 1.0（定义） |
| slot0 vs **同 bank 的 slot1** 相关 | 均值 **0.9419**（max 0.9990，"同一句两遍"） | 均值 **0.0535**，p95 0.5039，max 0.9533 | 均值 **0.0534**，p95 0.5039，max 0.9533 |
| 与正版基线的偏差 | — | **均值 +0.0000，最大 +0.0559，\|偏差\|>0.2 的条数 0** | — |

验收原文举例的那个 bank `ac/00dce2fe212af5dd`（`docs/replay-fix.md` §2.6 的例子）：

| 量 | 修复前 | 修复后 | 说明 |
|---|---|---|---|
| slot0 vs 正版自己那句 | −0.2574 | **1.0000** | 内容回来了 |
| slot0 vs 同 bank slot1 | **0.9668**（"同一句两遍"） | **−0.2001** | 正好是正版水平（原文记的"原版 −0.200 量级"） |

说明：
- `slot0 vs slot1` 不是 0，是因为**原版里也有 16 个 bank 的两条流本来就相似**（这 16 个 bank 的正版基线均值 0.8688）——
  修复后它们的相关度回到原版水平，不是残留 bug。
- 逐包证据：2,190 条修复流全部与正版**Opus 包 md5 相同**（`work_stage1/verify_compare.csv`），
  即 PCM 必然相同（不是"听着像"，是字节相同）。
- 按验收原文再直接量一遍 **PCM md5**：随机抽 20 个被修 bank，两侧都用同一条 AWC→Ogg→PCM 解码路径
  （避免封装器差异），`slot0(新)` vs `slot0(正版)` **20/20 md5 相同，0 不同**。
- 错位幅度分布：shift 1 → 1,702、2 → 326、3 → 86、4 → 31，其余 45 条是 5…13 和负值（−1/−2/−9）；
  这 45 条同样已修且包 md5 全等（不是"只处理了常见档位"）。

---

## 4. 重打包与校验

### 4.1 打包

```
mod check  : 11,238 files: 0 errors, 0 warnings            (30 s)
mod pack   : 4,126 files -> modstaging/rpf/pack/story000/story000.rpf   (59.7 s)
             19,934,887,648 B (19.93 GB / 18.56 GiB)
```

只重建了 `story000.rpf`：树里没有 `audio.rpf` 的任何文件（`modstaging/rpf` 下只有
`pack/story000/story000.rpf` 一个文件）。**`audio.rpf` 本轮零写入**，因此
**`conversations_story000.rpf` 零改动**（它在 `audio.rpf` 里），diff 也确认 0 条 conversations 变化。

### 4.2 校验

| 检查 | 结果 |
|---|---|
| `vicerpf verify --data` | **442 archives / 160,082 entries decoded: 0 problems, 11 notes**（8.3 s；11 条 note 全是「签名不匹配：TOC 明文，mod loader 签名开关加载」，vicerpf 写出的归档的常态） |
| `vicerpf diff`（正版 → 新归档） | **0 added / 0 removed / 13,231 changed**（修复前基线是 15,615 changed） |
| 逐 stream：RESTORE bank | 2,614 bank / **9,726 条流**，包 md5 = 正版 **9,726/9,726**，bad 0，missing 0；2,614 个 bank 的**全部**流 Ogg 文件 md5 也全等 |
| 逐 stream：错位流 | 1,512 条目标流包 md5 = 正版 **1,512/1,512**，bad 0 |
| 逐 stream：**未触碰的流是否被保留** | 2,600 条（ac/gi/su/pr/mo/df/vx/script 全部覆盖）与**安装版**逐包相同 **2,600/2,600**，bad 0 |
| 总账 | restored_ok **11,238** / restored_bad **0** / missing **0**；untouched_ok **2,600** / bad **0** |
| script 容器 | 4,681 条流全部导出，106 个 RESTORE bank 的 3,530 条流包 md5 = `xs_ogg` 正版 |
| 帧漂移 | 0（包 md5 相同 ⇒ 包数/granule 相同；逐流 Ogg 文件 md5 相同） |

（明细：`work_stage1/verify_compare.csv`、`verify_replay.csv`、`verify_replay_base.csv`、`diff_vs_genuine.jsonl`。）

### 4.3 changed 归因表（13,231 条，逐条见 `work_stage1/diff_attribution.csv`）

| # | 类别 | 条目数 | 归因 | 是否预期 |
|---|---|---|---|---|
| A | 容器头（10 个 sfx 子归档） | 10 | vicerpf 重建容器 TOC | ✅ 预期（历史基线同样有） |
| B | **RESTORE bank：AWC 头字节差** | **1,125** | **音频逐流相同**（2,614 bank 全部流 md5 相等）；差在 chunk 表/seek/peak 尾部：数据块 `0x36/0x55` 的 offset+length **完全一致**，只是 vicerpf 重建时少 2 字节 padding，`0x5c/0xa3/0xb2` 起点前移 2 字节；整 bank 大小差 −18…+32 B（均值 −3.5） | ✅ 预期（容器级，不涉音频） |
| C | 错位流 bank：已修那条 + 其余流仍是 Mandy | 616（其中 613 条同样只是头字节差，3 条内容差） | 613 条：所有流与正版逐字节相同，仅头差；3 条（`ac/a5873eef1f45dd16`、`mo/15a06b71c2b95fb2`、`mo/facd79acf5191b23`）其余流是旧转换结果，**这三家都在 PARTIAL 清单里**，属阶段 2 | ✅ 预期 |
| D | PARTIAL bank（阶段 2 未动） | 11,163 | 这些 bank 只做了一半替换，本轮按计划不碰；含 player 的 9 个全改 bank | ✅ 预期（阶段 2 范围） |
| E | 无 plan 行：cutscenes | 317 | 本轮未触碰；历史 mod 遗留的容器/AWC 头级差异（`docs/lucia-voiceprint-installed.md`：音频 md5 全同） | ✅ 预期（历史基线） |
| — | **合计** | **13,231** | 0 added / 0 removed | — |

**结论：changed 全部落在「被替换的 stream 所在 bank」+「容器头」上，没有一条落在无关条目；
RESTORE 覆盖到的 bank 里没有任何一条流仍与正版不同。**

### 4.4 安装（**未执行**，等验收）

staging 与现役文件是**同一个 inode 的硬链接**关系要注意：游戏目录
`GTA6.Xbox.../pack/story000/story000.rpf` 与 `vodka-win64/mods/rpf/pack/story000/story000.rpf`
指向同一份数据。安装时**原地覆盖**（`cp`，不要 `mv`/删除重建，否则会断开硬链接、留下旧副本）：

```bash
cd E:/GAME/GTA6/mandy-totalReplace
# 0) 退出游戏（loader 会锁归档）
# 1) 备份现役归档（19.9 GB，确认 E: 至少还有 20 GB）
cp --reflink=never "vodka-win64/mods/rpf/pack/story000/story000.rpf" \
                   "vodka-win64/mods/rpf/pack/story000/story000.rpf.bak-stage0"
# 2) 原地覆盖（保留 inode/硬链接）
cp "modstaging/rpf/pack/story000/story000.rpf" \
   "vodka-win64/mods/rpf/pack/story000/story000.rpf"
# 3) 复核
tools/vicerpf/vicerpf.exe verify --data \
   --exe "E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/game_scarlett_master.exe" \
   "vodka-win64/mods/rpf/pack/story000/story000.rpf"
# 4) 进游戏验收：第一章银行开户任务结束后那段对话 -> 应只播一遍
```

---

## 5. 空间账（开工前算过，过程中已核对）

| 项 | 大小 |
|---|---|
| 开工前 E: 可用 | 71 GB |
| 模组树（11,238 个 opus） | 0.17 GB |
| 校验用中间产物（两套容器 extract + convert） | 峰值 ~11 GB（已删） |
| staging 归档 | 19.93 GB |
| 峰值占用 | **~31 GB < 71 GB** ✅ |
| 收尾后可用 | **51 GB**（中间件全部删除：两套容器 extract+convert、测试归档；只剩 staging 19.93 GB + 模组树 184 MB） |

「不要同时留两份归档」：过程中只存在「现役 + staging」两份（+正版 20 GB 是既有资产），
测试打包那份 19.8 GB 用完立即删除（`work_stage1/testpack`）。

---

## 6. 本轮顺带修的工具 bug（`scripts/awc_tool.py`）

单流 bank（`streamCount = 1`）解析失败，被标成 `variant C?`：
- 原因 1：chunk 表探测窗口写死 21 条记录（=3 流），单流 bank 只有 7 条；
- 原因 2：单流 bank 的末尾 `0xbd`（peakblk）记录偏移越界被丢弃，只剩 6 条；
- 原因 3：分组要求每组 7 条，6 条时整条流被丢掉。

修法：探测窗口依次试 21/14/7/6 条，最少 6 条即成立，分组时 6 条也接受（`0x36` 数据块在即可）。
回归：4 流 bank 仍解析为 4 流；单流 gi bank 现在能读出 1 流 / 37 包 / 34,560 采样。

---

## 7. 还没修（阶段 2）

| 项 | 量 | 说明 |
|---|---|---|
| PARTIAL | **12,674 bank / 33,330 条 stream 指令** | 一个 bank 里只有部分流该换/该还原；需要逐条指令处理 |
| CONVERT | **2,138 bank / 2,689 条 stream** | 漏转的真露西亚台词，要跑 RVC（需要模型） |
| 当前 diff 里属于阶段 2 的条目 | 11,163（PARTIAL bank）+ 3（内容差）= 11,166 | 阶段 1 之后剩下的 changed 基本就是这一坨 |
| cutscenes 头级差异 | 317 条目 | 音频全同，属历史遗留，无功能影响 |
| 转换尾部 +49 ms 静音 | 全量已转条目 | `docs/replay-fix.md` §4.4 结论：不裁（成本/风险大于收益） |
| 运行时证据 | — | 「回滚后那段对话只播一遍」仍需**用户进游戏实测**（阶段 1 只交付数据侧修复） |

---

## 8. 产物与复跑

| 类型 | 路径 |
|---|---|
| 计划/清单 | `work_stage1/{worklist,restore_banks,rollback_resolved}.csv`、`plan.json` |
| 保守组证据 | `work_stage1/{unknown_banks,audit_unknown,audit_acoustic}.csv` |
| 模组树（staging 输入） | `modstaging/tree`（11,238 files / 166.8 MB） |
| **staging 归档** | `modstaging/rpf/pack/story000/story000.rpf`（19,934,887,648 B） |
| 打包 | `scripts/stage1_build.py`（建树）→ `vicerpf mod check` → `vicerpf mod pack` |
| 校验 | `scripts/stage1_verify.py {extract-new,extract-inst,compare,replay,cleanup}`、`scripts/stage1_replay_base.py` |
| 归因 | `scripts/stage1_attrib.py` → `work_stage1/diff_attribution.csv` |
| 逐流明细 | `work_stage1/{verify_compare,verify_replay,verify_replay_base}.csv`、`diff_vs_genuine.jsonl` |
| 工具 | `scripts/pcm_probe.py`（PCM/时长/RMS/谱质心）、`scripts/ogg_cmp.py`（包级 md5） |

收尾后 E: 可用空间：**51 GB**（中间件已删）。跑一次 `bash` 复跑全流程约 5 分钟（不含 extract/convert 校验那 2 分钟）。

---

## 9. 已知限制

1. `vicerpf mod pack` 重建 bank 时尾部元数据会差 2 字节左右（§4.3 B/C 类），**音频不受影响**；这是 vicerpf
   写 AWC 的固有行为，历史 mod 的 cutscenes 317 条同样如此。
2. 阶段 1 只保证「该还原的还原、该保留的保留」，**不增加 Mandy 覆盖率**——被还原的 2,190 + 2,614 bank 里
   那部分露西亚仍是原声（阶段 2/方案 B 再转）。
3. 声纹侧的「是不是 Mandy」没有重跑（本轮证据是 md5 + 包络 + 时长/谱特征），因为阶段 1 不改变任何转换结果。
