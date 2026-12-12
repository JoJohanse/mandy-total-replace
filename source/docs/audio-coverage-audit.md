# 全量音频审计结果（2026-12-12）

用户要求：找出所有需替换的露西亚音频，以及曼迪音频训练数据。
三个独立只读审计（Explore/oracle）交叉核对后的结论。

## A. 露西亚音频：已替换 vs 未替换

### 已转换（16,263 条）
- `work/audio/streams_lucia_story_final.csv`: 15,355 行，15,336 条有 WAV 并转换（19 行无源 WAV）
- `work/audio/streams_lucia_vofx_final.csv`: 927 条全部转换
- 转换 WAV：`work/converted/lucia_story/` + `work/converted/lucia/`
- 导入归档：`audio.rpf` + `pack/story000/story000.rpf`（已重建并硬链接到游戏目录）
- 内容主要是 `lucia_ai_main_*` 游戏内对话银行

### 实际存在的露西亚音频（约 24,200 条独立流）
- dialogue_links.json：27,481 条 Lucia 链接，24,272 条带音频，23,804 个唯一 stream_id
- 全 links 并集：24,198 个唯一 Lucia stream_id（24,186 story000 + 8 audio.rpf + 4 story000_restofworld）

### 未替换（约 7,900+ 条，33%）
根本原因：最初提取用文件名关键词 `lucia` 筛选银行，只有文件名含 "lucia" 的银行被提取（136 个）。按场景命名的银行全被跳过。

| 优先级 | 类别 | 数量 | 位置 | 说明 |
|---|---|---|---|---|
| 1 | 过场动画 CS*/CSC*/CSS* | ~2,000 波 / 2,099 链接 | `story000.rpf` 过场银行 + `work/audio/cutscene/story_speech_2068.rpf`（242MB，2068 banks/6858 streams，2464 匹配 Lucia） | 0 条转换；CSS 100% 未变，CSC 99.6% 未变；混合声道 c/l/r/ad，c 才是对白 |
| 2 | 场景命名银行（IE/SFH/BIL/PTFR/FLOW/BAN/ROB/CON/HO/AIR/MNY/CLB/INT/COM/CTI/MTL/ANT/COA/VR/SCV/FT…） | ~8,000 条 | `story000.rpf` | 文件名不含 lucia，全未提取 |
| 3 | audio.rpf 非 lucia 命名 VOFX | 8 条 | `audio.rpf` | CSC_ECO_FINALAU_ABNM_01 等，0/8 转换 |
| 4 | story000_restofworld.rpf | 4 条 | 独立归档 | 完全未处理 |
| 5 | 3,209 条无音频块的 Lucia 字幕链接 | 无音频 | — | 无法替换，仅字幕关联 |

未覆盖的 Lucia 对话家族 top（from dialogue_links）：
IE 3561, SFH 2153, BIL 1581, PTFR 1530, FLOW 1193, BAN 1131, CI 905, ROB 879, CON 874, HO 819, AIR 805, MNY 787, CLB 776, INT 747, COM 683, CTI 540, MTL 535, ANT 417, COA 316, VR 298, SCV 143, FT 134
（与过场类别部分重叠）

修复方向：按 speaker（hash 803581780 / label 2fe5af54）从 dialogue_links.json 重新选取银行，而不是按文件名关键词。工具：`tools/rpf9/story_inventory.py` + `awc_batch.py` + `voice/scripts/convert_banks_concat.py` + vicerpf pack。

## B. 曼迪训练数据

### 已有且已用于 mandy3 模型（16.16 min）
- `work/audio/mandy/wav/`: 174 条 / 647.03s / 10.78min，干净 gameplay 对白（所有 174 个 mandy 标注 wave 全部已提取）
- `work/audio/mandy_extra/wav/`: 167 条 / 322.57s / 5.38min，ambient speech（10 条 vocal_fx 9.13s 偏非语音）
- 训练语料：`voice/datasets/mandy3/raw/` 341 WAV（a_174 + b_167），48kHz
- 预处理：`voice/datasets/mandy3/prep/prep_report.json` 341→303 切片 / 927.16s / 40kHz
- 最终模型：`voice/models/mandy3/mandy3_final.pth` = e75，md5 290c70959b10da97，sample_rate 40000
- 音色指标 mandy2 0.953 → mandy3 0.946（改善有限），e100 过拟合回退

### 可用的额外曼迪音频
| 来源 | 数量 | 时长 | 状态/建议 |
|---|---|---|---|
| `work/audio/wav/mandy/arch153_*` | 55 | 3.11 min | 已解码，与已用无 PCM 重叠，可靠新增 |
| `work/audio/wav/mandy/arch170_mandy_ai_main_*` | 167 | 5.45 min | 与 mandy_extra 167 条疑似同源不同解码，需逐条波形/文本去重后才可用 |
| `work/audio/mandy/mandy_banks.csv` 其他 MANDY bank（archive 214 ig5/ig7 scripted 等 15 个） | 未提取 | 估计 < 分钟级 | 需从 RPF 导出 AWC |
| `work/audio/cutscene/story_speech_2068.rpf` c 声道 | 未知 | 可能十余分钟 | 无 speaker 标签，需人工筛 Mandy + 分离，质量/归因风险最高 |
| 83 条伪候选（共享 bank 误关联） | — | — | 说话人实为 bert/Jason，不可用 |

结论：已标注干净 Mandy 对白已全部用尽（174/174）。真正干净新增约 3 min（arch153），加上去重后 arch170 可能再有一些，距 30+ min 目标仍差约 14 min。音色变化不够不是参数问题，而是数据量 + RVC 检索式架构的天花板。后续方向：补数据（过场 c 声道挖 Mandy）或换 kNN-VC/GPT-SoVITS 小样本架构，而非加 epoch。

## D. 过场音频技术更正（2026-12-12 后续深度审计）

早期审计说"过场银行是混合 c/l/r/ad 声道、替换复杂"——这个说法只对了一半，现已更正：

1. **CS*/CSC*/CSS* 对话（2,002 stream ids，1,421 banks）其实是单声道 per-line 流**（flags `0xFF020001`，48kHz mono Opus），不存在混合声道问题，可直接用现有 awc 流程提取/替换。`story_speech_2068.rpf` 里另 2,465 个 Lucia 流同理。这批约 4,467 条是"容易做"的部分。
2. **真正多声道的是另 443 个 bank**：`audio/sfx/story000.cutscenes` 嵌套归档，flags `0xFF250001`，每 bank 一个 0x48 tag 多流（c/l/r/ad/music 等，4-8 子流，c 总时长 670.8 分钟）。`c` 是独立 mono stem（与 l/r/ad 相关性 ~0），无需音频分离，只需 packet demux —— 已验证可行。
3. 难点不在声道分离，而在**单句时间定位**：2,441 条 Lucia 过场台词里，834 条有 bank clock（可直接切，8% 与其他说话人重叠），1,172 条有 bank 但无 clock（能量对齐失败，中位误差 54.5s），435 条无 bank 无法定位。
4. 深度审计给出了可用脚本 `tools/rpf9/cutscene_dialogue_extract.py`（channel/lines/stream 三个命令，在真实数据上验证过 demux 与 3 个样本的窗口），但**它是只读 agent，没有落盘**。脚本全文在 agent 报告里，可复制保存。
5. 更正：`audio-coverage-audit.md` 第 24 行附近"cutscene 混合声道 c/l/r/ad 需只处理 c"——准确说法是多数 CS 对话是单声道；仅 story000.cutscenes 的 443 bank 是多声道且 c 为独立 stem。

## C. 当前交付状态（诚实）
- 模组技术上可运行：无崩溃、无 dstorage zlib 失败、kernel hook 4 次重定向、story000 持续读取
- 但内容层面：只覆盖约 67% 露西亚音频；过场动画基本未替换；Mandy 数据 16min 不足
- 用户听感"音色没变化"是合理的：若听的是过场动画或未覆盖的银行，本就没替换；即便听的是已覆盖部分，模型相似度也有限
