---
name: tao-travel-planner
description: Use when 规划、核验或重排城市、多地、自驾及公共交通旅行，或需要生成有证据支撑的旅行手册、可视化总览与可选媒体记录扩展；动态事实必须联网核验并显式降级。
---

# Tao Travel Planner

先形成可靠的旅行决策，再制作交付物。路线可执行性、用户硬约束和动态事实证据优先于景点数量与视觉效果。

## 不变量

- 先建立候选池、实体身份、空间关系和交通成本，再安排每日路线。
- 将必去、可选和排除项分开；必去项不能静默删除，排除项不能进入主方案。
- 将事实标记为 `user_provided`、`verified`、`estimated`、`community_signal`、`conflicting` 或 `unverified`。
- 每次联网任务都对所需通道执行最小真实请求；诊断成功或工具已安装不等于实际可用。
- 官方事实、平台数据、社区信号和估算各自承担不同职责，不互相冒充。
- 零配置即可完成核心规划。先使用宿主现有工具、坐标与保守区间；缺少地图 Key、登录态、社区平台、酒店价格或图像工具时继续完成方案，并显式标记降级项。
- 地图 API 只增强地点消歧、道路距离和预计车程。首次使用静默探测，缺少 Key 时直接规划；仅在用户主动选择增强精度，或估算误差可能改变长途自驾、紧凑换乘与返程可行性时提供配置选项。
- 媒体扩展只在用户明确要求时启用，读取结构化计划中的 `media_production`，生成拍摄卡片、口播记录或参考照片清单；它不能新增、修改或替代旅行事实，也不改变主行程质量门。
- 只在用户明确要求时保存计划或公开部署；敏感凭据不进入计划、日志、命令或交付物。

## 模式

根据用户当前请求选择一个主模式；需要时串联，不制造额外阶段。

- **规划**：从需求、候选池和空间模型生成完整方案。
- **核验**：复核既有方案的开放、预约、交通、天气、价格和证据。
- **重排**：响应天气、体力、位置、闭馆或偏好变化，并对受影响计划全量复检。
- **交付**：从同一份结构化计划生成文字、地图、手机手册或可视化总览。
- **媒体扩展**：在用户明确需要记录或拍摄辅助时，从同一份计划生成可选的拍摄卡片和现场记录，不进入默认旅行交付。

## 工作流

1. 读取 [workflow.md](references/workflow.md)，解析输入、默认假设与硬约束。复杂行程先保存为 [request.schema.json](schemas/request.schema.json) 并运行 `python scripts/validate_request.py <request.json>`；只有错误假设会造成明显风险时才把追问设为前置条件。
2. 涉及动态事实时读取 [evidence-policy.md](references/evidence-policy.md)，探测本次工具并建立声明—证据记录。
3. 建立候选池并按自然片区聚类。优先使用当前已可用的真实路线数据；不可用时直接使用有方法说明的区间估算，不因配置外部地图而暂停主链。
4. 编排每天的站点、交通、用餐、休息和缓冲，随后补全住宿区域、预算、天气、备选与返程闭环。
5. 按 [plan.schema.json](schemas/plan.schema.json) 保存草稿，使用定稿器重建日期、时长、预算、证据绑定和版本状态，并运行质量门：

   ```bash
   python scripts/finalize_plan.py <draft.json> \
     --output <plan.json> \
     --quality-report <quality-report.json>
   ```

   只审计现有计划、不改写派生字段时，运行 `python scripts/validate_plan.py <plan.json>`。天气、关闭状态或用户约束变化后，定稿时使用 `--increment-version --revision-reason "..."`。

6. `errors` 必须修正；`warnings` 必须解释或降级。质量门通过后，按用户需要读取 [outputs.md](references/outputs.md) 生成交付物。

## 按需引用

- 使用搜索、地图、天气、社区、酒店、票务、图片、部署或持久化能力时读取 [integrations.md](references/integrations.md)。
- 生成或修改结构化计划时读取 [plan-contract.md](references/plan-contract.md) 和 [quality-policy.json](schemas/quality-policy.json)。
- 生成 HTML、Trip Mode、交互地图、Org/PNG 或 GPT Image 视觉总览时读取 [outputs.md](references/outputs.md)；需要主题皮肤时再读取 [themes.md](references/themes.md)。
- 首次使用、配置高德路线、生成本地手册或静态部署包时读取 [getting-started.md](references/getting-started.md)。
- 单次简短事实核验不必加载输出文档；只做交付格式转换时不重新开启无关研究。

## 完成条件

只有同时满足以下条件，才能称为“已核验、可执行的旅行方案”：

- 主行程地点完成实体消歧，路线顺序与时间间隔可解释；
- 主景点的开放、票价、预约和关闭状态有允许来源，或醒目标为待确认；
- 关键交通标明地图结果、运营方信息或估算方法；
- 必去与排除约束、强度、预算、天气备选和返程缓冲通过质量门；
- 工具降级、来源冲突、未核验信息和用户仍需确认的事项没有被隐藏；
- 可视化中的地点、时间、金额和线路与结构化计划一致。

旅行规划不包含购物与伴手礼专题、语言伴侣、多 Agent 研究交接和酒店价格持续监测。媒体扩展是可选交付层，不属于默认规划主链。
