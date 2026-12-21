---
name: git-pr
description: >
  管理仓库 Pull Request 的统一入口：创建/查看/修改/关闭/重开/合并 PR，
  以及 PR 评审评论的增删查改回（含行级评论、回复、解决/取消解决、编辑、删除）。
  按仓库 origin 自动分流：gitee.com 使用 gitee CLI/API，github.com 使用 gh CLI/API。
  触发词：PR、Pull Request、提 PR、创建 PR、查看 PR、改 PR、关闭 PR、重开 PR、合并 PR、
  PR 评论、评审评论、review comment、代码行评论、行内评论、回复评论、解决评论、
  查看未解决意见、@ 同事评审。
---

# Git PR

当前仓库 Pull Request 相关操作的统一入口：PR 常规管理（创建、查看、修改、关闭/重开、合并、评审等）与 PR 评审评论。

## 定位与原则

- 所有 PR 相关操作都走本 skill，不按平台拆 skill；常规 PR 操作按对应平台 CLI / API 的常规用法执行，本 skill 不展开命令手册、不逐项约束参数。
- 按 `git remote get-url origin` 的 host 分流，不按其他线索猜平台：

| 仓库 host    | 使用的 CLI / API              |
| ------------ | ------------------------------ |
| `gitee.com`  | `gitee` CLI（`gitee api` 等） |
| `github.com` | `gh` CLI（`gh api` 等）        |

- 不预检 CLI 是否安装；仅当执行失败并报 `command not found` / 退出码 127 时，停止并提示用户自行安装并登录对应 CLI 后重试。本 skill 不包含安装流程，也不代装。
- 认证失败 / 未登录时，提示用户先登录对应 CLI 后重试。
- 仓库 host 既不是 `gitee.com` 也不是 `github.com` 时，提示当前平台不在支持范围，不强行套用其他平台命令。
- Gitee 的 PR 没有物理删除接口，只能关闭（closed）并可重新打开（open）；用户说「删 PR」时按关闭处理并说明这一点。

## 评审评论硬原则

评论是给人和 AI 看的，必须让接收方一眼定位到出问题的文件与具体代码：

- 文件必填：`location` 写相对项目根路径的完整路径（含文件名与扩展名），禁止只写模块名或「某处」；
- 行号尽力精确：能定位就给出行区间（如 `:55-69`）；跨多处或确实难定位时才省略行号，此时必须在意见内容里点出具体函数/符号名；
- 摘原文必填：用 `>` 原样引用出问题的代码或文档行（不改写、不转述），禁止用「某段逻辑」「这里」之类泛指替代；
- 意见具体：写清楚要改什么、为什么，指向具体函数、字段或行为；
- 一评一事：一条评论只讲一个独立问题，各自带自己的 `location` 与原文摘录，不要揉成没有定位的汇总描述；
- 优先发代码行评论（行级锚定到 PR diff 的文件行）；无法锚定时退化为 PR 整体评论，正文仍必须带 `location` + 原文摘录。

### 评论 body 模板

```markdown
【待处理】location: <文件>:<行区间>

> <出问题的原文代码或文档行>

<意见内容>

@<需要答复的人>
```

- 首行元信息固定为 `【状态】location: 文件:行区间`，状态默认 `【待处理】`，解决后为 `【已解决】`。
- 回复评论首行写 `Re: <被回复评论的ID>`，正文同样带 `location` 与必要原文；Gitee v5 没有独立 reply 端点，回复即新建评论并首行关联原评论。
- 解决时优先用平台原生能力（Gitee 代码行评论 `PUT /repos/{owner}/{repo}/pulls/comments/{id}/resolve` / `unresolve`；PR 整体评论用正文状态前缀；GitHub 按其 API / `gh` 能力处理），并同步正文首行状态。
- PR 号默认从用户给的编号或链接取；用户未给且是当前分支的 PR 时，用平台 CLI 查当前分支的 open PR（如 `gitee pr list -s open --head "$(git branch --show-current)"`、`gh pr status` / `gh pr list --head ...`），有多个或没有时再问用户。

### 用户没给文件/行时，AI 主动定位

- 用 `grep` / 上下文（主题、关键词、文件名、章节）找到对应文件；行数好找就带上，找不到至少写文件路径，不要因为行号不确定就卡住。
- 找到文件后把出问题的那行原文摘进 body 的引用块。

## Gitee 特有注意点

- 代码行评论：`POST /repos/{owner}/{repo}/pulls/{number}/comments` 传 `body` + `path` + `position` + `commit_id`；只传 `body` 则为 PR 整体评论（`pr_comment`）。
- `commit_id` 必须是 PR `head.sha` 的完整 40 位，传短 sha 会返回 400。
- `position` 是 diff 相对位置，不是文件绝对行号：`patch.diff` 中从第一个 `@@` 起按行计数（`@@` 行也占一位，1 起算）；新增文件可直接填目标行 `new_line`。可用 `scripts/pr_position.py` 从 `/repos/{owner}/{repo}/pulls/{number}/files` 的返回计算。
- 只能挂 diff 中的 `+` 行（新增行或被改动的行）；上下文行、删除行、`patch.diff` 为空的文件挂不上，直接退化为 PR 整体评论，正文保留 `location` + 原文。
- `comment_type` 区分评论类型：`diff_comment` 是代码行评论，`pr_comment` 是 PR 整体评论。挂不上时会被静默降级为 `pr_comment`（HTTP 仍成功），以读回的 `comment_type` 与 `new_line` 为准；降级后正文仍带定位与原文，直接使用即可，不要反复试候选 `position` 或重复发评论。
- PR 评论的列表 / 详情 / 编辑 / 删除 / 解决接口都在 `/repos/{owner}/{repo}/pulls/...` 下（评论单条操作路径为 `/pulls/comments/{id}`）。

## GitHub 注意点

- PR 常规操作使用 `gh pr ...`，需要 API 时用 `gh api`；评审评论同样遵守上面的定位原则与 body 模板。
- 行级评论、回复线程与解决线程按 GitHub API / `gh api` 的实际能力处理，平台细节不在此写死。

## 错误处理与提示

| 场景                                   | 处理方式                                                         |
| -------------------------------------- | ---------------------------------------------------------------- |
| `gitee` / `gh` 未安装（127 / 未找到）  | 停止，提示用户自行安装并登录对应 CLI 后重试；不给安装流程、不代装 |
| 未登录 / 凭据失效 / 认证错误           | 提示用户先登录对应 CLI 后重试                                     |
| 非 Gitee / GitHub 仓库                 | 提示不在支持范围，流程结束                                       |
| 用户要求删除 PR（Gitee）               | 说明 Gitee 无物理删除，改为关闭 PR（可重开）                      |
| 行级评论被静默降级为整体评论           | 保留该评论（正文已含 `location` + 原文），不重复发送              |
