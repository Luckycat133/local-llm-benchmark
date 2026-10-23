# 02 产品落地页：独立恢复验收记录

## 结论

- 成品工作区可以独立构建，生产构建通过。
- 冻结规则功能检查：12/12，通过率 100%。
- 人工视觉评分：84/100。
- 浏览器控制台：0 error，0 warning。
- 390×844 移动端存在约 30px 横向溢出；菜单、购买按钮、颜色切换和订阅成功反馈可用。

## 视频

- 已恢复 5K 录屏：`runs/02-product-landing-local-0731-q8-max-20260823-105946/full-run-5k-crf18-recovered.mov`
- 参数：5120×2880、30fps、68395 帧、2254.53 秒（约 37 分 35 秒）。
- SHA-256：`af6bef26d1ca9a786dcba383bab98dbe8c94e17258f15129fb785fc3a728aadd`
- 录屏可正常解码，画面主要是 Claude Code 初始化、等待状态和 mactop 数据，作为等待与功耗素材。

## 评分文件

- `scored-artifacts/scorecard.json`
- `scored-artifacts/desktop-1440x900.png`
- `scored-artifacts/mobile-390x844.png`
- `mobile-menu-open-390x844.png`
- `mobile-page-facts.txt`
- `mobile-overflow-elements.txt`

## 基础设施修复

- Agent 流改为独立进程组运行；不设置 Agent 超时。
- crouter 主进程退出后，才清理工具遗留的后台进程，避免评测永远卡住。
- 录屏停止后会等待进程真正退出，确保视频索引写入。
- Playwright 关闭只设置清理阶段的 5 秒边界，不影响模型或 Agent 运行时间。
