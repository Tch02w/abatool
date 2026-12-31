# Windows 发布构建（F026）

## 开发者构建

在 Windows 上使用本项目 Python 3.14 `.venv` 和 .NET 10 SDK：

```powershell
.\.venv\Scripts\python.exe packaging/build_release.py
```

命令每次在 `GPTWork/release-win-x64-*` 创建新目录，保留旧产物。先冻结 Qt-free 控制面，再用 Release、win-x64、SelfContained=true 发布 WinUI；同时带上 Windows App SDK 运行文件。构建日志分别为 `control-plane-build.log` 和 `winui-publish.log`。首次还原需要访问 NuGet；已用相同参数还原后，可附加 `--no-restore`。

发布目录使用随机唯一名称并继承项目目录权限。Windows Python 3.14 的 `tempfile.mkdtemp` 使用仅创建者可访问的权限，因此不用于最终发布目录；构建账户与使用账户不同时，交付前必须从使用账户读取清单及程序文件。已有候选的权限不被自动更改。

产物 `AbaqusTools` 包含：

- `AbaqusTools.WinUI.exe`、.NET 与 Windows App SDK 运行库。
- `control-plane/AbaqusTools.ControlPlane.exe` 及 `_internal` 依赖目录；保留后处理默认配置和全部 Abaqus worker 脚本的相对目录。
- README、Wiki 与交接文档；`release-manifest.json` 记录文件大小/SHA256、源提交及构建时工作区是否有未提交修改。
- `THIRD_PARTY_NOTICES` 保留 Python 及主要 Python 运行依赖的许可证/声明文件和版本清单；.NET 的声明随官方发布文件保留。

不打包 PySide6、项目虚拟环境、模型、队列数据库、凭证或用户配置。文件清单只证明产物内容，不能替代运行验收。

## 启动与配置

在目标目录运行 `AbaqusTools.WinUI.exe`。默认优先使用同目录的 `control-plane`；缺失该目录内的可执行文件会明确报错，不应悄悄使用上层源码环境。开发构建仍向上定位项目 `.venv`。显式 `ABAQUS_TOOLS_ROOT` 优先；如设置 `ABAQUS_TOOLS_PYTHON`，它应与有效源码根目录配套，纯目录包不支持借用外部 Python 执行隐藏源码。

后台服务继续使用原有 loopback 随机端口、随机 token、共享服务重连与安全关闭协议。应用数据保存在用户目录，替换发布目录不会主动清除队列和配置；升级前退出应用并等待后台任务结束。目录包没有自动更新入口；通过安装候选部署时使用标准卸载，见[安装说明](INSTALLATION.md)。

## Abaqus 脚本版本

控制面使用项目的 Python 3.14。随包后处理脚本需符合 Abaqus 2025 自带的 Python 3.10 语法。Ruff 按文件目录设置目标版本。构建开始前用 3.10 语法规则解析脚本，另在含 Abaqus 的机器执行实际导入与提取检查。新增 `rebar_fields.py` 为必备负载。

## 生成离线手册

项目根目录执行 `uv sync --locked --group dev` 后，常规 WinUI 构建会在输出目录生成 `Help`。发布时 `packaging/build_release.py` 也会从相同来源生成离线手册，所有生成文件都纳入发布清单。只验证手册时，在项目根目录执行以下命令并打开输出目录的 `index.html`。

```powershell
.\.venv\Scripts\python.exe -B -X utf8 packaging/build_help.py --output .\GPTWork\manual-check
```

八个页面由 `docs/repowiki/user-guide.md` 的二级标题拆分，标题与页面路由在 `packaging/build_help.py` 的 `PAGES` 对照。修改导航或标题时同步更新映射，并运行 `tests/common/test_release_readme.py` 验证页面、图片、搜索结果与章节链接。交接资料同时生成可阅读的 HTML。搜索索引只收录使用手册与后处理说明的操作章节。Mistune 只在构建时运行。网页不需要本机服务器、外部字体或联网脚本，源码 Markdown 也保留在包内。

## 随包文档与首次启动

源码目录与免安装目录分别使用项目 README 和 `packaging/portable-readme.md.in`。两份首页均保留「第一次启动」，便于交接文档直接定位。目录迁移测试在含中文和空格的新路径下检查本地文件及 Markdown 标题链接，覆盖同页定位、跨页定位、中文标题和重名标题的序号。

## 随包自检

`packaging/build_release.py` 将带 UTF-8 BOM 的 `packaging/Check-Workbench.ps1` 复制到程序目录，纳入发布清单和安装器负载。使用 Windows PowerShell 5.1 x64 运行，命令和排查步骤见[新电脑检查](../repowiki/user-guide.md#在新电脑上检查工作台)。本地清单用于发现缺失或损坏，不能鉴别发布者。

两种模式均核对来源状态、架构、启动文件、八页 XBF 及清单全部内容。按程序实际目录逐项读取，发现链接、额外文件、缺项或摘要变化时在启动前失败。完整模式先运行冻结后台的 `--check-bundle`，然后从同一程序目录启动 WinUI。子进程的 PATH 限于系统目录，移除源码启动、Python 和 .NET 开发变量，配置及临时目录指向新工作目录。按本次进程号选择窗口，逐页检查选项卡、标题和两个控件，复查连接及退出后的进程和描述文件。

在第八页检查连接后，`Test-RuntimeOrigins` 读取本次前台和后台的模块列表。前台必须加载根目录的 `coreclr.dll` 与 `Microsoft.UI.Xaml.dll`，发现 `hostfxr.dll`、`hostpolicy.dll` 或 `Microsoft.WindowsAppRuntime.dll` 时也核对。后台必须加载 `control-plane/_internal` 中带版本号的 Python 运行库及至少一个 `.pyd`，单独的 `python3.dll` 不能证明解释器版本。每个匹配模块都按完整路径与启动前已核验的文件比对，包含扩展和兼容库。无法读取、缺少必需项或出现包外同名组件都会在 `runtime-origins` 阶段失败，仍尝试正常关闭本次窗口。

第一次正常退出后，检查独立测试配置是否已保存 `result-browser`，复用同一配置重新启动程序。第二次不点击页签，检查结果浏览页是否已被选中、标题和两个控件是否正确、连接是否属于新后台，复查运行库来源并再次正常关闭。报告的 `reopen` 单独保存该次检查的进程号、`restoredPage`、运行库来源和退出状态。`reopen/` 开头的阶段标记重开时发生的故障。不读取用户的日常配置。

完整报告用 `runtimeOrigins` 记录 `coreClr`、`winUI`、`python` 三个布尔值和 `pythonExtensions` 数量，不写模块路径。`-FilesOnly` 跳过进程检查，不生成此字段。安装升级用 `--check-desktop` 时还要求 x64 自检、清单内文件总数一致（`filesVerified` 不含清单自身，`manifestSha256` 单独核对清单）、扩展数量在当前包范围内。旧报告缺少来源记录时不能用于本项验收。此检查只覆盖采样时加载的上述组件。

报告中只有 `status=passed` 且 `scope=files-and-startup` 才表示启动检查完成。超时或异常时保留报告和现场，不强制结束进程。中断后先核对本次进程状态。报告不收集主机名、配置内容或令牌，`cleanMachine=not-assessed` 表示需另行记录独立机器的环境。

## 应用资源发布门槛（2026-11-18）

真实目录包启动发现既有 `dotnet publish` 没有收集本应用的 XBF 和 PRI，主窗口加载报 `Cannot locate resource from 'ms-appx:///MainWindow.xaml'`，退出 `0xc000027b`。旧目录/安装候选的摘要、依赖、后台和安装生命周期通过只证明这些范围，**不证明原生程序能启动**。缺少应用资源的旧候选保留追溯，撤出可运行候选；准确新入口见当前状态。

`winui/AbaqusTools.WinUI/AbaqusTools.WinUI.csproj` 的 `PublishWorkbenchXamlResources` 在 `ComputeFilesToPublish` 后把 SDK 本次生成的 `GeneratedXamlDest` 与应用 PRI 加入发布列表，保持相对目录；源编译资源缺失即失败，不用历史输出目录的宽泛通配复制。`packaging/build_release.py` 在生成清单前检查资源，`packaging/build_installer.py` / `verify_winui_resources` 在接受负载时再次检查。检查覆盖根目录、Pages 和 Controls 当前 XAML 对应的 XBF 及 `AbaqusTools.WinUI.pri`，在本候选中共 16 个。空文件或遗漏资源会导致构建失败。新增 XAML 若放到其他目录，须同时扩展发布门槛和功能索引。

`tests/common/test_installer_manifest.py` 覆盖主窗口、页面、数字控件与 PRI 的缺失/空文件，且证明旧库存读取模式不能生成缺资源安装器。清单检查不是资源语义/原生启动证明；最终候选仍须从实际发布目录启动，核对包内后台、草稿和退出。

升级验收旧测试安装器时可显式使用 `packaging/verify_installer.py ... --legacy-old`：只允许旧负载按其历史清单核对，用来验证从缺资源旧候选升级；新负载始终通过完整门槛。报告记录 `legacyOldInventoryOnly=true`，不称旧负载具备完整界面资源，也不能用此开关构建新安装器。

实际进程验收工具均在GPTWork创建隔离夹具，仅操作自有进程，不启动Abaqus求解。运行前查看各工具说明，失败后先确认原句柄及进程状态，不因超时重复启动：

| 范围 | 验证入口 |
|---|---|
| 多作业资源准入与261行队列状态响应 | `packaging/verify_scheduler_load.py <完整目录或--source> <ControlPlaneHost.Tests.exe>` |
| 外部扫描期间读取、实际发现与自动完成监测 | `packaging/verify_external_scan.py <完整目录或--source> <ControlPlaneHost.Tests.exe>` |
| 归档中断后同一执行恢复 | `packaging/verify_archive_recovery.py <完整目录或--source> <ControlPlaneHost.Tests.exe>` |
| 归档完成回调丢失后的提醒补发 | `packaging/verify_archive_notifications.py <完整目录或--source> <ControlPlaneHost.Tests.exe>` |
| 内存采样、持久历史与结束提醒 | `packaging/verify_local_memory.py --bundle <完整目录> --notifications --host-client <当前C#主机测试DLL>` |

跨卷验收在归档恢复命令后追加 `--destination-root <已存在且已获授权的非C盘GPTWork目录> --payload-mib 128`，每个合成ODB为128MiB，实际复制8MiB时中断自有生产者。只用新建隔离目录，不选择工程结果目录；保留目标副本、中断现场和回执。工具核对真实设备号不同，源目录清理只涉及本次生成的文件。历史G:→C:结果见TASK-002，不代表断电事务或工程多GiB负载；最新用户约束禁止向C:写任何ODB，不能复用历史C:目标。

需要覆盖独立文件路径时，为资源准入命令追加 `--distinct-held`；需要覆盖归档单槽位竞争时，为归档命令追加 `--parallel-recovery` 并使用当前主机测试客户端。后者只对明确未受理的忙碌409等待，不重试超时/未知受理结果，不能通过增加客户端超时掩盖状态读取问题。

资源准入夹具声明CPU/内存请求，但helper仅使用少量内存等待；它不能证明真实Abaqus/MPI满载或网络目录性能。成功回执必须核对范围、原输入摘要和自有进程结束。源代码检查、打包依赖和正式客户端通过也不能代替原生业务操作。最终回执与保留的失败见 [TASK-002](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md) 与 [验收记录](../06-testing/VALIDATION.md)。

## 候选验证

1. 在复制/移动后的目录验证文件清单，确认没有 `.venv`、PySide6、用户数据；每次验收使用独立数据目录。
2. 调用包内诊断（输出父目录需可写）：

   ```powershell
   .\control-plane\AbaqusTools.ControlPlane.exe --check-bundle <检查输出父目录>
   ```

   它使用包内运行时验证默认配置、worker 文件、GIF、Agg 图表、工作簿预览、SSH 加密依赖与 Qt-free 导入。生成独立 `bundle-probe-*` 目录；不连接服务器、不读取 SSH 密钥、不启动求解。
3. 开发验收通过 `tests/winui_host/Program.cs` 的 `--launch-bundle <发布目录> <独立运行数据目录>` 分支，使用正式 C# 主机启动包内服务、检查资源/队列 API、验证空闲退出。不会连接用户的默认控制面。附加 `--odb <既有ODB>` 时，先将该文件复制到独立目录，再通过正式 API 调用包内 Abaqus 兼容性 worker，并核对副本 SHA256 不变；需设置 `ABAQUS_TOOLS_ABAQUS_COMMAND` 和 `ABAQUS_TOOLS_ABAQUS_RELEASE`，不执行求解。
4. 在无 Python/.NET SDK 的机器上验证原生窗口、八页业务、真实 Abaqus 只读检查及 SSH。完成后才能宣称目标环境可用；当前机器上的冻结运行不能替代此项。

归档中断恢复可用 `packaging/verify_archive_recovery.py <完整目录> <ControlPlaneHost.Tests.exe>` 验证；用 `--source` 替代完整目录先检查源码后台。它只在 GPTWork 创建非工程夹具，记录并中断自己创建的归档进程，核对原生跨进程锁、完整副本复用、部分清理恢复、正式 C# 客户端和第二次重启不重放，最后保存 `verification.json`。Windows 虚拟环境启动器可能有包装 PID，按自有父子链核对实际进程身份；不终止未知 Abaqus 进程。

合并记录的冻结运行验收可执行：

```powershell
.\.venv\Scripts\python.exe packaging/verify_merge_restart.py <完整AbaqusTools目录>
```

它在 GPTWork 创建独立用户数据和微小测试文件，使用固定返回失败的测试命令，实际启动/退出两次包内控制面，核对 SQLite 历史、重启去重、失败清理和退出预留；不调用 Abaqus、不访问真实模型。输出 `frozen-merge-recovery-*/verification.json`，不在报告中保存鉴权令牌。它不能代替真实 Abaqus 运行中断或原生页面验收。

后台突然退出、外部子进程仍存活时的批量恢复检查：

```powershell
.\.venv\Scripts\python.exe packaging/verify_batch_interruption.py <完整AbaqusTools目录>
```

该工具只创建独立测试后台与等待程序，记录其 PID/创建时间后中断自己启动的后台，保留子进程直到重启检查结束。核对原阶段中断、禁止重跑、后续阶段未提交，以及第三次启动仍恢复同一失败记录；最后释放测试子进程并确认自有进程退出。所有夹具、日志和回执保留在 `GPTWork/frozen-batch-interruption-*`，仅清除自有描述文件中的临时鉴权信息。三节点字节夹具不是真实 ODB，工具不调用 Abaqus、不启动求解，不证明真实连续三级链的数值正确性。若退出失败，应先读回执并核对原测试进程，不能重复启动测试或按程序名批量终止进程。

实现依据：[PyInstaller 相对资源定位](https://pyinstaller.org/en/stable/runtime-information.html)、[Windows App SDK 自包含部署](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/self-contained-deploy/deploy-self-contained-apps)。Windows App SDK 自包含仍需另行启用 .NET 自包含，且发布文件必须整体分发。
