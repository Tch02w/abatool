# Abaqus Tools 本地控制面 API v1

## 各模型末帧

`GET /healthz` 返回 `odb.postprocess.last-frame-v1` 时，运行参数的 `jobs[].frameMode` 除 `auto`、`all`、`manual` 外还可填 `last`。沿用既有字段类型及限制，建议传 `"manualSequenceExpression": ""` 和 `"prefractureSequenceIndex": -1`。选帧时忽略这两项旧值。适用于单次任务、分组队列、追加组与更新等待组。相同请求编号改变选帧方式会触发冲突。WinUI 检查当前连接对应的后台实例，旧后台不支持时提示升级或手动指定序号。

[按时间轴确定各自末帧](03-features/POSTPROCESSING.md#各模型仅取末帧)发生在预扫描阶段。审计本次选择应查批次回执的 `frame_selection`，工作进程收到已解析的具体序号。

## 切面坐标

`GET /healthz` 的 `odb.postprocess.soil-section-coordinate-v1` 表示支持土体 XZ 切面的 Y 坐标。创建后处理和分组队列可在运行请求顶层指定 `"soilSectionCoordinate": -2.75`。追加组或更新等待组时放在动作的 `run` 对象内。单位跟随模型。省略沿用设置，零是显式位置。字符串、布尔值、空值及超出有限范围的数字均拒绝。WinUI 对显式坐标先检查当前后台实例的能力，缺少时保留设置并提示更新或清空。

后处理请求摘要和分组条目提供有效坐标，活动组的 `run` 也包含冻结值。新组发布或恢复时核对组成员目录的 `job_config.json` 中的 `settings.soil_section_coordinate`，不依赖共享数值目录推断。未保存该字段的历史队列按旧规则恢复。

## 本机硬件与队列统计

`GET /api/v1/local-resources` 读取本机硬件与当前实例正式队列。成功时保留 `totalJobs`、`runningJobs`、`waitingJobs` 和 `activeJobs`。活动状态取提交器的 `ACTIVE_STATUSES`。其他状态含“等待”或等于“待运行”“待确认”计入等待。已完成等其他状态只计入总数。

当队列读取失败，默认返回 HTTP 500 和 `JOB_QUEUE_STATE_UNREADABLE`。能处理缺失统计的客户端可以发送单个 `X-Abaqus-Queue-Status: optional` 请求头。这时队列异常返回 HTTP 200、硬件字段及 `queueError`，省略上面四个队列字段。硬件自身的错误仍按失败处理。重启动结果预览读取损坏的队列也报 `JOB_QUEUE_STATE_UNREADABLE`。

同一服务用固定采样线程保持 CPU 时间基准。首次及空闲超过 10 秒后取 100 毫秒样本。250 毫秒内可复用同一份 CPU、内存和 `capturedAt`。此时间只表示硬件采样时刻。队列版本每次独立读取，无新增配置或取消动作，关闭后台时回收采样线程。

## 队列菜单与资源状态

`GET /api/v1/local-queue-command-state` 沿用本机鉴权，无查询参数。成功返回 `schemaVersion=1`、调度开关 `active`、字符串数组 `activeItemIds`、布尔值 `hasPendingTerminationTargets`。最后一项只统计正式队列中非外部的「待运行」或「等待前置」作业。仅用于菜单可用性，整队操作仍需后台重新生成并校验确认清单。

带 `Prefer: wait=0` 时，运行管理器或队列锁被占用会返回 `schemaVersion=1, refreshPending=true`。保留最近状态，等待下次观察。损坏的队列返回错误，客户端禁用相关命令。仅在旧后台返回 404 时改用无日志的队列运行接口。新接口不推进 `afterRevision`，也不占用作业概览的日志标签。

`GET /api/v1/remote-servers` 自有一个弱 `ETag`，比较包含配置、连接、资源、活动作业与事件游标的完整响应。携带单一匹配标签的 `If-None-Match` 返回 304、相同标签及空正文。仅自动观察可复用已验证的原响应。连接操作、手工读取和失效后重读仍使用完整返回。无标签后台继续按 200 处理。两项 GET 均无写操作，取消请求不会停止作业或中断 SSH。

## 合并进度与运行日志

`GET /api/v1/odb-merge-operations/{operationId}` 的 `progress.phase` 和批量任务中 `currentOperation.progress.phase` 在场校验期间显示已核对帧数和总帧数。进度只用于显示。调用方仍以操作状态、结果和校验回执判断成功，不能由帧数判断。内部计数不进入日志。

`logs` 保持字符串数组及最近 200 行的限制。新行在后台首次接收时加本机时间前缀 `[HH:mm:ss] `，已有时分秒或带小数秒前缀的行不重复加。旧历史记录按原文重放。时间只用于阅读，跨日判断和排序沿用操作时间、版本和事件顺序。SQLite 日志结构和 v1 版本不变。

## 作业概览日志范围

`GET /api/v1/local-queue-runtime` 和 `GET /api/v1/remote-jobs` 支持可选请求头 `X-Abaqus-Log-For`。沿用原鉴权。日志范围只控制返回字段，不改作业存储、远端详情接口或控制命令。

|请求头值|响应|
|---|---|
|未发送|默认包含日志。本机按开始时间返回最近 100 条运行记录，另保留更早的活动记录。|
|`none`|保留摘要，不传任何日志正文。|
|`id=<标识>`|只给匹配项传日志。本机用 itemId，远端用 operationId。无匹配时只返回摘要。|

指定范围时本机按队列顺序匹配 itemId 和 attemptId，已移除和上次运行的记录不参与。远端可同时指定 `activeOnly=true`。只有非空日志被省略时才返回 `"logsOmitted":true` 和 `"logs":[]`。客户端缺省按 false 处理，可读旧后台的响应。

标识按 UTF-8 百分号编码，仅字母数字与 `_.~-` 可直接传输。重复头、空标识、非法编码、ASCII 控制字符或超过 4096 字符的值返回 HTTP 400 `INVALID_LOG_SCOPE`。本机不能同时指定 `afterRevision` 和日志范围，混用返回 400 `INVALID_QUERY`。支持 `Prefer: wait=0`，收到 `refreshPending` 时保留已有快照。

### 作业概览的条件读取

指定日志范围时，完整的 HTTP 200 响应附带弱 `ETag`。下一次读取同一端、同一筛选范围时可用 `If-None-Match` 回传上次的单个标签。两端独立判断。仅在标签和当前内容一致时返回 304 及相同的标签，响应无正文。客户端只在本地仍持有该请求对应的完整结果时复用。旧后台不返回标签时继续读完整结果。未指定日志范围的请求及作业队列的 `afterRevision` 协议不走此路径。

比较包含所选日志正文、运行批次、成员与顺序、状态、进度、错误、输出文件、远端事件游标和 `activeOnly`。本机 `queue.capturedAt` 仅表示采集时间，不参与比较。每个后台实例只保留本机、远端各一份供比较的内容。切换所选作业或其他客户端更改读取范围后，下一次可能重新返回完整结果。标签不写入会话文件。

锁被占用时仍可返回 HTTP 200 和 `refreshPending`，无标签，不能据此清空列表或判定未变化。正常错误响应、鉴权与新版客户端对旧版后台的处理方式保持不变。

## 活动模型明细

后处理的 `parallelism.stages[].taskMs` 记录可选的 `prescanLookup`、`prescanData`、`prescanFields`、`prescanStore` 和 `legendPublish`。最后一项是组级工作。成员可显示前四项及 `fileLockWait`、`fileSync`。文件计时已包含在所属阶段内，分项按并行任务累计。客户端应兼容缺少计时项和未识别的任务名。

原生结构读取和后处理子操作的 `parallelism.activeMembers` 是可选数组，只有已分配并行名额且仍在执行的 ODB 才有记录。每项含完整路径 `path`、当前计时项 `task` 和当前阶段取得名额以来的 `elapsedMs`。任务名可为空，此时显示 `parallelism.phase`。多次读取同一个操作版本，耗时和帧数仍可变化。按操作、尝试和完整路径匹配，缺少数组、离开当前组或结束时清除临时显示。

`renderWorker` 可以带累计 `framesDone`、`framesTotal`。当前绘制请求中各动画分别取最新有效写出序号后求和。未匹配请求、字段或总数、重复及较小序号均忽略。首个有效样本之后，至少新增 10 帧且有效样本跨度达到 2 秒，用跨度除以新增帧数，再乘未写出的帧数，得到可选的 `remainingMs`。超过 5 秒无新增、绘帧结束及非绘图阶段省略估计。估计不计编码、整理、发布和其他模型。进度通知不参与成功判定。

## 结构读取阶段

`odb.postprocess.scan` 的运行中快照可附带 `progress.scanDetail`。它描述来源检查、缓存处理或最终发布等瞬时工作，可能随轮询变化，不能代替行游标、状态或完成数。字段缺失时使用现有的每行进度或 `progress.phase`。后台保留原始带时间戳的日志及 `SCAN_*` 事件，WinUI 在展示时翻译识别的行。

`parallelism.stages[].activeTasks` 按计时项返回当前数目。终态和已结束阶段返回空对象。结构读取阶段的 `taskMs` 按实际执行项累计，未启动的项目可以缺省。

| 项目 | 计时范围 |
|---|---|
| `scanIdentity` | 建立或核对本次的源文件身份 |
| `scanLookup` | 查询可用的完整或快速结构缓存，包括命中后的行处理 |
| `scanBeforeRead` | 启动单项读取前再次核对来源 |
| `scanWorker` | 调用 Abaqus 读取并等待回应，含适用的进程启动和通信 |
| `scanValidate` | 核对读取后的文件身份、返回路径和读取范围 |
| `scanCacheWrite` | 核对已有缓存，按需写入及发布单模型缓存 |
| `scanPublish` | 比较最终报告，按需同步写入，等待锁、最后核对来源并发布 |

以下明细已包含在以上分项中。`sourceRecheck` 记录复核既有 ODB 身份的实际读取，`fileLockWait` 从可取消文件锁首次争用起计至取得锁或中止，`fileSync` 只记录主机同步 JSON 文件的系统调用。对应的 `activeTasks` 键仅在操作进行中有值，缺少某项时不假定有等待或写入。

这些分项可重叠，未覆盖临时目录管理等全部开销。阶段总时长看该阶段 `elapsedMs`。`queueWaitMs` 是每个实际派发项从阶段开始到取得名额的累计值，包含前期准备。勿把上述读数相加作为总耗时。

## 本机查询连接

F023。WinUI 针对无请求体的通用 GET 查询及健康检查，显式发送 `Connection: keep-alive`。HTTP/1.1 成功响应可在同一连接继续查询。每次请求独立鉴权和生成追踪号，继续核对后台实例。服务最多保留 8 条空闲连接，等候下一次请求头最多 8 秒。WinUI 空闲连接回收时间设为 4 秒。请求头读取成功后解除空闲时限，业务请求保留原来的超时与取消规则。

缺少明确复用请求、携带正文或不明确的传输边界、非成功响应、POST 及空闲名额用尽时，服务在当前响应后关闭连接。旧客户端仍可逐次建连，新客户端也兼容逐次关闭的后台。提交和关闭命令可以使用刚核对过身份的连接，仍须独立鉴权、读取请求体并取得回执。确认关闭时后台释放等候中的连接。详见[验证方法](06-testing/VALIDATION.md)。

## 自选输出变量

后处理运行和分组队列请求可在顶层增加 `outputSelection`，沿用 schemaVersion 1。省略该键即旧版完整输出。以下为局部字段示例。

```json
{
  "outputSelection": {
    "data": ["RF3", "U3", "H_CFN3", "PILE_U_MAG"],
    "staticFields": ["PILE_U_MAG"],
    "animationFields": ["PILE_CON_S_MISES"]
  }
}
```

三个数组均须给出。允许任一数组为空，至少选一项。数组内区分大小写且不得重复。图像键来自 `modules/postprocessor/render_integrity.py` 的 `FIELD_SETS`。同一个键在 data 中代表逐帧视口极值。两个图像数组均为空时不启动图像渲染。只有请求静图或缺省输出时才要求至少一种 PNG 背景。

data 还可以使用 U、UR、RF、RM 加方向 1、2、3，或 H_CFN、H_CFS、H_CFT 加方向 1、2、3 或 M。接触面积为标量 `H_CAREA`，仅允许出现在 `data` 中，不带方向、幅值或单位后缀。后台声明 `odb.postprocess.contact-area-v1` 时支持这一选项。工作台对结构读取、直接运行、分组队列及嵌套运行请求核对当前后台实例，能力缺失时提示更新或取消该项。工程量为 `AXIAL`、`MOMENT`、`REBAR`、`LOAD_SHARING`。`["FULL"]` 选择原数值工作簿，与其他数据键互斥。空选择、缺键、未知变量、重复值或显式 null 返回 HTTP 400 `INVALID_OUTPUT_SELECTION`。配置为无纵筋却要求纵筋输出、或缺少钢构件集合却选择钢构件应力，返回 `INCOMPATIBLE_OUTPUT_SELECTION`。

运行快照保留规范化后的选择。纯数据成员的渲染清单必须包含 `dataOnly: true`、匹配的变量选择和空文件映射，成员目录不得存在额外图像。恢复时另核对数值资产与原组数据键。见[输出执行范围](03-features/POSTPROCESSING.md#按变量输出f030)。

## 队列增量与结果分页

`GET /api/v1/local-queue-runtime` 省略查询参数继续返回完整快照。订阅增量时首次带 `afterRevision=0`，以后原样回送最近成功应用的 `revision`。它只标识本后台的读取版本，不可用于写入冲突判断。无变化返回 `unchanged=true` 和该版本。使用 `Prefer: wait=0` 且后台忙碌时，`refreshPending=true` 不推进本地版本。重复、格式非法或未知查询参数返回 400。

有 `baseRevision` 的响应是差量，须与本地基线匹配。按 `itemId` 合并 `queue.candidates` 和 `queue.queueItems`，仅在成员或顺序改变时返回完整 `candidateOrder` 或 `queueOrder`，据此移除旧行并重算序号。两张表一起校验完成再提交。版本断开、进程重启或没有旧快照时使用全量，差量无法校验时重新获取全量。候选勾选与当前选中行是不同状态。

F021 沿用 v1 筛选条件、排序、游标、统计和错误语义。查询优化无需重新建库，见[已建索引的筛选和翻页](03-features/POSTPROCESSING.md#已建索引的筛选和翻页f021)。

## 后处理运行中调整并行上限

提取与渲染阶段中，`parallelism.stages[].activeTasks` 显示当前任务数，`taskMs` 累计同名任务的毫秒数。`gifDrain` 记录绘图结束后等待提前编码线程返回的时间，包含提前编码回退的情况。`finalizeWait` 仅在争用本批整理锁时记录，独立于 `derive`、`numericFinalize` 和 `renderFinalize` 的实际工作时间。未执行的项可缺省。多模型可重叠，累计值不可直接相加推算整批用时。渲染清单中的同名 `processing_ms.gifDrain` 仍只描述本成员成功采用的提前编码。调低上限的提示优先，其次 `waitReason` 依次提示整理排队、GIF 收尾、图像整理和数据表整理。

数值发布补充五个可选计时键。`numericWait` 记录取得公共版本锁和持久缓存锁的耗时（含无争用时的开销），`numericLookup` 记录公共版本核对与缓存恢复，`numericPublish` 记录路径修正、公共清单校验与发布，`numericStore` 记录持久副本制作、校验与入库，`groupPublish` 记录成员标记、配置、仅数据模式回执和成员清单写入。日志省略四舍五入后为零的分项。可用 `activeTasks` 与 `waitReason` 查看当前状态，阶段总耗时仍取 `elapsedMs`。

当 `renderFinalize` 同时活跃的数量大于 1，且没有更高优先级的调低并发、排队或编码等待提示时，`waitReason` 包含正在并行整理图像的模型数。完成日志中的「后处理用时」取完成前快照的 `elapsedMs`，同名阶段的实际时长分别累加。「各模型累计用时」取任务计时，省略零值及未执行项。接口结构保持不变。

结构读取或提取操作详情新增 `parallelism`。分组取当前运行子操作的 ID。示例请求如下。

```http
POST /api/v1/odb-postprocess-operations/{id}/parallelism
Content-Type: application/json

{"schemaVersion":1,"attemptId":"当前尝试编号","expectedRevision":1,"parallelWorkers":2}
```

使用原有鉴权。并行数须为 1 至 `maximum` 的整数，越界或类型错误返回 400。操作不存在返回 404，尝试不匹配、修订号过期、已停止或不支持动态调整返回 409。成功返回 200 和最新操作快照。生效值 `limit` 改变时专属 `revision` 才递增。原始 `request`、幂等键、后续组与全局设置均保持不变。超时先重新查询，禁止把调整响应作为读取日志或模型变化的游标确认。

- `active` 为正在处理的成员数，包含核查缓存、启动和整理。 `processes` 是当前已登记的 Abaqus 启动进程数，子进程不重复计数。`waiting`、`waitReason` 显示等待数和原因。采样可在相同操作版本下变化。
- `stages` 按执行顺序列出各阶段。每阶段有 `total/completed/failed/cancelled`、等待与活动数、`cacheHits`、`elapsedMs`、`peakActive` 和 `peakProcesses`。最后阶段命中仅表示数值复用，仍可能重新渲染。未派发而终止的成员计入取消。`retriedPaths` 是本后台生命周期内对同根目录上次失败或中止路径重新发起结构读取的数量，不代表后台主动重试。
- `queueWaitMs` 是各成员从阶段开始至取得执行名额的累计等待。`taskMs` 记录数值和渲染的 worker 与整理各自耗时总和，多个成员可重叠。总耗时看 `elapsedMs`。进程树约每秒采样，`readBytes` 为进程累计逻辑读取，包含其他文件，不能当作物理磁盘吞吐量。`peakWorkingSetBytes` 为采样时工作集之和的峰值。未采到返回 null，短进程可能漏采。

本文件记录 WinUI 3 前端与 Python 3.14 控制面的 v1 合同及后续扩展；基础切片和新增业务约定并列保留。准确入口见[功能索引](03-features/FUNCTION_INDEX.md)，功能完成状态与运行证据见[当前状态](08-handoff/CURRENT_STATUS.md)，不以协议存在证明迁移已验收。控制面只监听 IPv4 回环地址，不导入 Qt，也不允许前端直接提交 shell 命令。

## 图像复用回执

分变量复用时，`group_render_receipt.sources[].convertedPngs` 为从该批原图转换且通过校验的 PNG 张数。直接复制不计入，缺省表示零。原始单底色绘制的 `render_postprocess_manifest.json` 可选 `png_rgb_sources`，从可转换的交付 PNG 相对路径映射到绘图原件的 SHA-256。缺少此记录和下述调色板记录时只复用已有格式。部分新绘批次只为新绘项生成此映射。切换底色生成的白底图在 `white_png_sources` 保留原始摘要，`files` 始终对应交付文件。详见[切换底色时按变量复用](03-features/POSTPROCESSING.md#切换底色时按变量复用)。

调色板图采用独立的 `png_palette_sources` 映射，避免旧版按 RGB 直转。每项包含原图 `sha256`、透明索引颜色 `rgb` 和像素矩形 `box`（左、上含边界，右、下不含边界）。旧清单不补推区域。直接转换时 `sources[]` 可含 `conversionKey`、`conversionWorkers`（线程上限）和 `conversionMs`（毫秒）。直接复制已转换的底图时改记 `reusedConvertedPngs` 和 `conversionBatch`。这些副本不会写入下一次转换索引。原始来源的 `group`、`batch` 和 `request_id` 不变。

分变量复用仍使用既有请求。成员的 `metadata.json` 在 `group_render_receipt` 中记录 `method`。部分重绘为 `partial`，全部从原图组合为 `assembled`。`drawn.staticFields`、`drawn.animationFields` 是本次实际重绘的变量。`sources[]` 的每一项含原始 `group`、`batch`、`request_id` 和取用的 `staticFields`、`animationFields`，有 GIF 改速时还列出 `retimed`。成员清单继续覆盖本次完整选择。`processing_ms.fieldReuse` 记录查找、核验及暂存耗时。以下单批复用回执仍保留。

独立模型也可返回 `partial` 和 `assembled`。此时 `sources[].group` 是目录名 `未分组`，成员的 `comparison_group` 仍是逻辑模型名。内部 CAE 子请求与回执中的 `viewport_anchors` 按顺序记录需恢复的视角，每项含 `field` 和 `static`。并行绘图的 `parts[].viewportAnchors` 保存完整列表，`viewportAnchor` 保留首项或空值。没有新增客户端必填参数。

运行和分组队列请求可传布尔值 `reuseMatchingGroupImages`。省略时为关闭。WinUI 默认省略关闭值，打开时请求和运行摘要携带 `true`。与旧版服务通信时省略此字段。它不参与数值或图像指纹。强制重扫优先，纯数据请求不查图片。跨组命中时，新成员的 `metadata.json` 在 `group_render_receipt` 中另记 `source_group`，与 `source_batch`、`source_request_id` 一起定位原始绘图。当前组名、静图和动画图例仍记录本次组。

## 单模型并行绘图

运行和分组队列接受可选布尔值 `parallelFieldRendering`，默认关闭。旧工作区和关闭状态不发送该字段，非布尔值返回 400。启用时运行摘要携带 `true`。它仅影响派发，计入请求幂等性，不参与提取或图像指纹。单成员组按绘图阶段的实时 `parallelWorkers` 上限决定是否使用两路。`parallelism.active` 仍是模型数，`processes` 为在途进程数。双进程完成后成员 `metadata.json` 的 `group_render_receipt.parts` 保存两路 `requestId`、动画 `fields` 和 `caeMs`。两路时间可以重叠，壁钟时间以 `renderWorker` 为准。

`group_render_receipt.parts[].animationFrames` 为这一路实际生成的动画源 PNG 总数。按所绘变量的时间轴扣除预扫缺失帧，排除静图和仅用于定位的帧。它与 GIF 编码合并相同画面后的实际帧数可能不同。旧回执可以没有此字段。 部分补画仅保留本次实际绘制的两路记录。完全复用时不沿用旧进程的 `parts`。

## 图像复用和分段计时

沿用已有的分组请求和动画参数。运行后处理时，`forceRescan=true` 同时跳过图像复用，公共数值资产仍按自身规则核查。提取阶段的 `taskMs.renderLookup` 包含索引核对、图像复制、改速与复核。新绘图才会有 `renderWorker` 和 `renderFinalize`。这些分项按成员累加，不能相加作为墙钟时间。最后阶段的 `cacheHits` 仅统计公共数值资产。

成员目录中 `metadata.json` 的 `group_render_receipt` 保留本次请求编号和状态。命中原图时额外记录 `method`（`reused` 或 `retimed`）、`source_batch` 与 `source_request_id`。原绘图批次的数据选择不同还会记录原来的 `source_data` 数组。当前批次以 `render_postprocess_manifest.json` 的 `outputSelection` 及本次组成员清单指向的数据资产为准。图像复用不代表数值也命中缓存。

新绘制的 `cae_render_ms.fields` 是当前模型 CAE 渲染循环总毫秒数，不含 CAE 启动、打开 ODB 和 GIF 整理。`fieldLookup`、`frameSwitch`、`limits` 分别表示定位和检查场、切换视口帧、检查预扫覆盖及设置色标。`frames`、`still` 表示动画和静图调用 PNG 输出接口的耗时。五项均属于总数，未覆盖取景等全部操作。旧版回执可以缺少新增的前三项。[操作说明](repowiki/postprocessor.md#怎样看首次绘图的耗时)

`render_postprocess_manifest.json` 的 `processing_ms` 分别记录 PNG 准备、GIF 编码、GIF 校验、清理及清单统计，或本次复制校验和改速校验。`gif_layouts` 按场保存画布尺寸和每个连续画面的延时块位置、覆盖的源帧数及像素摘要。旧清单继续支持查看与恢复，只有带新索引的原始批次参与复用。[实现与约束](03-features/POSTPROCESSING.md#图像复用与-gif-改速)

完整与自选动画的 `gifStreamFrames` 都统计实际提前编码的源帧总数，已扣除缺场帧。`gifDrain` 表示 CAE 返回后等待编码线程的毫秒数，`gifWall` 表示此后 GIF 收尾的毫秒数。没有提前编码时，`gifWall` 包含编码与校验，前两项省略。`gifEncode` 是各变量编码的累计值，可能与绘制重叠。内部帧通知不改变 HTTP 请求字段和完整输出文件结构。

完整模式的 `processing_ms.whiteAhead` 和 `transparentAhead` 分别记录提前制作并采用的白底、透明底 PNG 张数。早期版本或未使用辅助处理时可以缺省。新绘制的 `whiteFinalize` 为白底收尾耗时（毫秒），属于 `cleanupAndInventory` 的一部分，统计整批时不要重复相加。详见[提前处理](03-features/POSTPROCESSING.md#绘制时校验动画和制作透明帧)。

新生成的动画在 `processing_ms.gifWall` 记录整个 GIF 编码、解码核对和写入阶段的实际用时（毫秒）。`gifEncode` 和 `gifVerify` 保留各变量累计耗时，并行时会重叠。旧回执没有 `gifWall`，读取时不把缺失值补成零。透明处理与动画调度见[多变量图像整理](03-features/POSTPROCESSING.md#多变量图像整理)。

## 修改等待组

`POST /api/v1/odb-postprocess-group-queues/{operationId}/update-pending` 使用 `schemaVersion=1`、新命令的 `clientRequestId`、`expectedVersion` 和完整 `run`。按命名组或独立模型键匹配尚未启动的组，保持组编号、批次、原队列位置不变。保存传入的 `run.forceRescan`，需要沿用旧值的调用方应提交原组请求中的值。旧后台可能返回原设置，客户端应核对回执。

保留在同组的原成员须与入队时的文件身份匹配。旧记录使用大小、修改时间和内容采样，新记录再核对卷与文件编号。新增成员在更新时记录身份，派发前再次核对。队列版本过期、目标已不在等待或原文件发生变化时，返回 HTTP 409 和 `POSTPROCESS_QUEUE_CONFLICT`。拒绝的更新不改变已保存的任何组。

## 撤回未受理的提取请求

仅在用户确认原进程已经退出、完整历史未找到原队列后调用 `POST /api/v1/odb-postprocess-group-queues/withdraw-missing`。必填 `schemaVersion` 为 1、原 `clientRequestId`、绝对目录 `root` 及 `operationId`。从未收到队列编号时传空串，否则传原 32 位小写十六进制编号。成功返回 HTTP 200，含上述四个字段及 `withdrawn: true`。客户端核对全部字段后才允许归档。

同一后台重复确认同一记录返回相同回执。原请求或队列已存在（包括终态）、同目录仍有执行或暂停队列、同请求改换目录或编号时返回 409。历史不可用或正在关闭返回 503。此动作不修改持久队列，不发起、取消或恢复任何提取。对迟到提交的拦截仅覆盖当前后台会话，重启后禁止重放旧的创建请求，新任务使用新的请求编号。

## 结构读取与分组回执

F016/F022 使用 `POST /api/v1/odb-postprocess-scans` 提交路径、并行数和重扫选项。可选的 `outputSelection` 沿用运行请求的三列校验，排序后参与重复请求判定。可选布尔值 `parametersOnly` 和 `acceptFrameCounts` 默认均为 false，分别参与重复请求判定。前者允许对任意输出方案只读参数，后者仅表示可以接受帧数。

支持 `odb.postprocess.assembly-counts-v1` 的后台还接受布尔值 `acceptAssemblyCounts`，默认 false，参与重复请求判定和请求摘要。只有它与 `parametersOnly`、`acceptFrameCounts` 均为 true，且存在[仅依赖装配集合的自选方案](03-features/POSTPROCESSING.md#自选输出与装配级结构复用)时，后台才可以返回装配级目录。未声明能力的后台不发送此字段。

| 请求条件 | 没有可复用缓存时的结果 |
|---|---|
| 同时满足上述装配计数条件 | `scope=assembly`、`frameAvailability=counts_only`，只含装配级集合，未扫描实例或各单元类型 |
| 其他 `parametersOnly=true`，或只选择加载点和接触历程 | 快速结构。默认每帧含 index 与 value，`acceptFrameCounts=true` 时按步返回帧数 |
| 未声明 `parametersOnly` 或为 false，且没有选择或选择了任意图片、极值、工程表或完整数据 | 完整目录，沿用原格式，无 scope |

单项结果以 `structureCatalog.scope` 为 `parameters` 或 `assembly` 和 `fieldAvailability=not_scanned` 标明快速读取。顶层空的场名、历程预览列表及空包围盒均表示未读取。允许复用信息更完整的缓存。浏览时省略上述三个布尔值和 `outputSelection`，使用新的请求标识提交完整读取。

操作详情 `GET /api/v1/odb-postprocess-operations/{id}` 对扫描增加以下可选字段，保持 schemaVersion 1。

- 请求可显式声明布尔值 `acceptFrameCounts=true`，表示快速读取可只返回每步的准确帧数，参与重复请求判定。此时若没有信息更完整的缓存，`structureCatalog.frameAvailability` 为 `counts_only`，每个 step 只有 `name`、`frameCount`，不生成帧数组及假时间。仅当该标记出现时按 `frameCount` 读取，其他情况沿用 `frames`。未声明或为 false 时仍返回原有逐帧时间。完整读取不受该选项影响。
- `scanSequence` 是当前操作的非负游标。每次路径状态变化时增加，独立于操作版本和日志偏移。操作列表只返回游标。恢复轮询时先取详情，不能直接从列表给出的游标向后读。
- `scanChanges` 按序号升序返回每条发生过变化的完整路径的**最新状态**。省略查询参数或传 `afterScanSequence=0` 取全部，传上次成功应用的游标仅取较新项，无变化返回空数组。中间状态可能合并，序号不要求连续。非法、重复、越界游标或在非扫描操作上使用游标返回 HTTP 400 和 `INVALID_QUERY`。
- 每条包含 `sequence`、`path`、`status` 及 `message`。状态为 `running`、`cached`、`succeeded`、`failed` 或 `cancelled`。成功和缓存命中含 `item`（与最终结构项相同），单项错误可附带含错误原因的结构项。未收到变化的模型仍在等待。源文件复核失败可以撤销较早的成功。
- 成功终态仍返回整批 `result.items`，须同时核对单项错误。失败或取消不能当作整批成功。新后台重开后以缓存身份复核为准，旧操作游标不能用于新请求。旧后台没有增量字段时，前台沿用整批终态。

分组队列 `/api/v1/odb-postprocess-group-queues` 的 `groups[].childSummary` 可缺省。内容为阶段 `phase`、百分数 `percent`、累计日志行数 `logPosition`、最后日志时间 `lastLogAt`（可为空）及有限类别的 `logSummary`。运行中按间隔保存，关键状态随父记录保存。仅更新进度不推进命令版本。父回执保留分组结论，子任务详情 404、超时、旧版本迟到或缺少摘要均不能改变父状态与退出许可。

`groups[].sharingWarnings` 为可选非负整数，表示本组已核验、已发布且荷载分担存在缺项的模型数，上限为该组 `result.outputCount`。普通完成、恢复核验和中断确认均从本批成员指向的公共数据读取。旧记录缺省时客户端不显示提示，不能由此断定旧结果分量齐全。状态和目录计数仍描述发布结果。

## 远端作业回执异常（F010）

准备阶段无效回执使作业失败。启动意图已保存但身份不完整时保留原操作核对，重复请求不触发第二次启动。暂停或恢复未收到有效退出码时返回 HTTP 502 和 `REMOTE_JOB_CONTROL_UNCONFIRMED`，不推断暂停状态改变。详见[命令与核对字段](03-features/REMOTE_JOBS.md#后台如何核对服务器回执)。

## 本机作业命令预览（F003）

`POST /api/v1/local-job-draft-previews` 与正式队列的 `enqueueDraft` 使用相同的本机草稿字段。预览响应的 `command` 包含实际选定的 INP、前置引用、子程序、计算参数和同名处理完成后的 `ask_delete=OFF`。`workDirectory` 给出实际计算目录，`archivePath` 为预计归档路径或保留结果的计算目录。同名结果处理、暂存和派发发生在执行阶段。

`useSsdCalculation=false` 时忽略 `calculationRootDir`。API 调用方可以单独指定 `archiveDir`。新建页面在 SSD 选项关闭时省略两个目录的值。子程序必须是已有文件。尚待前置作业生成的 ODB 可以先填入草稿，启动时再核对。字段校验失败时预览响应会给出 `valid=false` 与 `validationMessage`，命令留空。

本机 `enqueueDraft` 成功响应在 `stats.nextStartMaxParallel` 返回本次草稿确认的并行上限，供工作台预填下次「开始队列」。真正开始调度时沿用该次启动请求的 `maxParallel`。已在运行的队列使用当前运行的上限。

本机暂停或恢复命令退出码非零时，返回 409 `LOCAL_CONTROL_FAILED`。当 10 秒内未收到退出状态时，返回 409 `LOCAL_CONTROL_PENDING`，应查询运行快照。原命令还在处理期间重复发送会返回 `LOCAL_CONTROL_BUSY`。回执晚于该执行结束时，以实际终态为准。[作业概览的状态说明](03-features/LOCAL_SCHEDULING.md#暂停和恢复运行中的本机作业)

队列命令发布 `joblist.json` 遇到 Windows 共享占用时会短暂重试。写入持续受阻时返回 503 `JOB_QUEUE_SAVE_FAILED`，消息给出路径和原因。原文件保留，解除占用后可重试。[交互复测](08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md)

### 队列编辑与冲突（F004/F005/F011）

队列快照的候选行、正式行和重启动链节点提供 `editRevision` 字符串。客户端在打开编辑框时记下该值。作业标识、输入路径、可编辑设置或重启动依赖改变会更新版本，勾选、内存采样、状态文本和无关行的修改不影响版本。命令仍单独校验作业当前状态是否可编辑。

向 `POST /api/v1/job-queue-commands` 提交 `updateCandidate` 或 `updateQueueItem` 时可附上 `expectedEditRevision`。批量 `setCandidateDirectories` 可附 `expectedEditRevisions`，对象的键为全部目标 `itemId`，值为各自的版本。批量版本不完整、版本为空或类型错误返回 400 `INVALID_QUEUE_COMMAND_FIELD`。任一目标版本过期或写入前检测到文件被外部替换时，返回 409 `JOB_QUEUE_REVISION_CONFLICT`，整次修改不写入。刷新后重新核对设置再提交。旧客户端可省略版本，后台仍在共享锁内读取最新状态并执行命令，但无法判断历史编辑框打开时的值。

队列文件解析失败、列表或记录结构错误时返回 500 `JOB_QUEUE_STATE_UNREADABLE`，`details.reason` 说明原因，记录位置从 0 开始。先保留原件并修复或从备份恢复，再重新读取。[持久化与恢复条件](03-features/LOCAL_SCHEDULING.md#队列文件的事务与旧格式)

## 启动与就绪

### 单个已发布批次的缺失索引

F021。后台能力 `result.index.only-if-missing-v1` 支持在 `POST /api/v1/result-index-builds` 增加可选布尔值 `onlyIfMissing`。省略或 false 沿用手动刷新。true 只补建指定普通组下已发布的时间目录，要求路径无重定向且身份未变。此模式参与请求幂等性校验，不能用同一请求编号改为手动覆盖。执行前复查发布状态，写入锁内检查已有索引。若索引已存在，成功快照的 `metadata.skipped` 为 `existing`，仅重新读取，保留原索引。只在启用时回显 `request.onlyIfMissing`。取消、失败与恢复沿用单项任务接口。前端遇到旧后台时保留手动入口。

### 批量补建结果索引（F021）

后台通过 `result.index.batch-v1` 声明支持。向 `POST /api/v1/result-index-batches` 提交 `schemaVersion: 1`、`clientRequestId`、`root` 和 `scopeDirectory`。范围为已读取的结果根目录或其下的普通对比组。返回 202 和 `batchId`。同一个请求编号和范围可重复提交，改变范围返回 409。用 `GET /api/v1/result-index-batches/{batchId}` 查询，用同一路径加 `/cancel` 发送 POST 取消。

快照中 `total` 为范围内的时间目录总数。`succeeded` 为本次建成数，`skipped` 包含已有索引和已有活动任务的目录。`processed` 为建成、跳过、失败及取消的合计。`waiting` 和 `active` 分别表示尚在等待和正在执行的目录数。`failures` 含失败目录及原因。单项目录沿用 `result-index-builds` 协议，属于批次时额外返回 `batchId`。退出保护包含等待与执行中的所有成员。

单独提交的刷新优先于等待中的批量成员。每个索引以独立文件锁保护并原子发布。发布后到达的取消请求保留成功结果。后台进程重启后，重新提交范围会跳过已经发布的索引，原进程中的批次编号随进程结束失效。

另一实例持有写入锁时，本次刷新记录为失败，错误的 `details.exceptionType` 为 `ResultIndexLocked`，`retryable` 为 `true`。可以继续读取原索引。写入者结束后，以新的 `clientRequestId` 再次提交刷新；重复查询原操作仍会得到当时的失败记录。

### 中断后的结果范围（F021）

`POST /api/v1/result-scopes` 隐藏带未完成标志的成员及批次。若子目录全部未完成，且批次本身没有可浏览的普通文件，则目录树与批量建索引均跳过这一批。旧版直接存放文件的批次仍可见。已发布成员保留，`includeInternal` 也不绕过未完成标志。

直接把未完成的目录作为结果根、记录范围或直接浏览路径，以及用 `POST /api/v1/result-previews` 打开其中的文件，均返回 409 `RESULT_OUTPUT_INCOMPLETE`。重新读取目录后可见已完成的批次。请求和响应字段不变。

### Excel 工作表预览（F021）

工作簿的压缩包、XML 或共享文本无法解析时返回 422 `RESULT_PREVIEW_FAILED`。错误消息提示确认文件写完后重新选择。失败请求不会写入相邻页缓存。已返回的首页只代表所读范围，不能据此判断后续页完整。读取期间或重新请求时版本已变化仍返回 409 `RESULT_PREVIEW_CHANGED`。

`POST /api/v1/result-previews` 接受已读取结果目录 `root`、所选文件 `path` 和原有的可选行数上限 `maxRows`。XLSX 可附带 `worksheet` 精确选择工作表。省略时读取工作簿顺序中的第一张可见数据表。表格响应保留 `headers`、`rows`、`truncated`，并为 XLSX 附带可见数据表名称数组 `worksheets` 和当前名称 `selectedWorksheet`。旧式仅含单张表 XML 的文件仍可按默认方式读取，返回空名称数组和 `null`。CSV、文本和图像的原有响应字段不变。

隐藏表、深度隐藏表和图表页不在可选范围。空工作表返回空的表头与行。名称不可用时返回 422 `RESULT_WORKSHEET_UNAVAILABLE`。工作簿没有可见数据表、数据关系损坏或无法读取时返回 422 `RESULT_PREVIEW_FAILED`。非 XLSX 文件指定工作表或传入无效名称类型时返回 400 `INVALID_RESULT_WORKSHEET`。选择表使用工作簿内部关系，文件路径仍按原有结果根目录限制校验。

CSV、TSV 和文本预览按 Unicode 字节顺序标记读取 UTF-8、UTF-16 或 UTF-32。无标记时优先 UTF-8，失败后尝试 GB18030。文件中无法解码的字节返回 422 `RESULT_PREVIEW_FAILED`。文本的 `text` 字段保留原换行，最多展示开头 256 KiB 范围内的完整字符，超限时 `truncated=true`。CSV 与 TSV 按逗号或制表符分别解析，按逻辑记录限制行数。

文本格式的 `.rpt`、`.sta`、`.msg`、`.dat` 和 `.log` 截断时，`kind=text` 的响应可额外返回 `textTail`，包含同一次读取中最后至多 64 KiB 的可显示行。没有可辨认的行边界时省略。旧客户端可忽略这个字段。读取期间文件发生变化时返回 409 `RESULT_PREVIEW_CHANGED`，二进制空字符或解码失败返回 422 `RESULT_PREVIEW_FAILED`。

### 表格预览翻页（F021）

仍使用 `POST /api/v1/result-previews`。首次请求不传分页字段。仅表格响应增加 `fileRevision`、`pageSize` 和从 0 开始的 `rowOffset`。`truncated` 表示存在下一页。旧后台不提供这些字段时，WinUI 保留原首屏预览，不显示翻页控件。

翻页沿用原文件、工作表、`fileRevision`，将返回的 `pageSize` 作为 `maxRows`（1–100）。传 `rowOffset` 指定页首，必须是非负整数且为页大小的整数倍。传 `lastPage: true` 时省略 `rowOffset`。切换工作表只需保留文件版本并传新表名。CSV 和 TSV 的偏移不包括表头。XLSX 以行号计数且保留内部空行。仅查看所选行，不预先计算总页数。

错误包括 400 `INVALID_PREVIEW_PAGE`（类型、偏移、版本参数或文件类型无效）、409 `RESULT_PREVIEW_CHANGED`（预览前后或两次请求间文件身份、大小或时间戳改变）、422 `RESULT_PAGE_UNAVAILABLE`（页首超出末行）。文件版本只用于判断预览是否连续。每次仍校验根目录及所选路径。Windows 在可用时将额外的元数据变更时间纳入不透明的 `fileRevision`。读取普通文本和报告时也会核对读取前后的版本。收到 409 后须重新请求首页，不携带旧版本、旧偏移或末页标志。[文件重新读取](03-features/POSTPROCESSING.md#文件更新后的预览)

单个后台可以复用同一版本、工作表和页大小的非首页记录。命中后仍按本次请求重新打开文件、核对访问权限和版本。未带 `fileRevision` 的新选择会丢弃该版本的旧页并重新读取首页。之前开始的 Excel 和 CSV 请求不能再写入这些页。Excel 定位时也可复用同页大小的相邻完整页。首屏和翻页的请求及回执字段保持兼容，客户端无需管理缓存。CSV 还可按同一版本和解码方式复用逻辑记录位置，改变页大小不会改变记录编号。[复用边界](03-features/POSTPROCESSING.md#预览长表的首末页f021)

### 结果记录排序（F021）

当 `scope` 等于已验证的 `timeDirectory` 且 `includeInternal=true` 时，结果中增加一条可按普通规则筛选、排序、分页的索引诊断记录（`internal=true`、`section=info`、`recommended=false`）。其只读展示使用同一响应中的 `indexMetadata`。`totalCount` 和 `sectionCounts` 包含符合显示规则的诊断项，元数据的 `record_count` 是库内普通记录数。直接浏览和模型子目录均不生成该项。

`POST /api/v1/result-records` 在指定范围内先筛选和排序，再分页。可选的 `sortBy` 接受 `default`、`recommended`、`useCase`、`name`、`description`、`path`、`size` 或 `modified`。`sortDescending` 接受布尔值，省略时升序。省略 `sortBy`、传 `null` 或 `default` 都沿用该来源的默认顺序。响应回显实际的 `sortBy` 和 `sortDescending`，默认顺序统一回显 `default` 和 `false`。非法字段值或方向类型返回 400 `INVALID_RESULT_SORT`。

索引和公共数据版本查询的默认顺序为推荐优先、用途、自然文件名、路径。直接浏览默认文件夹优先，同类按自然文件名排序。自选顺序在直接浏览中也保留文件夹优先。名称和路径按自然序比较。路径采用 `relativePath`，范围内是相对路径，引用范围外的公共资产时保留完整路径。大小按字节、修改时间按纳秒数比较。无有效值的记录排在所属类型末尾，同值继续按自然文件名、原名、路径区分。索引及公共数据版本用 `offset` 翻页。

### 结果目录直接翻页（F021）

`directDirectory` 只列当前目录一层。首次读取、刷新、更换排序、筛选或目录时省略 `directAnchor` 并从 `offset: 0` 开始。响应非空时，首行和末行的 `sortAnchor` 可用于翻页，只有一条记录时共用该行。客户端原样传回边界行的 `name`、`isDirectory`、`sortAnchor`，并加入 `direction`。`after` 使用末行取下一页，`before` 使用首行取相邻上一页。两者都以请求的显示顺序返回。默认顺序兼容旧边界，例如 `{"name":"curve500.csv","isDirectory":false,"direction":"after"}`。

自选顺序的边界保存当时的排序值，边界文件已删除也能定位。自选顺序缺少令牌、令牌损坏、与目录、排序字段、升降方向或行身份不符，或索引查询携带直接浏览边界，返回 400 `INVALID_DIRECT_ANCHOR`。带边界的请求根据本次目录内容重新计算 `offset`、`filteredCount` 和 `hasMore`。向前翻到开头时可能少于 `limit` 条且仍有下一页。目录持续变化时各次请求读取各自的现状。仅用绝对偏移的调用也可翻页，深页会分段扫描。每页上限为 500 项。

### 历史远端作业输出（F005/F009/F010）

资源页调用 `POST /api/v1/remote-file-listings` 或 `POST /api/v1/remote-transfers` 时可携带 `expectedProfile`，其结构与服务器配置相同。后台只使用归一化的主机、端口、账号、主机指纹、计算目录、允许目录与 Abaqus 命令识别目标。显式传入空值或同时传入 `sourceOperationId` 会返回 400。浏览时在 SSH 通信锁内核对，新传输在受理和实际读写前各核对一次。创建时连接不匹配返回 409 `REMOTE_CONNECTION_CHANGED`，排队后换机则该任务失败。重放同一请求返回原任务，同一请求编号指定另一目标返回 409 `IDEMPOTENCY_CONFLICT`。

旧客户端省略两项身份字段时，浏览使用当前连接，传输绑定受理时已连接的主机。尚未建立连接时，新传输返回 409。历史作业仍从作业日志获取目标，可在重新启动前台或后台后使用。

`POST /api/v1/remote-file-listings` 和下载方向的 `POST /api/v1/remote-transfers` 接受可选 `sourceOperationId`，为远端作业的 32 位小写十六进制编号。普通资源页省略此字段。提供编号时从持久作业记录解析对应的服务器身份，作业下载还要匹配已登记的输出路径。目录请求遇到不同连接返回 409 `REMOTE_CONNECTION_CHANGED`。已受理的下载在执行文件操作前核对连接，错服时状态为 failed，保留目标文件。编号加入传输幂等签名并随该任务的 request 返回。未知作业返回 404，错误编号、未登记的输出和以作业身份上传均返回 400。

### 候选及正式队列的目录编辑（F004）

`POST /api/v1/job-queue-commands` 的 `setCandidateDirectories` 要求非空 `itemIds`，并接收一个或多个可选字段 `calculationRootDir`、`archiveDir`、`cleanupAfterArchive`。前两个字段是已存在的文件夹绝对路径，空字符串表示清除。清理字段接受 JSON 布尔值。省略字段表示保留每个目标各自的值，JSON null 不作为清除。清空任一目录会关掉清理，同时请求开启清理会报错。只有明确请求开启清理才可从关闭转为开启。`updateCandidate` 与 `updateQueueItem` 也接收上述三个可选字段。

批量命令根据最终工作目录与作业名检查所选项之间及其与其他候选、未终结正式作业的冲突。全部通过后一次保存，`changed` 为实际修改的候选数。选中标识失效返回 404 `QUEUE_ITEM_NOT_FOUND`，目录无效返回 400 `INVALID_QUEUE_DIRECTORY`，清理条件不满足返回 400 `INVALID_QUEUE_CLEANUP`，同名冲突返回 409 `QUEUE_DIRECTORY_CONFLICT`。失败均保留整批原值。

队列快照的 `calculationRootDir`、`archiveDir`、`archiveAfterComplete`、`cleanupAfterArchive` 表示原始保存配置，缺失目录默认空串，缺失布尔值默认 false。`effectiveWorkDir` 和 `archiveDestination` 仍分别表示作业工作目录和实际发布的归档位置。旧归档标记与路径不一致时的执行约定见[本机调度](03-features/LOCAL_SCHEDULING.md)。

### 外部扫描响应补充（2026-11-18，F004/F005）

队列快照新增 `externalScanActive` 布尔字段，旧后台缺省 false。包括 `GET /api/v1/job-queues`、`GET /api/v1/local-queue-runtime` 的 queue 及队列命令响应的 snapshot；扫描期间读取最近保存状态。`scanExternalJobs` 命令保持同步返回最终结果，同一后台重复手动扫描返回 409 `EXTERNAL_SCAN_BUSY`；关闭后拒绝开始/合并，返回 503 `CONTROL_PLANE_SHUTTING_DOWN`。

2026-11-19：同一快照增加 `externalManualScanActive`（旧后台缺省false），仅手动扫描期间为true；`externalScanActive`仍涵盖自动/手动扫描的互斥状态，原语义不变。界面“扫描中”与按钮禁用使用前者，自动监测不造成按钮闪烁。失败、取消关闭或完成均释放手动标记，手动请求与背景扫描相撞仍按既有409处理。

空轮询读取队列时两个扫描标记均为 false。有待监测目录后才进入独占扫描。手动请求如遇队列正在读取，可在读取结束后继续。

成功响应的 `added`、`updated`、`statusOnlyUpdates` 按实际合并条数统计；有过期或本机执行器管理记录时新增可选 `stats.staleResultsSkipped`，不会覆盖扫描期间的新状态。扫描失败不发布部分结果。目录输入和原状态证据规则不变，详见 [本机扫描说明](03-features/LOCAL_SCHEDULING.md)。

### 连接状态响应补充（2026-11-18，F008）

`GET /api/v1/remote-servers` 的 `connection` 新增可选 `busy`（布尔，旧后台缺省 false）和 `activity`（可读状态文本，空闲为空）。远端 I/O 执行期间返回最近完整发布的状态，不等待连接锁；资源值沿用原采样时间，并明确为上次读取。连接切换时 `status=connecting`、`resource=null`，不沿用旧机器资源。操作完成/失败/需确认指纹后发布对应状态并清除 busy。服务器命令 POST 返回本次操作的最终快照，仍遵守身份/指纹/活动任务校验。只读返回值与内部资源独立，事件游标随对应完整快照发布。

`POST /api/v1/remote-server-commands` 的 `refresh` / `disconnect` 可附已有结构的非敏感 `profile`，含主机、端口、用户名、指纹、计算目录、Abaqus命令与允许目录。后台在同一通信锁内用server_identity核对当前连接，再执行动作；不匹配返回409 `REMOTE_CONNECTION_CHANGED`，不刷新/断开其他服务器。WinUI新入口携带发起时身份；旧客户端省略profile的调用保持兼容。配置名称不是身份替代，密码或私钥内容不随此请求发送。

已保存的服务器密钥发生变化时，`connect` 返回 409 `REMOTE_HOST_KEY_CHANGED`。快照的 `connection.pendingFingerprint` 提供此次观察到的指纹。用户从独立来源核实后，用同一份已保存配置和 `confirmFingerprint` 重新连接；后台核对配置和本次握手的密钥，认证成功后按请求的 `saveProfile` 保存。放弃核对发送 `cancelHostKeyReview`，带上原 `profile` 与观察到的 `confirmFingerprint`。已失效的核对返回 409 `REMOTE_HOST_KEY_REVIEW_EXPIRED`。资源刷新失败时快照清空 `resource`。[连接操作](03-features/REMOTE_JOBS.md)

### GPU 与精度补充（2026-11-18，F028）

本机草稿/入队 draft、远端预览/创建增加可选 `gpuCount`（null 或 0–1024 整数）、`explicitPrecision`（default/off/explicit/both/constraint）、`outputPrecision`（default/single/full）。缺省均沿用环境，GPU=0 明确关闭；拒绝布尔、小数 GPU 及未知/null 精度。错误 400 `INVALID_EXECUTION_OPTIONS`。Explicit 双精度配单个用户子程序 .obj/.o 同样在启动前拒绝。

队列更新省略字段保持原值；gpuCount:null 和精度 default 撤销覆盖。队列投影与远端 request 快照公开三字段；远端恢复缺字段的旧记录取默认。同请求 ID 改变任一选项为请求冲突。三项进入非默认内存历史键，但不构成 GPU 独占调度；详见 [F028](03-features/EXECUTION_OPTIONS.md)。

### 作业结束提醒补充（2026-11-18，F027）

健康能力 `job.notifications-v1`。`GET /api/v1/job-notifications` 返回 `schemaVersion=1`、`unreadCount`、最多 50 条未读 `items`、可空的 `persistenceWarning`；每条含 `id/source/executionId/jobId/jobName/status/message/workDirectory/observedAt/read`，按记录时间倒序。`observedAt` 是记录/恢复观察时间。`status` 仅为 succeeded/failed/cancelled；未知、断线和活动状态不作为结束。

`POST /api/v1/job-notification-acknowledgements` 只接受 `{schemaVersion:1, ids:[...]}`，1–50 个已知 ID。重复确认幂等，逐条持久保存后返回当前快照；批量后续项失败时先前已保存项不回滚。错误为 400 `INVALID_JOB_NOTIFICATION_ACK`、404 `JOB_NOTIFICATION_NOT_FOUND`、503 `JOB_NOTIFICATION_HISTORY_UNAVAILABLE` / `JOB_NOTIFICATION_STORAGE_UNAVAILABLE`。遵循普通 POST 关闭准入，准备关闭/已预留退出时拒绝修改。

远端请求可选 `notify`，严格布尔类型，省略默认 true；进入请求幂等签名及持久恢复记录。本机沿用 `complete_notify`。队列条目增加 `attemptId`（旧条目为空）；查看本机提醒必须匹配此执行 ID，不能仅以 job ID 或名称定位。提醒规则见 [F027 说明](03-features/JOB_NOTIFICATIONS.md)。

### 远端完成确认补充（2026-11-18，F010）

作业概览自动读取 `GET /api/v1/remote-jobs` 时可发送 `Prefer: wait=0`。后台正在写入或读取远端作业状态时，若此次读取未能取得锁，返回 HTTP 200 和 `{"schemaVersion":1,"refreshPending":true}`，省略 `operations` 和 `eventCursor`。客户端保留上次确认的结果，并在下次轮询重试。`activeOnly=true` 支持相同语义。未指定该请求头的客户端仍等待读取完整列表；历史记录无法读取等原有错误继续按错误响应处理。

持久恢复补充：快照新增可选 `trackingState`（preparing/tracking/reconnecting/submission_unknown/unverified/finished/interrupted）和 `persistenceWarning`。启动后 SSH 失败不再返回终态失败，而保持 running/cancelling；重连后核对原回执与原任务。历史错误返回 503 `REMOTE_JOB_HISTORY_UNAVAILABLE`；保存错误返回 503 `REMOTE_JOB_STORAGE_UNAVAILABLE`，不启动新计算。preparing 阶段未取消的作业在后台重启后返回 failed / `REMOTE_PREPARATION_INTERRUPTED`，明确没有自动提交；线程提交失败为 `REMOTE_JOB_DISPATCH_FAILED`。同一 `clientRequestId`、同参数跨后台返回原操作，不重新要求已上传本地源文件存在；新请求仍验证本地文件。活动作业只允许连接相同的固定服务器身份/路径范围，存在活动传输时仍拒绝切换/重连，返回 409 `REMOTE_SESSION_BUSY`。取消成功写入后才通知线程，写入失败返回 503，不发送该终止请求。排队时可立即返回 cancelled。提交后的终止意图跨重启保持 cancelling，未核对时暂缓远端控制。重复取消返回当前快照。终止过程中暂停或恢复返回 409 `REMOTE_JOB_CANCELLING`，其他非 tracking 情形返回 409 `REMOTE_JOB_NOT_STARTED`。细节见 [ADR 0012](submitter/adr/0012-durable-remote-tracking.md)。

`POST /api/v1/remote-jobs` 可附带 `expectedProfile`，取自远端服务器状态的 `connection.profile`。受理新请求时核对当前连接的目标。已登记同一编号时核对原参数和服务器，可在离线或切换服务器后读回原作业。参数或目标冲突返回 409 `IDEMPOTENCY_CONFLICT`。新提交指向与当前连接不同的服务器返回 409 `REMOTE_CONNECTION_CHANGED`。

`POST /api/v1/remote-job-lookups` 接收原提交参数和必填的 `expectedProfile`，只读查询，返回 200 与原回执，或 404 `REMOTE_JOB_REQUEST_NOT_FOUND`。`POST /api/v1/remote-job-withdrawals` 接收相同请求体。若编号已登记则返回原回执；否则在后台持久记录该编号后返回 200、`trackingState=withdrawn`。迟到的提交也读回该记录，作业列表和作业结束提醒均不展示它。写入失败返回 503，客户端须保留原编号。

`remote-jobs` 的公开 DTO 结构保持兼容。收到成功文本后仍为 running（取消请求期间 cancelling），phase 说明正在确认，须 launcher/锁已停止且四种输出签名连续 3 次稳定才终结。数据检查不再凭进程连续消失判成功；稳定 5 次无成功证据返回 failed / `REMOTE_JOB_EXIT_UNCONFIRMED`。错误与非请求终止优先于成功，代码分别为 `ABAQUS_REMOTE_ERROR`、`REMOTE_JOB_TERMINATED`；不可读探测继续活动并重置确认。内部探针增加 launcher 创建时间、probe_complete、output_signature、DAT/MSG 尾部；它们不是新增公共请求字段。细节与连接中断/重启限制见 [远端作业说明](03-features/REMOTE_JOBS.md)。

### 取消单次归档（F005）

`GET /api/v1/local-queue-runtime` 中的本机执行条目增加 `archiveOperationId`。首次随计算归档时进入 `archiving` 才分配编号，每次独立恢复都分配新编号。同一 `attemptId` 可以有多次恢复。

作业概览通过 `POST /api/v1/local-queue-controls` 发送 `schemaVersion=1`、`action=cancelArchive`、只含一项的 `itemIds`、`attemptId` 与 `archiveOperationId`。服务端在同一调度锁内核对作业、计算执行、归档编号和当前阶段。202 表示受理，随后读取实际终态。缺少执行或归档编号、多选返回 400 `INVALID_ARCHIVE_TARGET`，旧确认或已经结束返回 409 `ARCHIVE_TARGET_CHANGED`。无法核对编号时，前台不会回退到通用终止命令。原 `terminate` 和整队操作继续兼容已有客户端。

### 本机调度补充（2026-11-18，F004/F005）

`POST /api/v1/local-queue-controls` 增加两种版本 1 的操作。使用 `previewTerminateAll` 获取 `confirmationId`、`schedulingActive`、`pending[]`、`running[]` 和 `untouchedCount`。每项目标包含正式队列的 `itemId`、`attemptId`、`jobName`、`inpPath`；活动项以 `archiveOnly` 区分归档。使用 `terminateAll` 回传原确认编号，由后台复查同一批作业、执行尝试和调度会话。返回 `status: accepted`、`pendingCancelled`、`terminationRequested` 和 `untouchedCount`。已受理的编号可在原队列读取相同回执。预览过期或范围变化返回 `LOCAL_QUEUE_TERMINATION_SCOPE_CHANGED`，记录中断返回 `LOCAL_QUEUE_TERMINATION_INTERRUPTED`。客户端应显示相应提示。[范围与用户流程](03-features/LOCAL_SCHEDULING.md#终止整个本机队列)

`GET /api/v1/local-queue-runtime` 保留现有结构并增加可选兼容字段 `schedulerMessage`（空字符串表示无调度提示）；`operations[]` 增加 `attemptId`，每次真正分配执行生成新的身份，后台重启观察原作业时保留身份、不重放操作。

从 2026-11-28 起，自动刷新可在此 GET 请求中发送 `Prefer: wait=0`。调度器和队列均可读取时，服务器返回原有完整快照。任一队列锁正被其他线程占用时，服务器立即返回 HTTP 200 和 `{"schemaVersion":1,"refreshPending":true}`。这次响应只表示需要重试。界面保留上次确认的作业、选区与日志，在下一次轮询重新读取。首次读取期间显示「正在读取」，取得完整快照后再显示队列数量。作业概览可独立更新已取得的远端作业。

省略请求头时，服务器等待取得锁后读取。当队列文件损坏等实际读取错误发生时，两种读取都返回原有错误。`wait=0` 只控制队列锁等待，取得锁后的文件读取仍需正常完成。用户指令、提交后核对及关闭流程使用各自的实时读取与校验。旧版服务器忽略该可选请求头并返回完整快照。

`POST /api/v1/local-queue-controls` 的 `start` 在待运行未暂停条目的 Core 未设置时返回 409 `LOCAL_QUEUE_CORE_REQUIRED`，`details.jobNames` 列出作业。队列不足或状态未核对不构成重复提交的许可。资源、依赖和目录等待显示在队列消息与 `pendingReason`；保存/派发异常暂停新派发并设置 `schedulerMessage`。队列文件损坏保留原文件，队列 API 返回 500 `JOB_QUEUE_STATE_UNREADABLE`，不阻止健康检查和其余服务启动。

`POST /api/v1/job-queue-commands` 的 `clearFinished` 依据删除前的队列保留幸存作业所依赖的全部前置记录，在 `stats.retainedRestartParents` 返回因此保留的条数。`removeQueueItems` 若会断开重启动依赖，整批返回 409 `RESTART_DEPENDENCY_PROTECTED`，`details.itemIds` 列出本次选中且仍被依赖的条目标识。详见[清理与移除](03-features/LOCAL_SCHEDULING.md#清理队列时保留重启动依赖)。

`clearFinished` 保留状态未知条目；删除未知或活动条目返回 409 `ACTIVE_QUEUE_ITEMS_PROTECTED`，重新排队未知条目返回 409 `QUEUE_ITEMS_NOT_REQUEUEABLE`。扫描核对后处于待确认状态的条目允许用户明确重新排队。重启扫描及双文件持久边界见 [本机调度说明](03-features/LOCAL_SCHEDULING.md)。

### 重启动链的上游诊断（F011）

同一个后台曾经读到或保存过队列后，如果文件丢失或损坏，读取重启动链、请求重启动计划及用旧预览申请新批次均返回 HTTP 500 和 `JOB_QUEUE_STATE_UNREADABLE`。首次使用的空目录和已保存的空队列仍可读取空图，此时按不存在的作业请求预览返回 404 和 `RESTART_JOB_NOT_FOUND`。已接收请求的幂等重放、独立结果图和原有取消流程不变。详见[队列来源一致性](03-features/LOCAL_SCHEDULING.md#队列来源一致性)。

重启动计划请求的 `itemId` 优先精确匹配正式作业行标识。找不到对应行时才兼容按 `jobId` 查询，兼容查询匹配多个作业返回 HTTP 409 和 `AMBIGUOUS_RESTART_JOB`。新批次在写入前用原目标和输出目录复核，旧预览已变化时返回 HTTP 409 和 `RESTART_PLAN_CHANGED`，不创建批次。重新预览只读，执行仍需单独请求。[使用说明](repowiki/user-guide.md#更新重启动计划)

`GET /api/v1/restart-chains` 按正式队列返回 `schemaVersion=1`。列表 `nodes` 包含重启动作业，`graphNodes` 还包含参与连线的基础作业。同一重启动作业在两处的 `validationStatus` 和 `validationMessage` 一致。

| 状态 | 含义 |
|---|---|
| `valid` | 从该节点到上游的队列依赖检查通过。生成前还须由 `POST /api/v1/restart-result-plans` 核对选中链的实际 ODB 文件并返回只读计划。 |
| `cycle`、`missing_parent`、`incompatible_path` | 节点本身处于循环、缺少前置或前置路径不相容。消息给出该节点的直接原因。 |
| `upstream_invalid` | 节点受到上游错误影响。消息给出最近一个直接出错的上游作业名和原因。循环节点及经父链通往循环的节点均返回 `stage=0`，页面显示「阶段未定」。 |

`checks.validCount` 只统计整条依赖有效的重启动作业。新增的 `checks.upstreamInvalidCount` 统计 `upstream_invalid` 作业，客户端读取旧版响应时该字段默认 0。`cycleCount`、`missingParentCount` 和 `incompatiblePathCount` 各自统计直接检查结果。客户端仅对 `validationStatus=valid` 的重启动节点提供生成入口。[迁移复测](08-handoff/ACTIVE_TASKS/TASK-002-migration.md)

### 本机内存观测补充（2026-11-18，F005/F007）

队列条目保留原 `runtimeMemoryBytes`（队列持久字段为 `rss_bytes`），新增兼容可选字段 `memoryObservationStatus`、`memoryPeakBytes`、`memoryEstimatedBytes`、`memorySampleCount`、`memoryEstimateSource`。旧客户端可忽略，旧响应在新客户端取空字符串/0 默认值。

`memoryObservationStatus` 为 `observed`（10 秒内且非未来的有效样本）、`waiting`、`unavailable`、`stale`、`ended` 或空字符串（旧记录）。非 observed 状态下旧 `runtimeMemoryBytes` 只供诊断，不应展示为新鲜占用或用于抵扣预留；结束清当前 RSS 并保留本次峰值。`memoryPeakBytes` 是该次执行的有效观测峰值；`memoryEstimatedBytes` 是带安全余量的调度参考。来源为 `observed`、`history`、`reference` 或空字符串；reference 明确指本次后台运行中其他作业的最大估计，不是该模型实测。

外部刷新即使 RSS 不变也会持久更新时间，内部时间戳不作为新增公开字段。采样失败不构成求解失败；历史保存失败通过 `schedulerMessage` 提示并保留内存重试。队列保存失败仍暂停新派发，不重启求解。身份匹配、采样覆盖及 85% 当前可用内存预算见 [内存说明](03-features/MEMORY_MONITORING.md)。

### 进程启动

本机后台与客户端对接先核对[版本、取消与失联处理](#版本取消与失联处理)。

开发环境启动命令：

```powershell
.\.venv\Scripts\python.exe -m modules.control_plane --port 0 --descriptor "<absolute-path>"
```

`--port 0` 让操作系统选择空闲端口。控制面绑定成功后，在目标目录中以临时文件加 `os.replace` 的方式原子发布 descriptor：

```json
{
  "schemaVersion": 1,
  "apiVersion": "v1",
  "instanceId": "opaque-uuid",
  "pid": 1234,
  "host": "127.0.0.1",
  "port": 54321,
  "baseUrl": "http://127.0.0.1:54321",
  "token": "random-bearer-token",
  "startedAt": "2026-08-20T12:00:00.000Z",
  "launchToken": "cold-start-correlation-nonce"
}
```

`launchToken` 不是鉴权凭据，只用于把 WinUI 发起的一次冷启动与 venv
redirector 创建的实际 Python 子进程关联。Windows 虚拟环境启动器的 PID
可能不同于最终控制面进程 PID，因此冷启动不得用 PID 相等作为唯一归属判断；
已有健康实例仍以 bearer token、`instanceId` 与 `/healthz` 共同验证。

### 版本、取消与失联处理

- WinUI 通过带鉴权的 `GET /healthz` 核对本机后台。描述文件和健康响应都必须是 `schemaVersion=1`、`apiVersion=v1`。健康响应还须满足 HTTP 200、状态 ok、实例编号一致，并同时提供 `jobQueue.scanExternalJobs` 和 `odb.resultGraph`。缺失、空值和格式错误都不能视为就绪。提交选项和升级功能会分别检查所需的额外能力。
- 单次健康检查有两秒期限。调用方取消时退出连接流程。原实例健康校验失败时重新读取描述文件并验证替代实例，启动锁内再查一次。需要自启时按本次启动标识等待就绪，等待期限为 25 秒。恢复连接不授权重新提交原来的写入命令。
- 普通查询取消时停止等待。已受理的操作按各自的操作编号核对状态，停止任务应按[取消操作](#取消操作)单独请求。已发出的[关闭提交](#可撤销的窗口关闭协议)仅向原实例核对。命令示例见 [ODB 兼容性检查](#odb-兼容性检查)，事件结构及进程内游标见[事件重放](#事件重放)。
- HTTP 访问记录限于请求方法、状态码和服务生成的追踪号。请求处理中的未预期错误另记异常类型。用响应头 `X-Trace-Id` 匹配记录。WinUI 健康诊断只采用固定原因、状态码或错误类型，子进程启动错误按预定义类别提示。请求参数、授权头、响应原文、异常消息和进程输出原文均不进入这些诊断。此约定仅适用于上述通道，作业自己的求解日志仍可能包含模型路径。

控制面正常退出时仅删除仍属于自身 `instanceId` 的 descriptor，避免旧进程删除新实例的连接信息。

## 鉴权与编码

所有已定义的业务端点（包括 `/healthz`）都要求：

```http
Authorization: Bearer <descriptor.token>
```

JSON 使用 UTF-8，路径保持原始 Unicode 文本。错误响应具有统一结构：

```json
{
  "schemaVersion": 1,
  "error": {
    "code": "ROOT_NOT_FOUND",
    "message": "ODB 根目录不存在或无法解析",
    "retryable": false,
    "traceId": "opaque-uuid",
    "details": {}
  }
}
```

## 健康检查

```http
GET /healthz
```

成功响应：

```json
{
  "schemaVersion": 1,
  "apiVersion": "v1",
  "status": "ok",
  "instanceId": "opaque-uuid",
  "pid": 1234,
  "startedAt": "2026-08-20T12:00:00.000Z",
  "capabilities": ["jobQueue.scanExternalJobs", "odb.resultGraph"],
  "eventCursor": 0
}
```

## ODB 发现

```http
POST /api/v1/odb-discoveries
Content-Type: application/json; charset=utf-8
```

请求：

```json
{
  "schemaVersion": 1,
  "root": "G:\\计算工程",
  "recursive": true
}
```

`recursive` 可省略，默认为 `true`。v1 拒绝未知请求字段。根目录必须存在且可解析。

若健康检查列出 `odb.postprocess.legacy-workspace-v1`，客户端可传布尔值 `includeLegacyWorkspace`。默认值为 `false`。显式请求且存在匹配的旧工程时，响应增加 `legacyWorkspace`，包含规范化的 `root`、依执行顺序排列的 `groups`（`name/members/legendOverrides`）、`rows`（`path/selected/parameters`）和显式保存的 `output` 字段。模型参数中的 `null` 表示下一次读结构时取新建议。未找到工程时省略整个字段，旧配置格式错误进入 `warnings`，不影响 ODB 发现结果。

支持完整组名的客户端在后台声明 `odb.postprocess.literal-group-names-v1` 时还可传 `includeLiteralGroupNames: true`。返回的每个 `groups[].name` 均代表一个组，中英文分号均可出现在名称内。对仅请求旧版工作区的客户端，遇到这类名称时返回更新提示及 ODB 发现结果，省略整份旧版配置。

发现规则：

- 扩展名 `.odb` 不区分大小写；
- 文件按相对路径自然排序，因此 `case-2.odb` 位于 `case-10.odb` 前；
- 递归时不进入 `.git`、`.venv`、`AbaqusODBPostProcessor_Results` 和 `_AbaqusODBPostProcessor_Results`；
- 忽略名称以 `-old` 结尾、包含 `-old-` 或包含 `-upgrading-` 的迁移/备份 ODB；
- 单个文件无法读取时写入 `warnings`，不会破坏其他发现结果。

成功响应：

```json
{
  "schemaVersion": 1,
  "discoveryId": "opaque-uuid",
  "root": "G:\\计算工程",
  "recursive": true,
  "odbs": [
    {
      "path": "G:\\计算工程\\case-2.odb",
      "relativePath": "case-2.odb",
      "name": "case-2.odb",
      "sizeBytes": 1024,
      "modifiedAt": "2026-08-20T12:00:00.000Z",
      "fileNameOrder": 0
    }
  ],
  "count": 1,
  "warnings": [],
  "eventCursor": 2
}
```

`fileNameOrder` 为本次完整发现结果按自然文件名排列的位置，从 0 开始。自然文件名相同时沿用相对路径发现次序。`odbs` 数组本身继续按相对路径排列。新工作区用这个位置生成运行预览和提交顺序，较早的客户端可忽略该字段。

## 发现和结果的来源标记

发现结果 `odbs[]`、兼容性操作 `results[]`、结构扫描 `result.items[]` 及逐项变化中的结构对象可带字符串 `sourceStamp`。它是设备号、文件标识、字节数和纳秒修改时间的组合摘要，独立于界面显示的毫秒时间。命中缓存时以本次已核实的文件为准。该标记不包含内容采样，不替代读取、提取或发布前的源文件验证。文件系统不提供有效文件标识时该标记为空。

从重连的局部列表恢复到完整工作区时，分别要求同一根目录、同一绝对路径和同一非空标记。缺少标记的旧响应仍可显示，但不用于接续回填。普通刷新对没有标记的旧后台保留原大小和时间判断。没有新增请求参数，取消、进度与操作编号不变。

## ODB 兼容性检查

创建只读检查操作：

```http
POST /api/v1/odb-compatibility-checks
Content-Type: application/json; charset=utf-8
```

请求的五个字段均为必填，v1 拒绝未知字段：

```json
{
  "schemaVersion": 1,
  "clientRequestId": "client-generated-stable-id",
  "root": "G:\\计算工程",
  "paths": [
    "G:\\计算工程\\case-2.odb",
    "子目录\\case-10.odb"
  ],
  "forceRescan": false
}
```

约束：

- `clientRequestId` 是客户端生成的非空稳定 ID，最长 128 个字符且不得包含控制字符；
- `root` 必须是可解析的现有目录；
- `paths` 包含 1–256 个互不重复的路径；相对路径按 `root` 解析，绝对路径也必须位于解析后的 `root` 内；
- 每个路径的扩展名必须是大小写不敏感的 `.odb`；创建操作时不强制文件仍存在，以便把发现后删除的文件稳定报告为 `missing`；
- `forceRescan=true` 跳过已有兼容性缓存读取，但仍按旧版语义写入新的稳定缓存。

服务端从 `modules/postprocessor/defaults.json` 读取 Abaqus 命令和发行版，可分别由 `ABAQUS_TOOLS_ABAQUS_COMMAND` 和 `ABAQUS_TOOLS_ABAQUS_RELEASE` 覆盖。服务端决定 worker 和缓存的位置。缓存位于 `<root>\cache`，继续用发行版和命令路径区分版本。同一后台按队列执行兼容性操作。

每次调用在缓存下使用独立的临时目录。Abaqus worker 逐文件发送进度，完成整批后写工作报告。控制面按请求顺序核对每条结果，再原子替换 `odb_compatibility_check_report.json`。部分输出、重复或意外的路径、无效状态，以及发布前确认的取消均会保留上一份完整报告。多个后台同时检查同一目录时，最后发布的完整报告可从这个固定路径读取，各操作的快照仍分别对应各自的请求。

`clientRequestId` 是幂等键。规范化后的 `root`、`paths` 与 `forceRescan` 全部相同时，重复 POST 返回原操作，同一 ID 对应不同参数时返回 `409 IDEMPOTENCY_CONFLICT`。当前版本在用户配置的 runtime 目录将受理和终态分别提交到 `odb-compatibility-receipts.sqlite3`。可用 `GET /api/v1/operations?clientRequestId=<经 URL 编码的原编号>` 按主键取得零条或一条记录，包括此前后台保存的回执。普通列表继续展示本次后台创建的操作。旧后台仅支持从当前实例的列表中匹配原编号。

重开后取回终态时保留原操作编号、执行编号、结果及结束时间。旧回执的事件游标复位为 0，事件流仍按后台实例区分。只有受理记录的请求会返回 `failed` 与 `COMPATIBILITY_CHECK_INTERRUPTED`，其执行结果待确认。重发原请求可读取同一回执，显式再检查需使用新请求编号。回执库无法访问或校验失败时返回 `COMPATIBILITY_HISTORY_UNAVAILABLE`。

创建成功返回 `202 Accepted` 和操作快照。后台线程可能在响应前已经推进状态，因此首次快照不保证仍为 `queued`：

```json
{
  "schemaVersion": 1,
  "operationId": "opaque-operation-id",
  "attemptId": "opaque-attempt-id",
  "kind": "odb.compatibility.check",
  "status": "running",
  "createdAt": "2026-08-20T12:00:00.000Z",
  "updatedAt": "2026-08-20T12:00:00.100Z",
  "version": 3,
  "progress": {
    "completed": 0,
    "total": 2,
    "currentItem": ""
  },
  "request": {
    "clientRequestId": "client-generated-stable-id",
    "root": "G:\\计算工程",
    "paths": ["G:\\计算工程\\case-2.odb", "G:\\计算工程\\case-10.odb"],
    "forceRescan": false
  },
  "results": [],
  "error": null,
  "eventCursor": 5
}
```

`status` 只允许以下小写值：

```text
queued → starting → running → succeeded
                         ↘ cancelling → cancelled / succeeded
                         ↘ failed
```

终态只有 `succeeded`、`cancelled` 和 `failed`。`version` 随状态或可见进度单调递增；`eventCursor` 指向该操作最新事件的全局 sequence。缓存命中和 Abaqus worker 的 `ODB_CHECK` 消息都会推进 `progress.completed`，完成后 `currentItem` 复位为空字符串。

只有 runner 返回全部请求路径、没有重复/越界结果且每项状态合法时，控制面才能发布 `succeeded`。成功时 `results` 保持请求顺序：

```json
{
  "path": "G:\\计算工程\\case-2.odb",
  "status": "valid",
  "message": "可由本机 Abaqus 直接读取",
  "sizeBytes": 1048576,
  "stepCount": 3
}
```

逐文件 `status` 为 `valid`、`upgrade_required`、`newer_release`、`invalid`、`missing` 或 `empty`。无法获得步数时 `stepCount` 为 `null`。文件锁、损坏、许可证等由现有 worker 归入相应逐文件结果；worker 启动失败、非零退出、缓存/报告错误或结果协议不完整则使整个操作进入 `failed`：

```json
{
  "code": "COMPATIBILITY_CHECK_FAILED",
  "message": "可读的失败摘要",
  "retryable": true,
  "details": {
    "exceptionType": "RuntimeError"
  }
}
```

### 查询操作

枚举操作：

```http
GET /api/v1/operations?activeOnly=true
```

`activeOnly` 可省略，默认 `false`，可选值为小写 `true` 和 `false`。响应按创建时间从新到旧返回本次后台的 `operations` 数组及当前全局 `eventCursor`。有原请求编号时，单独使用 `?clientRequestId=<编号>` 查询本次执行或已落盘的回执。WinUI 以快照中的 `request.root` 和 `request.paths` 恢复所选文件，仅对仍在进行的检查继续轮询。

```http
GET /api/v1/operations/<operationId>
```

成功返回 `200 OK` 和当前完整快照。不存在的 ID 返回 `404 OPERATION_NOT_FOUND`。客户端重启但控制面实例仍存活时，可用原 `operationId` 重新取得状态和结果。

### 取消操作

```http
POST /api/v1/operations/<operationId>/cancel
```

取消不需要请求正文，返回 `202 Accepted` 和最新快照。非终态先进入 `cancelling`。控制面通知该检查的 `ProcessController` 终止已关联的进程树，在关联前收到取消也会立即停止后续进程。发布前处理了取消时，终态为 `cancelled`。若完整报告已进入最终发布，即使确认应答晚于取消请求，仍会返回已经发布的结果和 `succeeded`。重复取消保留原终态。

兼容性操作发布：

- `odb.compatibility.queued`
- `odb.compatibility.starting`
- `odb.compatibility.running`
- `odb.compatibility.progress`
- `odb.compatibility.cancelling`
- `odb.compatibility.succeeded`
- `odb.compatibility.cancelled`
- `odb.compatibility.failed`

事件的 `aggregateType` 为 `operation`，`aggregateId` 等于 `operationId`，并携带相同 `attemptId`、操作版本、状态和进度。

## 事件重放

控制面提供以下有限重放端点。WinUI 通过 REST 快照轮询更新兼容性操作。重开应用后，工作台优先按保存的请求编号查询兼容性回执。没有已保存的编号时，才枚举当前后台的活动兼容性操作。兼容性页面使用快照恢复进度，SSE 的消费与序号去重另行实现。

```http
GET /api/v1/events?after=<non-negative-sequence>
Accept: text/event-stream
```

第一阶段采用有限 SSE：控制面按 sequence 重放当前进程内 `after` 之后的历史，然后发送 `replay-complete` 注释并关闭连接。客户端记录 `X-Event-Cursor`，以该值继续短轮询。若未传 `after`，可使用 `Last-Event-ID`；二者均未提供时从 `0` 开始。

```text
id: 2
event: odb.discovery.completed
data: {"schemaVersion":1,"sequence":2,"eventId":"...","occurredAt":"...","aggregateType":"odbDiscovery","aggregateId":"...","attemptId":"","version":2,"kind":"odb.discovery.completed","payload":{"root":"G:\\计算工程","recursive":true,"count":1,"warningCount":0}}

: replay-complete cursor=2
```

事件交付语义为至少一次。客户端必须按单调 `sequence` 去重，REST 响应仍是业务快照真相。

## 全受管后台退出预留

这是保留的旧主机路径。原生窗口使用下方的新关闭协议；处于关闭准备或存在已接收 POST 时，本旧接口返回 `safeToStop:false`，不抢占准备状态。

## 可撤销的窗口关闭协议

健康能力为 `controlPlane.shutdown.protocol-v1`。所有端点要求同一实例的 Bearer 鉴权，POST 正文必须有 `schemaVersion:1`，不接受未知字段。响应 `kind` 为 `controlPlane.shutdown`，包含 `requestId/state/safeToStop/pendingRequests/operations/stopBackend`；提交后还包含 `mode`。`operations` 仅提供类型、操作标识、显示名称和状态，不含凭证。

| 请求 | 正文字段（除 schemaVersion） | 行为 |
|---|---|---|
| POST `/api/v1/shutdown-requests` | `clientRequestId`：1–128 位字母、数字、下划线、点或连字符 | 建立或续期准备；相同 ID 幂等，其他活跃准备返回 409 |
| GET `/api/v1/shutdown-requests/{id}` | 无 | 查询并续期准备；已有完成回执则原样返回 |
| POST `/api/v1/shutdown-requests/{id}/abort` | 无 | 放弃准备并恢复准入；不撤回已经发出的停止 |
| POST `/api/v1/shutdown-requests/{id}/stop` | 无 | 停止调度并向管理器请求合作停止；不终止归属未知进程 |
| POST `/api/v1/shutdown-requests/{id}/commit` | `mode`：`idle`、`background` 或 `stop` | background 保留后台；idle/stop 要求所有任务、线程与已接收 POST 都结束后，由后台自行退出 |

准备租约为 60 秒，读取/停止会续期，窗口选择弹窗每 10 秒续期。租约失效返回 `SHUTDOWN_REQUEST_EXPIRED`；不会永久封锁操作。准备时新普通 POST 返回 503 `CONTROL_PLANE_CLOSE_PENDING`，已提交退出时为 `CONTROL_PLANE_SHUTTING_DOWN`。已接收请求由计数保护，仍在执行时停止/提交返回 409 `SHUTDOWN_REQUESTS_BUSY`。活动工作阻止 idle/stop 提交，返回 `SHUTDOWN_WORK_ACTIVE`；未先 stop 而提交 stop 返回 `SHUTDOWN_STOP_NOT_REQUESTED`。回执与不同提交方式冲突返回 `SHUTDOWN_COMMIT_CONFLICT`。

仅保存最近 32 个进程内完成回执，不承诺跨后台重启保存。客户端遇到提交回执丢失，只能查询原实例；不得以断连推断停止成功，或根据旧回执终止替换后台。已提交 idle/stop 后，即使响应连接丢失，后台仍完成清理退出。响应前限时读取大小受限的已声明未读正文，既覆盖解析前被拒的请求，也覆盖取消等不解析可选正文的成功命令，避免 Windows 连接重置遮蔽 200/202 或 401/503；不执行被拒请求。协议实现见 [ADR 0009](submitter/adr/0009-reversible-workbench-close.md)。

### 旧接口响应与范围

为兼容旧客户端，继续使用经过鉴权的 `POST /api/v1/odb-upgrade-shutdown-check`。这会在全部空闲时预留退出并拒绝新任务，因此不是普通状态轮询。当前成功响应包含：

```json
{"schemaVersion":1,"scope":"all-workers-v1","safeToStop":true,"operations":[]}
```

检查范围为批量结果、单步合并、升级、本机队列/作业、后处理、兼容性、索引、远端传输和远端作业，以及尚未保存的结束提醒（已保存未读不阻止退出）。任何管理器活动、线程未收尾或持久记录不可确认时拒绝整体预留；返回非空 `operations` 或 `safeToStop:false`，其他管理器仍可使用。运行状态未知时可能直接返回错误，新客户端同样保留后台。新客户端必须校验 `scope`，不能将旧版只覆盖 ODB 的成功响应视为允许结束整个后台。健康能力为 `controlPlane.shutdown.all-workers-v1`。关闭交互、同步命令协调与完整 Prepare/Commit/Abort 不在本接口完成范围，见 [ADR 0008](submitter/adr/0008-all-worker-shutdown-fence.md)。

后台能力为 `job.execution-options-v1`。正式客户端在发送这组参数前核对同一后台实例的能力；连接旧后台时明确提示安全退出旧后台后更新，不发送预览/提交/编辑 POST，不自动停止原作业或替换其后台。
