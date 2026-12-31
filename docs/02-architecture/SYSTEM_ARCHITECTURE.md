# 系统架构与模块定位

## CAE 进程的生存期

同一模型的预扫描、数值和绘图请求由控制面依次生成。对可[连续使用 CAE](../03-features/POSTPROCESSING.md#同一模型连续使用-cae)的请求，控制面持有一个随本次任务创建的进程。工作进程从私有目录读取与本次编号匹配的请求。每步重新打开、关闭 ODB 并释放视口，结束后才返回当前编号。控制面保留原有的文件身份、数值完整性、色标、绘图回执与发布检查。前端请求和已保存的工程格式不变。

多个模型的预扫描先按组完成，再统一色标。在 Abaqus 2025 中，成员数不超过初始并发上限时，[同组多模型的 CAE 复用](../03-features/POSTPROCESSING.md#同组多模型的-cae-复用)按 ODB 绝对路径分配进程。调度线程负责回收预扫描后空闲过久或超出新上限的进程。较大的组继续使用扫描池。不同模型的数值与绘图进程互不复用。已启用双路绘图的单模型沿用独立调度。进程随模型完成、失败或取消而释放。

## 本机查询连接

每个 WinUI 控制面宿主共用一个 HTTP 客户端。健康检查和无请求体的通用 GET 查询可以复用本机 TCP 连接。每次请求仍经过身份校验、路由和响应处理。空闲连接只持有套接字和请求处理线程，不保留业务管理器的锁。控制面关闭时，先停止接收请求并释放等待新请求的连接，再依次关闭操作管理器。并发连接数、超时与旧客户端行为见[本机查询连接约定](../api-contract.md#本机查询连接)。

## 控制面数值库

工作簿检查会间接加载 NumPy。Windows 控制面没有显式线程设置且尚未加载 NumPy 时，在启动本地服务前仅在导入 NumPy 期间设置 `OPENBLAS_NUM_THREADS=1`。按模型和图片的并行规则不变。导入结束立即还原环境，后续子进程按原环境启动。仅控制面入口启用，Abaqus 自带解释器、独立脚本和 PySide 回滚入口保持原样。

已有 `OPENBLAS_NUM_THREADS`、`OPENBLAS_DEFAULT_NUM_THREADS`、`GOTO_NUM_THREADS`、`OMP_NUM_THREADS` 的任一配置时，程序保留用户设置。预载依赖失败时记录警告，不阻断其他功能，实际使用时仍按原规则处理缺失依赖。

基础设计沿用 [整体架构](../architecture.md) 和 [WinUI 控制面 ADR](../submitter/adr/0002-native-winui-control-plane.md)。本页补充接手时需要的入口和数据流，不重复维护所有 API 字段。

## 三个运行环境

| 层 | 入口与职责 | 禁止混用 |
|---|---|---|
| C# / .NET 10 / WinUI 3 | `winui/AbaqusTools.WinUI/App.xaml.cs`、`winui/AbaqusTools.WinUI/MainWindow.xaml.cs`；页面、编辑草稿、显示和操作跟踪 | 不在页面中实现应力积分、队列调度或直接操控 SSH |
| 项目 Python 3.14 | `modules/control_plane/__main__.py`、`modules/control_plane/server.py`；鉴权、校验、业务操作和进程管理 | 不导入 Qt 控件，不以普通 Python 直接打开 ODB |
| Abaqus 自带 Python / CAE noGUI | `modules/postprocessor/abaqus_scripts/`；读取 ODB、截面、渲染；由业务层启动 | 保持与 Abaqus 版本兼容，不能照搬 Python 3.14 专属语法 |

兼容入口：`main.py` → `modules/workspace.py`；独立旧后处理 `modules/postprocessor/app.py`。暂不删除 PySide6。

本机队列：`JobQueuePage → LocalQueueRuntimeManager → LocalQueueScheduling → SchedulerCore / SQLiteSchedulerRepository → execute_local_job`。计划先持久化再启动；后台重启保留未知条目并扫描原目录，不自动重复执行。合计 CPU、绝对内存、百分比限制和双文件提交边界见 [本机调度说明](../03-features/LOCAL_SCHEDULING.md) 与 [ADR 0010](../submitter/adr/0010-native-shared-local-scheduler.md)。

本机观测：多个执行器共用进程快照，以执行身份和 PID 创建时间约束统计；回调先聚合，再由队列线程批量保存。`LocalMemoryMonitor` 复用纯 Python 学习服务，历史写入同一 SQLite 的兼容元信息表，按 job ID 将估计交给调度核心。采样不可读与零占用不同，当前 RSS 与历史估计不同；详见 [内存说明](../03-features/MEMORY_MONITORING.md) 和 [ADR 0011](../submitter/adr/0011-native-memory-observation.md)。

作业提醒：本机/远端终态回调 → `JobNotificationManager` → 独立 SQLite → 全局 WinUI 提醒区。执行身份去重，已读必须保存确认；待保存提醒参与联合退出检查。旧作业历史补查不持有提醒锁，避免与完成回调形成反向锁顺序。原生仅负责显示和确认，不能自行推断作业成功。见 [提醒说明](../03-features/JOB_NOTIFICATIONS.md) 与 [ADR 0013](../submitter/adr/0013-durable-job-notifications.md)。

F028 提交参数由 Qt-free `execution_options.py` 统一校验和生成；WinUI 共用编辑区与契约传递 GPU/计算精度/输出精度，本机与远端使用相同枚举及默认语义。参数进入持久记录、请求幂等身份和内存历史键，原默认键不变。它尚不是 GPU 资源分配器。详见 [提交选项](../03-features/EXECUTION_OPTIONS.md)。

## 远端作业与连接

远端作业：`RemoteJobOperationManager → RemoteJobJournal / RemoteJobRecovery → RemoteServerService → Windows PowerShell`。启动 intent 本地持久化，服务器独占提交回执约束单次启动；恢复仅观察原身份，凭据不入任务记录。连接锁同时保护身份核对和命令执行。实现、未确认窗口和测试边界见 [远端说明](../03-features/REMOTE_JOBS.md) 与 [ADR 0012](../submitter/adr/0012-durable-remote-tracking.md)。

F008 连接视图由 `RemoteServerService._publish_snapshot_locked` 在命令状态改变时发布完整副本，`snapshot` 仅持有独立快照锁并再次深拷贝。慢 SSH/SFTP/PowerShell 不阻塞连接视图读取；`busy/activity` 区分正在通信和上一份资源采样。网络操作与服务器身份校验继续串行使用原连接锁，不能把快照缓存用于授权命令或判定作业完成。原生资源页忙时只观察快照，避免定时器排入重复远端刷新。

## 后处理数据流

```text
OdbPostprocessingPage → ControlPlaneHost → server.py
    ├─ discovery.py → ODB 路径与文件状态
    ├─ postprocessing.py → analyze_postprocess_inputs → runner.py → scan_odb_core.py
    │       → OdbScan / structureCatalog → OdbFileRow → 参数与对象选择
    ├─ 原基础流程 → execute_postprocess_plan → 预检查/缓存/提取/数值整理/渲染
    └─ 通用对象流程 → RegionExtractionRequest → execute_region_extraction
            → extract_region.py
                ├─ region_extract_core.py：梁或桁架保存字段
                └─ region_solid_core.py：CAE 截面应力积分
            → 临时 CSV → 完整性校验 → manifest → 移除未完成标记
结果浏览 → results.py / result_indexing.py → result_catalog.py / result_index.py
```

两条提取流程并存；通用对象提取不应偷偷带入基础模型的集合角色、材料尺寸或钢筋直径假设。已有 基础模型 提取应继续按迁移前口径校核。

## 底色转换索引

F020/F022 由 Qt-free 控制面管理 `png_conversion` 缓存。它只记录首次实际转换后已发布的文件所在批次与校验信息，不存图片。每次使用都先核对原始绘制，再按目标组、原始批次与请求、原始清单摘要、文件映射摘要和版本查找。只有转换回执中直接声明该映射的输出才可作为相应 PNG 的副本来源。实际文件通过本组目录和受限批次名定位，校验成员、元数据、图像清单及文件摘要，拒绝未完成批次或重定向。

程序不会把复制的 PNG、拼合的 GIF 或二次转存当作新的绘图来源。原始图像校验、组间授权和选帧要求不变。复制结果不登记为转换，强制重扫跳过查询。清理来源指纹时同时清空该层索引。索引写入失败只影响下次速度，取消或来源变动仍阻止发布。

## 状态与配置的所有权

- F016/F017/F020/F022 共用 `OdbSourceIdentity`。队列保存派发前的源身份，扫描与组执行在发布前重新核对。缓存只服务于可复用计算，不能替代源身份、数值或渲染产物校验。WinUI 与旧版批量工作台都经 `prepare_numeric_asset` 写入同卷暂存区，只有核对完成的版本目录才供分组引用。组恢复依次核对源身份、成员记录、两份清单和逐文件摘要。[发布与恢复说明](../03-features/POSTPROCESSING.md#源文件核对与结果发布)
- F004/F005 以磁盘队列为准。后台在文件锁内读改写，旧工作台携带加载时的文件版本。WinUI 另传单条作业设置的版本，运行监控和勾选不使无关编辑过期。[队列事务](../03-features/LOCAL_SCHEDULING.md#队列文件的事务与旧格式)
- 控制面是队列和执行操作的权威；UI 的勾选、搜索、展开及未提交草稿是编辑状态，不应被资源轮询清空。
- `modules/submitter/app_paths.py` 定义队列配置路径：默认本地应用数据下 `AbaqusSubmitter`，可通过 `ABAQUS_SUBMITTER_DATA_DIR` 为测试隔离。文件包括 `config.json`、`joblist.json`、`scheduler_state.db`。
- 后处理编辑工作区由 `winui/AbaqusTools.WinUI/Services/OdbPostprocessWorkspaceStore.cs` 保存；页面使用本地应用数据 `AbaqusTools/postprocess-workspaces`。只持久化编辑配置，不把旧结构有效性视为永远有效。
- 输出默认位于所选根目录下 `AbaqusODBPostProcessor_Results`；通用结果另分 `通用对象提取`。源 ODB 只读。
- 升级恢复专用 `modules/control_plane/odb_upgrade_journal.py`；**不能据此推断所有异步任务均有跨控制面重启恢复能力**。
- F012 在 WinUI 配置目录保存待核对的批次编号、目标与选项，进度、步骤及发布路径由控制面记录。界面重开只查询，不重放请求。见[按原请求恢复合并](../03-features/ODB_RESULT_BATCH.md#按原请求恢复合并)。
- F013 合并记录在 `modules/control_plane/odb_merge_journal.py`，使用 descriptor 同目录的 SQLite 文件恢复终态和请求身份，非终态显示中断待核对。升级/合并联合退出预留见 [ADR 0006](../submitter/adr/0006-durable-merge-history.md)。
- F014 检查回执由 `CompatibilityOperationManager` 通过共用的 `OperationJournal` 保存于同目录的 `odb-compatibility-receipts.sqlite3`。每个请求分别持久化受理记录和终态，查询按请求编号读取一条。工作台草稿只保存请求身份，检查结果来自后台回执。单批结果经校验后才替换项目缓存内的正式报告。[兼容性接口](../api-contract.md#odb-兼容性检查)
- F012 批量计划与阶段提交记录由 `modules/control_plane/odb_result_batches.py` 持久管理，WinUI 只提交和观察。批量/合并/升级按固定顺序联合退出预留；后台重启后显式检查再继续，不能重跑不明子任务。见 [ADR 0007](../submitter/adr/0007-durable-result-batches.md)。其他任务的跨后台恢复仍需分别实现与验收。
- 控制面 descriptor 含 bearer token，只供本机客户端使用，不进入文档、Git 或验收截图。
- F001 退出保护检查九类任务及线程收尾，底层固定锁顺序见 [ADR 0008](../submitter/adr/0008-all-worker-shutdown-fence.md)。窗口新增可撤销准备/提交/放弃协议，由 `shutdown_protocol.py` 持有 60 秒租约和 POST 准入计数；后台自行执行已确认的退出，客户端不按过期空闲回执杀进程。后台继续时仅分离窗口。原生验收仍待完成，见 [ADR 0009](../submitter/adr/0009-reversible-workbench-close.md)。
- `WorkbenchSession` 保存八页登记的编辑输入、最近路由和窗口位置；`WorkbenchSessionStore` 原子替换本地草稿，损坏原文件不覆盖。页面轮询不能把草稿当运行事实；凭证不持久化。该草稿机制和保留原后台不等于全任务跨进程恢复。

## 修改的影响链

| 改动 | 同时检查 |
|---|---|
| 请求字段 | C# Contracts → 页面构造 → Python 请求校验 → worker → API 和 C# HTTP 测试 |
| 扫描目录 | 扫描 worker → `models.py` → 执行层投影 → Contracts → 缓存版本 → 页面旧缓存提示 |
| 数值方法 | 输入单元族/字段/位置 → 参考系与单位 → 发布清单 → 数值基准 → 结果分类 |
| 输出格式 | worker → manifest 校验 → `result_catalog.py` → SQLite 索引 → 预览与兼容测试 |
| 节点式重启动 | 计算图与结果图分离；参考 [ADR 0004](../submitter/adr/0004-separate-restart-computation-and-result-materialization.md) |

精确功能文件见 [功能索引](../03-features/FUNCTION_INDEX.md)。本页描述架构，不证明迁移已完成。

本机归档在 Qt-free 执行层先复制校验再发布，求解与归档分别报告状态，目录清理只在发布后进行。已存在独立的归档恢复入口 `LocalArchiveRecoveryMixin._retry_archive` 和 `resume_archive`。适用条件见[归档规则与恢复边界](../03-features/LOCAL_ARCHIVE.md)及 [ADR 0014](../submitter/adr/0014-verified-local-archive-publication.md)。

## 代码审查与开发路线

以下是首阶段修复所涉及的四类风险。当前功能入口见[功能索引](../03-features/FUNCTION_INDEX.md)。

保留 WinUI 3、无 Qt 的 Python 控制面、Abaqus 自带解释器三层。先保证新任务失败时旧结果仍可用，读到的 ODB 与缓存对应，队列确认的更改可从磁盘重新读到。随后再优化中断续跑、耗时和交互。

### 第一阶段　保护已交付结果和队列

下列四项均在修改前的隔离样例中复现，列为发布前回归项。没有检查或推断实际工程文件是否受影响。

| 优先级与范围 | 触发条件及后果 | 实现方向 | 合入前验证 |
|---|---|---|---|
| P0-1　F017/F020/F022 公共数值结果 | 目录键（`modules/postprocessor/result_assets.py`）不含 Abaqus 版本和命令身份，有效性检查（`modules/postprocessor/result_assets.py`）包含它们。重建（`modules/postprocessor/postprocess_execution.py`）先删除原目录。同源同参数更换版本，新提取失败后旧组仍引用已经丢失的工作簿。即便重建成功，原组也可能指向后来生成的数据。 | 把版本、命令身份、数值算法及工作簿版本纳入资产标识。按目标加写锁，写入同卷独立目录，校验后发布不可变版本，再提交组引用。相同版本的修复也先暂存。保留旧清单解析，不自动清理被引用的资产。复用合并发布与回滚（`modules/submitter/odb_merge_execution.py`）的处理经验。 | A 版发布后用 B 版重做，分别注入失败、取消、进程中断及同时写入。A 版引用始终可读且摘要不变，B 版未完成时不可浏览，两个成功版本各自可追溯。 |
| P0-2　F016/F017/F022 读取期间源文件变化 | 结构读取（`modules/postprocessor/runner.py`）在启动前取指纹，写缓存（`modules/postprocessor/runner.py`）使用旧指纹并新取文件属性。替换后读到的结构可在还原原文件后被误用。预扫描（`modules/postprocessor/postprocess_execution.py`）也有同类窗口。 | 将一次任务的源文件身份贯穿结构、预扫、数值、渲染。记录规范路径、卷及文件标识、长度、修改时间和现有内容指纹，读取前后及提交前核对。参考兼容性检查及 `require_source_identity`。变化时只使受影响项失效，禁止发布及写缓存。快速采样不能提供全文件一致性保证，对交付或身份存疑的输入采用完整校验。 | 用读前、读中、提交前替换及还原的样例核对。旧指纹下没有新结构，已完成的其他 ODB 仍可复用。相同文件名、不同路径的成员状态独立。 |
| P0-3　F020/F022 产物损坏后仍通过 | 恢复核对（`modules/control_plane/postprocess_group_queue.py`）按数量检查 PNG，GIF 仅检查存在且非空。工作簿检查（`modules/postprocessor/cache.py`）接受非空截断件。模拟恢复时空 PNG 计为成功，64 字节的损坏 XLSX 仍通过数值验证。 | 让发布、缓存命中和恢复共用同一套验证。按请求记录应有的字段、帧、相对路径、长度和摘要。发布时校验图像可解码、GIF 帧序、工作簿结构和必需工作表、关键 CSV 行与分析步及帧的对应关系。恢复时逐项核对清单，区分未请求、缺少和损坏。旧清单缺信息时明确要求复核。 | 零字节、同数量换图、截断、缺帧和重复帧均不得报完整。合法单帧、关闭某类输出、未配筋等合法例外仍通过。数值可信时只补受影响的渲染。 |
| P0-4　F004/F005 队列持久化 | 读取（`modules/submitter/queue_store.py`）会跳过无法解析的项，反选候选时可将格式异常的正式队列写成空列表。保存（`modules/submitter/queue_store.py`）只看进程内上次写入内容和文件存在性。外部改动后，勾选回执与再次读取可能相反。 | 先校验容器和每项结构，兼容约定的旧字段。异常时保留原件，报字段与行号，阻止覆盖。让所有写入方在同一跨进程锁下完成读、校验、修改和原子替换。外部变化时让缓存失效，过期操作按版本显式冲突。可参考结果图版本检查（`modules/control_plane/odb_result_graphs.py`）。 | 损坏输入触发写操作后原件逐字节不变。两个服务交错写、旧界面写入和原子替换异常后，已确认的勾选与重开状态一致或收到明确冲突。调度、外部纳管、依赖和历史格式回归通过。 |

### 第二阶段　让长任务可见、可恢复

下表保留修复前的观察值。单项缓存、失败停止派发和单次汇总写入随 P0-2 改进。P1 在同一控制面增加按操作与路径合并的最新变化，WinUI 按序号更新已有模型和侧栏节点。跨后台重启只复用重新核对通过的缓存。远端作业以已持久保存的启动意图区分明确失败与身份待核对。分组队列保留子操作进度摘要，实时子日志由独立请求读取，父状态控制命令与退出许可。[接口及兼容性](../api-contract.md#结构读取与分组回执) · [迁移复测](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md)

| 范围 | 现有证据 | 建议与验收条件 |
|---|---|---|
| P1-1　F016/F022 结构扫描 | 扫描器（`modules/postprocessor/runner.py`）一次提交全部任务，在池退出之后才处理普通异常。每次完成重写累计报告，初始缓存等扫描函数返回才保存。单线程第 2 项抛错，10 项全部启动，初始缓存为 0。进度转发（`modules/postprocessor/postprocess_execution.py`）只有数字与文件名，页面（`winui/AbaqusTools.WinUI/Pages/OdbPostprocessingPage.xaml.cs`）直到整批成功才应用结构。 | 限制待执行数量，在池内处理失败和取消。每项核对源身份后独立存盘，用操作 ID、路径、递增序号返回状态变化。主表和左侧树使用同一份模型状态，分开显示兼容性和结构读取。硬失败停止投递，可继续的单模型错误单列。重开后只补未完成项。保留已成功项和用户选择，末尾再生成完整报告。 |
| P1-2　F010 远端回执 | 工作目录回执（`modules/control_plane/remote_jobs.py`）缺字段触发 `KeyError`，完成回调（`modules/control_plane/remote_job_recovery.py`）未处理该异常。后台任务已结束，作业仍显示启动中，阻止安全退出。 | 在边界验证每个命令的必需字段及类型。完成回调兜底记录异常。写入提交意图前明确失败，意图已落盘而结果未知时保留原身份核对，严禁自动重提。模拟缺字段、断连、迟到回执和重复请求，核对启动次数与退出许可。 |
| P1-3　F022 分组恢复 | 父队列（`modules/control_plane/postprocess_group_queue.py`）已持久化，子操作保存在当前进程（`modules/control_plane/postprocessing.py`）。重建管理器后父队列仍为成功，按旧 ID 查询子操作却返回未找到。页面读取子日志（`winui/AbaqusTools.WinUI/Pages/OdbPostprocessingPage.GroupQueue.cs`）与读取父状态共用异常处理，可能导致停止轮询和禁用操作。后台复现，界面影响为代码推断。 | 父记录保留阶段、结论、摘要及最后日志位置。分开处理子日志不可用和父队列不可用。仍需核对的父状态继续阻止危险操作。测试成功、暂停、中断三态重启，以及旧子任务响应晚到。 |

### 第三阶段　按测量值削减等待

下列三项为审查时基线。[迁移复测](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md)和[读取协议](../api-contract.md#队列增量与结果分页)记录当前实现。队列的读取修订只保留一个进程内基线，写入仍按存储版本校验。结果页在同一只读快照执行验证、计数与查询。并行上限属于活跃子操作，由 Qt-free 控制面校验，调度器按名额派发；工作进程和入队参数保持独立。

1. **F004/F005 队列。** 页面（`winui/AbaqusTools.WinUI/Pages/JobQueuePage.xaml.cs`）已有行级更新和过期响应保护，但约每 1.5 秒仍取完整运行快照（`modules/control_plane/local_queue_runtime.py`）。勾选丢失与后台开销应分别验证。先实现按修订号返回未变化，再支持增删和行补丁，序号断开才拉全量。测空闲传输量、单行变化次数、选区和滚动位置。
2. **F021 结果浏览。** 索引读取（`modules/postprocessor/result_index.py`）先返回全部有序行，分页（`modules/control_plane/results.py`）再逐条投影筛选。先将常用排序、目录范围和分页下推给 SQLite，复用同一索引版本的统计结果。验证中文及大小写检索、同名稳定排序、共享资产合并、总数、首尾页和翻页无漏项。保留索引损坏检查。
3. **F017/F020/F022 并发。** 先按阶段分别计时，记录等待、实际运行数、读取量、内存峰值、命中率和失败重试。现有分组队列（`modules/control_plane/postprocess_group_queue.py`）逐组执行，组内有独立工作池。若增加运行时调整，降低上限时等待现有进程自然结束，提高时仅对尚未派发的成员生效。界面分别显示上限、运行数和等待原因。用相同输入及冷暖缓存分别对比，数值、图例和帧序必须一致。

### 持续迁移与维护边界

| 现有边界 | 优先拆分点 | 必须保留的行为 |
|---|---|---|
| WinUI 页面与 HTTP 客户端 | `OdbPostprocessingPage` 已跨 14 个 C# 文件、4,336 行，`ControlPlaneHost` 跨 7 个文件、3,938 行。先抽取扫描状态合并、子任务观察及日志缓冲，再按作业、远端、ODB、结果拆分客户端。 | 页面负责渲染和输入，后台负责执行事实。复用作业概览的 `RuntimeLogUpdateState`，测试换页、选择文本、滚动、筛选隐藏选择和关闭期间晚到响应。 |
| Python 路由与业务层 | POST 分派（`modules/control_plane/server.py`）集中在单个约 280 行方法。先按域提取请求处理器，复用同一鉴权、错误响应、退出准入和幂等规则。提交端与后处理端通过 CPU 策略、配置及进程执行相互引用，先抽离无界面依赖的共用能力。 | 路由和字段保持兼容，每次迁移一个端点族。用 C# 客户端和 Python HTTP 测试共同验证。禁止将 Qt 依赖引入控制面。 |
| Abaqus 脚本与旧工作台 | 正式提取、兼容入口、结构与分组绘图已停止运行时拼接和编译源码。时间轴与损伤读取见[计算约定](../03-features/POSTPROCESSING.md#完整提取的时间轴与损伤峰值)。进一步拆分截面与纵筋读取时，按独立计算阶段增加真实对照。 | 每一步以旧版对照同一合法样例的集合、步帧、坐标、符号、数值和图像。以实际单元族决定算法，缺失输出继续明确失败。真实样例和独立安装验证前保留 PySide6 回退入口。 |

建议在上述可靠性验证后扩展用户功能。优先提供按失败成员或阶段重试、单独重绘、分组统一色标与单模型色标切换及越界提醒。图例变化只使相关渲染失效，影响数值的参数变化必须重新提取。下一步再将重启动曲线拼接和按模型组织的历程工作簿纳入可重复的导出流程，明确时间接续、重叠帧、单位及缺列规则。上述均为产品方向，不涉及实际工程数据操作。

### 如何判断可以发布

建议按改动范围组合下列检查，每次记录同一候选版本、测试输入、回执和未验证项。旧版回执只作对照。

1. **每次合入。** 将 P0/P1 的复现条件变为正式回归，按[工作流](../05-development/WORKFLOW.md)执行控制面、C# 契约、WinUI 构建及文档导航检查。测试临时目录必须解析到项目 G 盘的 `GPTWork`。固定 Ruff 检查配置并逐项处理存量提示。
2. **涉及界面或任务恢复。** 用隔离配置在原生窗口核对选择、筛选、日志、运行中换页和重开，区分与原后台重连及重启后台。远端提交恢复需在受控 SSH 环境核对同一身份的提交次数。
3. **涉及算法、缓存或打包 worker。** 用同一批获准只读的基准输入，比较源码、候选包与已确认基准的关键数值、输出完整性和图例。分别记录冷启动、命中缓存及中途取消。缺少真实环境时保留待验标记。
4. **发布候选。** 复用 [发布构建](../05-development/RELEASE.md)和[安装检查](../05-development/INSTALLATION.md)，核对冻结后台无 Qt、包内 worker 与清单一致，独立无开发环境的 Windows 机器可安装、升级、启动和卸载且保留用户文件。版本与回执一致后再评估关停旧入口。
