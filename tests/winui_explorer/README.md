# 原生浏览侧栏选择回归

`CheckOutputSelectionAsync` 在原生 `ContentDialog` 中测试生产 `OutputSelectionDialog`。包括深浅色、数量与按钮的边界、空选项、纯图、纯数据、保留历程与工程表、取消和保存失败后重试。工作区保存由回调替身记录，真实提取另验。`CheckFeedbackHostAsync` 在宿主收到 Loaded 事件后测量弹出前的坐标。 另测全程曲线开关的适用范围、放置边界、默认值、添加动画后清除选择和保存失败重试。原生分量菜单通过自动化接口连续展开并选择 1、2、3 方向，验证主按钮仍选择 U3 与 RF3。逐帧极值、静图和 GIF 列标题逐列核对中心和字段勾选，极值列整选与清空须保留其他勾选。

`CheckResultCellsAsync` 使用生产 `ResultTableCells` 和 `ResultTablePreview` 执行 9 项检查。原生 Grid 中连续换页 100 次，比较控件实例、列宽、短页增减行、选区、工具提示、读屏行号、列组和关闭后的清理。完整工作台的 CSV 与 Excel 交互另见 [TASK-002](../../docs/08-handoff/ACTIVE_TASKS/TASK-002-migration.md#csv-深页定位)。

`CheckSelectionsAsync` 新增 6 项带页面选区的回归。通过原生树验证初次绑定、同一快照内改选、连续 100 次刷新、过滤后清空、快速改选和普通上下文恢复。测试使用提供选区的适配器替身。真实计算资源页另见[多节点记录](../../docs/08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#资源节点定位与局部刷新)。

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
