# 重放问题：运行时证据 + 近似重复判定 + loader 判断 + 修复方案

**2026-12-14 起草（分阶段落盘，本轮已完成 §1–§7）**
**线程**：#11「重放问题运行时证据与修复方案」（lead: `alma:mxm4ycomppo30n6647l`）
**前置**：`docs/probe22-results.md`、`docs/mandy-handoff-2026-12-14.md` 第 4–5 节
**纪律**：不改游戏归档；分析全部只读；新产物都在 `work_replay/`、`scripts/` 与本文档。

---

## 0. 结论速览

| 问题 | 结论 | 证据强度 |
|---|---|---|
| 现有 capture 里有没有银行开户任务后那段对话的读取？ | **没有。一条都没有**，而且不是「缺一次会话」这么简单 | 强 |
| capture 为什么没有？ | **读取钩子看不见语音流的读**：7,293 条 story000 读取 100% 落在 `anim/animscenes/cine.rpf` 与 `gesture.rpf` 两个条目上，speech 容器 0 条 | 强（条目级归因） |
| 转换制造近似重复（时长差<60ms + 包络相关>0.93）？ | **净增很小**：player 47,836→51,125（+6.9%），scripted.ac 22,933→23,342（+1.8%）；但**集合churn 很大**（新增 11,874 / 消失 8,585），说明大多只是跨过阈值线 | 强 |
| 音色维度上转换有没有让「同一句话的两个版本」变得一样？ | **有，但幅度有限**：两边都被转换的候选对，16 频带音色相似度 0.670→0.770（+0.100），"几乎同音色"（≥0.95）的对数 236→450 | 中（粗粒度音色度量） |
| 银行分片错位 / 把邻句音频塞进本条？ | **player 库没有**（97,659 条全量，`sim_self<0.5` 只有 9 条）；**但 7 个 scripted 容器都有**：合计 **2,190 条**流（2.28%）内容不是自己的，**几乎全部是每个 bank 的第 0 条流**（2,187/2,190），装的是同 bank 里往后第 1–4 条流的音频 | **强（★ 本轮最强静态候选根因）** |
| loader 双读？ | **没有双读。** 唯一真实缺陷：已指向重建文件的路径会被 kernel 钩子**再重定向一次**（计数翻倍，功能无害） | 强 |
| 「转换尾部多 49ms 静音」要不要裁？ | **不裁**（详见 §4.4）：不是重放成因，裁它要重新编码全量条目，风险远大于收益 | — |

**一句话**：静态扫描把「重复条目 / player 库错位 / loader 双读 / 静音分隔符」全排除了，
但顺手挖出一个**真错**——7 个 scripted 容器里 2,190 条流（几乎都是每个 bank 的第 0 条）
装的是同 bank 后面第 1–4 条流的音频，这能解释「同一句两遍」的全部听觉特征。
修复建议先回滚这 2,190 条（§4.1 方案 A，不需要模型），同时按 §5 补运行时证据。

---

## 1. 现有 capture 能不能定位？——不能，而且原因是结构性的

### 1.1 手上有什么

| 文件 | 内容 | 覆盖 |
|---|---|---|
| `vodka-win64/mods/capture/manifest.csv` | 1,347 行（1 个 capture 段） | 2026-12-13 23:50:34 → 00:16:05（本地） |
| `vodka-win64/mods/mandy-voice.log` | 8,033 行 / 4,908 条 read | 21:32 → 00:16，7 个会话段 |
| `vodka-win64/mods/logs/mandy-voice.20261213-212732.log` | 5,088 条 read | 18:38 → 21:26 |
| `vodka-win64/mods/logs/mandy-voice.20261213-213233.log` | 977 条 read | 21:28 → 21:32 |

`mandy-voice.ini` 当时已是 `capture=1 / capture_dump=0 / log_reads=500000 / verbose=1`，也就是
**用户报告「听到两遍」的整段时间里 capture 一直是开着的**。

### 1.2 朴素口径（相邻 / 等长 / 同 bank 连续）先查一遍：没有

对 `manifest.csv` 直接统计：

- 1,347 次读取：`story000.rpf` 787 / `audio.rpf` 560
- 重复 `(path, offset)`：**0**
- 相邻等长对：全部是 4096 / 65536 的**顺序扫描块**，不是条目级读取
- `story000.rpf` 覆盖 `0x0 – 0x2812000`（**42.0 MB**，文件 18.9 GB）
- `audio.rpf` 覆盖 `0x0 – 0x454000`（**4.5 MB**，文件 27.2 GB）

会话时间轴（30 s 桶）：`0s 1018 条 → 1320s 155 条 → 1500s 162 条 → 1530s 12 条`，
中间 22 分钟零 I/O。这个 capture 段里游戏基本停在菜单/暂停。

### 1.3 把读取翻译成条目（决定性一步）

`vicerpf ls --json` 能给出 `story000.rpf` 里 763 个条目的精确 `offset/size`，于是每一次读取
都能归因到具体条目（脚本 `scripts/analyze_procmon.py` 的同一套区间索引；本轮用的是
`work_replay/map_reads.py`，条目表 `work_replay/story000_entries.jsonl`）。

**4 个日志 + 当前 capture 合计 7,293 条 `story000.rpf` 读取，只落在 2 个条目：**

| 条目 | 读取次数 | 累计字节 |
|---|---|---|
| `anim/animscenes/gesture/gesture.rpf` | 6,165 | 403.2 MB |
| `anim/animscenes/cine.rpf` | 1,087 | 56.9 MB |
| **9 个 speech 容器里的任何一个** | **0** | **0** |

speech 容器在归档里的位置：

| 条目 | offset | 大小 |
|---|---|---|
| `audio/sfx/story000.speech.vofx.rpf` | 4.77 GB | 3.1 MB |
| `audio/sfx/story000.speech.scripted.pr.rpf` | 10.58 GB | 232.3 MB |
| `audio/sfx/story000.speech.scripted.vx.rpf` | 10.81 GB | 151.3 MB |
| `audio/sfx/story000.speech.scripted.ac.rpf` | 12.63 GB | 2,336.1 MB |
| `audio/sfx/story000.speech.player.rpf` | 14.96 GB | 2,690.5 MB |
| `audio/sfx/story000.speech.scripted.gi.rpf` | 17.71 GB | 1,378.8 MB |
| `audio/sfx/story000.speech.scripted.su.rpf` | 19.09 GB | 213.2 MB |
| `audio/sfx/story000.speech.scripted.df.rpf` | 19.30 GB | 315.3 MB |
| `audio/sfx/story000.speech.scripted.mo.rpf` | 19.62 GB | 223.0 MB |

**最深的一次读取是 42 MB，最浅的 speech 容器在 4.77 GB。**

### 1.4 判定

- **是的，缺一次真正玩到那段对话的会话**（这 4 段全部停在启动/菜单）。
- 但更关键：**再跑一次同样的采集，大概率还是 0 条 speech 读取**。原因见 §3.4——
  `ReadFile` 只挂在游戏 IAT 的那一个槽位上，语音走的是 HLE/DirectStorage 自己的读路径；
  游戏自己的读取（`anim/*`）能看见，恰好反证这条路是分开的。
- 顺带一个精度缺陷：`filehook.rs::note_read()` 对 overlapped 读记录的是**调用前的文件指针**
  （`note_seek(pos)` 把指针还原），不是 `OVERLAPPED.Offset`。所以即便语音的读被记下来，
  若它是 overlapped 读，**记录里的 offset 也不可信**。这条同样必须在改采集时一起修。

**所以现有证据只够证明「没捕获到」，不足以判定「两条不同 stream」还是「同一条被读两次」。**

---

## 2. 静态近似重复判定（补 probe22 只查「完全相同」的空缺）

### 2.1 数据与口径

| 数据集 | genuine | installed | 说明 |
|---|---|---|---|
| player（`story000.speech.player.rpf`） | 97,779 | 97,779 | 全量，两侧同名一一对应 |
| scripted.ac | 63,914 | 63,914 | 全量；genuine 侧另有 df/gi/mo/pr/su/vx（共 128,330），只取 ac 做可比 |

判定量（每个流只存 40 维 log 能量包络 + 时长，不保留 PCM）：

- **近似对** = `|Δ时长| < 60 ms` **且** 40 维包络 Pearson 相关 `> 0.93`
- 候选生成：50 ms 时长桶（含相邻桶）+ 12 维随机投影 LSH 预筛，再每条算精确相关（无抽样）
- 脚本：`work_replay/neardup.py`（提取）、`work_replay/paircount.py`（配对集合差分）

### 2.2 完全相同的 PCM（复述 probe22，不重做）

player 6 组 → 2 组，scripted.ac 57 组 → 45 组，**只减不增**。本轮不重复验证。

### 2.3 近似对数量：净增很小

| 数据集 | genuine 近似对 | installed 近似对 | 净变化 |
|---|---|---|---|
| player | 47,836 | 51,125 | **+3,289（+6.9%）** |
| scripted.ac | 22,933 | 23,342 | **+409（+1.8%）** |

### 2.4 但集合 churn 很大——新增的对其实大多只差一点点

| 数据集 | 保留 | **只在转换后出现** | 只在原版出现 | 新增对的「原版相关」均值 / 中位 |
|---|---|---|---|---|
| player | 39,251 | **11,874**（+24.8%） | 8,585 | 0.907 / 0.916（其中 63.9% 原本就 >0.90） |
| scripted.ac | 15,082 | **8,260**（+36.0%） | 7,851 | 0.752 / 0.906（其中 53.7% 原本就 >0.90） |

读法：**净变化小、双向 churn 大** = 0.93 这条阈值线附近堆了大量对子，转换把它们的包络
轻微推来推去，一部分跨线上、一部分跨线下。这不像「转换制造了重复」，更像是「度量在阈值附近抖动」。
scripted.ac 的新增对里出现了 `0.73 → 0.999` 这种跳跃（例如
`b4a4fe35b0603b8a/000_00da4491 ~ ea99b69e9f177e77/000_03ebef97`），是**真实变像**，
但绝对数只占 8,260/63,914 = 0.13 对/流，仍然撑不起「系统性」。

### 2.5 换成音色维度（真正对应「听起来是同一个声音」）

包络只说明「节奏/字词一样」，用户听到的「同一个声音」是音色。补一个 16 频带平均对数谱
（`work_replay/tfdesc.py`），对「同字同节奏」的候选对（149,162 对）算音色相似度：

| 分组（player） | 对数 | 音色相似度 genuine → installed | 差 | ≥0.95 的对数 |
|---|---|---|---|---|
| **两边都被转换** | 2,670 | 0.670 → 0.770 | **+0.100** | 236 → **450** |
| 只有一边被转换 | 28,679 | 0.501 → 0.579 | +0.079 | 92 → 137 |
| 两边都没动 | 117,813 | 0.553 → 0.553 | 0.000 | 7,037 → 7,037 |

同时量到的事实：player 库里**只有 14,976 条（15.3%）被真正改过**（genuine 与 installed 同条
音色相似度 <0.99 的只有 14,976 条，其余 84.7% 完全没动）。所以上表的「两边都没动」占了 79%，
把整体统计稀释得很厉害——**必须按分组看，不然会得出「转换几乎没影响」的错误结论**。

### 2.6 ★ 意外发现：7 个 scripted 容器里 2,190 个 bank 的「第 0 条流」装的是后面第几条流的音频

这一节不是近似重复，而是把 §2.1 的逐条归因做完之后浮出来的**内容错位**，也是本轮唯一一条
能用「同一句播两遍、音色相同、字句相同」六个约束同时解释的静态证据。

方法：对每个 bank，把 installed 的每条流与本 bank 的**全部** genuine 流算节奏相关，
看最佳匹配是不是「自己」（`work_replay/content_check.py`，对角带 vs 偏移带）。

| 库 | 比对的流 | 对角相关均值 | 最佳匹配不是自己的 | 其中 `sim_self < 0.5`（严重错位） |
|---|---|---|---|---|
| player（全量，`--max-bank 6000`） | 97,659 | 0.9869 | 4,859（4.98%）* | **9（0.009%）** |
| scripted.ac | 51,144 | 0.9582 | 1,548（3.03%） | **1,141（2.23%）** |

\* player 那 4,859 个里，绝大多数是**被转换过**的条目（换声后包络自然略变），`sim_self` 在
0.6–0.9、「最佳」只赢 0.05–0.2；`sim_self < 0.5` 的全库只有 9 条 ⇒
**player 库基本干净，逐条一一对应，没有成规模的错位/串音**（9 条的单看在 §7 记着）。

scripted.ac 不同，而且是**极度集中**的模式（精确统计）：

- 严重错位 **1,141 条**，分布在 **1,141 个不同 bank**——**每个 bank 只坏一条**，
  其余条目 `sim_self = 1.0`（一个字节都没动）；
- 坏掉的那条 **1,140 次是流下标 `000`**（第 0 条流），另 1 次是 `003`；
- 错位方向：**+1 有 869 条、+2 有 182、+3 有 48、+4 有 15**——即 installed 的 `000_x`
  装的是同 bank 里**往后数第 k 条流**的音频，相关 0.94–0.99。

**这不是 ac 独有。** 把同样的检验跑遍 7 个 scripted 容器（gi/su/df/mo/pr/vx 的容器先从
已安装归档里 `vicerpf extract` 出来、再 `vicerpf convert` 成 opus，见
`work_replay/extend_containers.sh`），结果一致：

| 容器 | 参与比对的流 | 严重错位（`sim_self<0.5` 且错位） | 占已比对 | 涉及 bank | 其中下标 `000` |
|---|---|---|---|---|---|
| scripted.ac | 51,144 | **1,141** | 2.23% | 1,141 | 1,140 |
| scripted.gi | 17,921 | **334** | 1.86% | 334 | 334 |
| scripted.su | 5,340 | **235** | 4.40% | 235 | 235 |
| scripted.pr | 6,197 | **185** | 2.99% | 185 | 185 |
| scripted.mo | 5,738 | **184** | 3.21% | 184 | 182 |
| scripted.df | 5,824 | **88** | 1.51% | 88 | 88 |
| scripted.vx | 3,784 | **23** | 0.61% | 23 | 23 |
| **合计** | 95,948 | **2,190** | 2.28% | 2,190 | 2,187 |

覆盖率说明：每个容器里还有一批「单流 bank」（vicerpf 把一条流的 bank 平铺成
`<hash>.opus`，ac 有 12,760 个），它们在矩阵检验里被跳过；**多流 bank 是全量比对的**
（ac 63,914 − 51,144 = 12,770，正好等于平铺条目数）。所以上表是「能坏的地方全查了」的下限。

名单已落盘：`work_replay/rollback_streams.tsv`（2,190 行：`name / container / sim_self /
sim_best / shift`），旧版的单容器名单是 `work_replay/rollback_slot000.txt`（1,141 行）。

实例（`story000.speech.scripted.ac.rpf\00dce2fe212af5dd`）：

| 流 | genuine 时长 | installed 时长 | installed 与 genuine 自己的相关 | 与 genuine `001` 的相关 |
|---|---|---|---|---|
| `000_04418681` | 2,770.3 ms | **1,340.0 ms** | **−0.257**（完全不是它） | **0.967** |
| `001_047dbb83` | 1,291.6 ms | 1,291.6 ms | 1.000 | — |
| `002_08123a63` | 5,954.1 ms | 5,954.1 ms | 1.000 | — |

也就是说：**这个 bank 的第 0 条流被写成了第 1 条流的音频**，其余条目原封不动。
注意 1,340.0 − 1,291.6 = **+48.4 ms**，正好是交接报告里那条「每条转换剪辑多约 49 ms 尾部静音」
——说明写进 slot 0 的东西是「`001` 的源音频经过一次转换 + 补 49 ms 尾巴」，不是简单拷贝。

这同时把 §4.4 的疑问一并回答了：**49 ms 是转换流水线统一补的**，不是某几条的偶然现象。

**为什么能确定是「已安装归档」坏了、而不是「正版提取」标错了**——在**同一个归档内部**比
slot 0 与 slot 1 的包络相关：

| 同一侧内部对比 | 结果 |
|---|---|
| genuine 的 `000` vs `001` | **−0.200**（两条毫不相干） |
| installed 的 `000` vs `001` | **+0.967**（几乎同一条） |

**重复是在已安装那一份文件里凭空出现的**；两侧文件名都由同一条 vicerpf 命名规则生成，
不存在「谁整体错位一格」的余地（若整体错位，整个 bank 都会错，而不是只有 `000`）。

同样的「内侧重复」在 gi/su/vx 上复现（样本 9 例，installed 0.93–0.98 / genuine −0.25–+0.44），
所以这不是某一侧的提取工具造成的假象。

为什么这条能解释用户听到的东西：

- 同一份音频在同一个 bank 里出现两次（slot 0 与 slot 1 都是 `001` 的词）⇒
  **字句完全相同、音色完全相同**；
- 两次相隔一个 slot 的调度间隔 ⇒ **短停顿**；
- 只在被触发的那个 bank 发生（原始 slot 0 的台词被顶掉）⇒ **只出现在那一小段**；
- 原版 slot 0 是它自己那句台词 ⇒ **原版没有**。

一个还没对上的细节：用户说「只显示一条字幕」。如果 slot 0 与 slot 1 是**同一段对话里连续
两句**，那按理会有两条字幕（slot 0 的字幕配上 `001` 的词）。所以真正的触发结构要么是
（i）slot 0 那条在脚本里没有字幕（非对白槽），要么是（ii）两个 slot 分属两处对话/一个对话
的两个分支。这两种都能同时满足「一条字幕」，但**必须靠 §5 的运行时证据来区分**——
静态数据只能证明「内容被写错了」，证明不了「游戏把它播了两次」。

这是本轮最强的静态候选根因，但它**还没有和银行开户任务那段对话对上号**——需要 §5 的运行时
证据把「那段对话用到哪个 bank」钉住，然后查这个 bank 是否在下面这份名单里。

名单就是 `work_replay/rollback_streams.tsv`（2,190 行），重新生成它：

```bash
python -I - <<'PY'
import csv, glob
out = []
for f in glob.glob('work_replay/content_*.csv'):
    for r in csv.DictReader(open(f, encoding='utf-8')):
        if float(r['sim_self']) < 0.5 and int(r['best_shift']) != 0:
            out.append(r['name'])
print(len(out))
PY
```

**结论（§2）**：
1. 「转换制造完全重复」——probe22 已证伪，本轮不重复；
2. 「转换制造近似重复」——**方向上存在、量级上很小**：净增 1.8%–6.9%，被转换的那部分条目里
   "同字对"的音色相似度 +0.10、接近同音色的对数近乎翻倍（236→450）；
3. **「转换把邻条的音频写进本条」——坐实**：7 个 scripted 容器合计 **2,190 条**，
   几乎全部落在每个 bank 的**第 0 条流**（2,187/2,190）；player 库几乎没有
   （97,659 条里只有 9 条，0.009%）；
4. 因此修复方向从「重转 + 随机化」改成「**把这 2,190 条单独修好**」，这是可定位、
   可验证、可回滚的局部修复（§4.1）。

---

## 3. loader 代码判断（`filehook.rs` / `kernel_hook.rs`）

### 3.1 安装顺序（`lib.rs` worker 线程）

```
filehook::setup_redirects()   // 读 mods/rpf 树，2 个条目
kernel_hook::install()        // inline patch kernel32!CreateFileW
filehook::install(game, ...)  // 填游戏 IAT 的 5 个槽位
```

一次 open 的实际链路：

```
game_scarlett_master.exe  IAT slot
        │  （我们换成 create_file_w thunk）
        ▼
filehook::create_file_w  ── 命中 rebuilt map ──▶ 把「宿主路径」交给 HLE
        │
        ▼
vodka.exe HLE（0x7ff61000bfa0）→ 调 kernel32!CreateFileW
        │
        ▼
kernel_hook::detour  ── 再查一次 map ──▶ 真实 kernelbase!CreateFileW
```

### 3.2 真实缺陷：重建路径被第二次重定向

`kernel_hook.rs::rebuilt_path_for_host()` 的注释说：

> An already-rebuilt path lives under the mods `rpf` folder and **never ends with the
> title-relative key**, so it is passed through unchanged.

**这句是错的。** key 是 `\pack\story000\story000.rpf`，而重建路径
`e:\game\gta6\vodka-win64\mods\rpf\pack\story000\story000.rpf` 归一化后**正好以这个 key 结尾**，
`match_key` 的 `ends_with` 会命中 → detour 把同一个路径再「重定向」一次。

日志实测（`mandy-voice.log` 第 3303–3801 行）：

```
23:45:52.378  redirect: open G:\audio.rpf
23:45:52.378  redirect G:\audio.rpf -> E:\...\mods\rpf\audio.rpf    ← IAT 层，计 1
23:45:52.379  file hook: open [audio] E:\...\mods\rpf\audio.rpf
23:45:53.299  kernel32 hook: 1084 opens seen, 2 redirected to rebuilt RPF   ← 同一次 open，计到 2
```

**一次 open、两次计数** ⇒ 双重定向成立。后果：

- 功能：**无害**（第二次只是把同一路径再交给真实 API 一次，没有第二个句柄、没有第二次读）；
- 可观测性：`REDIRECTS` 与「稳定 4 redirected」这个「正常值」全是假的，排查时容易误判；
- 多余副作用：给已重定向的句柄再加 `FILE_SHARE_READ|WRITE|DELETE`。

建议补丁（**未应用**，避免改动他人正在构建的 loader；改动仅影响计数诊断）：

```rust
// kernel_hook.rs::rebuilt_path_for_host 开头
let rd = crate::filehook::redirect_dir().to_string_lossy().to_ascii_lowercase();
let normalized = normalize(host_path);
if normalized.starts_with(&rd) {           // already pointing at a rebuilt file
    return None;                           // pass through, do not count again
}
```

（需要把 `redirect_dir()` 提升为 `pub(crate)`。）

### 3.3 有没有「双读」：没有

| 可能成因 | 代码事实 | 判定 |
|---|---|---|
| IAT 槽 + kernel detour 各 open 一次 → 两个句柄 | 两层都只在命中时调一次原函数，且第二层命中后目标路径不变 → 一个句柄 | 无双开 |
| `fallback()` 打不开重建文件时回退原版 | 只在 `INVALID_HANDLE_VALUE` 时触发并写日志，当前日志 0 次 | 未触发 |
| `ReadFile` thunk 重入 | HLE 调到的是 `kernel32!ReadFile`，我们**没有** inline hook 它；IAT thunk 只调原函数一次 | 无 |
| `voice_map` 二次替换 | `voice_map.txt` 0 条，`lookup()` 无调用点 | 无 |
| 一次读被记两遍 | capture 里 `(path,offset)` 重复 = 0（1,347 行） | 无 |

**loader 不可能让游戏把同一段音频播两遍**——它最多给错内容，不能给「多播一次」。
这条线索到此为止。

### 3.4 同一套代码结构解释了 capture 为什么瞎

- `kernel_hook.rs` 只 inline hook 了 `CreateFileW`，**没有** `ReadFile`；
- `filehook.rs::read_file` 只挂在游戏 IAT 的那一个槽上；
- detour 里**不调用** `note_open()`（注释明说 detour 里不许 log），所以 HLE 直接 open 的句柄
  根本不进 `FILES` 表 → 后续读即便经过某个钩子也认不出路径；
- 结论：要看见语音读取，必须「**inline hook 读路径 + detour 里静默登记句柄**」，
  或在 loader 之外采集（§5 的 Procmon）。

---

## 4. 修复方案（按风险排序）

### 4.1 (a) 「对这批条目逐条重转 + 随机化」——**改成「只修 2,190 条错位流」**

原本的写法是「整批重转 + pitch/protect 微扰」，现在按 §2.6 改口：

**不要随机化。** 随机化只是让两遍"略有差别"，两遍照样播，用户的症状一点没消。
真正的问题是 **2,190 条流的内容是错的（装成了同 bank 里往后第 1–4 条流的音频）**，
要修的是内容。

三条可选修法，按风险从低到高：

| 方案 | 做法 | 代价 | 风险 |
|---|---|---|---|
| **A. 回滚这 2,190 条**（推荐先做） | 从正版提取里取出这 2,190 条的原始音频，放回模组树 repack | 不需要模型；只需要 2,190 条原版 opus（`probe2/gen_scr_conv/<容器>/…` 现成）；repack 一次 | **低**。副作用是这 2,190 处会听到原版 Lucia 声（占 7 个 scripted 容器 2.28%），但「同一句两遍」消失 |
| B. 重训后重转这 2,190 条 | 用新模型（另一条线程正在训 `mandy5s2`，见进程 `core.py train --model-name mandy5s2`）只转这 2,190 条 → repack | 中（模型就绪后只需转 2,190 条） | 中 |
| C. 从邻近条目"借"音频 | 不可行 | — | 借来的还是别人的句子，等于换个位置继续错 |

方案 A 的具体做法（只重建模组归档，不碰正版）：

**① 树路径已验证**（`vicerpf mod check` 0 errors）——模组树按游戏包布局，形如

```
<tree>/pack/story000/story000.rpf/audio/sfx/story000.speech.scripted.ac.rpf/<bank>/<NNN_hash>.opus
```

`GAME` 参数要传 `E:\GAME\GTA6\GTA6.Xbox.v1.0.2.1-CYBERLEEK`（真正带 `pack\` 的游戏根），
不是 `vodka-win64`——后者会报 *not in a folder named as an archive … of the game*。

**② 步骤**

```bash
GAME="E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK"
EXE="$GAME/game_scarlett_master.exe"
TREE="work_replay/fix_tree"
# 1) 备份现有重建归档（两个文件，46 GB，硬链接注意别用 -L 复制错）
#    cp --reflink=never 或 robocopy /COPYALL 到另一块盘
# 2) 按清单建树：第 1 列 story000.speech.scripted.<x>.rpf\<bank>\<file>.opus
#    从 probe2/gen_scr_conv/<x>/ 取同名「正版」opus，写到
#    $TREE/pack/story000/story000.rpf/audio/sfx/<容器名>/<bank>/<file>
# 3) 干跑校验
./tools/vicerpf/vicerpf.exe mod check --exe "$EXE" "$GAME" "$TREE"
# 4) 增量打包进 loader 的 rpf 目录
./tools/vicerpf/vicerpf.exe mod pack --exe "$EXE" --out "vodka-win64/mods/rpf" "$GAME" "$TREE"
# 5) 复验
python -I work_replay/tfdesc.py probe2/gen_scr_conv/ac --workers 8   # 若只改了 ac 之外的可跳过
python -I work_replay/content_check.py <x> inst_<x>_conv              # sim_self<0.5 应归零
```

> 清单可执行性已核：2,190 条的**正版源文件全部在位**
> （`probe2/gen_scr_conv/<x>/story000.speech.scripted.<x>.rpf/…`，0 缺失）。
>
> 两个坑：`vicerpf mod pack` 是**增量**替换（树里没有的条目保留归档现状，所以必须显式把这
> 2,190 个文件放进树里，不能只删）；`mandy-totalReplace-delivery\mod` 现在是空的（上一轮已清），
> 所以这次只放这 2,190 个文件，不要整树重打包。归档与游戏目录是**硬链接**，重打包前先确认
> 链接状态，否则会在游戏目录里留下旧副本、被 loader 之外的东西读到。

### 4.2 (b) 「loader 双读」——已证伪，只剩整洁性修复

§3.3 逐条排除。唯一可改的是 §3.2 的「已重建路径不再二次匹配」，它只影响计数，与重放无关。
好处是让 `kernel32 hook: N redirected` 变成可信指标，后续排查不再被骗。

### 4.3 (c) 「调度本来就播两条 → 改 conversations」——**不可行**

1. `audio/conversations_story000.rpf` 是 `.zmt`，**归档级零改动已确认**；改它需要 `.zmt` 的
   读写能力，而本机 `vicerpf` 只把它当不透明条目（`convert` 不认 zmt），没有工具链；
2. 改对话定义会动到**时长/字幕/镜头/口型同步**，直接违反项目约束「台词文本与配音演出不变」；
3. 如果那两条是「同一句话的两个**合法**语料变体」（不是调度 bug），删一条等于删掉一句真台词，
   比现在更糟，且只对这一段生效、无法验证没伤到别处；
4. 归档 diff 已经是 0 added / 0 removed / 15,615 changed 的纯内容替换基线，一旦改 `.zmt`
   就要重建这条基线。

### 4.4 「转换尾部多 49 ms 静音」要不要裁？——**不裁**

- 量级：`+2,361 samples @48 kHz ≈ 49 ms`，`tail_rms ≈ 0.0002`、`head_rms ≈ 0`，是真静音；
- 用户描述的间隔是「短停顿」（几百毫秒级），49 ms 补不出这种听感；
- 成本：裁它必须**解码 → 切 → 重编码**全量条目（模型已丢失，不能再走一次 RVC），
  等于对 4 万条做一次有损再编码 + 重打包 + 重校验，风险远大于收益；
- **例外条件**：如果 §5 量到两次读取的间隔只有 ~50–100 ms（几乎连着播），那 49 ms 就有意义，
  届时只裁被定位到的那几条（按原版样本数裁剪 + 重编码，单条验证）。
- 另外一个已量到的事实校正：**不是所有条目都 +49 ms**。player 全库 97,660 条配对里
  时长差中位数 **0.0 ms**、均值 −7.5 ms——只有被转换的那 14,976 条更长。

### 4.5 推荐路径（按顺序）

1. **先做 §4.1 方案 A（回滚这 2,190 条）**——它不依赖模型、不依赖运行时证据、可回滚，
   而且是目前唯一「内容和原版语义一致 + 不会让同一句播两遍」的修法。做完直接进游戏听那一段，
   这就是目标验收 3 的销账动作；等 `mandy5s2` 训完再用方案 B 把这 2,190 条重转成 Mandy 声
   （两步不冲突，B 是在 A 的基础上把音色补回来）；
2. **同时补运行时证据**（§5）：用来回答「如果回滚后还重复，那第二条到底是哪来的」。
   按判读表分三支：同一条被播两次 → 调度侧（不可改，只能接受/绕开）；
   两个不同条目 → 继续局部改；两条都看不见 → 走 §5.4 功能标记法；
3. 顺手把 §3.2 的计数补丁 + §3.4 的读钩子补上，让下一次采集有眼睛。

顺序的理由：方案 A 的证据（§2.6）已经足够强（2,190 条、模式跨 7 个容器一致、
player 库 97,659 条里只有 9 条同类），而运行时采集还要改代码/装 Procmon、
要用户进游戏跑一趟；先修再验，比先验再修少一次往返。

---

## 5. 游戏内复现步骤（用户自己跑）

> 结论先说：**「只对 speech 容器开 capture_dump」这条路是死的**——`capture_dump()` 和
> `note_read()` 是同一个入口，读看不见，dump 也不会触发。上次被 bk2 视频占满配额（caller RVA
> `0x314186`）只是表象，真问题是入口根本不在语音读路径上。

### 5.1 一次性准备（约 2 分钟）

```bash
cd E:\GAME\GTA6\mandy-totalReplace
EXE="E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/game_scarlett_master.exe"
# 1) 条目表（offset -> 条目名），后面所有分析都靠它
tools/vicerpf/vicerpf.exe ls --json --exe "$EXE" \
    "E:/GAME/GTA6/vodka-win64/mods/rpf/pack/story000/story000.rpf" \
    > work_replay/story000_entries.jsonl
# 2) 清空旧日志与 capture（务必先退出游戏）
bash scripts/rotate_logs.sh
```

`mandy-voice.ini` 保持现状即可（`capture=1 / capture_dump=0 / log_reads=500000 / verbose=1`）。

### 5.2 采集（二选一，推荐 A）

**A. Procmon（零改动，能看见 loader 看不见的读）**

1. 以管理员运行 Process Monitor；
2. Filter：`Process Name is game_scarlett_master.exe` → `Operation is ReadFile`
   （再加一条 `Path contains .rpf`，或第二组 `Process Name is vodka.exe`）；
3. 开始捕获 → 进游戏，**从「银行开户任务结束后、那段对话开始前」的存档进**，走完整段对话；
4. 退出游戏 → 停止捕获 → `File > Save > CSV (comma separated)` →
   存成 `E:\GAME\GTA6\mandy-totalReplace\work_replay\capture.csv`。

**B. loader capture（对照组）**：同一段流程照常跑，结束后 `bash scripts/rotate_logs.sh`。

### 5.3 分析（一条命令，我来跑也行）

```bash
python -I scripts/analyze_procmon.py work_replay/capture.csv \
    --entries work_replay/story000_entries.jsonl
```

输出会告诉你三件事：`speech entries touched` 是不是 0、每个 speech 容器的读取 burst、
以及每次 burst 覆盖的字节区间。

**判读表**

| 现象 | 结论 | 下一步 |
|---|---|---|
| `speech entries touched = 0`，但游戏确实播了 | 读路径是 mapping / DirectStorage，Procmon 也看不见 | 走 §5.4 |
| 两次 burst 命中**同一个条目、同一字节区** | **同一条流被播两次** → 调度侧 | 不可改，只能绕 |
| 两次 burst 命中**两个不同条目**，时长相近 | **两条不同条目**（同句两个版本） | 局部改其中一条 |
| 只看到一次 burst，但听到两遍 | 第二遍来自内存缓存 | 检查该 bank 是否被预载 |

### 5.4 功能标记法（最终判据，不依赖任何 I/O 可见性）

1. 从 §5.3 定位到的候选条目（或按 bank 二分）里挑一条；
2. 把它的音频替换成 **0.5 s 1 kHz 蜂鸣**（或用静音），`vicerpf mod pack` 增量打包；
3. 进游戏听同一段：
   - 只有一遍变成蜂鸣 → **两条不同条目**（数据侧，可局部修）；
   - 两遍都没变 → 播的不是这条，换候选；
   - **两遍都变成蜂鸣 → 同一份数据被播两次**（调度侧）。
4. 验证完把原样恢复（`vicerpf mod pack` 树里必须有原文件，否则会保留蜂鸣）。

代价：每次重打包几分钟 + 一次进游戏；但它不受任何 hook 限制，是能给出终局答案的办法。

---

## 6. 本轮产物与复现

| 文件 | 用途 |
|---|---|
| `work_replay/neardup.py` | 提取 40 维包络 + 时长，统计近似对 |
| `work_replay/paircount.py` | 配对集合差分（新增/消失/保留） |
| `work_replay/tfdesc.py` | 32 维包络 + 16 频带平均谱（节奏 vs 音色分离） |
| `work_replay/pairtest.py` | 同字候选对的音色变化（genuine vs installed） |
| `work_replay/content_check.py` | 分片错位检验（对角带 vs 偏移带） |
| `work_replay/level_diff.py` | 逐条电平审计（静音↔可听） |
| `work_replay/map_reads.py` | 把 capture/log 读取归因到条目 |
| `work_replay/extend_containers.sh` | 把 gi/su/df/mo/vx 容器从已安装归档抽出→转 opus→跑 content_check |
| `work_replay/rollback_streams.tsv` | **修复清单**：2,190 条错位流（name/container/sim_self/sim_best/shift） |
| `work_replay/story000_entries.jsonl` | `story000.rpf` 的 763 条 offset/size 条目表 |
| `scripts/analyze_procmon.py` | **新**：把 Procmon CSV 归因到条目，按 burst 汇报 speech 读取 |

跑一整套（player 全量，约 25 分钟）：

```bash
PY=C:/Users/Johnn/.conda/envs/mandy-rvc/python.exe
# player 库（近似重复 + 音色 + 电平 + 错位）
$PY -I work_replay/tfdesc.py probe2/genuine_conv --workers 10
$PY -I work_replay/tfdesc.py probe2/inst_conv   --workers 10
$PY -I work_replay/paircount.py   genuine_conv inst_conv
$PY -I work_replay/content_check.py genuine_conv inst_conv
$PY -I work_replay/level_diff.py  genuine_conv inst_conv
# 7 个 scripted 容器（含 §2.6 的 2,190 条错位名单）
bash work_replay/extend_containers.sh        # gi/su/df/mo/vx，约 8 分钟
$PY -I work_replay/tfdesc.py probe2/gen_scr_conv/ac --workers 8
$PY -I work_replay/tfdesc.py probe2/inst_scr_conv     --workers 8
$PY -I work_replay/content_check.py ac inst_scr_conv
```

---

## 7. 未决 / 边界

1. **运行时证据仍缺**（§5）——这是本目标唯一未销账的环节，且必须用户自己进游戏跑一次。
   §2.6 的 2,190 条只证明「内容被写错了」，没证明「游戏把它播了两遍」。
2. `script.rpf` 的 107 个被改条目**替换正确性未验证**：已把 installed 的 206 个 `.awc`
   容器抽到 `work_replay/inst_script_raw`（52.6 MB，本轮清理时删掉了），但 `vicerpf convert`
   对这批**无名 bin**（`type (none)`）不认，需要先 `vicerpf repack` 包成临时 RPF9 才能转。
   若 §5 指向 script 容器，这一步要补。
3. §2.6 的根因**没有定位到代码**：`work/audio` 的 AWC 提取脚本（审计里叫 `tools/rpf9/awc_batch.py`）
   本机不存在，所以「为什么恰好是每个 bank 的第 0 条流被写成后面第 k 条」只能给出特征描述
   （每 bank 恰好一条、几乎都是 `000`、位移 1–4、时长带上 +49 ms），无法给出代码级证明。
   不影响修复（回滚名单是按结果选的，不依赖根因）。
3. 音色度量是 16 频带平均对数谱，粒度粗；换成 MFCC/说话人嵌入会把 §2.5 的 +0.100 量得更准，
   但不会改变方向结论。
4. `content_check` 已用 `--max-bank 6000` 跑满 player 全量（97,659/97,779，另 120 条解码失败
   已跳过）：`sim_self<0.5` 只有 **9 条**，但其中 9 条也带错位标记 —— 这 9 条的名字与
   `shift` 在 `work_replay/content_genuine_conv_inst_conv.csv` 里，量级不足以解释系统性症状，
   本轮未深挖。
5. 本轮未修改任何游戏归档、未重建 loader、未改动 `source/loader/src/*`（§3.2 补丁以 diff 形式给出）。
