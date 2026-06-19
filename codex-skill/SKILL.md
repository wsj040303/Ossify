---
name: ossify-codex
description: Transform a personal or internal project into a polished, GitHub-ready open-source repository. Use when reviewing a codebase for open-source release, generating missing project files such as README, LICENSE, .gitignore, and CONTRIBUTING, auditing secret leakage and hardcoded personal settings, preparing GitHub release hygiene, or guiding a repository through a staged open-source packaging workflow.
---

# Ossify Codex

用于将“个人可运行”的项目整理为“适合公开发布”的 GitHub 仓库。该 Skill 面向以下任务：

- 开源发布前审计
- README、LICENSE、CONTRIBUTING、`.gitignore` 等基础文件补齐
- 密钥泄露、个人路径、平台绑定、供应商锁定等问题排查
- 开源发布前的结构整理与质量把关
- 推送 GitHub 前的安全核查

## Required Inputs

开始执行前，应尽量明确以下输入：

- 目标项目路径
- 是否允许生成或覆盖 README、LICENSE、CONTRIBUTING、`.gitignore`
- 是否允许生成 Logo 与社交预览图
- 是否允许执行 GitHub 推送相关操作

若上述信息缺失，不要边做边问，应优先在开始阶段一次性确认。

## Core Workflow

整个流程分为四个阶段，必须按顺序执行：

1. Pre-flight：一次性收集全部缺失信息
2. Audit：审计安全、硬编码、缺失文件与开源阻塞项
3. Generate：生成或补齐缺失文件
4. Verify：在推送前完成最终检查

## Critical Rule

任何需要用户确认、认证信息或外部权限的阶段，不得在信息不完整的情况下继续推进。

尤其禁止以下情况：

- 在未确认 License 偏好的情况下直接生成 LICENSE
- 在未确认是否允许覆盖文件的情况下直接重写 README
- 在未确认 GitHub 认证条件的情况下继续推送流程
- 在检测到密钥泄露未处理时继续推进发布

## Phase 0 — Pre-flight

### Goal

在修改任何文件之前，一次性收集整个流程所需的信息，避免在处理中途反复打断。

### Read Existing Project State

优先读取以下文件，用于判断项目现状：

- `README.md` 或 `README_zh.md`
- `.gitignore`
- `.env.example`
- `LICENSE`
- `requirements.txt`、`pyproject.toml` 或 `package.json`

并可结合以下命令获取基础信息：

```bash
git config --global user.name
git config --global user.email
git -C . remote get-url origin 2>/dev/null || echo "NO_REMOTE"
ls .ossify.yaml .ossify.yml 2>/dev/null || echo "NO_OSSIFY_CONFIG"
```

### Ask Once

若关键信息缺失，应尽量一次性询问，而不是在后续阶段逐项追问。优先确认：

- GitHub 用户名
- 项目一句话描述
- License 选择
- 是否生成 Logo
- 图像 API 方案与密钥
- 是否有额外自定义徽章
- 是否允许最终推送到 GitHub

### GitHub Token Reminder

若流程可能进入推送阶段，应在开始阶段主动提醒准备 GitHub Classic Token，并明确说明：

- 需要 `repo` scope
- Fine-grained token 可能导致 `git push` 返回 403

## Phase 1 — Audit

### Run Audit Scripts

如需执行审计，优先使用本 Skill 自带脚本：

```bash
python3 scripts/github_assistant/audit.py .
```

### Audit Focus

重点识别以下问题：

- 密钥、Webhook、Token 泄露
- `.env` 等敏感文件被跟踪
- 个人路径、个人账号、个人目录写死
- 单平台强绑定、硬编码供应商 URL
- README、LICENSE、`.gitignore`、`CONTRIBUTING.md` 等基础文件缺失

### Present Findings

输出时按严重程度组织：

- Category A：必须修复的安全问题
- Category B：影响开源可移植性的硬编码问题
- Category C：影响可用性的缺失文件问题
- Category D：增强建议

Category A 默认优先修复；Category B 与 Category C 中如涉及有争议的修改，应先征求确认。

## Phase 2 — Generate

仅在获得必要确认后，才生成或更新以下内容：

- README
- LICENSE
- `.gitignore`
- CONTRIBUTING
- `.env.example`
- Logo / social preview

### Templates and Assets

相关模板位于：

- `assets/templates/README.template.md`
- `assets/templates/CONTRIBUTING.template.md`
- `assets/templates/.gitignore.template`
- `assets/templates/LICENSE_templates/`

### Badge Generation

如需生成徽章，可使用：

```bash
python3 scripts/github_assistant/badges.py --license MIT --python "3.10+" --framework LangGraph
```

### Logo Generation

如用户确认生成 Logo，可使用：

```bash
python3 scripts/github_assistant/logo_gen.py \
  --api dalle \
  --api-key <API_KEY> \
  --project-name "<PROJECT_NAME>" \
  --description "<PROJECT_DESCRIPTION>" \
  --output-dir ./assets/
```

若用户不希望引入图像 API，则跳过该步骤。

## Phase 3 — Verify

### Secret Check

在准备推送前，优先执行：

```bash
python3 scripts/github_assistant/git_check.py . --mode verify
```

若发现泄露或忽略规则不完整，必须停止后续发布流程。

### File Completeness Check

确认以下文件是否齐备且内容合理：

- README
- LICENSE
- `.gitignore`
- CONTRIBUTING
- `.env.example`（如项目依赖环境变量）

### Final Report

完成后应说明：

- 新增或更新了哪些文件
- 修复了哪些安全问题
- 保留了哪些原有结构
- 仍存在哪些风险或待人工确认项

## GitHub Push Rules

只有在用户明确要求推送时，才进入 GitHub 推送流程。

进入前应检查：

1. `gh` CLI 是否已安装
2. `gh auth status` 是否通过
3. 用户是否准备了 Classic token

如 `gh repo create` 或 `git push` 失败，应优先解释原因，再给出回退方案，不要盲目重试。

## Resource Loading Guide

按需读取以下资源：

- `references/config.example.yaml`
  用于理解 `.ossify.yaml` 配置项
- `references/before_after.md`
  用于理解典型改造前后效果
- `scripts/github_assistant/*.py`
  用于执行审计、徽章生成、Git 检查和 Logo 生成

## Output Style

- 与用户沟通时，优先使用中文
- 生成的项目文件默认使用英文，除非用户明确要求中文
- 输出应以审计、发布准备、工程化整理为主线，不使用夸张或宣传式措辞
