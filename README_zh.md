# Ossify

Ossify 是一个面向开源发布整理的工具包，当前同时提供两个版本：

- **Claude Code 版本**
- **Codex 版本**

其目标是把“个人可运行”的项目整理为“适合在 GitHub 上公开发布”的开源仓库，包括安全审计、结构整理、缺失文件补齐和发布前检查。

## 功能概览

- 审计密钥泄露、`.env` 被跟踪、个人路径、供应商硬编码等问题
- 生成或补齐 `README.md`、`LICENSE`、`.gitignore`、`CONTRIBUTING.md`
- 生成 shields.io 徽章
- 推送 GitHub 前执行最终安全检查
- 可选生成 Logo 与社交预览图

## 双版本结构

### 1. Claude Code 版本

位置：

- [`claude-skill/ossify.md`](./claude-skill/ossify.md)

该版本适用于 Claude Code 的 Slash Command 风格工作流。

### 2. Codex 版本

位置：

- [`codex-skill/SKILL.md`](./codex-skill/SKILL.md)
- [`codex-skill/agents/openai.yaml`](./codex-skill/agents/openai.yaml)

该版本适用于 Codex 的 Skill 目录结构与调用方式。

## 共享脚本

两个版本共用同一套核心脚本能力：

- `audit.py`：安全与发布准备审计
- `badges.py`：徽章生成
- `git_check.py`：`.gitignore` 与密钥泄露检查
- `logo_gen.py`：AI Logo 生成

## 安装方式

### Claude Code

将 Claude 版本复制到 Claude Skill 目录：

```bash
cp claude-skill/ossify.md /path/to/your-project/.claude/skills/
```

### Codex

将 Codex 版本复制到用户级 Skill 目录：

```bash
cp -R codex-skill ~/.codex/skills/ossify-codex
```

若安装后未立即显示，可重启 Codex 或重新打开 Skill 列表。

## 可选配置

示例配置文件位于：

- [`config.example.yaml`](./config.example.yaml)

可复制到目标项目根目录并命名为 `.ossify.yaml` 后再填写。

## 目录结构

```text
Ossify/
├── README.md
├── README_zh.md
├── LICENSE
├── CONTRIBUTING.md
├── .gitignore
├── config.example.yaml
├── examples/
│   └── before_after.md
├── claude-skill/
│   ├── ossify.md
│   ├── src/github_assistant/
│   └── templates/
└── codex-skill/
    ├── SKILL.md
    ├── agents/openai.yaml
    ├── scripts/github_assistant/
    ├── assets/templates/
    └── references/
```

## 改造示例

可参考：

- [`examples/before_after.md`](./examples/before_after.md)

该文件展示了 Ossify 预期处理的典型改造前后效果。

## 说明

本仓库将 **Claude 版** 与 **Codex 版** Skill 并列管理，同时把共享的 README、License、配置示例和贡献说明统一放在仓库根目录，便于维护与发布。

## License

MIT，见 [LICENSE](./LICENSE)。
