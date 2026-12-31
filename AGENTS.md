# Agent Skills 仓库指令

本仓库维护一组可复用的 Agent Skill。当前可执行入口是各 Skill 目录与验证命令；仓库根目录没有统一的构建、测试或包管理入口。

## 当前结构

```text
skills/
├── git-pr/                     # Git PR 统一入口（Gitee / GitHub）
├── score-prompt/               # Prompt/文档评分
└── skill-creator/              # 创建和维护 Skill
```

`.opencode/skills/` 存放仅本仓库自用的 skill（不随 `npx skills` 分发）：`skill-distill/` 用于搜索、评估并蒸馏外部 Skill。

## 修改 Skill 的硬约束

### 目录与引用

- 引用使用相对 Markdown 链接；禁止 `@path`、硬编码绝对路径和依赖当前工作目录的 `./`；
- Skill 激活后以 OpenCode 注入的 Base directory 为锚点，调用 `scripts/` 和 `references/` 不自行探测安装路径；
- Skill 自身文档按 Skill 目录位置校验相对链接；
- Skill 目录只保留 `SKILL.md` 以及必要的 `references/`、`assets/`、`scripts/`；不把临时产物、截图或构建输出写入仓库。

### Frontmatter

- `name` 必填，使用小写 kebab-case，且必须与目录名一致；
- `description` 必填，包含功能和触发词，长度小于 1024 字符；
- `license`、`compatibility`、`metadata`、`allowed-tools` 是可选字段；`allowed-tools` 在 OpenCode 不负责权限控制。
- 仅用户可调用（模型不得自动加载）的 skill，在 `metadata.opencode/autoinvoke` 写 `false`；OpenCode 也认顶层
  `disable-model-invocation: true`，但 `agentskills validate` 不接受该字段，故统一用前者。

格式细节见 [skill-creator 的格式规范](skills/skill-creator/references/skill-md-format.md)。

### 内容约定

- `SKILL.md` 控制在 500 行以内，核心工作流放在正文；方法类细节可下沉到 `references/`。
- 所有文档、注释和面向用户的说明使用中文，技术术语、命令和路径保留原文。

## 验证命令

修改 Skill 后至少运行对应验证：

```bash
# 单个 Skill 合规校验
uvx --from skills-ref agentskills validate ./skills/<skill-name>

# 逐个校验所有 Skill
for d in skills/*/; do uvx --from skills-ref agentskills validate "$d" || exit 1; done
```

## 校验与生效

- 改动已有 Skill 前先记录一次 `agentskills validate` 基线，以区分既有问题和本次引入的问题；
- 本仓库是 Skill 源文件 SSOT；安装到 Agent、更新本机副本和提交 Git 由用户显式执行，AI 不代装、不自动 commit/push；
- 用户同步已安装副本后需要重启 OpenCode 会话，Skill 列表和激活内容才会刷新。

## 维护原则

- 不修改 `improve/`、`.codegraph/` 等非 Skill 目录；
- 发现文档与脚本冲突时，以可执行脚本、配置和测试为准，再更新文档；
- 新增/删除 Skill 时同步更新根 `AGENTS.md` 的结构清单与相关引用。
