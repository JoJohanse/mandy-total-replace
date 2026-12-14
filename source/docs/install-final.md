# 阶段 3 成品安装到运行实例 — 最终记录

**安装时间**：2026-12-14（UTC+8，线程 #21）
**状态**：已安装到运行实例。数据侧验收通过；最后一步是用户进游戏听下面三处。

## 安装前后 md5 与大小

| 文件 | 安装前 | 安装后 | 期望 |
|---|---|---|---|
| `modstaging/rpf/pack/story000/story000.rpf`（源） | `8b611ea13390a5e219b052d05a7641a0`，20,393,800,384 B | — | `8b611ea13390a5e219b052d05a7641a0` |
| 运行实例 `E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf` | `b4839d466785e444e64a6f73d8ddb6d6`，19,838,419,536 B | **`8b611ea13390a5e219b052d05a7641a0`，20,393,800,384 B** | 与源一致 ✅ |
| 游戏目录硬链接另一路径 `E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/pack/story000/story000.rpf` | `b4839d466785e444e64a6f73d8ddb6d6` | **`8b611ea13390a5e219b052d05a7641a0`** | 与运行实例一致 ✅ |
| `modstaging/rpf/pack/story000_restofworld/story000_restofworld.rpf`（源） | `ea00d92d8057f9dad29070ecf4a4a5f6`，198,375,120 B | — | `ea00d92d8057f9dad29070ecf4a4a5f6` |
| 运行实例 `E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000_restofworld/story000_restofworld.rpf` | 不存在（目录不存在） | **`ea00d92d8057f9dad29070ecf4a4a5f6`，198,375,120 B** | 与源一致 ✅（新建文件） |

`restofworld` 在游戏目录的原文件（`GTA6.Xbox.../pack/story000_restofworld/story000_restofworld.rpf`，
198,354,992 B，md5 `5fb0f4c33c1a959ff41d0c163db70f0d`）未动——它与现役路径不是硬链接，
loader 按 `redirect` 把打开重定向到 mods 里的新文件。

## 硬链接状态

安装全程用 `cp` 原地覆盖（同一 inode 写入），没有用 `mv`/`rm`/删除重建。

- 安装前：运行实例与游戏目录同为 inode `562949953701013`，link count **2**，19,838,419,536 B。
- 安装后：仍为同一 inode `562949953701013`，link count **2**，20,393,800,384 B。
- 结论：硬链接关系完好，两条路径指向同一份阶段 3 新内容，两份 md5 一致（`8b611ea1…`）。✅

## 备份（回滚点）

- 主归档备份：`E:/GAME/GTA6/vodka-win64/mods/story000.rpf.bak-stage3`
  - 大小 19,838,419,536 B，link count 1，inode `4222124650668999`
  - md5 `b4839d466785e444e64a6f73d8ddb6d6`（与安装前的现役归档一致 ✅）
  - **2026-12-14 位置变更（线程 #26）**：原在 `E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf.bak-stage3`，
    已用 `mv` 移到 `mods/` 根。原因：loader 会递归扫 `mods\rpf` 下的**所有**文件建 redirect 表
    （`source/loader/src/filehook.rs` 的 `find_mods(redirect_dir())`），备份放在里面就被登记成
    “第 4 个重建文件”，`redirect: 4 rebuilt files` 这句话对后来人是误导（游戏永远不会 open 这个名字，功能无害）。
  - **md5 移动前后各实算一次，都是 `b4839d466785e444e64a6f73d8ddb6d6`**（同卷 `mv` = 改名，
    inode `4222124650668999` 不变、link count 仍 1、20 GB 未重写）。现役归档未动
    （`8b611ea1…`，inode `562949953701013`，link count 2，游戏目录硬链接仍完好）。
  - 副作用：下次启动日志开头应从 `redirect: 4 rebuilt files` 变成 **`redirect: 3 rebuilt files`**
    （`audio.rpf` / `story000.rpf` / `story000_restofworld.rpf`）。这条**要等下次启动实测**，
    本文只按源码口径记下预期，不当已验证。
  - **还有哪些地方仍写老路径（有意不改）**：`preview/replay_ab/metrics.json` 与
    `preview/replay_ab/report.md` 里 `OLD` 的 root 是移动前的路径——那是 12-14 取样当时的
    历史记录，改写等于篡改证据，保持原样。`scripts/ab_build_preview.py:53`、`scripts/ab_report.py:25`
    两个常量也仍指向老路径：**若要重跑 AB 生成，先改成 `mods/story000.rpf.bak-stage3`**，
    否则会报找不到归档（本次按"只改文档 + 移备份"的边界，没有动脚本）。
- loader 配置备份：`E:/GAME/GTA6/vodka-win64/mods/mandy-voice.ini.bak-stage3`
- `restofworld` 在运行实例里是全新文件，没有覆盖任何东西，无需备份。
  若要完全回到“没有这份重定向”的状态，删
  `E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000_restofworld/story000_restofworld.rpf` 即可
  （游戏目录原文件未动）。

## verify 结果（安装后的现役归档）

工具：`tools/vicerpf/vicerpf.exe --exe E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/game_scarlett_master.exe`

- `story000.rpf`：`442 archives, 160082 entries decoded: 0 problems, 12 notes` ✅
  （12 条 notes 是 vicerpf 写出的归档 signature 不 match，属预期——靠 loader 的
  `signature_patch`/`rpf_assert_patch` 进游戏。）
- `story000_restofworld.rpf`：`19 archives, 507 entries decoded: 0 problems, 2 notes` ✅

## loader 配置（`E:/GAME/GTA6/vodka-win64/mods/mandy-voice.ini`）

| 键 | 改前 | 改后 |
|---|---|---|
| `enabled` | `1` | `1`（未动） |
| `hook_files` | `1` | `1`（未动） |
| `kernel_hook` | `on` | `on`（未动） |
| `redirect` | `on` | `on`（未动） |
| `story_redirect` | `on` | `on`（未动） |
| `signature_patch` | `on` | `on`（未动） |
| `rpf_assert_patch` | `on` | `on`（未动） |
| `capture` | `1` | **`0`**（改前已备份 `.bak-stage3`） |
| `log_reads` | `500000` | **`200`**（改前已备份 `.bak-stage3`） |

其余键未动（`probe=0`、`capture_dump=0`、`verbose=1`、`voice_map=voice-map.txt` 等）。

为什么改：`capture=1` 会持续写 capture 日志（可能涨到 GB 级）；`log_reads=500000` 太大。
改小只是降低日志量，不改变重定向行为本身。重定向相关的 7 个开关全部保持原值。

## 磁盘空间

- 开工前 E: 可用约 **38 GB**（932 GB 总量，96% 已用）。
  预算：备份约 19.8 GB + 覆盖涨幅约 0.56 GB（19,838,419,536 → 20,393,800,384）
  + restofworld 约 0.20 GB。账够，**没有删 `work_stage2/story000_stage2.rpf`**
  （19,991,281,376 B，阶段 2 基底，保留）。
- 备份完成后 E: 可用约 **20 GB**；安装完成后约 **19 GB**（98% 已用）。

## 回滚命令

先退出游戏（loader 会锁归档），然后原地拷回（同样用 `cp`，不要 `mv`，保住硬链接）。
备份现在在 **`mods/` 根**（2026-12-14 为清 redirect 表移出来的，不在 `mods/rpf` 里了）；**目标路径不变**，仍是运行实例的 `mods/rpf/pack/story000/story000.rpf`：

```bash
cp --reflink=never \
  "E:/GAME/GTA6/vodka-win64/mods/story000.rpf.bak-stage3" \
  "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf"
# 回滚后应为 md5 b4839d466785e444e64a6f73d8ddb6d6，大小 19,838,419,536 B，
# 且运行实例与游戏目录两路径 md5 一致（同一 inode）。

# 如需同时还原 loader 配置（capture/log_reads）：
cp --reflink=never \
  "E:/GAME/GTA6/vodka-win64/mods/mandy-voice.ini.bak-stage3" \
  "E:/GAME/GTA6/vodka-win64/mods/mandy-voice.ini"

# 如需取消 restofworld 重定向（可选）：
rm "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000_restofworld/story000_restofworld.rpf"
```

## 进游戏要听的三处（用户验收）

1. **第一章银行开户任务结束后那段对话** → 只播一遍（阶段 1 修的双播不应回归），
   且露西亚应为 Mandy 音色。
2. **过场动画里露西亚的声音** → 已变声（mandy6），并与主线对白音色统一，
   不应出现“这一句像另一个 Mandy”。
3. **任意非露西亚角色的声音** → 未变（仍是原声）。随便挑几句路人/其他主角的语音对比，
   应与原版一致；露西亚本人的对白（主线+过场+玩家语音容器）应全部是 mandy6。

## 备注

- 安装前已确认游戏不在运行（无 GTA / PlayGTA / scarlett 进程），没有强装。
- `modstaging/` 里的两份成品未删、未改；`work_stage2/story000_stage2.rpf` 未删；
  `E:/GAME/story000.rpf` 未动。
- 过程临时文件（`.install-md5-pre.txt`、`.install-verify-*.txt`）记录在工作区根目录，
  可删，不影响成品。
