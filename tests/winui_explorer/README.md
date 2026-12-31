# 原生浏览侧栏选择回归

`OdbProgressChecks.cs` 在原生窗口检查预扫缓存核对、场值和数据读取、保存、锁等待及写盘六个状态。518 和 900 DIP、浅色与深色均要求文字完整、行高和选中稳定、离开绘帧后恢复原摘要。

`OutputSelectionChecks.cs` 的 `CheckSoilSectionAsync` 在两个主题里验证切面默认值、自选值和错误定位。特意在输入无效值后立即提交，检查错误文本、焦点和可视范围，避免延迟文字事件清除本次错误。

`ImagePreviewChecks.cs` 在首次装入、移除和重新装入图像时等待相应的 Loaded 或 Unloaded 事件，再判断动画是否已经停播、恢复或保持手动停止。每次等待限时 5 秒，超时按失败处理，事件监听在退出时解除。

`ReportPreviewChecks.cs` 在原生只读文本框中，用 300 行文字核对查看末尾后的实际滚动位置、返回开头、换文件清理、短报告和未附末段的旧响应。

`OdbProgressChecks.cs` 直接加载工作台的 `OdbMemberResources.xaml`。在浅色与深色主题下，用 518 和 900 DIP 宽的列表验证帧数、耗时、估计出现与消失、恢复原状态、行高、容器标识和选中项。逐次测量兼容性、状态和帧数相对于文件名首行的纵坐标，差值须小于 0.5 DIP。

`OutputSelectionChecks.cs` 校验加载点和接触历程的 24 个复选框，逐列检查 1、2、3 与 M 的起始位置和文本边界。另检查面积标量 CAREA 与 CFN1 左对齐、文字完整、默认未选，以及加入摘要、取消和重新保存。

`CheckHistoryFeedbackAsync` 用工作台的 `OutcomeMessage` 和真实的通知控件验证分组失败、部分完成。检查深浅主题下的自动换行、文字和关闭按钮边界及实际关闭。需要保留测试卡片的渲染效果时，可在启动本检查进程前设置环境变量 `ABAQUS_TOOLS_TEST_CAPTURE_NOTICES=1`。使用全新的回执路径，程序将六张 PNG 写到回执旁，包含单项、全部 13 项缺失与部分完成，已有同名图片时拒绝覆盖。只渲染控件中的固定样例。

`CheckImagePreviewAsync` 使用内存中的最小 GIF 验证固定、变化、缺失和大延时，检查自动播放、手动停止后切页、正在播放时切页、快速换图、单帧与清空。控件重新加入可视树后等待真实 Loaded 事件，再读取播放状态。`CheckGifTimingBlocks` 单独覆盖色表、含标记字节的注释、图形控制扩展的作用范围、截断流和取消。换图测试检查已卸载图像的复用与过期计时的丢弃，损坏输入须返回可读错误。工程图片的最小窗口检查见[原生复测说明](../../docs/06-testing/NATIVE_ACCEPTANCE.md#结果图片与动画)。

`CheckOutputSelectionAsync` 在两种主题下以真实 ScrollViewer 验证场变量区。滚动 401 DIP 后检查三列位置，用元素命中测试核对标题不会点到下方复选框，切换整列后核对其余输出与滚动位置。用键盘焦点检查遮挡，继续滚到加载点，返回顶部，调整窗口高度，并检查内联保存错误出现时的可用高度。放大到 1330 × 1160 DIP 后滚动到底，将最后一个复选框的底边转换到外层弹窗的可见区域，防止内层滚动条已到底、末行仍被外框裁切。

`CheckOutputSelectionAsync` 在原生 `ContentDialog` 中测试生产 `OutputSelectionDialog`。包括深浅色、数量与按钮的边界、空选项、纯图、纯数据、保留历程与工程表、取消和保存失败后重试。工作区保存由回调替身记录，真实提取另验。`CheckFeedbackHostAsync` 在宿主收到 Loaded 事件后测量弹出前的坐标。 另测全程曲线开关的适用范围、放置边界、默认值、添加动画后清除选择和保存失败重试。原生分量菜单通过自动化接口连续展开并选择 1、2、3 方向及 1 与 3 合选，验证主按钮仍选择 U3 与 RF3。核对混合、全选、空选和方向切换后的悬停文字和读屏帮助。另将 U1、RF1 改为 U2、RF2 再切回，要求摘要数量相同且明细随勾选更新。逐帧极值、静图和 GIF 列标题逐列核对中心和字段勾选，极值列整选与清空须保留其他勾选。

`CheckResultCellsAsync` 使用生产 `ResultTableCells` 和 `ResultTablePreview` 执行 9 项检查。原生 Grid 中连续换页 100 次，比较控件实例、列宽、短页增减行、选区、工具提示、读屏行号、列组和关闭后的清理。完整工作台的 CSV 与 Excel 交互另见 [迁移复测](../../docs/08-handoff/ACTIVE_TASKS/TASK-002-migration.md)。

`CheckSelectionsAsync` 新增 6 项带页面选区的回归。通过原生树验证初次绑定、同一快照内改选、连续 100 次刷新、过滤后清空、快速改选和普通上下文恢复。测试使用提供选区的适配器替身。真实计算资源页另见[交互复测](../../docs/08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md)。

直接编译生产 `WorkbenchExplorerHost` XAML、代码和数据契约，在测试自身的离屏窗口中运行；不启动工作台、控制面或求解器，不读取用户配置或模型。原有54项检查中，18项为深浅主题添加/编辑/连接服务器表单的等高、对齐、无横向溢出和无端口步进按钮，13项为真实ListView与侧栏可见字段变化判定的100次相同刷新、字段通知、容器/勾选/多选/滚动保持与重排删除；其余23项中，4项测量标题刷新/收起按钮在副标题与主操作显示/隐藏组合下的实际边界，6项检查深浅主题下六级缩进、文件夹/文件图标绑定以及折叠再展开后的选择，4项用真实InfoBar复现24 DIP顶部空白，验证关闭释放边距、打开与再关闭恢复；其余9项覆盖选择回调同步发布新快照、连续100次更新、节点移除/返回、上下文恢复和下一次真实TreeView选择事件。它不代表业务页鼠标、截图、CSV预览或导出验收。

2026-11-24新增56项生产QueueTableView/QueueTableRow检查，总计110项：深浅主题、两表、900/1600/2300 DIP下列边界、数值居中、选中不偏移、长文本约束、浅色行列线、表头/表体同步横向滚动，以及正式勾选与ListView选择双向同步。直接编译生产控件，不复制表格模板；实际工作台候选页的鼠标与截图证据另见TASK-004。

浮动操作提示直接加载工作台的 `WorkbenchFeedbackHost`。22 项检查覆盖深浅主题的实际渲染颜色与右下角位置、页面位置保持、重复合并、多条错误保留、原生关闭按钮、键盘焦点暂停与续时、消息和警告的自动关闭、模态窗口期间暂存，以及宿主退出后的清理。真实队列页的鼠标悬停与截图另见 TASK-004。

在项目根目录执行（TEMP/TMP与产物均放GPTWork）：

```powershell
$env:TEMP = "$PWD/GPTWork/explorer-test-temp"
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
dotnet build tests/winui_explorer/Explorer.Tests.csproj -c Release -o GPTWork/explorer-control-checks
$check = Start-Process -FilePath "$PWD/GPTWork/explorer-control-checks/WorkbenchExplorer.ControlChecks.exe" -ArgumentList "$PWD/GPTWork/explorer-control-checks/verification.json" -WindowStyle Hidden -PassThru
if (-not $check.WaitForExit(90000)) { throw "检查未结束，先核对原进程 $($check.Id)，不要重复启动" }
if ($check.ExitCode -ne 0) { throw "原生检查失败：$($check.ExitCode)" }
Get-Content GPTWork/explorer-control-checks/verification.json
```

项目路径有空格时应将传入程序的完整回执路径作为一个带引号的参数。检查进程应正常退出，退出码为 0，本次回执的 status 为 passed，并列出当前测试版本的所有检查。受限环境可使用已经验证的 NuGet 缓存；当前工作站缓存为 GPTWork/nuget-release-packages，构建时可同时传 RestorePackagesPath/RestoreSources 指向它。构建或无新回执的异常退出均不得写成通过，保留原失败产物。
