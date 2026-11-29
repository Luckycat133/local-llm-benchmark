# 项目 AI 配置恢复

仓库：<private-repo-url>/local-llm-benchmark （私有，需要当前账号的访问权限）。默认分支 main。

本次保存项目入口 AGENTS.md / CLAUDE.md / GEMINI.md、.agents 路由与规则、skills 真源、.agents/.codex/.claude 的相对发现链接以及 .codex/hooks.json 和 .codex/hooks/ 源码。客户端全局配置另从全局迁移包恢复；不要把这些项目 Skill 正文再塞回全局包。

## 接手 AI 的操作

1. 将本仓库 clone 到目标项目路径；已有完整项目目录时，先比较本地改动，再合入本仓库 main 的配置，保留实验原始证据。不要直接覆盖或清理现有目录。
2. 核对相对符号链接均指向本仓库 skills 下的真实文件，读取 AGENTS.md；本次配置来源审计的 45 个唯一文件均已纳入 Git。以实际远端提交和文件内容为准。
3. 恢复 Codex Hook 时要同时保留同仓 `.codex/hooks/session_start.py` 与 `.agents/rules/project-context.md`，脚本使用 Python 标准库读取这份提示。阅读定义后在客户端 /hooks 审查；不要复制其他机器的 trust hash。文件存在不代表原生客户端已启用或事件已触发。
4. 验证对应 IDE 的项目指令/Skill 原生发现，再记录 Hook 事件结果。迁移包里的全局设置、认证和 MCP 是独立层。

本次没有上传评测执行代码、模型权重、原始实验数据、runs、artifacts、前端产物、虚拟环境、浏览器数据或缓存；本仓库不是完整评测项目备份。技能中的项目文件链接和评测命令可能需要先恢复原完整项目代码/数据。不要因 clone 成功就宣称评测可运行；本轮未启动模型或运行实验。
