# GitHub Release v2.0.0 记录 — 2026-12-15

## 结果：已发布（补全说明 + 资产）

v2.0.0 Release 在 2026-12-14 已存在并已正式发布（非 draft），但当时 body 只有
GitHub 自动生成的 “Full Changelog” 一行，且没有任何资产。本次在不重建 tag / Release 的前提下补齐：

- **Release**：`v2.0.0`，id `481822819`，draft=false，prerelease=false
  - html_url：https://github.com/JoJohanse/mandy-total-replace/releases/tag/v2.0.0
  - created_at 2026-12-14T14:54:47Z，published_at 2026-12-14T15:01:23Z
- **tag `v2.0.0`**：轻量 tag → commit `3d9a033eca60f95ed206faf4037dbae4139fa3a9`
  （核验时 = 远端 `main` HEAD，与本地 `HEAD` 一致；本文档的提交使 `main` 在其后前移，tag 不动）
- **说明（body）**：中文 + 英文，包含 v2.0.0 变更摘要（mandy6 全量转换 35,689 条流、
  修复 2,190 条重放错位流、移除 v1.0.1 的 541 个 cutscene 静音 stem 旧方案、
  `mandy6_final.pth` timbre 0.9442 vs 旧 baseline）、醒目备份警告与可复制 PowerShell
  备份命令（`Copy-Item` 两个 `.rpf`；说明 `install.ps1` 自动备份到 `<game>\mandy-voice-backup\` 但仍请自备）、
  Git LFS 说明（`git lfs pull`，游戏运行不需要模型）、关键 md5 校验值表（5 项）、安装步骤。
- **资产（release assets）**：
  | 名称 | 大小 (B) | asset id | state |
  |---|---|---|---|
  | `checksums.sha256` | 8,402,793 | 883655336 | uploaded |
  | `README.md` | 10,977 | 883656120 | uploaded |

  说明：`checksums.sha256` 实际大小 8,402,793 B（约 8.0 MiB），上传顺利；附带 `README.md` 作为安装说明。
  未上传约 20GB 的归档（超 GitHub 单档 2GB 限制）和 ~955MB 的 audio 树。

## 核验方式

- `GET /repos/JoJohanse/mandy-total-replace/releases/tags/v2.0.0` 返回 200，id / draft / prerelease /
  html_url / assets 列表如上；body 长度 3562 字符，关键词（35,689；2,190；541；0.9442；5 个 md5 值；
  Git LFS；Copy-Item；mandy-voice-backup；install.ps1）逐项命中。
- `GET /repos/.../git/ref/tags/v2.0.0` 返回 `type=commit`，sha 与 `git ls-remote origin main`、
  `GET .../git/ref/heads/main` 均为 `3d9a033eca60f95ed206faf4037dbae4139fa3a9`。
- 两份资产 `state = uploaded`，存储大小与本地文件字节数一致。
- 全程未在输出中打印 token 或带凭据的 remote URL。

## 可见的公开链接

- Release：https://github.com/JoJohanse/mandy-total-replace/releases/tag/v2.0.0
- 资产：https://github.com/JoJohanse/mandy-total-replace/releases/download/v2.0.0/checksums.sha256
  、https://github.com/JoJohanse/mandy-total-replace/releases/download/v2.0.0/README.md

## 备注 / 未做

- 未重建或移动 tag；未新上传模型文件（模型在仓库中走 Git LFS）。
- Release 归档本体（story000.rpf ~20GB）不在本 Release 内，完整交付通过仓库 main 分支提供。
