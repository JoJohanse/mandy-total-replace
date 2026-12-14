# 推送记录 — v2.0.0 (2026-12-14)

## 结果：成功

- **远端 `main`**：`092489fe84bd97f10b740e926bab3c150ab34c76`（含本文件的最终提交；`git ls-remote origin main` 实测）
- 内容提交（13 块推送的最后一个）：`0ae830a3baaa84d421608354b537a381f16cff8b`
- **本地 `main`**：同一 commit；最终 tree `e7c1ed5247d8378a12fda4d30259c51ce5cf2f16`
  （与重建前的 v2.0.0 交付树 `backup/v2.0.0-orig` 完全一致，`git diff --stat` 为空）
- 分支：`main`，基于 v1.0.1 `a5549d581b93b3e9b58224c38765fea2374213a4`；
  **未 force push**、未覆盖他人提交（远端 v1.0.1 之后只有本次自己的提交）
- 工作区干净；`.portwatch` 未改动（`portwatch-verify-l4lbqujcpcv2`）

## 提交链（为什么不是一个大提交）

单次 `git push` 上传约 500MB 时被 GitHub 以 `HTTP 408` 中断
（`send-pack: unexpected disconnect while reading sideband packet`）。
实测链路：代理 `127.0.0.1:7890` 单连接约 250–450 KB/s；直连约 190 KB/s 且大文件常被重置
（`curl 55 Send failure: Connection was reset`）。2 路并发走代理可用（合计约 900 KB/s），
但同一分支不能并发更新，且 GitHub 的 pack 协商不会复用临时分支上的对象
（并行推 `refs/heads/tmp-*` 后，`main` 仍会重传 49,011 个对象）——因此最终采用
**分块提交 + 逐块快进推送**，每块约 60MB，每次 2–5 分钟：

| # | commit | 内容 |
|---|---|---|
| 0 | `f082caa1f` | 非 audio 部分：loader ini、scripts、docs、模型（LFS）、删除 v1.0.1 audio 树 |
| 1 | `ed90a6fe` | `speech.scripted.ac` 前 6,754 条（约 124MB） |
| 2–13 | `058b5b2d3` … `0ae830a3b` | 每块约 60MB：`speech.player`、`scripted.ac/gi/pr/su/df/mo/vx`、`script`、`cutscenes`、`syncscenes`、`restofworld` |

推送脚本：`work_delivery/push_sequential.sh`，日志 `work_delivery/push-seq.log`
（第 13 块第一次遇 `curl 55` 重置，脚本自动重试一次后成功）。

## 模型文件（Git LFS）

`mandy6.index` 169.5MB 超过 GitHub 单文件 100MB 限制，`gzip -9` 后仍 157.6MB，故启用 Git LFS
（`.gitattributes` 中 `*.index` / `*.pth`）。`git lfs push origin main` 先单独完成
（2 个对象 / 233MB），远端已有对象时秒过（`0 B/s`）。clone 后需 `git lfs pull` 取实体文件；
游戏运行不需要模型。

## 磁盘

推送前的临时归档（`_step1/2/3_out`、`_genuine_game`、`_chain_game`，各约 19GB）与
`work_stage2/story000_stage2.rpf`（约 20GB，用户授权；阶段3 文档记录完好）已删除，
E: 可用从约 8GB 恢复到 100GB 以上。`modstaging/` 成品未动（`story000.rpf` md5 仍
`8b611ea13390a5e219b052d05a7641a0`），运行实例归档未动。

## 远端临时分支

预上传用的是 `refs/heads/tmp-g*` / `tmp-h*`，全部在推送完成后删除（见下方清理命令）。

## 核验命令

```bash
git ls-remote origin main    # 应为 092489fe84bd97f10b740e926bab3c150ab34c76
git ls-remote origin 'refs/heads/tmp-*'   # 应为空
```

## 可选的后续（非必须）

若希望提供一站式下载（不想让用户逐块 clone + `git lfs pull`），可在 GitHub 上建一个 Release，
把 `story000.rpf` / `story000_restofworld.rpf` 的 SHA-256 与安装说明放进去（成品归档本身约 20GB，
GitHub Release 单文件上限 2GB，需要分卷或外部存储）。本次未做。
