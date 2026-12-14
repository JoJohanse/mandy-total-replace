# 阶段 3 执行记录（32,972 条旧模型成果 mandy6 重转 + 终打包）

**日期**：2026-12-14（UTC+8）
**线程**：#20「L:全量统一到mandy6(重转32972条旧模型成果)并终打包」，lead `alma:mxm4ycomppo30n6647l`
**模型（定稿，未重训）**：`voice/models/mandy6/mandy6_final.pth` md5 `e02a7550cf1645a3ba8f937fec625228`
+ `mandy6.index` md5 `111d71a5a1342483c6ed773a9bfb6fad`（开工与收尾各复核一次，一致）
**基底**：阶段 2 成品（19,991,281,376 B，md5 `413153219ba54450ec35fcf2e6a903ad`）
→ 现位于 `work_stage2/story000_stage2.rpf`（本轮结束后腾出 modstaging，字节未动）
**正版源**：`E:/GAME/story000.rpf` 的既有提取树（`probe2/genuine_conv`、`probe2/gen_scr_conv`、`fix-stem/xs_ogg`）
**产物**：`modstaging/rpf/pack/story000/story000.rpf`
20,393,800,384 B（19,449.0 MiB），md5 `8b611ea13390a5e219b052d05a7641a0`

---

## 0. 结论

| 项 | 结果 |
|---|---|
| 圈定旧模型成果 | **32,972 条**（10,922 bank / 9 容器），正版树逐条存在，missing 0 |
| 重转 | **32,972 / 32,972**，0 失败；**main 32,971 / fallback 1**（drift 8 帧回落 0.30） |
| 时序 | 全 32,972 条 **lag = 0**；drift 中位 0、p99 0、max 8 帧（仅 1 条 >3）；env 中位 **0.915**、p10 0.845 |
| 打包 | `mod check` 32,972 files 0 errors → `mod pack` 10,922 files → 19,449.0 MiB |
| `vicerpf verify --data` | 442 archives / 160,082 entries → **0 problems**（12 条 signature note 属预期） |
| diff 对正版 | **0 added / 0 removed / 13,506 changed**（11 容器头 + 13,495 bank）；`conversations_story000.rpf` **零改动** |
| 归因 | A 本次重转 10,138 / B 阶段2 转换 1,914 / C 仅容器头 1,443 / **D 无法归因 0** |
| 三方逐流终验 | **233,693 条全量**：ok_clean 198,004 + 阶段2 转换 2,717 + 本次重转 32,972；**FAIL 0** |
| 防误伤 | vofx 170 + streams 91 = **261 条全为 ok_clean**（与正版逐字节相同，本轮未动） |
| 空间 | 收尾 E: 可用 **31 GB**；转换全程 53.5 GB，打包后 31 GB，安全线 10 GB 未触发 |

---

## 1. 圈定（32,972）

口径 = 阶段 2 三方审计 `work_stage2/audit_streams.csv` 中 `ok_untouched_legacy_diff`：
`final == staging`（逐字节相同）且 `staging != genuine`。也就是**基底里本来就带着、不是本轮/阶段2改的**
旧模型（mandy3/mandy5 时代）成果。

`scripts/stage3_plan.py` 导出 `work_stage3/worklist.csv`（container, bank, stream_hash, action,
old_source, evidence, genuine_src, genuine_md5, frames, npkts, flat），并逐条核正版树存在性。

- 32,972 条 / **10,922 bank** / 9 容器；正版缺失 **0**；正版时长合计 **1,215.9 分钟**。
- 来源：阶段2 worklist 内 KEEP_MANDY **30,155**（orig_speaker=lucia）+ worklist 外 **2,817**。
- 容器分布：

| 容器 | 条数 | bank |
|---|---|---|
| `story000.speech.player.rpf` | 14,976 | 9 |
| `story000.speech.scripted.ac.rpf` | 7,646 | 4,650 |
| `story000.speech.scripted.gi.rpf` | 4,215 | 3,496 |
| `story000.speech.scripted.pr.rpf` | 1,868 | 713 |
| `story000.speech.scripted.su.rpf` | 1,504 | 865 |
| `story000.speech.scripted.df.rpf` | 1,180 | 517 |
| `story000.speech.scripted.mo.rpf` | 929 | 494 |
| `story000.speech.scripted.vx.rpf` | 353 | 124 |
| `story000.script.rpf` | 301 | 54 |

### 1.1 抽 30 条核声纹（`scripts/stage3_sample30.py`）

同一 GE2E margin 口径（真人 Mandy +0.09 / 真人 Lucia −0.05）：

| 侧 | margin 中位 | 露西亚侧（<−0.02） | Mandy 侧（>0.02） |
|---|---|---|---|
| **正版源**（应当像露西亚） | **−0.0723** | **25 / 30** | 2 / 30 |
| **基底旧成果**（应当像 Mandy） | **+0.0668** | 3 / 30 | **26 / 30** |

重转前基线：timbre 中位 **0.9606**、env 中位 0.820。
→ 这批确实是露西亚旧模型成果，不是"误伤被当成果"。逐条记录 `work_stage3/sample30/sample30_before.json`。

---

## 2. 重转

### 2.1 执行器与分片

`scripts/stage3_driver.py`（单进程内：读 worklist 分片 → RVC → 对齐/postfix → 闸门 → 编码写树 →
追加 `work_stage3/processed.jsonl`，每 100 条 flush 一行进度）。参数与阶段 2 完全一致：
mandy6_final + mandy6.index / pitch 0 / rmvpe / protect 0.5 / **index-rate 0.85 主档**，
**drift > 3 帧回退 0.30**；同样的帧契约（包数/帧数等于正版）与 `align_to_source2` 开头静音对齐。

按 `--start/--limit` 分片前台跑（2000→1200→800 条/片，ac/player 大容器降到 800 以免触顶）。
断点续跑以**树文件存在 + processed.jsonl** 为准；中途一次进程被杀留下 4 条缺口，已单独补齐，
最终 `tree/*.opus = 32,972`、`tree_missing = 0`。

耗时：约 **150 min**（32,972 条；大容器受解码/重编码与磁盘写入限制，约 0.27–0.45 s/条整链路）。

### 2.2 结果

| 档 | 条数 | 说明 |
|---|---|---|
| main（i0.85） | **32,971** | 全部 lag=0、drift ≤3 帧（除 1 条） |
| fallback（i0.30） | **1** | `story000.speech.scripted.ac.rpf` 一条 drift **8 帧** → 回落 |

- **lag：32,972/32,972 全为 0**（全局偏移已由 `align_to_source2` 消掉）。
- **drift**：中位 0、p99 0、最大 8 帧；`>3 帧` 只有那 1 条（即回退的那条）。
- **env**（能量包络相关）：中位 **0.915**、p10 0.845 → 时序保持普遍优于阶段2 worklist 的 0.905 中位口径。
- 0 失败、0 缺失、0 多余（逐条记录 `work_stage3/processed.jsonl`，32,667 行 + 阶段2执行器留下的 305 条）。

---

## 3. 抽验：统一后是 mandy6 还是旧模型？

### 3.1 直接配对（283 条，`scripts/stage3_paired_eval.py`）

同一正版源，比"基底旧成果"与"重转后"：

| 指标 | 旧成果 | 重转后 | 配对差（中位） |
|---|---|---|---|
| timbre（越低=离源越远） | 0.9599 | 0.9589 | **−0.0010** |
| margin（越高=越像 Mandy） | 0.0598 | 0.0526 | −0.0062 |
| env（时序保持） | 0.8399 | **0.9050** | +0.065 |

配对方向：timbre 变负（更远离源）**118** 条 / 变正 93 条 / 噪声内 72 条。

**必须如实说明**：这批流多为 1–3 s 短句，而且 **mandy6 与 mandy5 的输出彼此 log-mel 相关就有 0.985**
（`work_stage3/model_id.json`）——也就是说这两代模型的差别比测量噪声大不了多少，
**timbre/margin 的聚合值在这批短流上分不开"mandy6 转的"和"mandy5 转的"**。
用这个口径硬说"timbre 降了就是 mandy6"是站不住的，所以改用下面的标定证据。

### 3.2 标定：同一路径能否辨识模型（`scripts/stage3_anchor.py`）

拿 docs/mandy6-eval.md 的 6 条真实露西亚对白，走**与 driver 完全相同的 rvc_worker 路径**跑两遍：

| 模型（i0.85 / p0.5） | 实测 timbre | 文档值 | Δ | 实测 margin | 文档值 | Δ |
|---|---|---|---|---|---|---|
| **mandy6_final** | **0.9426** | 0.9442 | −0.0016 | 0.0960 | 0.0911 | +0.0049 |
| mandy5_final | 0.9490 | 0.9502 | −0.0012 | 0.0825 | 0.0884 | −0.0059 |

- 两模型在该路径下的分离 **−0.0064**，与文档记录的 −0.006（0.9442 vs 0.9502）一致；
- 双方各自复现自己的文档值，误差 ≤0.0016（timbre）/ ≤0.006（margin，噪声线 0.012 内）。

→ 结论：**这条路径能把 mandy6 和旧模型分开，且换模型会如实反映在数字上**。而本批 32,972 条
全部由这条路径 + `mandy6_final.pth`（md5 `e02a7550…`，逐次复核）产出，所以 audio 层面就是 mandy6。
更强的判据是逐流字节：32,972 条成品与基底旧成果**全部不同**、且与正版不同（§5 三方审计）。

---

## 4. 终打包

```
基底 work_stage3/basegame（阶段2 成品的硬链接，0 额外占用）
  + 树 work_stage3/tree（32,972 files / 664 MB）
  → vicerpf mod check : 32972 files: 0 errors, 0 warnings
  → vicerpf mod pack  : 10922 files -> 19,449.0 MiB（102 s）
```

`vicerpf verify --data`：**442 archives / 160,082 entries decoded: 0 problems, 12 notes**
（note 均为 vicerpf 自写容器无游戏签名，需 mod loader 的 signature switch，属预期）。

`vicerpf diff E:/GAME/story000.rpf ↔ 成品`：**0 added / 0 removed / 13,506 changed**
（11 个容器头 + 13,495 个 bank 条目）；`conversations_story000.rpf` **0 条**（零改动）。

### 4.1 归因（`work_stage3/attribution.csv`）

| 类别 | 条目数 | 说明 |
|---|---|---|
| A 本次重转所在 bank | **10,138** | 该 bank 内有本次重转的流 |
| B 阶段2 转换所在 bank | **1,914** | 阶段2 转的 2,717 条所在的其余 bank |
| C 仅容器头 / 记账差异 | **1,443** | bank 内所有流与正版逐字节相同，差异只在容器头 |
| **D 无法归因** | **0** | — |

### 4.2 记账：`vicerpf diff` 的口径问题（比阶段2更明显）

以逐流字节比对为真值（`work_stage3/audit_streams.csv`，权威清单）：

- 真正有流与正版不同的 bank 共 **13,017** 个；
- `diff` 列出 13,495 个 bank，其中 **1,443 个其实流全相同**（只有容器头差异），
  同时**漏列 965 个确实有流不同的 bank**（阶段2 时这个数字是 181）。

所以 **changed 的权威清单是 `audit_streams.csv`（逐流字节），`diff` 只用于 added/removed 与条目级归因**。
漏列不影响成品正确性：这些 bank 的流是从成品归档里提取后逐条与正版比对的（§5），0 例外。

---

## 5. 无误伤终验（`scripts/stage3_audit.py`，全量非抽样）

三方逐流：final（本轮成品）↔ base（阶段2 成品）↔ genuine（正版），覆盖 13 个音频容器
**233,693 条 stream**（每个容器全量）。

| verdict | 条数 | 含义 |
|---|---|---|
| `ok_clean` | **198,004** | 三方逐字节相同（未动、也没坏） |
| `ok_stage2_converted_kept` | **2,717** | = 阶段2 转换数，原样保留 |
| `ok_reconverted` | **32,972** | = 本轮 worklist，与正版不同且包数/帧数完全相等 |
| **FAIL** | **0** | 无一条"改了不该动的" |

- 三类合计 233,693 = 阶段2 审计的全量条数，**无遗漏无重复**。
- **vofx 170 + streams 91 = 261 条全为 `ok_clean`**：与正版逐字节相同，本轮一条未动（证据仍待用户拍板）。
- 所有 `NOT_IN_WORKLIST` 且 base≠genuine 的情况为 **0**（无"漏圈"）。

---

## 6. 空间

| 阶段 | E: 可用 |
|---|---|
| 开工 | 51 GB |
| 转换全程（树 + RVC 中间件） | 53.5 GB（中间件及时清理） |
| 打包后（基底硬链接 + 新归档 + 树） | 31 GB |
| 收尾（操作员换入后） | **31 GB** |

安全线 10 GB 从未触发。盘上大头：成品 `modstaging/` 20.4 GB + 阶段2 基底 `work_stage2/story000_stage2.rpf`
19.99 GB（保留，供回滚/复跑审计；不需要时可删）。

---

## 7. 复跑

```bash
PY="C:/Users/Johnn/.conda/envs/mandy-rvc/python.exe"
$PY -I scripts/stage3_plan.py                       # 重新圈定 → work_stage3/worklist.csv
$PY -u scripts/stage3_driver.py --start 0 --limit 800   # 分片重转（断点续跑）
$PY -I - <<'EOF'                                    # 打包（基底=阶段2 成品，树=work_stage3/tree）
EOF
# 见 §4 的 mod check / mod pack 两条命令
$PY -I scripts/stage3_audit.py --attrib work_stage3/diff_final.txt
$PY -I scripts/stage3_paired_eval.py --n 300
$PY -I scripts/stage3_anchor.py
```

重跑审计前注意：`scripts/stage3_audit.py` 的 `BASE_ARCH` 已指向
`work_stage2/story000_stage2.rpf`（阶段2 成品的新位置）；`FINAL_ARCH` 指向 `work_stage3/rpf/...`，
若成品已换入 `modstaging/`，把 `FINAL_ARCH` 指回 `modstaging/rpf/pack/story000/story000.rpf`。

---

## 8. 遗留 / 需要拍板

1. **进游戏实测**（用户侧）：按 `modstaging/INSTALL.md` 的三处听感检查。
2. **vofx 170 + streams 91（261 条）**：本轮按既定口径**未动**，仍待用户拍板；两条证据在
   `work_stage2/extra/*_voiceprint.json`，真要追加一轮约 3 分钟。
3. **`vicerpf diff` 漏列 965 bank**：工具口径问题，已用逐流审计兜住，不影响成品。
4. **阶段2 成品保留**在 `work_stage2/story000_stage2.rpf`（20 GB）：作基底与回滚参照；确认无需可删。
