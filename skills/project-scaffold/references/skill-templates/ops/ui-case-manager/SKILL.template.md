---
name: ui-case-manager
description: UI 用例的管控面——创建 / 修改 / 删除 / 查询用例。输入是「用户在页面上选中的元素（锚点）+ 用户的说法（意图）+ 可选的步骤编号」，由 AI 决定用哪些 browser 工具、按什么顺序实现；产出人读卡 + 可执行代码 + 锚点登记，并过编译门禁。同时是本工程（test/）结构与维护规则的唯一说明处。不负责执行（执行归 ui-case-run）。当用户要新增一条 UI 用例、把一段操作固化成用例、给某个页面元素加校验、改/删已有用例、或问这个测试工程怎么组织时使用。
---

# ui-case-manager — UI 用例的增删改查

一条用例的来源永远是两样东西： **用户选中的那个元素（锚点）** + **用户说的话（意图）**。锚点只是定位起点，怎么用由意图决定。

```text
锚点（用户选中）+ 意图（用户原话）+ 可选步骤编号
        │
        ▼  AI 判断：读什么 / 点什么 / 等什么 / 跟谁对账
   人读卡（权威）  →  用例  →  原子能力  →  tools.browser.*
        │
        ▼
   锚点登记 + 编译器门禁  →  可执行单文件（交 ui-case-run 执行）
```

## 一、锚点不是「要点击的东西」

用户选中什么，只说明他关注哪里；动作要自己判断。

| 用户选中                    | 用户说的话           | 正确做法                                                  |
|-----------------------------|----------------------|-----------------------------------------------------------|
| 表头 `th「地址」`           | 校验地址这一列的数据 | 由这个表头求列号 → 读整列 → 与接口 `connection.host` 对账 |
| 按钮 `span「+ 新增数据源」` | 点击这个             | 点它 → 等弹窗出现（出现「确 定」按钮）                    |
| 输入框 `#name`              | 填数据源名称         | 写值 → 回读一致                                           |
| 页头登录人 `span`           | 首页要显示当前登录人 | 读它的文本 → 断言包含角色名                               |
| 表格某一行                  | 删除第一条           | 由行定位到操作列里的「删 除」→ 点 → 等行数减一            |

判断口诀： **用户指位置，意图定动作**。拿不准就问一句，别猜。

## 二、意图 → browser 工具

| 意图               | 用什么                                                                                                   |
|--------------------|----------------------------------------------------------------------------------------------------------|
| 点击 / 关闭 / 提交 | `evaluate` 里 `querySelector(锚点).click()`，然后 `wait` 等效果出现                                      |
| 填值               | 原生 setter + `dispatchEvent(new Event('input', { bubbles: true }))`（React 受控输入必须这样）           |
| 读一个值           | `evaluate` 取 `.innerText` / `.value`                                                                    |
| 读一整列           | 由锚点求列号（`ths.indexOf(anchor)`）→ 遍历行取 `td[idx]`                                                |
| 读整张表           | `tr` → 每行 `td` 文本数组                                                                                |
| 等状态变化         | `tools.browser.wait`（文案）或轮询 `evaluate`（行数、元素消失）                                          |
| 看接口结果         | 页面内 `fetch`（带上登录态 token），或 `network.list` 看状态码 |
| 证据               | `screenshot`                                                                                             |

React 受控输入不能只写 `el.value = x`，React 会忽略：

```js
const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), 'value').set;
setter.call(el, x);
el.dispatchEvent(new Event('input', {bubbles: true}));
```

## 三、顺序怎么定

- 用户给了编号（`1`、`1.1`、`2.1`…）→ 严格按编号排，编号就是步骤号；
- 用户没给 → 按业务前置关系推导：登录 → 进入页面 → 造数 → 断言 → 清理 → 收尾校验；
- 推导结果必须写进人读卡让用户看见；与用户说法冲突时停下来问，不自行改意。

## 四、工程结构

用例工程在仓库根 `test/`：

```text
test/
├── src/
│   ├── compiler.mjs             编译器（唯一入口）
│   ├── esbuild-boundaries.mjs   层间边界插件（layers / allowed / ignore）
│   ├── prelude.js               报告契约 + 找/建标签页（无页面动作）
│   ├── selectors.json           锚点登记表
│   ├── manager/<域>/            人读卡 <编号>.md + 用例 <编号>.mjs
│   └── service/<域>/            原子能力，一个文件一个动作
├── records/                     执行台账（ui-case-run 写）
└── dist/                        编译产物（git 忽略）
```

域目录名与 `docs/L2/DOMAIN-MAP.md` 登记的域目录一致，当前：`data-collection`、`system`。

三层各管一段：

| 层                  | 只管                                   | 不管                         |
|---------------------|----------------------------------------|------------------------------|
| 人读卡              | 业务步骤与断言                         | 怎么点、用什么选择器         |
| 用例（manager）     | 编排、业务断言、清理、收尾校验         | 页面怎么操作                 |
| 原子能力（service） | 一个业务动作，动作内只断言「动作成功」 | 流程顺序、参数取值、收尾策略 |

调用方向单向：用例可调原子能力（含跨域），原子能力之间可互调；原子能力不得依赖用例，用例之间不得互调。这条由
`esbuild-boundaries.mjs` 在构建期判定，违规即构建错误。

`src/prelude.js` 只有报告契约，没有页面动作：

| 函数                                  | 作用                                                              |
|---------------------------------------|-------------------------------------------------------------------|
| `runCase(def)`                        | 找/建标签页 → 交 `ctx` → 跑 `run` → 成功后跑 `verify` → 出报告    |
| `step(id, title, fn)`                 | 包住一步：成功记 pass，失败标 `failedStep` / `failureKind` 并中断 |
| `expect(id, title, expected, actual)` | 比一次，不等就失败（中断）                                        |
| `expectSoft(bucket, …)`               | 收尾校验用：记结果不中断                                          |
| `residual(kind, what, how)`           | 申报残留（清理失败时）                                            |
| `fail(kind, message)`                 | 抛带失败类型的错                                                  |

`ctx` 里给：`tabID`、`P`（编译期替换好的参数）、`report`、`step`、`expect`、`expectSoft`、`fail`、`residual`。

报告字段见 `ui-case-run`。

## 五、产出与代码样例

四个产出：人读卡、用例、原子能力、锚点登记（路径见 §四）。

人读卡 `src/manager/data-collection/data-source-lifecycle.md`：

```markdown
1. 登录控制台 —— 用账号 {{user}}、口令 {{pass}} 登录。断言：登录后能看到系统主界面。
2. 进入数据源管理页 —— 打开「数据管理 → 数据源管理」。断言：出现「数据源管理」，且列表已渲染出数据行。
3. 新建数据源 —— 点「+ 新增数据源」，填名称 {{dsName}} 与五个连接参数。断言：保存后列表出现该数据源。
```

用例 `src/manager/data-collection/data-source-lifecycle.mjs`：

```js
export const caseDef = {
    id: 'data-source-lifecycle',
    title: '数据源管理 · 新建与清理',
    params: {base: 'http://127.0.0.1:5173', user: 'admin', pass: 'admin123', dsName: 'test-rds-{{ts}}'},

    async run(ctx) {
        const {tabID, P} = ctx;
        await ctx.step('1', '登录控制台', async () => {
            await login({tabID, base: P.base, user: P.user, pass: P.pass});
        });
        await ctx.step('3', '新建数据源', async () => {
            await createDataSource({tabID, P});
        });
    },

    // 收尾校验：整体成功后才跑，验的是「这次没留下东西」
    async verify(ctx) {
        const {items} = await listDataSources({tabID: ctx.tabID});
        const checks = ctx.report.verification.checks;
        ctx.expectSoft(checks, 'V1', '列表不含本次测试数据', false, items.some((d) => d.name === ctx.P.dsName));
    },
};
```

原子能力 `src/service/data-collection/open-data-source-modal.mjs`：

```js
export async function openDataSourceModal({tabID}) {
    const ok = (await tools.browser.evaluate({
        tabID,
        script: `(() => { const btn = document.querySelector('.ant-card-head button'); if (!btn) return false; btn.click(); return true; })()`,
    })).value;
    if (!ok) fail('locator_missing', '找不到「+ 新增数据源」按钮');
    await tools.browser.wait({tabID, condition: 'text', text: '确 定', timeoutMs: 5000});
    return {opened: true};
}
```

编号规则：`<能力实体>-<验证场景>`（`data-source-connectivity`），不带类型前缀、不带无语义序号。

## 六、锚点登记（防呆）

`src/selectors.json` 里每个被代码使用的选择器都要有一条：

```json
{
  "key": "table.address-column",
  "anchor": "#root > div > … > thead > tr > th:nth-of-type(4)",
  "intent": "校验地址这一列的数据",
  "how": "由这个表头求列号 → 读整列 → 与接口 connection.host / port 对账",
  "order": "收尾校验",
  "chosen": "…",
  "kind": "long",
  "confirmed": true,
  "options": [
    {
      "kind": "long",
      "selector": "…",
      "seen": "唯一命中"
    },
    {
      "kind": "short",
      "selector": "th:nth-of-type(4)",
      "seen": "唯一命中"
    }
  ]
}
```

- 候选有长有短时（语义容器 vs 位置路径），两条都摆给用户选，不默认：
  长路径靠位置（结构位移就断，失败可见）；短选择器靠语义容器（结构位移没事，但同类元素变多会静默指错，靠后续断言兜住）；
- id、固定结构类（`.ant-modal-wrap`、`.ant-table-tbody tr.ant-table-row`）没有长短之分，登记成 `kind: "id"` / `"structure"`
  并写理由；
- 失败方式写进 `risk`（会静默指错，还是找不到）。

## 七、编译门禁

```bash
node test/src/compiler.mjs --case <用例编号>            # 编译
node test/src/compiler.mjs --case <用例编号> --print    # 附带把产物打到 stdout
node test/src/compiler.mjs --case <用例编号> --minify   # 压缩版
```

四道门，全过才算建完：

| 门                                                        | 不通过   |
|-----------------------------------------------------------|----------|
| 构建（esbuild，含层间边界插件）                           | 退出码 2 |
| 锚点登记（代码里的选择器必须已登记且 `confirmed`）        | 退出码 2 |
| 产物自检（无 import/export、无解释器不认的构造）          | 退出码 2 |
| 卡 ↔ 代码（步骤号顺序 + 标题逐字 + 实现清单 ↔ import 图） | 退出码 1 |

编译器在 esbuild 之外做的四件事：

1. 占位符替换：`{{ts}}` 编译期生成时间戳，`len:{{x}}` 取长度，结果注入入口；
2. 卡 ↔ 代码核对：步骤编号/标题逐字；卡的实现清单与真实 import 图对比（`impl-missing` / `impl-extra`）；
3. 锚点门禁：扫 `querySelector` / `set(...)` / `closest(...)`，未登记或未确认就退出码 2；
4. 产物自检：残留 `import`/`export` 必须为 0，不得出现 `Object.defineProperty` / `__toESM` / `__commonJS` / `__name`。

构建参数：`--bundle --format=esm --platform=neutral --target=es2022`，并挂两样东西：

- `inject: [src/prelude.js]` —— 报告契约的标识符未绑定时自动引入，用例文件里不写 import；
- `plugins: [boundaries()]` —— 层间调用边界，违规即构建错误。

产物是自包含单文件（`dist/<编号>.js`），贴进 Code Mode 的 `execute` 就能跑。

## 八、维护

### 新增一条用例

1. 卡：`src/manager/<域>/<编号>.md`（编号步骤 + 收尾校验 + 失败残留约定 + 实现清单）；
2. 用例：同目录同名 `.mjs`，`ctx.step('N', '标题', fn)` 与卡逐字对应；
3. 能力：可复用的动作抽到 `src/service/<域>/<动作>.mjs`；只属于这条用例的编排留在用例里；
4. 锚点：用到的每个选择器写进 `src/selectors.json`（字段见 §六）；
5. 编译：四道门全过；
6. 交 `ui-case-run` 跑，首次通过后才算这条用例可用。

### 改一条用例

先改卡（卡是权威）→ 再改用例 / 能力 → 元素变了就改锚点 → 重新编译。只改代码不改卡，编译器会以 `drift.diffs` 拦住。

### 删一条用例

删卡 + 删用例 → 能力没人引用就一起删 → 编译报告里 `selectors.unused` 指出可清的登记项 → 清掉 → 重编译确认 `unused` 为空。

### 日常巡检

```bash
node test/src/compiler.mjs --case <编号>
```

- `selectors.unused` 非空 → 有登记了但没人用的锚点，确认后清掉；
- `selectors.pending` 非空 → 有登记了但没确认的锚点（不阻塞编译，等用时先让用户选）；
- 台账在 `test/records/`，按 `<YYYYMMDD-HHmmss>-<编号>.md` 追加，不覆盖历史。

### 红线

- 用例只放 `test/` 下，不散到 `docs/` 或业务代码目录；
- 不手写 bundler、不手写浏览器驱动，页面动作用原始 `tools.browser.*`；
- 不改被测系统的业务代码；发现是被测问题就记进台账，不动手修；
- 不替用户决定选择器长短，候选摆出来让他选；
- `dist/`、`node_modules/` 不进 Git，源文件才是资产。

## 九、边界

- 不在本 skill 里执行用例（执行归 `ui-case-run`）；
- 用户没给的意图不替他补：缺断言就问「这一步要验什么」；
- 一列/一张表这类需求，先确认「跟什么对账」（接口字段、期望值），再写断言。
