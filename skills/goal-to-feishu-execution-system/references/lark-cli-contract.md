# lark-cli 当前入口

核验日期：2026-08-04。

官方来源：`https://github.com/larksuite/cli` 的 `README.zh.md`、`skills/lark-shared/SKILL.md` 和 `skills/lark-base/SKILL.md`。

当前确认入口：

```bash
npx @larksuite/cli@latest install
lark-cli config init --new
lark-cli auth login --recommend
lark-cli auth status --json --verify
lark-cli auth check --scope "<space-separated scopes>" --json
lark-cli base --help
```

运行时始终以本机 `--help`、`schema` 和官方随 CLI 安装的 Skills 为准。本文件只记录设计时确认的入口，不替代实时命令契约。

历史任务使用过旧版 `lark-cli`，曾遇到：旧组织登录态、组织未开放 CLI 使用权、写入后才发现缺读回 scope、Node 子进程 Keychain 失败。新 Skill 必须在批量写入前拦截这些问题。

## Base Dashboard 实测合同

2026-08-04 使用 `lark-cli 1.0.81` 实测确认以下入口：

```bash
lark-cli base +dashboard-create --help
lark-cli base +dashboard-list --help
lark-cli base +dashboard-get --help
lark-cli base +dashboard-block-create --help
lark-cli base +dashboard-block-list --help
lark-cli base +dashboard-block-get --help
lark-cli base +dashboard-block-get-data --help
lark-cli base +dashboard-arrange --help
```

Dashboard 是独立 Base 资源，必须通过 `+dashboard-list` 或 `+dashboard-get` 读回；普通 Grid View 或看板视图不等价。

当前 shortcut help 明确给出的安全 `data_config` 只有：

```json
{"text":"# Dashboard Note"}
```

以及：

```json
{"table_name":"Orders","count_all":true}
```

前者用于文本块，后者用于统计全部记录数。静态文本不能作为唯一进度展示；`count_all` 只能证明表记录数量，不能替代目标差距、完成率或阶段进度。

## 已读回验证的图表配置形状

2026-08-04 从用户提供的 CPA Base Dashboard 只读获取了以下真实 block 配置。这些配置可以作为创建相同数据模式图表的已验证起点；替换表名和字段名前仍需先读回目标 Base 的真实结构。

按分类统计记录数量：

```json
{
  "table_name":"学习任务表",
  "count_all":true,
  "group_by":[
    {
      "field_name":"科目",
      "mode":"integrated",
      "sort":{"type":"group"}
    }
  ]
}
```

按日期汇总数字：

```json
{
  "table_name":"每日打卡表",
  "group_by":[
    {
      "field_name":"日期",
      "mode":"integrated",
      "sort":{"type":"group"}
    }
  ],
  "series":[
    {"field_name":"学习时长分钟","rollup":"SUM"}
  ]
}
```

按分类计算平均值：

```json
{
  "table_name":"章节专题表",
  "group_by":[
    {
      "field_name":"章节专题",
      "mode":"integrated",
      "sort":{"type":"group"}
    }
  ],
  "series":[
    {"field_name":"当前掌握度","rollup":"AVERAGE"}
  ]
}
```

创建后必须用 `+dashboard-block-get` 核对 `data_config`，并用 `+dashboard-block-get-data` 核对分组、聚合和真实值。Dashboard 视觉类型可以使用 `line`、`column`、`bar`、`pie`、`ring` 或 `combo`，但不要只凭截图推断内部类型；以当前 CLI 创建结果和读回数据为准。

通用 `schema` 注册表不暴露 Base；`+dashboard-block-create --help` 要求复杂图表读取 `dashboard-block-data-config.md` 后再构造。若纯复测或用户边界不允许读取该参考，不得猜测 filter、metric、group_by 等 JSON：创建当前能力允许的真实 Dashboard 骨架和安全 block，把动态组件列入 `manual-setup-guide.md`，状态保持 `partial`。

创建 block 后至少执行：

```bash
lark-cli base +dashboard-block-list --base-token <base_token> --dashboard-id <dashboard_id>
lark-cli base +dashboard-block-get --base-token <base_token> --dashboard-id <dashboard_id> --block-id <block_id>
lark-cli base +dashboard-block-get-data --base-token <base_token> --block-id <block_id>
```

文本 block 不返回计算数据；统计和图表 block 必须使用 `+dashboard-block-get-data` 核对真实结果。计算结果读取必须按 block 串行执行：2026-08-04 并发读取曾触发 `GetChartLatestSnapshot` 的 1 QPS 限制和 `GetChartDataV3` 的 1 秒 timeout；改为逐块读取后才能稳定取得真实值。只有 Dashboard 存在、关键 block 配置正确且动态数据与表记录一致，Dashboard 验收才通过。

## 人工降级证据边界

尚未尝试、配置复杂或需要确认都不等于 CLI 不支持。生成任何人工配置步骤前，必须用当前 CLI 逐项核验命令、`--help`、guide/schema、scope、目标现状、dry-run/执行/读回结果，并把结论记录到“自动化能力审计”表。

已实测可用于避免误降级的入口包括：

```bash
lark-cli base +field-create --help
lark-cli base +record-batch-update --help
lark-cli base +view-create --help
lark-cli base +view-set-filter --help
lark-cli base +dashboard-block-update --help
lark-cli drive +member-list --help
lark-cli drive +permission-get-setting --help
```

其中字段创建支持关联、公式和 lookup；批量更新可回填关联记录 ID；视图可创建并设置包括 `Today` 在内的日期筛选；Dashboard block 可更新。日期等于今天可用 `== Today`；包含今天的日期区间使用 `< Tomorrow` 与 `> Yesterday`，不要直接写 `<= Today` / `>= Today`，因为当前 view filter API 对 datetime 实测只接受 `==`、`>`、`<`、`empty`、`non_empty`。权限与协作者读取是否可执行取决于当前身份和 scope，缺少 `docs:permission.member:retrieve` 或 `docs:permission.setting:read` 应归类为 `PERMISSION_BLOCKED`，不能写成 `CLI_UNSUPPORTED`。

`+field-update` 的类型转换采用白名单。存储型 `number` 不在安全原位转换为 `formula` 的白名单内；应保留旧字段，新建公式字段、读回计算值，再用 `+dashboard-block-update` 等入口切换下游引用。不得为了减少字段数量强制执行可能清空整列的原位转换。

人工降级分类只允许 `CLI_UNSUPPORTED`、`PERMISSION_BLOCKED`、`POLICY_BLOCKED` 和 `HUMAN_ACCEPTANCE`；已执行并读回的能力归类为 `AUTO_DONE`，不得列为人工项。CLI 能力或 scope 更新后应重新审计，并删除已经失效的人工步骤。

## Workflow 与权限边界

`+workflow-create --dry-run` 只回显请求，不验证 steps 语义；没有当前 schema 或官方 guide 时不能把 dry-run 成功当作 workflow 可写证据。

当前 CLI 已提供 `+workflow-list`、`+workflow-get`、`+workflow-create`、`+workflow-update` 及配套 workflow guide/schema 时，应先读回现状，再用完整定义更新，最后重新读回 `status`、触发时间、筛选、通知对象和消息内容。定时查找未完成记录后发送消息的流程，`FindRecordAction.data.should_proceed_when_no_results` 必须为 `false`，否则即使当天没有未完成记录也会继续发送。

### 已验证的记录级提醒与跳转按钮

2026-08-04 使用 `lark-cli 1.0.81` 实测通过：日期型执行记录可以使用 `ReminderTrigger → LarkMessageAction`，在记录自身日期的指定时间发送消息，并通过底部按钮打开触发记录。核心形状：

```json
[
  {
    "id":"step_reminder",
    "type":"ReminderTrigger",
    "next":"step_message",
    "data":{
      "table_name":"每日执行",
      "field_name":"日期",
      "offset":0,
      "unit":"DAY",
      "hour":21,
      "minute":0,
      "condition_list":null
    }
  },
  {
    "id":"step_message",
    "type":"LarkMessageAction",
    "next":null,
    "data":{
      "receiver":[{"value_type":"user","value":{"id":"ou_xxxx"}}],
      "send_to_everyone":false,
      "content":[{"value_type":"text","value":"请更新今天的执行记录。"}],
      "btn_list":[{
        "text":"打开今日记录",
        "btn_action":"openLink",
        "link":[{"value_type":"ref","value":"$.step_reminder.recordLink"}]
      }]
    }
  }
]
```

`ReminderTrigger` 的 `recordLink` 是触发记录链接；也可以在已读取真实视图 ID 后使用 `$.step_reminder.recordLink.<viewId>`。`FindRecordAction` 不提供可直接引用的 `recordLink`，只读回 `fieldRecords`、首条记录、字段和记录 ID 等输出。因此需要“一条消息打开一条精确记录”时，优先使用记录级提醒；不要把 Base 首页或普通视图链接当作精确记录链接。

`LarkMessageAction.btn_list` 还声明支持 `addRecord` 和 `setRecord`，但“打开记录后由用户手动编辑”只对应 `openLink`。不得自行增加自动改状态按钮。

### 创建、更新和人工降级

- 创建或更新前：先 `+workflow-list`，按真实 ID、标题、时间和通知对象识别目标；发现同名或同时间重复流程时先消歧，不直接新建。
- 新建：读取 help/guide/schema → dry-run → `+workflow-create` → `+workflow-get` → `+workflow-enable` → 再次 get。
- 更新：`+workflow-get` 取得完整定义 → 保留未知字段和扩展配置，只修改目标字段 → 完整定义 dry-run 并比较差异 → `+workflow-update` → 再次 get。PUT 是完整替换，省略 steps 会清空流程。
- 读回至少核对：`status`、触发类型和时间、条件、接收人、消息内容、`btn_list` 及引用路径。
- CLI 当前没有立即运行 workflow 的入口时，保留真实定时运行作为运行时验收，不要未经确认临时改时间。

ReminderTrigger 按记录触发：同一日期有多条符合条件的记录时会分别发送。创建前确认用户需要逐条提醒还是一条汇总提醒，并读回 Base 时区；时间或时区有歧义时先确认。

结构和状态读回通过后可记录为“配置已完成、真实运行证据待补”。只有真实运行日志、实际收件人和手机按钮跳转都通过后，才能写“运行时验收完成”或端到端验证通过。

人工创建提醒不是默认交付路径。只有 help/guide/schema 明确没有所需能力、目标或接收人未确认、必要 scope 被用户拒绝、组织策略阻断，或写入后无法安全读回时，才生成提醒的人工创建步骤；只缺真实运行日志时仅列“运行验收”，不让用户重建提醒。

如果用户不允许登录或新增 scope，遇到权限读回缺口时停止补权，将具体 scope、影响、人工检查步骤和验收方法写入 `manual-setup-guide.md`。不要只在最终回复中列一句“权限待确认”。
