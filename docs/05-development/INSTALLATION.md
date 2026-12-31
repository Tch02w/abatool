# Windows 安装、升级与卸载（F026）

## 使用

1. 正常结束任务并退出工作台，再运行 `AbaqusTools-0.1.0-win-x64-setup.exe`。如果曾选择“后台继续”，先重新打开工作台，等待任务结束后正常退出。
2. 默认按用户安装到 `%LOCALAPPDATA%/Programs/AbaqusTools`，不要求管理员权限。也可选择本机空目录；拒绝磁盘根目录、网络路径、目录链接及含其他文件的陌生目录。
3. 从开始菜单打开“Abaqus Workbench”。安装后不会自动启动应用或求解。Abaqus 及许可证仍由目标机提供。
4. 升级时运行新包并选择原安装目录。该目录的程序或后台仍在运行时明确拒绝，不替用户终止计算。
5. 通过 Windows 应用列表或安装目录的 `unins000.exe` 卸载。卸载同样拒绝活动后台，只移除安装器登记的程序文件和入口；队列、配置、工程模型及结果不在卸载清单中。

## 跨版本恢复窗口设置

用两个同一测试标识的完整安装包运行 `packaging/verify_installer.py`，附加 `--check-desktop`。旧版安装后在隔离的 `upgrade-profile` 中填写一个唯一的本机作业名，不选择输入文件，也不提交。打开「结果浏览」，勾选「内部」，填写带空格的中文目录并关窗。安装器升级前后，比较这份配置及其中数据文件的摘要。

新版首次使用同一配置启动时，脚本先核对自动选中的「结果浏览」、目录和「内部」状态，再进入「新建作业」核对草稿。恢复阶段不写入表单。两次正常关闭后各自复核 `workbench-session.json` 中的四项内容。应用运行可更新窗口位置等其他状态，所以再次保存的整个文件可能变化。此次退出后的文件作为卸载前比对基准。现有随包八页检查使用另一份空配置，继续验证独立首次启动和同版本重开。

未加 `--check-desktop` 时不打开界面。使用 `--legacy-old` 时，旧版可能缺少完整的界面资源，跳过跨版本窗口检查。打开失败或字段不一致时，检查验收目录中的 `session-save.log`、`session-restore.log` 和 `verification.json`。复测前先查明测试进程和注册状态，保留原回执。

## 在目标机检查随包程序

从开始菜单快捷方式定位当前的 `versions/<负载编号>`，在该目录按[工作台自检步骤](../repowiki/user-guide.md#在新电脑上检查工作台)运行 `Check-Workbench.ps1`。脚本和程序文件都随版本安装。工作文件夹选在安装目录以外，便于升级后从相同位置比对两份报告中的提交号和清单摘要。每次都使用新配置。

开发机隔离安装的命令可在文末 `packaging/verify_installer.py` 的参数后加 `--check-desktop`。须使用有交互桌面的 Windows 会话，旧安装包可不含自检，新版本必须包含。只允许对同一测试身份的前后两版运行。两版均具备完整界面资源时先检查[跨版本恢复窗口设置](#跨版本恢复窗口设置)。升级后再用新配置打开安装目录中的工作台，核对八个页面、七项依赖、提交号、清单摘要及退出记录，并再次校验安装文件。未指定此参数时沿用原有后台和客户端检查。

## 安装或卸载时提示进程位置不明

当 Windows 没有返回某个工作台或后台程序的位置时，安装器会按该进程号重新查询。若它已退出，或其可执行文件位于另一安装目录，可以继续。若程序在本次安装目录中运行，请先在工作台内结束任务并退出。复查仍读不到位置时，会提示具体进程号，旧版继续保留。安装日志记录发生复查的进程号及结果。

开发时可用项目 Python 运行 `packaging/verify_installer_process_check.py <ISCC.exe>`。该检查在独立目录创建三个同名测试进程，对比目录内运行、目录外运行和已经退出三种情况；持续无法取得位置的分支使用空 WMI 属性检查。验证程序在写入安装文件前退出。[迁移复测](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md)

## 数据与失败处理

负载安装到 `versions/<源码摘要前缀>-<清单摘要前缀>`。新文件全部写入并逐文件校验后建立开始菜单入口；升级保留旧版本，不原地混合 DLL。普通安装失败由 Inno 登记和回滚机制管理，不承诺断电时的文件系统事务。

应用继续使用既有用户数据目录，例如提交器的 `AbaqusSubmitter` 和工作台的 `AbaqusTools`。安装器没有删除这些目录或迁移数据库格式的规则。用户添加到安装目录的非程序文件不会被递归清空；不要把工程数据放在版本目录中。

提示目录已有其他文件时，选择空目录或原安装目录，不删除已有文件强行继续。无法读取运行进程时停止安装/卸载，检查 Windows 管理服务后重试。失败先保存日志，不重复启动多个安装器。用 `/LOG=<完整文件路径>` 指定日志，否则自动日志位于 Windows 临时目录。

旧版本目录是恢复材料；当前没有自动回退按钮，跨版本数据库降级兼容未验证，不把手工执行旧程序称为安全降级。

## 构建与核验

先按[发布构建](RELEASE.md)生成干净源码的完整目录，然后运行：

```powershell
.\.venv\Scripts\python.exe packaging/build_installer.py <完整目录> --compiler <ISCC.exe> --version 0.1.0
```

正式标识构建要求工作区干净。脚本检查负载清单的架构、源码状态、相对路径、大小和完整 SHA256，拒绝缺失、多余或变化的文件；编译后再次检查来源未变。新建 `GPTWork/installer-win-x64-*` 保存安装器、生成脚本、日志及 `build-report.json`，分别记录负载和安装器源码身份。`status=compiled` 只表示编译及来源校验通过，不表示目标机或原生操作通过。

隔离测试用 `--test-id <12位小写十六进制>` 创建独立卸载标识，不能把这种包交付最终用户。用前后两份负载构建后运行：

```powershell
.\.venv\Scripts\python.exe packaging/verify_installer.py <旧测试包build-report.json> <新测试包build-report.json> <ControlPlaneHost.Tests.exe>
```

验证器只接受测试标识、事先不存在的注册/快捷方式以及不同负载。在GPTWork新建中文空格目录，检查陌生目录拒绝、首次安装/全摘要、活动自有后台阻止升级/卸载、正常退出后升级、开始菜单指向、正式主机启动/API/退出、卸载保留用户文件并移除测试注册与入口。移除前核实绝对目标和归属；失败保留回执，只收回捕获的自有进程，不清理历史数据。

在可用的交互桌面上，为上述命令追加 `--check-desktop`，可在升级后、卸载前运行[完整自检](RELEASE.md#随包自检)。验收器使用新包清单的 `files` 计算文件数，并单独比较清单摘要。新包还要求 `reopen.restoredPage` 为「结果浏览」，两次运行均通过运行库来源、前后台退出及连接记录删除验证。若报告缺少 `runtimeOrigins` 或统计不符，先保存本次 `verification.json` 和自检报告，确认测试注册和正在运行的进程后再处理。

检查器应构建到普通GPTWork目录，如 `dotnet build tests/winui_host/ControlPlaneHost.Tests.csproj --no-restore -o GPTWork/installer-lifecycle-host`，避免不同Windows执行账户无法访问pytest创建的私有目录。验证器在任何安装前执行检查器纯状态检查；工具不可运行则直接停止，不留下新安装。后台正常退出后记录data/post-data/installed-host内实际数据库及旁文件，升级和卸载分别核对完整文件清单与SHA256；这些数据必须完整保留。该项不等于验证所有历史配置的数据库格式迁移。

测试标识的本机向导与静默安装分别验收。正式身份、签名/SmartScreen 及无开发环境目标机仍待验证。

## 工具依据

采用[按用户安装规则](https://jrsoftware.org/inno-setup/documentation/topic_setup_privilegesrequired.htm)，关闭[自动结束应用](https://jrsoftware.org/inno-setup/documentation/topic_setup_closeapplications.htm)，利用[安装/卸载事件](https://jrsoftware.org/inno-setup/documentation/topic_scriptevents.htm)检查前置条件和[文件回调](https://jrsoftware.org/inno-setup/documentation/topic_scriptinstall.htm)验证摘要。下载遵循[官方签名校验说明](https://jrsoftware.org/inno-setup/downloads/verify)。
