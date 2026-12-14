# 推送记录 — v2.0.0 (2026-12-14)

- 本地 commit：`ce7bb125d893437023459e537a499e3a6f744164`
  （`v2.0.0 final delivery: mandy6 full conversion, replay fix, model files via LFS`）
- 分支：`main`（基于 v1.0.1 `a5549d581b93b3e9b58224c38765fea2374213a4`，远端 push 前无领先分叉，fetch 后 `origin/main` 与本地基线一致，未 force push）
- 内容：86,776 files changed（48,569 `.opus` + 模型 LFS + 文档/脚本）；LFS 对象：
  `mandy6.index`（852bd7f3ee…）、`mandy6_final.pth`（ce205cca0d…）

## push 结果

两次 `git push origin main` 均在客户端 600s 超时内未返回（仓库含约 955 MB loose 文件 + 223 MB LFS，
慢速上传）；两次后 `git ls-remote origin main` 仍为 `a5549d581b93b3e9b58224c38765fea2374213a4`，
即**推送未成功，远端仍在 v1.0.1**。未做第三次重试（按任务上限 2 次）。

本地状态完好：commit `ce7bb12…` 已生成，工作区干净，续推只需在网络顺畅时执行：

```bash
cd E:/GAME/GTA6/mandy-totalReplace-delivery
git push origin main
git ls-remote origin main   # 应为 ce7bb125d893437023459e537a499e3a6f744164
```

推完后请把远端核验结果补进本文档。

## 同步清理（2026-12-14）

- 已删自己建的临时归档 `_step1_out/_step2_out/_step3_out`、`_step*_game`、`_genuine_game`、`_chain_game`（各约 19 GB）。
- 已删 `work_stage2/story000_stage2.rpf`（约 20 GB，用户授权；阶段3 文档记录完好）。
- 未动：`modstaging/` 成品（story000 md5 仍 `8b611ea1…`）、运行实例归档、loader。
- E: 可用空间：清理前约 36 GB → 清理后约 109–111 GB。
