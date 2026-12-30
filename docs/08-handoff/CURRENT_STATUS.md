# 当前状态与接续点

2026-12-30，[重启动队列读取](ACTIVE_TASKS/TASK-002-migration.md#重启动队列读取准确续接点)已通过[三次原生窗口检查](../06-testing/VALIDATION.md#35a919c-重启动图谱及队列恢复)和[开发机安装升级](../05-development/INSTALLATION.md#开发机候选包-35a919c)。随包脚本另通过[工程多节点对照](../06-testing/VALIDATION.md#35a919c-多节点集合与加载点对照)。独立无开发工具 Windows、混合 DPI、物理断网与长期求解仍待验收。

2026-12-30，[等待组编辑状态](ACTIVE_TASKS/TASK-002-migration.md#等待组编辑状态准确续接点)已通过[独立包七组验收](../06-testing/VALIDATION.md#888fe59-等待组启动时的三个编辑窗口)和[开发机升级卸载](../05-development/INSTALLATION.md#开发机候选包-888fe59)。尚未完成独立 Windows、混合 DPI 和真实长时运行的全部验证。

2026-12-30，N07 [按变量输出](../06-testing/VALIDATION.md#254e2b2-按变量输出实测)已在 254e2b2 独立包核对三批。当时的[等待组保存时序问题](ACTIVE_TASKS/TASK-002-migration.md#254e2b2-输出自选准确续接点)已在 888fe59 补验。

2026-12-30，[本机资源与队列完整性](ACTIVE_TASKS/TASK-002-migration.md#本机资源与队列完整性)已通过 394 项回归、[独立包原生窗口](ACTIVE_TASKS/TASK-004-ui-interaction.md#本机队列统计准确续接点)和[开发机隔离安装](../05-development/INSTALLATION.md#开发机候选包-254e2b2)验证。

2026-12-30，N02–N04 [跨页刷新](ACTIVE_TASKS/TASK-004-ui-interaction.md#跨页刷新准确续接点)完成源码回归、[千行队列测量](../06-testing/VALIDATION.md#千行队列交替读取)、[1fcd866 独立包三页选区与滚动](../06-testing/VALIDATION.md#1fcd866-跨页刷新)和[开发机升级及卸载](../05-development/INSTALLATION.md#开发机候选包-1fcd866)。长期求解、物理断网和独立无开发工具 Windows 等验收仍开放。

2026-12-30，N07 已修正[切换根目录](../repowiki/postprocessor.md#切换-odb-根目录)时旧筛选与分组输入残留。[2f7dcbb 独立包](../06-testing/VALIDATION.md#2f7dcbb-分组发布位置)的甲乙两批队列分别发布到对应项目，296 个分量值及恢复的两份日志全文一致。[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-2f7dcbb)通过。见[工作区隔离准确续接点](ACTIVE_TASKS/TASK-002-migration.md#工作区隔离准确续接点)。

2026-12-30，[加载点方向与极值列](ACTIVE_TASKS/TASK-004-ui-interaction.md#方向预设与极值列)完成深浅主题原生验证。[GIF 像素校验](ACTIVE_TASKS/TASK-002-migration.md#动画像素校验准确续接点)通过[五份旧动画的四轮对照](../06-testing/VALIDATION.md#gif-像素校验与方向选择)，两组校验耗时缩短约 20%。[9db0cff 的方向数据与 4K 对照](../06-testing/VALIDATION.md#9db0cff-加载点方向和动画校验)及[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-9db0cff)均通过。另通过[同一窗口三批方向导出、资源刷新和两次重启恢复](../06-testing/VALIDATION.md#9db0cff-原生方向切换与资源刷新)。

2026-12-30，[TASK-002 并行绘图](ACTIVE_TASKS/TASK-002-migration.md#并行绘图准确续接点)完成[两份源码验收副本的图像与数值核对](../06-testing/VALIDATION.md#并行绘图与土体切片核对)。已验证 4K 绘图、共用编码线程、调低上限及两种取消时机。[4826f5d 独立包六对对照](../06-testing/VALIDATION.md#4826f5d-并行绘图对照)在两份模型上分别缩短整批中位耗时 18.2% 和 16.1%，峰值工作集均上升。[开发机隔离升级与卸载](../05-development/INSTALLATION.md#开发机候选包-4826f5d)通过。

2026-12-30，[TASK-002 静力场时间轴](ACTIVE_TASKS/TASK-002-migration.md#静力场时间轴准确续接点)已完成[五批源码队列核对](../06-testing/VALIDATION.md#静力场时间轴批读核对)，覆盖单步与四步、损伤原始场和历程与图像分别选择。[独立包四对首次提取](../06-testing/VALIDATION.md#95ee74d-首次提取对照)整批中位数缩短 10.7%。两份六步重启动副本预扫描内容与旧版一致。[隔离升级](../05-development/INSTALLATION.md#开发机候选包-95ee74d)通过，独立 Windows 仍待验。

2026-12-30，[TASK-002 手动选帧与多变量取景](ACTIVE_TASKS/TASK-002-migration.md#多变量取景准确续接点)已完成[两份模型的九批验证](../06-testing/VALIDATION.md#手动选帧与双动画取景)，单帧、双动画改速、串并行的静图与动画均已核对。[独立包同条件改帧](../06-testing/VALIDATION.md#87a45e8-双动画复测)的总耗时中位数缩短 57.9%。[本机隔离升级](../05-development/INSTALLATION.md#开发机候选包-87a45e8)已通过。

2026-12-30，[TASK-002 手动改帧](ACTIVE_TASKS/TASK-002-migration.md#手动改帧准确续接点)已完成[旧目录包与源码的六批核对](../06-testing/VALIDATION.md#改选静图帧与动画核对)。改末帧时两张静图更新，101 帧全程动画与强制重扫一致。[独立包双动画与改速](../06-testing/VALIDATION.md#ab337e1-改帧与双动画)及[隔离升级](../05-development/INSTALLATION.md#开发机候选包-ab337e1)均已核对。双动画的局部绘图未表现出稳定提速。

2026-12-30，[TASK-002 工程表单节点配对缓存](ACTIVE_TASKS/TASK-002-migration.md#单节点配对缓存准确续接点)已通过[两份验收副本交替读取](../06-testing/VALIDATION.md#工程表与单节点配对读取)。首次开销略增，连续两次预扫描合计缩短 31.4% 和 37.1%。[11e79d6 独立包](../06-testing/VALIDATION.md#11e79d6-配对缓存与旧版兼容性)已核对新旧缓存和[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-11e79d6)。

2026-12-30，[TASK-002 改选变量时复用工程表](ACTIVE_TASKS/TASK-002-migration.md#自选工程表准确续接点)已通过 G 盘单模型[前后对照](../06-testing/VALIDATION.md#自选工程表跨组合复用)。新增接触历程仍需预扫描，物理参数变化仍重新计算。[a929b3b 候选包](../06-testing/VALIDATION.md#a929b3b-改选变量与混合出图)的三组验收均通过，数据、应力 PNG 和位移 GIF 按选择独立输出。另已完成[四步无纵筋选帧对照](../06-testing/VALIDATION.md#四步无纵筋验收副本改选工程表)与[开发机升级验收](../05-development/INSTALLATION.md#开发机候选包-a929b3b)。

2026-12-30，[TASK-002 Excel 长表连续翻页](ACTIVE_TASKS/TASK-002-migration.md#excel-长表连续翻页)已在 [9126d8f 开发机候选包](../05-development/RELEASE.md#开发机候选包-9126d8f)完成[原生长表、工程历程、CSV 与 GIF 复验](../06-testing/VALIDATION.md#9126d8f-原生结果浏览)以及[隔离安装、升级和卸载](../05-development/INSTALLATION.md#开发机候选包-9126d8f)。[计时](../06-testing/VALIDATION.md#长-excel-表相邻翻页)覆盖后台连续读取。独立 Windows、跨屏及其余现场条件详见[交付核对](../06-testing/COMPLETION_AUDIT.md#业务验收)。

2026-12-30，[TASK-002 合并校验顺序与逐帧进度](ACTIVE_TASKS/TASK-002-migration.md#合并校验顺序与逐帧进度)已在 [505950b 开发机候选包](../05-development/RELEASE.md#开发机候选包-505950b)完成[工程合并、逐帧进度、带时间日志和重开](../06-testing/VALIDATION.md#505950b-合并进度与日志)及[隔离升级与卸载](../05-development/INSTALLATION.md#开发机候选包-505950b)。另已复核[按变量分别输出应力静图和位移动画](../06-testing/VALIDATION.md#应力静图与位移动画)、[资源表四种宽度的刷新](../06-testing/VALIDATION.md#资源刷新时的六列表头)。

2026-12-30，[TASK-002 分支图目标与共用步骤](ACTIVE_TASKS/TASK-002-migration.md#分支图目标与共用步骤)已在 [a9dcd91 开发机候选包](../05-development/RELEASE.md#开发机候选包-a9dcd91)完成[原生编辑、GJB-16 双末端合并和重开](../06-testing/VALIDATION.md#a9dcd91-原生分支图与双末端合并)。另已复验[分开选择静图和动画](../06-testing/VALIDATION.md#a9dcd91-分别选择静图与动画)、[资源表刷新](../06-testing/VALIDATION.md#a9dcd91-资源表的列对齐和刷新)及[隔离升级](../05-development/INSTALLATION.md#开发机候选包-a9dcd91)。未通过独立 Windows 和其余现场条件前保留 PySide6 回滚入口，详见[交付核对](../06-testing/COMPLETION_AUDIT.md#业务验收)。

2026-12-30，[21dc4e9 候选包](../05-development/RELEASE.md#开发机候选包-21dc4e9)已通过[手工合并、复制中断和重开](../06-testing/VALIDATION.md#21dc4e9-合并与复制中断)及[独立测试标识升级与卸载](../05-development/INSTALLATION.md#开发机候选包-21dc4e9)。已复验[自选输出和资源表](../06-testing/VALIDATION.md#21dc4e9-自选输出与资源列表)、[两步合并日志和重开](../06-testing/VALIDATION.md#两步合并时的日志选区)。[TASK-002 续接记录](ACTIVE_TASKS/TASK-002-migration.md#合并编号准确续接点)区分已验证和仍待现场检查的部分。

[GPU 草稿和队列编辑窗口](ACTIVE_TASKS/TASK-004-ui-interaction.md#执行选项准确续接点)已通过开发机原生控件和[七个状态实测](../06-testing/VALIDATION.md#队列编辑窗口和-gpu-草稿)。7ff55c6 已复验。已完成[最小窗口布局](../06-testing/VALIDATION.md#最小窗口下的队列编辑)。上一开发机候选为 [27f493a](../05-development/RELEASE.md#开发机候选包-27f493a)，位于 `GPTWork/release-win-x64-13541f26b0f1/AbaqusTools`。已核对[两种窗口、STA 与自选输出回归](../06-testing/VALIDATION.md#27f493a-原生复验)、[八页启动和隔离升级](../05-development/INSTALLATION.md#开发机候选包-27f493a)。独立 Windows、跨屏和工程现场条件仍见[交付核对](../06-testing/COMPLETION_AUDIT.md#业务验收)。

[作业概览条件读取](ACTIVE_TASKS/TASK-004-ui-interaction.md#概览条件读取准确续接点)的[HTTP 对照及 STA 重放](../06-testing/VALIDATION.md#作业概览的条件读取与-sta-重放)及[打包版选区连续检查](../06-testing/VALIDATION.md#dfa6d22-作业概览与执行选项)通过。dfa6d22 仅作对照，能复现 GPU 草稿恢复问题。

[表格定位和放大预览](ACTIVE_TASKS/TASK-002-migration.md#表格定位准确续接点)已实现。前轮开发机候选为 [567d466](../05-development/RELEASE.md#开发机候选包-567d466)，目录为 `GPTWork/release-win-x64-4f7ccff33345/AbaqusTools`。已核对[最小窗口和常规窗口](../06-testing/VALIDATION.md#567d466-结果预览复测)、八页自检与[隔离升级及卸载](../05-development/INSTALLATION.md#开发机候选包-567d466)。独立电脑与现场条件见[交付核对](../06-testing/COMPLETION_AUDIT.md#业务验收)。

[多成员等待组](ACTIVE_TASKS/TASK-002-migration.md#多成员编辑准确续接点)已支持单组改序、全选、全不选与还原。[运行前提示、七个结果目录与关闭重开](../06-testing/VALIDATION.md#8e073e8-自选变量与多成员等待组)及[隔离升级](../05-development/INSTALLATION.md#开发机候选包-8e073e8)已验证。现场环境仍按[交付核对](../06-testing/COMPLETION_AUDIT.md)补验。

[等待组更新与会话选择](ACTIVE_TASKS/TASK-002-migration.md#等待组编辑准确续接点)已通过[五组原生实测与旧版数据对照](../06-testing/VALIDATION.md#2467d8a-等待组与自选输出)。[资源列表三处刷新](ACTIVE_TASKS/TASK-004-ui-interaction.md#2467d8a-资源表表头与刷新)和[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-2467d8a)通过。

[按变量交叉复用色标](../06-testing/VALIDATION.md#按变量交叉复用色标)已完成七批实测。[队列状态回退](ACTIVE_TASKS/TASK-002-migration.md#取消反馈准确续接点)已修复。[四轮计时](../06-testing/VALIDATION.md#取消后的窗口恢复计时)、[整批停止](../06-testing/VALIDATION.md#整批停止与已发布结果保护)、[00558e7 原生复验](../06-testing/VALIDATION.md#00558e7-分组图例与自选输出)及[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-00558e7)通过。

[提取队列展开时的选择](ACTIVE_TASKS/TASK-002-migration.md#展开提取队列时的选择)已通过[跨组刷新、编辑冲突及自选输出复测](../06-testing/VALIDATION.md#63a1d91-展开队列时的更新与冲突)。[开发机升级与卸载](../05-development/INSTALLATION.md#开发机候选包-63a1d91)通过。

## 后处理停止与文件释放

[两模型预扫和截面计算的取消、重试](../06-testing/VALIDATION.md#后处理取消与重跑)通过。[进程收尾与测试记录](ACTIVE_TASKS/TASK-002-migration.md#取消测试准确续接点)已更新。[动画中断及目录树复验](../06-testing/VALIDATION.md#动画中断与结果树)已通过。[d2e7752 原生取消、再次提取与多组接续](../06-testing/VALIDATION.md#d2e7752-原生取消与重跑)和[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-d2e7752)已核对。

## 加载点批读与选帧指引

[双模型交叉对照](../06-testing/VALIDATION.md#单节点加载点批读实测)和[回归](ACTIVE_TASKS/TASK-002-migration.md#批读与原生选帧准确续接点)已完成。[62de745 原生手动选帧](../06-testing/VALIDATION.md#62de745-原生选帧与批读)和[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-62de745)已复验。

## 荷载分担与截面合选

[两路大模型交叉实测](../06-testing/VALIDATION.md#大模型荷载分担与截面同组实测)和[开发接续](ACTIVE_TASKS/TASK-002-migration.md#荷载分担与截面合选)已记录。组合回归 1,285 项通过，[9f69641 候选包](../06-testing/VALIDATION.md#9f69641-原生混合工程表与进程采样)及[隔离安装](../05-development/INSTALLATION.md#开发机候选包-9f69641)在开发机通过。

## CAE 进程与后处理速度

[Abaqus 2025 连续处理](../03-features/POSTPROCESSING.md#同一模型连续使用-cae)已完成[交叉计时、两模型并发与取消重试](../06-testing/VALIDATION.md#同一模型连续使用-cae-实测)。[开发交接](ACTIVE_TASKS/TASK-002-migration.md#同一模型连续使用-cae)记录本轮范围。[1d5655e 原生窗口](../06-testing/VALIDATION.md#1d5655e-原生进程复用与出图)和[隔离安装](../05-development/INSTALLATION.md#开发机候选包-1d5655e)已在开发机复验。

## 多步时间轴与预扫描进度

[多步读帧与长任务日志](../03-features/POSTPROCESSING.md#多步时间轴与进度)已在 Abaqus 2025 完成[实际模型对照](../06-testing/VALIDATION.md#多步时间轴实测)。组合回归 1,260 项通过。[90de91e 原生包](../06-testing/VALIDATION.md#90de91e-多步时间轴原生验收)及[测试安装升级](../05-development/INSTALLATION.md#开发机候选包-90de91e)已在开发机核对。[本轮交接](ACTIVE_TASKS/TASK-002-migration.md#减少多步模型的重复读帧)和[整体迁移缺口](../06-testing/COMPLETION_AUDIT.md)分别记录。

## 自选工程表按帧读取

开发机[两种模型与三种选帧](../06-testing/VALIDATION.md#自选工程表按帧对照)完成。仅自选截面、纵筋工程表时，数值任务按需回读原始帧，预扫描、原始历程和动画的时间范围不变。组合回归 1,244 项通过。[a50e9ce 原生窗口](../06-testing/VALIDATION.md#a50e9ce-自选工程表原生复验)和[开发机安装升级](../05-development/INSTALLATION.md#开发机候选包-a50e9ce)已验证。见[交接](ACTIVE_TASKS/TASK-002-migration.md#自选工程表按帧计算)。

## 100 截面数值提取

Abaqus 2025 的后台视口优化完成[全程 138 帧、13,800 行报告对照](../06-testing/VALIDATION.md#全程截面报告与后台刷新)。仍显式切帧，退出报告循环时恢复刷新。[迁移记录](ACTIVE_TASKS/TASK-002-migration.md#截面报告期间的视口刷新)。组合回归 1,233 项通过。[86f78a0 原生两批导出](../06-testing/VALIDATION.md#86f78a0-原生出图与截面复验)与[独立标识升级](../05-development/INSTALLATION.md#开发机候选包-86f78a0)通过。下一步分项检查有筋模型首次预扫。[独立净机等外部环境](../06-testing/COMPLETION_AUDIT.md)仍待验证。

## 纵筋逐帧提取

已完成[纵筋提取和截面方向修正](ACTIVE_TASKS/TASK-002-migration.md#纵筋逐帧读取与截面方向)，[505 条截面记录复算](../06-testing/VALIDATION.md#纵筋全程截面复算)通过。开发机有筋模型的完整数值用时中位数从 14.60 秒降到 9.10 秒。[fecf3eb 目录包](../05-development/RELEASE.md#开发机候选包-fecf3eb)通过[原生两批输出及工作簿检查](../06-testing/VALIDATION.md#fecf3eb-原生纵筋导出)和[独立安装升级](../05-development/INSTALLATION.md#开发机候选包-fecf3eb)。下一步检查预扫和全时程截面报告。[外部环境](../06-testing/COMPLETION_AUDIT.md)仍待验证。

## 1d0a5ee 开发机验收

1,215 项组合回归通过。已检查[八个原生页面与五批操作](../06-testing/VALIDATION.md#1d0a5ee-原生混合输出切换)、[目录包](../05-development/RELEASE.md#开发机候选包-1d0a5ee)和[安装升级](../05-development/INSTALLATION.md#开发机候选包-1d0a5ee)。保留 PySide6 对照与回退。后续性能检查聚焦有筋模型的逐帧读取，[外部环境](../06-testing/COMPLETION_AUDIT.md)未全部覆盖。

## 按变量混合输出

[直接创建提取计划](../03-features/POSTPROCESSING.md#自选变量的顺序)已与工作台入口使用相同的选择顺序。两次[实际导出](../06-testing/VALIDATION.md#纵筋静图与位移动画混合输出)中的五份 CSV、纵筋静图和位移动画摘要一致。

## 完整工程提取

[完整提取与损伤计算](../03-features/POSTPROCESSING.md#完整提取的时间轴与损伤峰值)已经移除运行时源码替换。两种分析步布局的时间轴、选帧、损伤、截面与加载点结果已和旧版核对，9 张静图与 63 张动画源帧像素一致。[真实对照](../06-testing/VALIDATION.md#完整提取与损伤分块对照) · [接续点](ACTIVE_TASKS/TASK-002-migration.md#完整提取与损伤峰值)。

## 同组数据预扫描

仅取数据时可[连续读取同组 ODB](../03-features/POSTPROCESSING.md#同组范围预扫描进程复用)。[四对实际试验](../06-testing/VALIDATION.md#六份副本交替对照)中六份输入的预扫描只启动 2 次 Abaqus Python，整批中位数下降 8.7%，该阶段进程树采样峰值工作集的中位数多约 33 MiB。见[任务记录](ACTIVE_TASKS/TASK-002-migration.md#同组数据预扫描进程复用)。

1ff5b11 的[原生验证](../06-testing/VALIDATION.md#1ff5b11-五批原生输出切换)包含两路混合出图、仅数据、调至单并发全程重读、全程复用和恢复自动。两份来源各自保留两套数值缓存。另已完成[开发机升级与卸载](../05-development/INSTALLATION.md#开发机候选包-1ff5b11)。

## 荷载分担全程曲线

[全程曲线](../repowiki/postprocessor.md#只要荷载分担和历程时如何跳过损伤扫描)允许在不修改模型原设置的前提下跳过自动损伤选帧。默认关闭。已完成[18 批对照](../06-testing/VALIDATION.md#全程曲线与临时文件同步对照)，两模型四项数据的控制面同步由 34 次减至 26 次，耗时改善因模型而异。[任务记录](ACTIVE_TASKS/TASK-002-migration.md#荷载分担全程曲线)。

bc8c4e8 已在开发机验证[混合输出、仅保留数据、全程重读和恢复自动](../06-testing/VALIDATION.md#bc8c4e8-全程曲线原生切换)。切回自动后两份模型均复用原数值，原求解中断和分担缺项警告保留。[独立测试标识升级](../05-development/INSTALLATION.md#开发机候选包-bc8c4e8)通过，正式安装与净机验收仍待完成。

## 数值缓存按来源恢复

[数值持久副本](../03-features/POSTPROCESSING.md#同指纹的多份-odb)可按路径区分。两端复制均校验文件清单，锁外准备副本，锁内复查来源。进度增加数据核对、锁等待、发布和保存计时。见[任务记录](ACTIVE_TASKS/TASK-002-migration.md#数值缓存按来源恢复)。 [恢复及耗时核对](../06-testing/VALIDATION.md#持久数值缓存的恢复与计时)通过。首次处理耗时仍有波动，尚无稳定加速证据。

2e84c8b 已完成开发机[原生双副本复验](../06-testing/VALIDATION.md#2e84c8b-数值恢复与原生输出选择)和[独立标识升级](../05-development/INSTALLATION.md#开发机候选包-2e84c8b)。两模型的 4 张静图、4 份动画核验通过。随后仅保留原数据，三阶段各命中 2/2，369 毫秒完成，未启动 Abaqus 工作进程。

## 同指纹副本的缓存复用

不同路径的同指纹 ODB 可分别保留结构和范围预扫描。[双副本实测](../06-testing/VALIDATION.md#同指纹双副本的重复提取)中，重复运行中位数从 9.470 秒降至 0.520 秒，首次与强制重扫均未提速。[接续记录](ACTIVE_TASKS/TASK-002-migration.md#同指纹副本的缓存复用)。

02f8bd3 在开发机通过[原生窗口复验](../06-testing/VALIDATION.md#02f8bd3-从出图切换到仅保留数据)及独立标识[安装与升级](../05-development/INSTALLATION.md#开发机候选包-02f8bd3)。由出图切换为仅数据后，两份结构、预扫描和数值全部命中，用时 0.301 秒。[四对首次提取对照](../06-testing/VALIDATION.md#首次运行与缓存写入分开计时)整批中位数增加 0.736 秒，单独写入核对未重现增幅。

## 后处理日志

「已发布公共数值数据」和「已发布成员结果」分别指明数据目录及本轮成员目录。小于 0.10 秒的结构和批次用时按毫秒显示。[本轮验证](ACTIVE_TASKS/TASK-002-migration.md#后处理日志中的目录和短耗时)。目录版 6ac9954 的[原生窗口日志复验](../06-testing/VALIDATION.md#6ac9954-后处理日志与结果路径)已通过。

## 多模型图像整理与批次耗时

已提前编码的模型可与普通整理任务并行。批次日志区分实际与各模型累计用时。开发机[交替实绘与两份不同时程的结果核验](../06-testing/VALIDATION.md#双模型图像整理对照)通过。相同输入下整批中位数减少 10.7%，控制面采样峰值工作集中位数增加 68.2 MiB。[交接记录](ACTIVE_TASKS/TASK-002-migration.md#多模型图像整理与批次耗时)。

目录版 de1e218 在开发机通过[原生双模型整理](../06-testing/VALIDATION.md#de1e218-原生双模型整理)和[独立标识升级](../05-development/INSTALLATION.md#开发机候选包-de1e218)。切换为仅数据后，提取与渲染阶段两成员均复用已有数据。相同内容但写入时间不同的测试副本仍有一份重新读结构和预扫描。未替换正式安装。

## 高分辨率动画和整理进度

4K 两路绘图可共享一个 GIF 编码线程，资源不足时保留原图回退流程。[实绘对照和双副本验证](../06-testing/VALIDATION.md#大图提前编码对照)通过。回归与候选包验收见[交接记录](ACTIVE_TASKS/TASK-002-migration.md#大图编码和整理进度)。

[目录版 dfe95fe](../05-development/RELEASE.md#开发机候选包-dfe95fe)在开发机通过[八页与 4K 自选输出、仅数据复用](../06-testing/VALIDATION.md#dfe95fe-高分辨率自选输出)及[独立标识安装验收](../05-development/INSTALLATION.md#开发机候选包-dfe95fe)。测试 ODB 原求解未完成，37 帧方向接触力缺项已提示并留空。正式安装未替换。

## 单模型按帧数分配绘图

「单模型并行绘图」按本次实际帧数分配任务，仍默认关闭。日志显示两路帧数，部分补画仅记录本轮实际启动的进程。[三组计时及完整模式逐帧对照](../06-testing/VALIDATION.md#单模型并行绘图的帧数分配) · [交接记录](ACTIVE_TASKS/TASK-002-migration.md#单模型按帧数分配绘图)。

[245af44 目录版](../05-development/RELEASE.md#开发机候选包-245af44)通过[原生连续五批操作](../06-testing/VALIDATION.md#245af44-并行补画与完整重画)和[九项独立标识安装检查](../05-development/INSTALLATION.md#开发机候选包-245af44)。开发机未更改正式安装。独立净机、现场远端断网与 GPU / MPI 工程作业仍需另验。

## 独立模型补画

独立模型可按需追加静图或动画。[实际绘图对照](../06-testing/VALIDATION.md#独立模型补画与视角核对)中，补画和并行绘图已按串行顺序重现视角。升级后旧图片仍能打开，旧绘图程序产生的缓存需首次重画。[验收路径](ACTIVE_TASKS/TASK-002-migration.md#独立模型补画与视角核对)。

[fa21fa8 目录版](../05-development/RELEASE.md#开发机候选包-fa21fa8)通过[连续四批输出](../06-testing/VALIDATION.md#fa21fa8-连续追加与纯数据)及[独立标识安装检查](../05-development/INSTALLATION.md#开发机候选包-fa21fa8)。尚未在无开发环境的另一台 Windows 电脑验收。

## 损伤积分点读取

[自动选帧](../03-features/POSTPROCESSING.md#损伤预扫描与选帧记录)通过[三份工程模型逐帧对照](../06-testing/VALIDATION.md#混凝土损伤积分点读取对照)和[已知损伤场完整及部分集合验收](../06-testing/VALIDATION.md#已知损伤场的断裂前帧与静图色标)。GJB-10 五轮预扫中位耗时减少 24.8%。[97df377 按变量追加图像](../06-testing/VALIDATION.md#97df377-按变量追加图像)及[开发机升级九项](../05-development/INSTALLATION.md#开发机候选包-97df377)通过。[续接记录](ACTIVE_TASKS/TASK-002-migration.md#混凝土损伤积分点读取)列出应用复测和现场缺口。

## 保留数据与取消绘图

[输出选择](ACTIVE_TASKS/TASK-002-migration.md#输出选择与长表对照)完成[三批成品核对](../06-testing/VALIDATION.md#feab37e-仅保留数据)与[独立标识升级](../05-development/INSTALLATION.md#开发机候选包-feab37e)。混合与纯数据输出的五份 CSV 和工作簿四张数据表一致，缺失的接触力分量仍提示缺项，纯数据两批无图像。独立净机与长期现场项目仍按[迁移清单](../06-testing/COMPLETION_AUDIT.md#业务验收)核对。

## 长 CSV 连续翻页

[结果浏览](ACTIVE_TASKS/TASK-002-migration.md#csv-深页定位)完成[长表预览与成品 96 次翻页](../06-testing/VALIDATION.md#b96d9ce-长表预览)及[开发机升级九项检查](../05-development/INSTALLATION.md#开发机候选包-b96d9ce)。50 万行测试表从末页回退第 4 至 12 页的本机请求中位数由 285.07 降至 3.95 毫秒。自动点击时前台句柄数增加，静置和隔离版直接翻页 768 次均未复现持续增长，[同构建对照](../06-testing/VALIDATION.md#长表翻页的句柄对照)只在外部调用按钮时重现。

## 2026-12-30 迁移回归

[主套件和 Windows 专项](../06-testing/VALIDATION.md#2026-12-30-迁移回归与轮询复测)共 2,255 个不同用例和 13 个子检查取得通过记录，含 4 项修复测试观察函数后复验的队列轮询场景。[复现步骤和后续现场验收](ACTIVE_TASKS/TASK-002-migration.md#轮询回归与接续点)。

## 随包运行库来源

[目录版与安装版](../06-testing/VALIDATION.md#cc4e485-随包运行库来源)已核对实际加载的 .NET、WinUI、Python 和 27 个扩展。4628950 修复验收器的清单计数误判后，[安装升级九项通过](../05-development/INSTALLATION.md#开发机候选包-cc4e485)。[首次失败及恢复](ACTIVE_TASKS/TASK-002-migration.md#随包运行库来源)。独立净机仍待验。

## 远端结束复核

ac616eb 已通过[回环 SSH、原生运行日志连续追加与错误确认](../06-testing/VALIDATION.md#ac616eb-远端长日志结束复核)和[独立标识安装升级](../05-development/INSTALLATION.md#开发机候选包-ac616eb)。[故障复现及待验范围](ACTIVE_TASKS/TASK-002-migration.md#远端长日志结束确认)。

## 概览按作业读取日志

503e2a6 已通过[作业切换和选区、两轮变量自选及 148 个值的独立核对](../06-testing/VALIDATION.md#503e2a6-作业概览与自选输出)与[独立标识安装升级](../05-development/INSTALLATION.md#开发机候选包-503e2a6)。一轮复用数值，另一轮新增 U1、RF1 并重新生成数值。[回归和现场待验项](ACTIVE_TASKS/TASK-004-ui-interaction.md#概览日志接续点)。

## 资源节点定位与局部刷新

[资源页](ACTIVE_TASKS/TASK-004-ui-interaction.md#多节点接续点)在 14da635 通过 108 项回归、164 项原生控件检查、[40 个隔离配置的三屏定位与刷新](../06-testing/VALIDATION.md#14da635-多节点定位与三屏刷新)及[独立标识安装升级](../05-development/INSTALLATION.md#开发机候选包-14da635)。仅一个回环 SSH 连接。三屏均为 96 DPI，混合 DPI 和物理网络中断待验。

## 远端作业的终止请求

[重连与取消记录](ACTIVE_TASKS/TASK-002-migration.md#远端终止接续点)在 97ab4a5 通过 224 项远端等回归、43 项输出选择与资源检查、[原生终止和两次回环 SSH 断线](../06-testing/VALIDATION.md#97ab4a5-远端终止与两次断线)及[独立标识安装升级](../05-development/INSTALLATION.md#开发机候选包-97ab4a5)。未在用户服务器上发起作业，物理网络和远端 MPI 仍待验证。

## 荷载分担方向修复

[方向核对](ACTIVE_TASKS/TASK-002-migration.md#接触力修复接续点)在 df23a63 通过 1,102 项相关测试、WinUI 后处理测试程序、[五轮自选与原生导出](../06-testing/VALIDATION.md#df23a63-接触力方向与队列提示)、[八页启动](../05-development/RELEASE.md#开发机候选包-df23a63)及[隔离升级卸载](../05-development/INSTALLATION.md#开发机候选包-df23a63)。[旧表复核](../repowiki/postprocessor.md#荷载分担有空白怎么办)适用于缺少所选方向分量的模型。独立环境与对等验收见[完整核对表](../06-testing/COMPLETION_AUDIT.md)，保留 PySide 对照入口。

## 荷载分担与历程补读

[荷载分担与历程补读](ACTIVE_TASKS/TASK-002-migration.md#9801c0e-准确续接点)完成[五组两版对照](../06-testing/VALIDATION.md#9801c0e-荷载分担与历程补读)、[八页交互与带图导出](../06-testing/VALIDATION.md#9801c0e-原生自选与缺失变量)、1,087 项相关测试及[隔离升级卸载](../05-development/INSTALLATION.md#开发机候选包-9801c0e)。额外的现场检查见[迁移核对](../06-testing/COMPLETION_AUDIT.md)。保留 PySide 对照与回滚入口。

## 单模型并行绘图

[单模型并行绘图](ACTIVE_TASKS/TASK-002-migration.md#31a2001-准确续接点)已在开发机复验。31a2001 修正了 38e11b9 的取景差异。自选数据、静图、双动画与[四轮分组队列](../06-testing/VALIDATION.md#31a2001-并行绘图视口复验)、八页自检及[隔离升级卸载](../05-development/INSTALLATION.md#开发机候选包-31a2001)通过。分批回归覆盖 2,188 项和 13 个子测试。候选包未签名，未正式发布。[剩余迁移验收](../06-testing/COMPLETION_AUDIT.md)

## 静图追加动画

[按变量补齐全程范围](ACTIVE_TASKS/TASK-002-migration.md#b1fee0e-准确续接点)已通过[两版各五组出图、两模型统一色标及 WinUI 自选导出](../06-testing/VALIDATION.md#b1fee0e-静图追加动画与分组色标)、2,163 项回归及 13 个子测试、八页自检和[隔离升级卸载](../05-development/INSTALLATION.md#开发机候选包-b1fee0e)。开发机候选包为 b1fee0e，尚未签名或正式发布。下一步核对 CAE 切帧耗时，现场缺口见[完整迁移核对](../06-testing/COMPLETION_AUDIT.md)。

## 改选加载点方向

[改选加载点方向](ACTIVE_TASKS/TASK-002-migration.md#77062d7-准确续接点)已完成[开发机五组图表核对和 WinUI 复验](../06-testing/VALIDATION.md#77062d7-加载点换向与图表对照)，1,190 项组合回归通过。两次换向连同出图由 38.621 秒降至 8.385 秒。未测得首次读取或新增动画稳定提速。[现场与发布缺口](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)仍保留。

## 补读普通场的时间轴

[时间轴复用](ACTIVE_TASKS/TASK-002-migration.md#f8e7881-准确续接点)通过 1,164 项回归、跨步缺场和八页原生复验。[打包版两次补读](../06-testing/VALIDATION.md#f8e7881-同一模型的两版出图对照)的组操作合计从 41.811 秒降到 28.336 秒。五组图表、色标和数据通过对照。首次提取仍需读取完整时间轴。[现场与发布清单](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)保留独立环境和工程现场验收项。

## 改选静图帧

[按实际帧复用](ACTIVE_TASKS/TASK-002-migration.md#c4a914a-准确续接点)通过 1,146 项组合回归、开发机八页和原生自选操作。[五次分组操作](../06-testing/VALIDATION.md#c4a914a-改选静图和动画)合计从 100.916 秒降至 80.937 秒，缩选与合并已扫范围减少两次 CAE 启动，扩选与加动画的整组用时未缩短。10 对 PNG、1 对 GIF、15 对 CSV、五对工作簿内容及色标核对通过。仍需[现场和发布验收](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

## 绘制期间整理图像

[提前核对动画和制作透明帧](ACTIVE_TASKS/TASK-002-migration.md#出图期间校验-gif-和制作透明帧)已完成原型绘制与四轮定时回放。[3c15b8a 目录包](../06-testing/VALIDATION.md#3c15b8a-目录包复验)复核两种图幅和原生自选导出。[同一版本四轮实测](../06-testing/VALIDATION.md#同一版本交替开启和关闭提前处理)中，单模型出图和整理均值从 96.41 秒降到 80.29 秒。组合回归 1,135 项通过。未覆盖的实际环境见[交付核对清单](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

## 逐帧色标与纵筋表

[绘图专项](ACTIVE_TASKS/TASK-002-migration.md#逐帧色标检查与纵筋标签)已完成无纵筋和有纵筋模型的图片摘要比对。[af52225 开发机实测](../06-testing/VALIDATION.md#af52225-目录包复验)覆盖两种图幅完整导出、WinUI 按变量混合输出和选区保持。原求解未完成的样例只导出已有帧。[组合回归](ACTIVE_TASKS/TASK-002-migration.md#af52225-准确续接点) 1,119 项通过，文档导航 52 项通过。仍需[现场与发布验收](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

## 本机刷新按钮

[定时刷新与手动点击](ACTIVE_TASKS/TASK-004-ui-interaction.md#轮询期间手动刷新本机)已合并本机请求，[dd3394a 原生验收](../06-testing/VALIDATION.md#dd3394a-本机刷新按钮)期间观察了 4 次自动更新，165 次采样均显示按钮可用。三次手动刷新均保留六列表头与选中行。

## 完整模式的 GIF 处理

[完整与自选动画](../03-features/POSTPROCESSING.md#绘制期间编码-gif)共享边绘制边编码的流程。[两轮新旧包对照](../06-testing/VALIDATION.md#dc86310-完整模式同步编码验收)的图像、色标和时长一致。原生窗口已从按变量模式切回完整输出，核验 693 个图像文件。[验收过程](ACTIVE_TASKS/TASK-002-migration.md#完整输出与绘图同步编码)

## 结构读取耗时与等待

[结构读取进度与报告复用](../03-features/POSTPROCESSING.md#结构读取进度与报告复用)已通过 [111950a 开发机验收](../06-testing/VALIDATION.md#111950a-结构读取和缓存等待)，1,085 项关联回归通过。三模型五轮结果保持一致，三种文件锁等待都可取消。原生窗口核对发布前 99% 提示、按变量导出、计算资源表头与刷新选区。见[准确续接点](ACTIVE_TASKS/TASK-002-migration.md#111950a-准确续接点)及[完整迁移待验项](../06-testing/COMPLETION_AUDIT.md)。

## 分变量重绘

[分变量重绘](../03-features/POSTPROCESSING.md#跨组复用相同云图)已通过开发机[六模型四组自选输出和原生操作](../06-testing/VALIDATION.md#c222e9a-六模型分变量重绘实测)。[11d0a46 目录包](../05-development/RELEASE.md#开发机候选包-11d0a46)通过八页启动和退出。[完整输出复验](../06-testing/VALIDATION.md#11d0a46-完整输出复验)中只重画位移图，复用其余 344 份文件。两组图像逐一相同。参见[准确续接点](ACTIVE_TASKS/TASK-002-migration.md#11d0a46-准确续接点)和[待验范围](../06-testing/COMPLETION_AUDIT.md)。 关联回归 1,078/1,079，参数扫描等待超时，保留原阈值复测该文件 16/16。

## 跨组复用相同云图

2026-12-29 [0ca8d73 目录版](../05-development/RELEASE.md#开发机候选包-0ca8d73)已通过 1,055 项关联回归、八页启动、原生操作和[六模型四轮对照](../06-testing/VALIDATION.md#0ca8d73-跨组复用与色标变化)。[跨组复用](../03-features/POSTPROCESSING.md#跨组复用相同云图)默认关闭。开启后仍独立确定每组色标，只有同一模型的绘图条件相符且原图核验通过才复用。现用安装未替换。下一步见[准确续接点](ACTIVE_TASKS/TASK-002-migration.md#0ca8d73-准确续接点)。

## 先前版本记录

2026-12-29 [93bb131 目录版](../05-development/RELEASE.md#开发机候选包-93bb131)通过 1,034 项关联测试、八页自检、资源刷新、日志选区、按变量输出和两组六模型对照。[108 次配对查询](../06-testing/VALIDATION.md#93bb131-分组查询与输出核对)确认反复建连的成本，未复现上轮最长的单次查询。后续见[准确续接点](ACTIVE_TASKS/TASK-002-migration.md#93bb131-目录包与连续查询)。

2026-12-29 [3302437 目录版](../05-development/RELEASE.md#开发机候选包-3302437)已通过 1057 项关联测试、八页启动退出、原生资源刷新与日志选区、六模型强制重扫、换组和回到原组的[三次运行对照](../06-testing/VALIDATION.md#3302437-原生操作和三次分组运行)。后续重点是首组轮询较慢的原因，见[续接记录](ACTIVE_TASKS/TASK-002-migration.md#3302437-原生与分组验收)。独立净机、混合 DPI、物理断线、真实 GPU/MPI 及签名待验。

2026-12-29 [同组预扫描](../06-testing/VALIDATION.md#同组预扫描双向对照)在开发机通过六份真实模型的对照、取消和并行数调整。

2026-12-29 [27b66ea 目录包](../05-development/RELEASE.md#开发机候选包-27b66ea)已通过八页启动和关闭、[三级链与重启](../06-testing/VALIDATION.md#27b66ea-三级链与冷启动)、[6 个模型共 4 组的自选输出](../06-testing/VALIDATION.md#27b66ea-自选输出与重复预扫描)及 1049 项关联回归。仍保留 PySide 对照。独立净机、混合 DPI、物理断线、真实 GPU/MPI 和签名待验。[验收文件和后续工作](ACTIVE_TASKS/TASK-002-migration.md#27b66ea-目录包验收)

2026-12-29 [批量合并进度查询](../03-features/ODB_RESULT_BATCH.md#批次进度读取)已通过保存阻塞和重启回归。两项修改合并后 1049 项关联回归通过。

2026-12-29 [六模型结构重扫](../06-testing/VALIDATION.md#六模型结构重扫)确认全部重读且未改写内容相同的缓存。关联测试 147 项通过。

2026-12-29 [78cc970 目录版](../05-development/RELEASE.md#开发机候选包-78cc970)在开发机通过八页启动关闭、三屏恢复、六列资源刷新、[按变量输出和日志选区](../06-testing/VALIDATION.md#78cc970-自选输出与资源刷新)、[新版 25 组连续重绘](../06-testing/VALIDATION.md#连续六模型重绘与队列查询)与[测试标识升级卸载](../05-development/INSTALLATION.md#开发机候选包-78cc970)。相关回归最后一次 962 项通过、7 项失败，7 项按原条件单独复跑全部通过。仍有时间敏感用例，详见 [TASK-002 失败现场与下一步](ACTIVE_TASKS/TASK-002-migration.md#78cc970-验收)。独立净机、不同 DPI、物理断线、GPU/MPI 和发布签名待验，保留 PySide 对照与回滚。

2026-12-29 分组队列查询已与长时间写盘分离。成功和失败两条阻塞测试通过，见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md#分组队列轮询与写入)。[目录版并行对照](../06-testing/VALIDATION.md#同时运行期间的状态查询)中状态查询第 95 百分位由 268.04 毫秒降至 24.45 毫秒。

2026-12-29 [日常草稿保存](../03-features/UI_INTERACTION.md#草稿写入顺序)通过三轮 64 份连续快照及单独保存、错误传播和重试检查。前次高负载回归在 `GPTWork/soak-1229/full-recheck`，范围和超时记录见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md#连续分组与采样线程回收)。

2026-12-29 [f91c33f 目录版](../05-development/RELEASE.md#开发机候选包-f91c33f)已通过[三屏重开与最大化恢复](../06-testing/VALIDATION.md#三屏重开与工作区边界)、[自选输出](../06-testing/VALIDATION.md#三屏版本的自选输出)和[测试标识升级卸载](../05-development/INSTALLATION.md#开发机候选包-f91c33f)。三屏均为 96 DPI。[TASK-002](ACTIVE_TASKS/TASK-002-migration.md#连续分组与采样线程回收)已核对六模型持续重绘和后续的[采样句柄回收](../06-testing/VALIDATION.md#采样线程和历史记录)。独立净机、混合 DPI、物理断线、GPU/MPI 和签名待验。

2026-12-29 [819e884 免安装包](../05-development/RELEASE.md#开发机候选包-819e884)完成[原生窗口和六份工程 ODB 复测](../06-testing/VALIDATION.md#原求解未完成时的原生窗口验收)。同批快速读取可复用解释器，六模型四轮对照平均耗时减少 31.1%。原求解中止、现有数据提取成功分别提示。866 项相关回归与八页自检通过。独立净机、混合 DPI、物理断线、数小时并发、GPU/MPI 和签名待验。[TASK-002](ACTIVE_TASKS/TASK-002-migration.md#同批快速读取和原求解状态)

2026-12-29 [6b1039f 免安装版](../05-development/RELEASE.md#开发机候选包-6b1039f)完成[自选输出的原生窗口复测](../06-testing/VALIDATION.md#自选输出的原生窗口复测)。选择无关输出时可保留空纵筋集合，切换到纵筋场会立即核对。849 项相关回归、随包八页自检与双模型强制出图通过。[TASK-002](ACTIVE_TASKS/TASK-002-migration.md#自选输出与空纵筋集合)记录前一版复现和修复证据。独立净机、混合 DPI、物理断线、GPU/MPI、长时间工程并发和签名仍待验。

2026-12-29 [TASK-002 工程损伤判断](ACTIVE_TASKS/TASK-002-migration.md#工程损伤判断与单次读取)已有默认阈值下的真实正例和未达标对照。[三模型预扫描与逐帧核对](../06-testing/VALIDATION.md#工程模型的自动选帧与对照)通过，双模型已完成[免安装版重绘对照](../06-testing/VALIDATION.md#免安装版双模型重绘对照)。

2026-12-29 [2873fbd 免安装版](../05-development/RELEASE.md#开发机候选包-2873fbd)通过开发机随包自检与真实窗口复测。[后处理日志阅读](ACTIVE_TASKS/TASK-004-ui-interaction.md#后处理日志阅读)支持复制与回看。原版[连续十六组](../06-testing/VALIDATION.md#连续十六组任务的发布与资源占用)和新版[前六组对照](../06-testing/VALIDATION.md#控制面线程池和私有提交量)均通过取消、接续与发布核验。前六组后台私有提交量采样峰值由 833.8 降至 95.0 MiB，常驻工作集峰值变化很小。独立净机、混合 DPI、物理断线、长时间工程并发和正式签名仍待验。

2026-12-29 TASK-002 [渲染与 GIF 编码并行](ACTIVE_TASKS/TASK-002-migration.md#渲染与-gif-编码并行)通过[开发机验收](../06-testing/VALIDATION.md#动画提前编码与取消重试)。[01dc295 免安装版](../05-development/RELEASE.md#开发机候选包-01dc295)在一份 1500 × 1000 样本上强制重绘三轮的中位用时为 18.267 秒，对照版为 23.736 秒。数值表已缓存。独立净机、物理断线、混合 DPI、工程长时间运行与签名仍待验。

2026-12-29 TASK-002 [预扫描场目录与首次工程表](ACTIVE_TASKS/TASK-002-migration.md#预扫描场目录与首次工程表)在 [1870b46 免安装版](../05-development/RELEASE.md#开发机候选包-1870b46)通过开发机实测。[双模型四轮对照](../06-testing/VALIDATION.md#预扫描场目录与工程表首次提取)预扫描均值下降 14.7%，整批下降 8.2%，沿用公共数值。另验无缓存工程表、跨步缺场、八页自检和原生强制重绘。独立净机、物理断线、混合 DPI、GPU/MPI、长期运行与签名仍待验。

2026-12-29 TASK-002 [在当前视口校验绘图变量](ACTIVE_TASKS/TASK-002-migration.md#在当前视口校验绘图变量)已通过开发机验收。[双模型强制重扫](../06-testing/VALIDATION.md#当前视口核对与原始帧核对的性能比较)平均总时长由 30.066 秒降至 26.644 秒，采用已有公共数值表。[c6f4068 免安装版](../05-development/RELEASE.md#开发机候选包-c6f4068)通过八页自检、原生重新绘图和前后台退出。独立净机、物理断线、混合 DPI、工程长时间运行及正式签名仍待验。

2026-12-29 [52effda 免安装版](../05-development/RELEASE.md#开发机候选包-52effda)已通过八页自检、原生混合输出和 TASK-004 [窄窗口横向滚动复测](ACTIVE_TASKS/TASK-004-ui-interaction.md#资源列表滚到最右后的刷新)。TASK-002 [减少出图变量时复用原批次](ACTIVE_TASKS/TASK-002-migration.md#减少出图变量时复用原批次)已通过 703 项回归及开发机八批双模型核对。两模型缩减到各两张静图和两段动画时，后台处理由 23.525 秒降到 0.815 秒。已有原图是本项提速的前提。已知损伤场选帧通过，工程损伤正例、远端物理断线、混合 DPI、独立净机和签名仍待验。

2026-12-29 TASK-002 [静图变量的选帧预扫描](ACTIVE_TASKS/TASK-002-migration.md#静图变量的选帧预扫描)在 [0be8722 免安装版](../05-development/RELEASE.md#开发机候选包-0be8722)完成开发机验收。通过 686 项回归、WinUI 契约和随包自检。[双模型静图对照](../06-testing/VALIDATION.md#静图选帧及完整动画的双模型对照)中，指定输出组合的平均用时由 38.903 秒降到 29.950 秒。另验自动选帧、完整动画和加选变量。独立净机、实际网络中断、混合 DPI 及正式签名仍待验证。

2026-12-29 [绘图参数与运行前校验](ACTIVE_TASKS/TASK-002-migration.md#绘图参数与运行前校验)通过 677 项后处理及控制面测试、WinUI 契约和 76 项文档与发布检查。[双模型四轮对照](../06-testing/VALIDATION.md#绘图参数与强制重绘的四轮对照)在指定变量下平均强制运行用时从 67.649 秒降到 38.366 秒。ba7b467 的[免安装包](../05-development/RELEASE.md#开发机候选包-ba7b467)和[隔离升级](../05-development/INSTALLATION.md#开发机候选包-ba7b467)均通过开发机验收。独立净机、混合 DPI、物理断线和签名仍待验证。

2026-12-29 [快速读取帧数与跨步时间](ACTIVE_TASKS/TASK-002-migration.md#快速读取帧数与跨步时间)通过 683 项去重功能测试、WinUI 契约检查和 76 项文档及发布检查。[59fbd47 免安装包](../05-development/RELEASE.md#开发机候选包-59fbd47)在开发机通过双模型实测、八页原生导航和随包自检。[四轮计时及核对](../06-testing/VALIDATION.md#按步读取帧数的双模型对照)覆盖新建与复用表格、强制重绘、兼容、取消重试。混合 DPI、物理断线、独立净机和正式签名仍待验证。

2026-12-29 [加载点与接触历程快速读取](ACTIVE_TASKS/TASK-002-migration.md#加载点与接触历程快速读取)通过 350 项专项回归、C# 后处理检查、76 项文档及发布检查。[两版实测](../06-testing/VALIDATION.md#加载点和接触历程的首次结构读取)覆盖首次扫描、补全目录、独立源值核对、两个 WinUI 窗口及随包自检。免安装候选包 e5943e1 仅在开发机验收。独立净机、混合 DPI、物理断线与正式签名仍待验。

2026-12-29 [只换数据时复用原图](ACTIVE_TASKS/TASK-002-migration.md#只换数据时复用原图)已完成 265 项相关回归、C# 后处理检查、[两版八批双模型对照](../06-testing/VALIDATION.md#保留图像更换数据的双模型对照)及 b3cff7f 原生界面两次发布。重绘、重启复用、六列表头与本机行刷新、随包八页自检通过。独立净机、混合缩放与真实断线恢复待验。

2026-12-29 [F021 分块读取成品验收](ACTIVE_TASKS/TASK-002-migration.md#分块读取成品验收)已在 bdbed97 免安装版完成。通过 87 项功能回归、76 项文档和发布相关检查、原生窗口错误恢复、随包八页导航和[两版计时](../06-testing/VALIDATION.md#excel-分块读取实测)。首次末页提速只针对 Excel 预览。上次全量回归和安装升级见下文。

2026-12-29 [F021 长表优化成品实测](ACTIVE_TASKS/TASK-002-migration.md#长表优化成品实测)记录重复翻页、源变化、工程表列组、安装升级和全套回归。共 1,799 项测试及 13 个子检查通过。查看[两版接口耗时](../06-testing/VALIDATION.md#长表翻页计时)及[独立环境待验项](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

2026-12-29 [019da4c 发布工具验收](ACTIVE_TASKS/TASK-002-migration.md#随包自检的实窗和安装验收)已在开发机完成。免安装版和从 e6cc542 升级的测试安装版分别通过 1,704 份清单文件、七项依赖、八页和退出检查。测试标识安装生命周期九项通过。独立无开发环境的设备、正式标识及签名验收仍待完成。

2026-12-29 [翻页版本全量验证与续接](ACTIVE_TASKS/TASK-002-migration.md#翻页版本全量验证与续接)已通过 1,775 项及 13 个子检查，另验旧版原生启动 1 项，失败、错误、跳过均为零。

2026-12-29 [e6cc542 表格翻页成品验收](ACTIVE_TASKS/TASK-002-migration.md#表格翻页成品验收)已在开发机核对[自包含包](../05-development/RELEASE.md)、[隔离安装升级](../05-development/INSTALLATION.md)、窄窗口和 48 次往返。CSV 和 Excel 可以[直达末页](../repowiki/user-guide.md#怎么直接看最后一级荷载)，保留当前列组，文件变化后会要求重读。独立净机及长期运行等项目仍见[迁移验收](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

2026-12-29 [76b8c80 原生混合输出和纯数据切换](ACTIVE_TASKS/TASK-002-migration.md#同一模型切换输出)已通过。两个批次的 101 行加载点数据相同，纯数据没有生成图像。八页导航和资源行刷新也通过。[全套回归](ACTIVE_TASKS/TASK-002-migration.md#归档与输出选择的整套回归)通过 1,768 项及 13 个子检查，另验旧版启动 1 项。参见[使用示例](../repowiki/postprocessor.md#从混合输出切换到只取荷载和位移)。

2026-12-29 [76b8c80 成品归档验收](ACTIVE_TASKS/TASK-002-migration.md#成品归档验收)通过 2 GiB 合成文件恢复、取消与旧请求拦截、双客户端中断重开、遗漏通知和[隔离安装升级](../05-development/INSTALLATION.md)。220 项归档相关检查、102 项自选输出及计算资源检查通过。最新[免安装候选包](../05-development/RELEASE.md)已在开发机核验。正式切换仍见[未完成条件](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

2026-12-29 [a79910d 成品与持续回放](ACTIVE_TASKS/TASK-004-ui-interaction.md#日志持续回放与成品验收)完成 43,700 条模拟记录、原生窗口、六列资源表、精简路径启动、隔离安装升级与整套回归。1,744 项及 13 个子检查通过，旧版 Windows 启动另验 1 项。见[免安装包](../05-development/RELEASE.md)、[安装包](../05-development/INSTALLATION.md)及[未完成条件](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

2026-12-29 [提交中断后的队列恢复](ACTIVE_TASKS/TASK-002-migration.md#提交中断后的队列恢复)在 a365d56 通过五种状态的原生实窗验收。回执丢失时接回原队列，只有确认未受理时允许备份并解除。独立 Windows 环境与其他[发布条件](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)仍待核对。

2026-12-29 [dc7aec0 开发机候选](ACTIVE_TASKS/TASK-002-migration.md#多变量图像整理候选包)已完成原生八页导航、双变量动画及[安装升级](../05-development/INSTALLATION.md)验收。两份 GIF 各 101 个不同画面，实窗显示整段动画用时和逐项累计用时。独立净机与[正式切换条件](../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)仍待核验。

2026-12-29 [多变量图像整理](ACTIVE_TASKS/TASK-002-migration.md#多变量图像整理与取消)完成两份 ODB 工程副本的全量与 1500 × 1000 自选对照。保留原色标、帧序、时长和画面。GIF 编码或校验时可通过控制器停止。详见[耗时口径](../repowiki/postprocessor.md#怎样看首次绘图的耗时)。

2026-12-29 [52ce77a 候选包](ACTIVE_TASKS/TASK-002-migration.md#预扫描候选包与整体验收)已在开发机通过八页导航、本机资源刷新、按变量选择、双模型同组输出、手动及自动色标和[安装升级](../05-development/INSTALLATION.md)。双模型强制重扫 92.005 秒，同配置完整命中 0.911 秒，后者没有启动 Abaqus。两次结果均与基准图像一致。1,726 项回归、13 个子检查和独立 Qt 启动测试通过。独立净机和[正式切换条件](../06-testing/COMPLETION_AUDIT.md#原生主流程和输出选择)尚未全部核验。

2026-12-29 [多变量预扫描](ACTIVE_TASKS/TASK-002-migration.md#多变量预扫描与失败重试)通过 Abaqus 2025 双模型源码验收。两模型所有场的 1,480 个范围及损伤判定与原流程一致。新增进度日志、分析步错误提示和覆盖旧结果前的检查。[预扫描操作说明](../repowiki/postprocessor.md#预扫描进行到哪里了)。

2026-12-29 [截面报告候选包](ACTIVE_TASKS/TASK-002-migration.md#截面报告候选包与原生窗口)完成开发机核验。两份模型各选前三帧，命中结构缓存后完整数值子任务 41.786 秒。WinUI [同批选择数据、静图和动画](ACTIVE_TASKS/TASK-002-migration.md#自选数据静图与动画同批输出)实测 24.427 秒，沿用已校验的数值，输出两张位移 PNG 和 101 帧混凝土应力 GIF。见[使用手册](../repowiki/postprocessor.md#按变量选择数据静图和动画)和[切换条件](../06-testing/COMPLETION_AUDIT.md#原生主流程和输出选择)。

2026-12-29 [首次截面计算](ACTIVE_TASKS/TASK-002-migration.md#首次截面计算与原生报告对照)已用 Abaqus 2025 真实副本取得 10 帧共 62 份 CSV 的逐字节对照结果。额外验证了抽查失败时整帧重算。697 项相关回归通过。下一步验收包内后台和 WinUI，保留[未验条件](../06-testing/COMPLETION_AUDIT.md#原生主流程和输出选择)。

2026-12-29 [工程表候选包与原生窗口](ACTIVE_TASKS/TASK-002-migration.md#工程表候选包与原生窗口)已在开发机验证。自选纵筋、荷载分担与 U3、RF3 共 21.406 秒。纵筋与荷载分担同完整数据逐字节一致。双模型已有完整结果时生成轴力和弯矩等自选表只需 1.753 秒，另有 RF1 补读等耗时，总计 23.462 秒。下一项为首次截面计算性能。最终切换仍需[剩余环境与评审](../06-testing/COMPLETION_AUDIT.md#原生主流程和输出选择)。

2026-12-29 [工程表按需计算与完整结果复用](ACTIVE_TASKS/TASK-002-migration.md#工程表按需计算和完整结果复用)已通过双模型源码实测。只要纵筋分层内力和荷载分担可跳过截面力计算。匹配完整结果时，轴力、弯矩等自选表可直接生成。改动选帧后按新帧重算。下一步核对候选包和 WinUI 窗口，保留[阶段 7 未验条件](../06-testing/COMPLETION_AUDIT.md#原生主流程和输出选择)。

2026-12-28 [首次绘图候选包与全量回归](ACTIVE_TASKS/TASK-002-migration.md#首次绘图候选包与全量回归)在开发机通过。两份 ODB 的完整绘图循环由 240.971、281.738 秒降至 41.718、38.084 秒。1,520 个图像文件逐字节相同。WinUI 窗口完成八页导航、本机资源刷新与变量选择、GIF 改速。包内后台同时重绘两模型全套图像，沿用数值时 60.511 秒，重新预扫描和提取时 324.584 秒。下一步检查数值提取各环节耗时，保留[未验条件](../06-testing/COMPLETION_AUDIT.md#原生主流程和输出选择)。

2026-12-28 [图像复用候选包与 WinUI 调速](ACTIVE_TASKS/TASK-002-migration.md#图像复用候选包与-winui-调速)已在开发机验证。原生窗口对 101 帧动画由 25 调至 37 帧/秒，子任务 0.573 秒，像素、顺序及原始文件不变。双模型时长过短时在预扫描阶段拒绝。645 项相关回归通过。[性能证据与范围](../06-testing/COMPLETION_AUDIT.md#原生主流程和输出选择)

2026-12-28 [图像复用与改速](ACTIVE_TASKS/TASK-002-migration.md#图像复用与改速实测)完成双模型源码版对照。复用时无需启动 CAE，改为 37 帧/秒或统一 2.37 秒的 GIF 均与相应强制重绘文件一致。更改宽度会触发重绘。首次绘图仍有较高的视口处理耗时。[使用说明](../repowiki/postprocessor.md#只改-gif-播放速度)

2026-12-28 [预扫描复用候选包与原生实测](ACTIVE_TASKS/TASK-002-migration.md#预扫描复用候选包与原生实测)已通过八页启动与重开、双模型自选输出和成品窗口两轮真实提取。窗口加选 U2、CFN3 时沿用 U3、RF3。双模型混合输出的提取与渲染仍用时 39.218 秒，图像处理是下一项性能检查重点。[整体验收与剩余条件](../06-testing/COMPLETION_AUDIT.md#原生主流程和输出选择)

2026-12-28 [自选变量预扫描复用](ACTIVE_TASKS/TASK-002-migration.md#自选变量预扫描复用)通过 597 项回归及双模型对照。改选输出可补读缺少的变量。相同组合在已有缓存与强制重扫下的预扫描分别为 0.052 秒和 34.857 秒，静图仍重新渲染。详见[操作说明](../repowiki/postprocessor.md#加选一个变量要重读整个模型吗)。

2026-12-28 [结构提速候选包](ACTIVE_TASKS/TASK-002-migration.md#结构提速候选包)已验证两份模型不命中缓存时的混合输出。结构读取 28.61 秒，后台总计 94.03 秒。两份工作簿仅来源路径有差异，所选 CSV、静图、GIF 及分组色标均核对一致。该版本为开发机候选包。

2026-12-28 [结构读取与单次重扫](ACTIVE_TASKS/TASK-002-migration.md#结构读取提速与单次重扫)完成开发机双模型交替对照。并行强制读取结构均值由 85.46 秒降至 27.95 秒，六次报告的模型信息全部相符。原生窗口复核一次性强制检查、重扫、普通读取和接回原请求。全功能迁移验收仍在进行。

2026-12-28 [自选输出候选包](ACTIVE_TASKS/TASK-002-migration.md#自选输出候选包验收)已通过开发机冷启动、重启和八页导航检查。包内后台使用两份真实测试副本重扫后，按变量输出的数值资产、图像和色标均与源码版一致。

2026-12-28 [本轮回归](ACTIVE_TASKS/TASK-002-migration.md#自选输出回归与准确续接点)按最新结果核对全部 1,605 个用例。两份测试副本的默认输出共 1,520 个图像文件与基准摘要相同，自选 CFN3 历程 1,341 条均同源核对通过。自选数据的耗时受缓存和模型大小影响。

2026-12-28 [F030 自选输出](ACTIVE_TASKS/TASK-002-migration.md#按变量自选输出f030)已接入原生工作台、分组队列和 Abaqus worker。双模型数据、静图和动画已完成本机对照，原生弹窗通过隔离检查。[用户操作](../repowiki/postprocessor.md#按变量选择数据静图和动画) · [迁移剩余条件](../winui-migration.md#阶段-7整体验收与切换评审p0)。保留 PySide 回滚入口。净机、物理断网和系统关机等验收尚未完成。

2026-12-23 第三阶段本机回归已完成。1,586 项 pytest 用例按最新结果去重均有通过记录。WinUI 原生交互、冻结后台动态调节、双模型冷读和暖读通过。[实测](ACTIVE_TASKS/TASK-002-migration.md#第三阶段实测)复核数值与图像一致，未证实整体提取时间较上一版缩短。输出选择的后续进展见上方新记录。未发布，独立净机尚未验证。

2026-12-23 [第二阶段真实环境复核](ACTIVE_TASKS/TASK-002-migration.md#第二阶段真实环境验收)已覆盖真实服务器只读连接、本机 SSH 故障恢复、Abaqus 2025 取消与缓存及原生分组冷启动。[第三阶段](ACTIVE_TASKS/TASK-002-migration.md#第三阶段性能与并发)已实现作业队列增量、结果索引分页与运行中调整并发。计算资源新增六列表头，采样就地更新。后续已增加[按变量选择](../03-features/POSTPROCESSING.md#按变量输出f030)。

2026-12-22 [第二阶段长任务与恢复](ACTIVE_TASKS/TASK-002-migration.md#第二阶段长任务与恢复)三项开发和本机回归完成。结构读取逐模型更新，可按选择续读。异常远端回执按提交阶段判断，未确认启动不重提。子日志失联不再阻断父队列查询。本机 Abaqus 2025 已通过首项完成、第二项取消、后台重启后命中一份缓存并补完另一项。全量与补测按编号去重后，1,543 项均有通过记录。WinUI x64 构建和原生进度、选择与重试检查通过。远端使用本机夹具。

2026-12-22 [第一阶段四项修复](ACTIVE_TASKS/TASK-002-migration.md#第一阶段可靠性修复)及[本机真实验收](ACTIVE_TASKS/TASK-002-migration.md#第一阶段真实环境验收)通过。源码及冻结后台用两份 G 盘基准副本执行 Abaqus 2025 后处理，数值、图像、取消、缓存及恢复核对通过，原生队列和候选包八页导航通过。此候选包仅供 P0 验收，不包含 P1。独立净机安装仍待另验。

2026-12-22 初始审查以 `1f75df9` 和当时工作树为基线。原始故障与改进顺序见[开发路线](../02-architecture/SYSTEM_ARCHITECTURE.md#代码审查与开发路线)和[复现记录](ACTIVE_TASKS/TASK-002-migration.md#代码审查复现记录)。

2026-12-05 17:43，GJA-13 的 U100D、U40D_V20D 已各自按原 D1000 根键层数与层间距组的色标完成补提。两组现在各交付 5 个成员。本次新增 22 张末帧图、22 个 GIF，两份工况表已拼接原算 U40D；模型历程工作簿覆盖四份 ODB 的 31 个非能量变量。U40D_V20D 有两个场量的末帧极值超出原组显示范围。[交付位置、色标与复核记录](ACTIVE_TASKS/TASK-001-postprocessing.md#d1000-工程提取与截面积复核)

2026-12-05 13:57 只读复核 GJA 工程批次。正式目录有 484 张末帧 PNG、484 个 GIF，均在发布清单中。D1000 的 16 个组有 8 个成员齐全、2 个部分交付、6 个尚无成员图。三份工况表齐全，单模型非能量历程已交付 24/30 份。原队列在 12:21 记录取消，等待组已清除，发布监视锁空闲。当前状态与后续恢复边界见[D1000 工程提取与截面积复核](ACTIVE_TASKS/TASK-001-postprocessing.md#d1000-工程提取与截面积复核)。

2026-12-05 三份跨模型工况表已在 `G:\Job\GJA_ODB\ODB` 根目录核对摘要。单模型历程等归入该模型的 `Results`。原先分散在模型目录的 452 张 PNG 和 452 个 GIF 已按 10 个组、42 个组成员迁至 `G:\Job\GJA_ODB\ODB\Results\<对比组名>\<ODB名>`，逐文件核对 SHA-256 通过。[D1000 工程提取与归档续接点](ACTIVE_TASKS/TASK-001-postprocessing.md#d1000-工程提取与截面积复核)

2026-12-05 本批 D 盘 ODB 暂存上限已调至 100 GiB，应用已确认 29 个等待组的并发上限为 12。当前执行组沿用启动时的 8。各组顺序执行，每组按实际成员数分配进程。[批次运行记录](ACTIVE_TASKS/TASK-001-postprocessing.md#d1000-工程提取与截面积复核)

2026-12-04 后续提交了 31 组的正式工程队列，D1000 的 16 组优先。实际加载曲线、非能量历程、纵筋面积校正和原生云图分别核验，进度与准确续接路径见 [D1000 工程提取与截面积复核](ACTIVE_TASKS/TASK-001-postprocessing.md#d1000-工程提取与截面积复核)。

2026-12-04 查明 GJA 组运行约 65 分钟后由用户取消，停止时尚在八模型的组色标预扫描，正式发布结果为零。工具栏筛选、模型右键分组和时间戳调整及其验收范围见[现场预扫描与模型操作](ACTIVE_TASKS/TASK-001-postprocessing.md#现场预扫描与模型操作)。 独立 WinUI 候选位于 `GPTWork/release-win-x64-f12069e2a4f1/AbaqusTools/AbaqusTools.WinUI.exe`，包内后台启动和关闭已经通过。

本机使用 Abaqus 2025 时可从「ODB 后处理」运行结果提取。2026 年 12 月 3 日，当前成品在 GJA 与 GJB 同组发布 20 个 GIF，两个模型的位移云图和动画均采用所设的 0 至 110 范围。[工程回执与验证范围](ACTIVE_TASKS/TASK-001-postprocessing.md#60b4882-成品的工程提取与组色标)

Windows x64 免安装成品为 `60b4882`。该版已用 G 盘隔离配置打开八个页面，并用三个已有的实体 ODB 完成两次连续合并，最终结果的三个分析步、15 帧及历史输出已只读核对。合并回执为 `GPTWork/merge-package-check-20261202/433b9c9ca8/verified.json`。后台按需加载绘图和工作簿组件，本机作业在收尾时合并保存最后一次内存采样。[当前可执行文件](../05-development/RELEASE.md) · [启动、写盘与恢复记录](ACTIVE_TASKS/TASK-002-migration.md#后台启动和任务收尾的存盘开销)

上一版 `11f5550` 随包手册已核对正式队列的重新排队、更换根目录、保存和启动顺序。两代界面均已验证 SSD 暂存的同名 INP、前置 ODB 和现有硬链接得到保护，内容相同可复用。数字框的两端使用浅底减加键，中间支持直接输入。[文件冲突与重试](ACTIVE_TASKS/TASK-002-migration.md#ssd-同名输入及前置文件) · [数字框实图](../repowiki/images/queue-parallel-limit.png) · [安装程序与适用环境](../05-development/INSTALLATION.md)

最新整套回归通过 1390 项及 13 个子检查，另有 15 项等待超时。这 15 项以原断言和原时限复测全部通过。慢速环境下整套连续通过、同时冷启动及独立 Windows 环境仍有待验项。[完整及复测记录](ACTIVE_TASKS/TASK-002-migration.md#ssd-保护版本的完整回归)

迁移阶段 4 的三项已完成开发和对应的实窗检查。两代窗口的三组作业命令、计算位置和入队字段一致。概览能识别暂停或恢复命令失败，24 层失败依赖在同一次队列更新内传递。阶段 5 已补齐作业概览的恢复归档、取消、再次恢复和冷启动实测。[提交与队列](ACTIVE_TASKS/TASK-002-migration.md#本机草稿命令与失败依赖) · [作业概览](ACTIVE_TASKS/TASK-004-ui-interaction.md#本机队列与作业概览的调度控制和恢复) · [归档](ACTIVE_TASKS/TASK-002-migration.md#在作业概览恢复中断的归档)

后处理工作区已可区分名称中的中英文分号与多组归属。同一份 GJA 模型经两次原生提交，实际静态图和动画分别使用两组设置的 0–110 和 0–37。另一个模型只进入中文分号组。[运行与输出记录](ACTIVE_TASKS/TASK-001-postprocessing.md#完整组名的恢复和提取)

Windows x64 的免安装和安装入口均随发布记录更新。此前成品 `bba95d9` 已从 `741dc4e` 隔离升级并卸载，彼时完整回归通过 1359 项和 9 个子检查。[免安装程序](../05-development/RELEASE.md) · [安装程序](../05-development/INSTALLATION.md)

后处理页首次发现的模型各用自己的色标。显式分组后，新工作区按建组顺序运行，独立模型按文件名运行。两个工程的实际窗口、重开和既有 WinUI 工作区已经核对。同一命名组的 11 张静态图、1,111 张源帧及 11 个 GIF 在采用相同的减色选项后逐字节相同。[分组与历史顺序](ACTIVE_TASKS/TASK-001-postprocessing.md#新发现的模型及历史工作区顺序) · [云图颜色](ACTIVE_TASKS/TASK-001-postprocessing.md#云图颜色与导出调色板)

从 PySide 首次打开同一工程会载入原组序、成员、手动色标和模型设置。已在 WinUI 实窗核对空组、双重归属、重开、取消导入、原配置备份，以及 GJA、GJB 实际出图的共同范围 0–110。[两代窗口及工程输出](ACTIVE_TASKS/TASK-001-postprocessing.md#从-pyside-恢复旧工程)

成品 `f4b46a1` 已从 WinUI 提交 GJA、GJB 同一对比组，实测自动与手动色标、20 个等时长 GIF，以及两份同名 CSV 的 1729 个原生预览单元格。迁移阶段 3 的两项现已完成。本版另在 2,400 个模型上实测分组、反选、重新发现和关闭后的保存。下一项为阶段 4 的新建作业草稿、两代前端生成的命令及队列压力验证。[工程数据与回执](ACTIVE_TASKS/TASK-001-postprocessing.md#正式窗口双模型分组提取) · [迁移清单](../winui-migration.md)

此前 Windows 成品 `f4b46a1` 已修正 GIF 时长的 0.1 秒步进。实窗读回 3.7 秒，41 帧和 101 帧的两份工程云图在统一时长模式均播放 3.70 秒。[操作与输出](ACTIVE_TASKS/TASK-001-postprocessing.md#gif-时长输入与工程动画) · [八页导航与回归](ACTIVE_TASKS/TASK-002-migration.md#f4b46a1-成品与八页导航) · [安装程序](../05-development/INSTALLATION.md)

12 月 1 日的成品 `d182781` 在正式窗口实测了兼容性检查超时后查询、后台退出后重开及随包 worker 的强制重查。完整回归通过 1348 项及 9 个子检查。八页导航、正式队列浅底减加按钮和开发机八项安装生命周期均已复验。版本过新的真实 ODB 和无开发工具的独立 Windows 仍待实测。[检查恢复](ACTIVE_TASKS/TASK-001-postprocessing.md#兼容性检查超时和中断恢复) · [成品与回归](ACTIVE_TASKS/TASK-002-migration.md#d182781-成品八页导航及回归) · [安装程序](../05-development/INSTALLATION.md)

前版 `273d867` 已实测 96002 条结果索引期间重开窗口。进度条与取消按钮恢复，完成计数、发布元数据、SQLite 行数一致，逐条路径、大小和修改时间吻合。已复验正式队列浅底按钮和八项安装生命周期。[结果页记录](ACTIVE_TASKS/TASK-001-postprocessing.md#单目录索引在关闭前台后继续运行) · [按钮实图](../repowiki/images/queue-parallel-limit.png) · [安装程序](../05-development/INSTALLATION.md) · [兼容性检查的五种实际状态](ACTIVE_TASKS/TASK-001-postprocessing.md#真实-abaqus-2025-兼容性状态)

前版 `73d4711` 已在正式窗口核对整队终止，外部作业仍运行，重开后台后重复确认得到原回执。侧栏展开和收起时，最小窗口下的浅底加减按钮均与参考实图一致。开发机从前版升级及卸载等八项安装检查通过，另核对 67 份随包文档中的 1025 个链接。[本机队列](ACTIVE_TASKS/TASK-002-migration.md#从作业菜单或正式队列终止整队) · [安装器](../05-development/INSTALLATION.md)

`175e683` 的安装版已在开发机隔离标识下完成从 `cf58e9e` 升级的八项安装、运行中保护和卸载检查，核对安装后的 67 份文档及 989 个链接。整套回归通过 1318 项与 9 个子检查，另行检查的 PySide 原生窗口已通过。首次升级的进程位置检查曾中止，重新验收后通过。[安装程序及记录](../05-development/INSTALLATION.md) · [回归](ACTIVE_TASKS/TASK-002-migration.md#175e683-成品与回归)

前版 Windows x64 免安装程序来自 `175e683`，已核对 1700 个负载文件。正式队列页的浅底减加键与已选样式逐像素一致。作业概览的三个正式窗口通过 21 项检查，涵盖展开时轮询、同名选择、后台增删与日志选区。后处理已复查两份文件的大小与修改时间。[程序](../05-development/RELEASE.md) · [按钮实图](../repowiki/images/queue-parallel-limit.png) · [作业概览](ACTIVE_TASKS/TASK-004-ui-interaction.md#作业概览的下拉列表与轮询) · [文件详情](ACTIVE_TASKS/TASK-001-postprocessing.md#发现列表中单个-odb-的修改时间)

前版 Windows x64 成品来自干净提交 `cf58e9e`。1700 个负载文件通过核对，在开发机的隔离安装标识下从 `2c06b77` 升级、卸载等八项检查通过。实际安装目录中的程序已读回旧版作业参数，随包后台验证了服务器设置的旧版往返，正式窗口验证了顶栏访问键和模型索引重建。另核对安装后的 67 份文档、967 个本地链接。[免安装程序](../05-development/RELEASE.md) · [安装程序](../05-development/INSTALLATION.md) · [本机设置](ACTIVE_TASKS/TASK-002-migration.md#pyside-保存的本机设置与-winui-草稿) · [服务器](../03-features/REMOTE_TRANSFERS.md#旧版保存的服务器配置f008) · [四组菜单](ACTIVE_TASKS/TASK-004-ui-interaction.md#四组菜单的键盘访问) · [结果页](ACTIVE_TASKS/TASK-001-postprocessing.md#从模型直接浏览并重建索引)

上一版 `2c06b77` 安装后的 67 份文档及 924 个本地链接已检查。无开发工具的独立 Windows 仍待实测。其时发现的队列差异和新增操作见[迁移合同](../winui-migration.md)。

通过源码与成品重放已核对 GJB-16 合并在目标替换前和替换后中断的两种状态。公开成功回执只在目标就位后出现；重开可以核对输出和两份备份，再报告实际发布状态。结果浏览在刷新过程中可以继续查看其他已列文件，取消或失败后保留当前预览。单文件索引在本轮 G 盘负载下四组交错测量的中位耗时从 9.08 秒降到 1.22 秒。[合并中断](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--合并回执已经出现时后台退出) · [索引操作与计时](ACTIVE_TASKS/TASK-001-postprocessing.md#刷新索引时保留文件列表与预览f021)

已核对迁移前 PySide 与 WinUI 的结果索引双向读写。两个写入者竞争时原任务可正常结束，写入者意外退出后上一份完整索引继续可读。组内顺序和结果图已核对系统会话结束消息后的草稿恢复，结果图中最后输入的节点名、ODB 和 INP 已在成品 `2c06b77` 重开后读回。[索引跨版本实测](ACTIVE_TASKS/TASK-001-postprocessing.md#迁移前结果索引的互读与写入恢复) · [草稿与正式保存](ACTIVE_TASKS/TASK-001-postprocessing.md#组内顺序与结果图的会话结束恢复)

正式版 `2c06b77` 队列窗口已核对左减、数值居中、右加及两端浅底按钮。96 DPI 下，工具栏截图与上一版逐像素一致。同一提交的 1300 项及 9 个子检查一次通过，PySide 原生窗口也已单独启动验证。[当前版队列截图与测量](ACTIVE_TASKS/TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮) · [完整回归](ACTIVE_TASKS/TASK-002-migration.md#2c06b77-成品回归) · [剩余验收](../06-testing/COMPLETION_AUDIT.md)

作业概览已在远端写入暂停约两秒的实窗中保留日志选区并继续更新本机数据。结果浏览可读取 GBK 和带标记的 UTF-16，GJB 工程状态表的原件和两种另存副本已在 WinUI 结果页对照。另在 `cbe221e` 的管理分组和图例范围窗口核对了会话结束后的原文恢复，输到一半的负号可恢复，数值有效且显式保存后才更新正式色标。[概览实测](ACTIVE_TASKS/TASK-004-ui-interaction.md#作业概览在远端记录写入期间更新本机日志f005f010) · [结果浏览与参数草稿](ACTIVE_TASKS/TASK-001-postprocessing.md)

前版 Windows x64 免安装成品从干净提交 `328ad47` 构建，1699 个文件、20 个 Abaqus 脚本和正式客户端的队列接口均已核验。成品实测覆盖 GJB-16 带历史合并、慢启动返回上次查看的子目录及中文结果预览。[程序与清单](../05-development/RELEASE.md) · [安装包](../05-development/INSTALLATION.md) · [队列工具栏](ACTIVE_TASKS/TASK-004-ui-interaction.md)

首次打开空配置时，五个操作历史的初始化中位耗时从 10.80 秒降到 1.40 秒。五组成对测试均保有五个所有权锁，首次启动只建立有业务记录的提醒库。这个计时只涵盖五个历史库。[原始范围与验证方法](../06-testing/VALIDATION.md#空历史与首次业务写入)

新建远端作业在回执丢失时可以查回原请求。在丢弃首次 HTTP 回执的实际 WinUI 窗口中，旧版两次点击产生两次受控启动。`cbe221e` 在改名、关闭并重开后仍查回唯一的原作业。尚未受理时，按原参数重试得到一个作业，放弃则为零作业。此次测试使用替代启动程序。[窗口和操作回执](ACTIVE_TASKS/TASK-002-migration.md#远端提交超时后的回执核对)

GJB-16 的 U40D 步中途续算时，合并保留原步前三帧，再接入续算的八帧。Abaqus 合并工具给 60 个接触通道加了来源中没有的零点。新版可用目标已有的内部节点集重建这些曲线。G 盘实际三阶段批次已发布；独立进程重开后，两个末端分别核对了 15252 和 12421 个历史采样及对应位置，四个工程源文件的摘要一致。[工程合并与保留历史](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--gjb-16-三级结果链保留接触历史)

结果浏览在后台启动较慢时也可保留上次的模型子目录和另一个尚未提交的路径草稿。新旧窗口在同一启动锁条件下完成对照，修复后的窗口自动回到 `data`，点击「返回索引视图」才清除保存的位置。[慢启动实窗](ACTIVE_TASKS/TASK-001-postprocessing.md#结果浏览慢启动期间保留直接浏览目录n08f021)

README 已按安装包、免安装目录和 GitHub 源码分别给出启动方法。使用一次全新克隆的源码重建依赖并实际打开 WinUI 窗口，核对了新配置下的空队列、本地资源和正常关闭。回执为 `GPTWork/source-start-20261128-134322/source-start.json`。另外一台无开发环境 Windows 机器的安装仍待验。[源码启动](../../README.md#第一次启动) · [八页使用手册](../repowiki/user-guide.md#按页面查找)

新建作业草稿在文件被占用时会取消普通关闭，解除占用后可继续保存。已在正式窗口验证系统会话结束消息的取消、确认、重复到达，以及重开后恢复作业名并接回原后台。使用独立桌面，Windows 会话持续运行。[实测与边界](ACTIVE_TASKS/TASK-002-migration.md#窗口关不掉或系统结束会话时的草稿)

正式版 `c876875` 的最终回归通过 1229 项及 9 个子检查，另 5 项超时。待磁盘负载回落后，以相同的等待时限在 G 盘逐项复测，5 项均通过。PySide 窗口启动另测通过。[原始回执与复现条件](ACTIVE_TASKS/TASK-002-migration.md#成品-c876875-回归中的磁盘等待)

已在两台独立回环 SSH 服务器间实测跨页刷新、断开和连接变化。传输进行中点击断开会立即提示并保留连接；切换服务器期间的旧命令也不会作用到新服务器。[原生交互验收](ACTIVE_TASKS/TASK-004-ui-interaction.md)

结果浏览可以直接切换 Excel 工作表。在 GJA-32 的 10 张表中核对了荷载分担表的第 77 列、轴力表的行数与预览上限，另用空表、损坏表和延迟返回验证了换表和切换文件。[使用手册](../repowiki/user-guide.md) · [验收记录](ACTIVE_TASKS/TASK-001-postprocessing.md)

后处理逐帧编码 GIF。在 1500 × 1000 的 GJA-1-R 时程上，101 帧的进程峰值工作集从 405.68 MB 降至 97.09 MB。GJB-15 的 41 帧从 230.21 MB 降至 101.92 MB。逐帧解码保留颜色、透明度和停留时间。Excel 汇总按模型的纵筋记录说明轴力和弯矩，新旧发布分别保存。[实测及来源](ACTIVE_TASKS/TASK-001-postprocessing.md#工程-gif-逐帧编码及工作簿配筋说明)

在正式成品的 ODB 合并窗口，三目标、五阶段的小型批次关闭前台后由后台继续，重开接回 1/5 并完成 5/5。另在已发布两份结果后中断自有后台，恢复时原样复用已发布的文件。运行中作业菜单也已与页面命令逐项对照。[合并恢复](ACTIVE_TASKS/TASK-002-migration.md#多分支合并的前台关闭与后台恢复) · [队列菜单](ACTIVE_TASKS/TASK-004-ui-interaction.md#运行中队列的菜单与页面命令)

实际 GJB-16 工程的三级重启动链已核对到两个分支。从 5 份既有 ODB 只读核对分析步和增量，并区分了 7 月与 8 月的同名基础作业。上游指向错误目录时，两个后续分支都显示原因并禁用生成。正常路径 15 项、错误路径 8 项原生检查通过，35 份工程文件大小与时间一致。[工程证据与限制](ACTIVE_TASKS/TASK-002-migration.md#三级-gjb-16-工程与上游依赖校验)

混合队列中，前置作业失败后，未启动的后续作业能及时清除等待原因，后台多次核对只记一次失败。七项队列的 Windows 进程实测包括三个资源名额和三级依赖，既有记录原样保存。真实求解器的长时并发仍待核验。[资源准入及历史恢复](ACTIVE_TASKS/TASK-002-migration.md#混合队列的资源准入与失败依赖)

从后处理页按 `Ctrl+8` 或选择「后处理 → 打开结果浏览」，现在与页面按钮打开同一工程。时间目录可查看内部索引的来源、条数和更新时间。索引分页按请求范围保留排序记录，16,000 条样例首页的 Python 分配峰值由 45.65 MB 降至 1.48 MB。正在浏览旧索引时，刷新允许短暂等待读者退出，期间可取消。原生结果页也已实际显示三帧不同颜色的 GIF。[菜单路由](ACTIVE_TASKS/TASK-004-ui-interaction.md) · [分页、并发与图像实测](ACTIVE_TASKS/TASK-001-postprocessing.md#已建索引的分页内存与只读诊断)

后处理页的像素与毫米设置按两个方向分别换算宽、高，读取已保存设置时直接恢复其单位和值。实体截面提取另用只读 C3D8 样例验证了两种三向斜切面，两帧的 72 个力与力矩分量均与解析值一致到 2.04 × 10⁻⁵ 以内。[斜截面与设置验收](ACTIVE_TASKS/TASK-001-postprocessing.md)

结果浏览切页后能接回原来的分页、选区和预览。已在 502 条记录的原生业务页实际操作 Windows 目录选择器，核对取消、确认和导出文件的内容。[结果页回执](ACTIVE_TASKS/TASK-001-postprocessing.md)

远端文件操作已增加选定服务器校验与本机下载的覆盖确认。旧版在取消新下载后会留下空文件。修复后的计算资源窗口与回环 SFTP 通过 20 项核验，涵盖取消、已有文件、完整下载和发布前才出现的同名文件。[远端文件任务记录](ACTIVE_TASKS/TASK-002-migration.md#选定服务器与下载目标)

结果浏览页已恢复按大小、修改时间、文件名等七个字段排序。631 条索引记录和 629 个直接浏览项目已在原生页面逐条核对跨页顺序和预览。12,000 文件的正反向翻页中，峰值 Python 分配约 1.4 MB，相同目录全量排序约 22 MB。[结果排序与性能](ACTIVE_TASKS/TASK-001-postprocessing.md)

计算资源页已恢复「在线」「未连接」筛选及添加、编辑服务器时的私钥文件选择。测试使用独立配置，原生交互的范围和限制见[计算资源记录](ACTIVE_TASKS/TASK-002-migration.md#资源筛选和私钥选择)。

作业概览已恢复本机 Standard 的 STA 增量表，GJB 两份既有工程日志在原生页面完成 10 项核对，包括 300 行数值、两种视图的选区、固定表头及窄视口横向对齐。[实测和范围](ACTIVE_TASKS/TASK-004-ui-interaction.md#2026-11-28--本机作业的-sta-增量与固定表头) · [操作步骤](../repowiki/user-guide.md#作业概览和日志)

随包 README 记录程序的源码提交，可在程序目录打开工作台和离线手册。`c876875` 安装目录内 67 份说明的 825 个相对文件链接均可达。从 `41c104c` 升级独立安装标识通过 8 项检查，升级、卸载前记录的用户数据均保留。独立无开发工具 Windows 上的安装仍待验收。[安装、升级与运行环境](../05-development/INSTALLATION.md)

新配置的空操作历史库在正式发布前使用内存回滚日志。三对已发布程序的后台认证就绪时间，中位数由 1.33 秒降至 1.18 秒，第三对新版慢 0.14 秒。同条件下另外三对源码后台的中位耗时从 1.33 秒降至 1.00 秒。已有库和发布后的业务记录继续使用磁盘回滚日志与 FULL 同步。[测量口径及中断检查](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--空操作历史库的首次启动)

11 月 28 日新增结果根目录和对比组的批量补索引，以及未确认数字输入的原文恢复。索引后台的 14 项定向检查和 8 项原生组/根操作、参数三进程的 19 项原生检查、数字框的 74 项原生检查已通过。现场证据还包括 92 节点真实工程图谱，以及旧版 ODB 在写入前、写入中、两次改名之间、新版就位但尚未写入成功回执时的四种中断。[后处理任务](ACTIVE_TASKS/TASK-001-postprocessing.md) · [工程图谱](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--真实-gjb-和-zc-工程的重启动图)

此前免安装版 `cbe221e` 曾在队列实窗核对左减、居中数值、右加及浅底圆角键。`c876875` 已核对 GJA-32 的工作簿选表和 GJB-15 的九个 GIF 及无纵筋截面汇总。[可执行文件与清单](../05-development/RELEASE.md) · [队列实窗](ACTIVE_TASKS/TASK-004-ui-interaction.md) · [八个页面的验收范围](../06-testing/COMPLETION_AUDIT.md)

本轮已复现队列状态写入期间自动刷新超时，现可在后台忙时保留上一次的显示。另修复了后台启动失败时的资源释放与首次创建操作历史中途失败后的重试。18 MiB 下载已在计算资源页完成切页、断线、返回、重连与手动重试。[实现与测量](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--队列自动刷新后台启动及传输切页)

前一版程序提交 `850f753` 包含重启动链、结果大目录分页以及 SSH 断线与换钥修复，包内后台通过 17 项实际回环 SSH 检查。[发布记录](../05-development/RELEASE.md) · [远端连接验收](ACTIVE_TASKS/TASK-002-migration.md)

程序提交 `de319eb` 已推送 GitHub，1181 项与 9 个子检查在同一次完整运行中通过。前一版 `c847e05` 分两次覆盖 1180 个用例，期间曾遇到 G 盘慢写及启动超时，单独复测已通过。[本版回归与计时](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--空操作历史库的首次启动) · [前版故障与复测](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--c847e05-安装与全量复核) · [安装程序](../05-development/INSTALLATION.md)

ODB 后处理已用官方 2021 示例通过原生升级。原始备份摘要一致，升级后与 Abaqus 独立升级结果逐帧逐场一致，原样例只读，测试副本和临时输出均位于 G 盘。[模型及数值对照](ACTIVE_TASKS/TASK-001-postprocessing.md)

11 月 28 日已修复安装向导逐文件弹出错误的问题。浮动通知版的重建安装器已通过测试标识的普通向导、升级、卸载与数据保留检查，详见[安装说明](../05-development/INSTALLATION.md)。结果浏览对 12,000 个普通文件直接翻页时，六个位置的临时分配峰值从约 23.02 MB 降至 1.34 MB。[测量条件](ACTIVE_TASKS/TASK-001-postprocessing.md)

11 月 28 日源码修复了重启动图谱放大后的滚动范围，以及编辑前置 ODB 被拒绝时输入丢失的问题。八节点链通过 10 项离屏 WinUI 与实际后台检查。结果浏览另用 256 MiB 的普通文件验证导出中取消和部分失败后的重试。[重启动链](ACTIVE_TASKS/TASK-002-migration.md) · [导出验收](ACTIVE_TASKS/TASK-001-postprocessing.md) · [其余交付条件](../06-testing/COMPLETION_AUDIT.md)

正式 C# 客户端连接 `850f753` 的包内后台，在 12,000 个文件中从首页翻到第 24 页再回首页，共核对 23,500 个返回行。[软件包与摘要](../05-development/RELEASE.md)

11 月 28 日，八个页面改用右下角操作通知。队列折叠区在固定的可见区域内滚动，窗体上沿和保存按钮已通过实窗测量。数字输入使用左右分置的浅底减加键及实心信息图标。[交互和验证](ACTIVE_TASKS/TASK-004-ui-interaction.md)

11 月 28 日，结果浏览可以在时间或模型目录缺少有效索引时逐层查看已有文件。在原生工作台的两个进程中验证了文件预览、导出内容、重开恢复目录和手动建立索引，再读取新根目录时会切换到新结果。[结果浏览记录](ACTIVE_TASKS/TASK-001-postprocessing.md)

11 月 28 日，候选和正式作业共用编辑表单，支持单条或批量修改目录。Core 和优先级采用与内存框相同的 32 DIP 外框，队列工具栏的「同名结果」与「并行上限」统一为相同的 40 DIP 外框。亮暗原生控件 47 项回归通过。[队列实测记录](ACTIVE_TASKS/TASK-004-ui-interaction.md)

11 月 27 日，在 `9d862b5` 的实际作业队列中核对 40 个候选、40 个暂停调度的正式作业。两表序号居中，长名称和路径在各自列内省略。浅色和深色主题的表头与正文分隔线已在同源控件逐项核对。独立样例窗口保留供查看。[实际窗口和像素核对](ACTIVE_TASKS/TASK-004-ui-interaction.md) · [手册示例](../repowiki/user-guide.md#作业队列)

F017/F020 修复了混凝土损伤场缺失引起的预扫描失败。用同一 GJA 工程的 `Pile_Gra` 两帧重跑 B、A 两组，分别生成 9 个有效变量的云图与动画，损伤峰值及阈值判断留空。[工程和数值核对](ACTIVE_TASKS/TASK-001-postprocessing.md)

11 月 25 日，源码已补上对比组之间的执行顺序。原生后处理页两次进程中的 33 项检查，以及生产 HTTP 队列取组顺序已核对。远端历史作业的工作目录和 STA/MSG/DAT 下载已绑定原服务器，两台同路径替身与正式客户端验证通过。[对比组验收](ACTIVE_TASKS/TASK-001-postprocessing.md) · [远端作业验收](ACTIVE_TASKS/TASK-002-migration.md)

F004 候选区和正式队列的表头及内容采用同一套列宽，明暗主题均有细行列线。[原生渲染和滚动验收](ACTIVE_TASKS/TASK-004-ui-interaction.md)。F026 同负载安装、升级和卸载已通过 8 项检查，16 个应用数据文件在卸载前后内容一致。[安装实测](../05-development/INSTALLATION.md)

F022 的运行范围已经接入工作台。GJA 属于 A、B，GJB 只属于 A 的实页数据验证了只选 B 时只提交 GJA，独立模型使用自身色标，批量则按各组的顺序和图例出图。空工作区的组名、图例、持久化与确认删除已在离屏页面通过。[开发及验收记录](ACTIVE_TASKS/TASK-001-postprocessing.md)

## 历史版本与验收时间点

11 月 27 日的 `9d862b5` 目录包与安装候选曾核对 1694 个负载文件。下文记录各日期的程序、环境与测试限制；当前可用包见本页开头。[工程运行记录](ACTIVE_TASKS/TASK-001-postprocessing.md) · [发布校验](../05-development/RELEASE.md) · [安装说明](../05-development/INSTALLATION.md)

11 月 24 日，F022 已接入多模型参数对照和预建空组。多选已读取结构的 ODB 后可以逐个修改，也可以只复制勾选的字段。148 项原生控件回归包含真实 GJA/GJB 扫描和 64 模型分页。另在实际后处理页离屏触发控件，10 项检查覆盖两模型取消、重开、文件写入失败和重试，只保存指定字段。桌面仍锁定，可见窗口内的参数对照和空组操作待实点。[准确续接点](ACTIVE_TASKS/TASK-001-postprocessing.md)

F022 分组队列已通过 GJB-15 工程副本实测。第一组取消后第二组继续，发布 9 个 41 帧 GIF，源文件完整摘要前后一致。运行中追加、编辑等待参数、命令重试及局部状态查询的验证范围见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。其他工程分支及无开发环境目标机仍待验收。

11 月 24 日晚，WinUI 原生窗口完成新建作业从草稿到入队、三级重启动依赖纠正、两阶段 ODB 合并、实体截面提取和连续切换结果目录的实测。合并最终含 3 步 15 帧，截面 CSV 的 36 行与已知基线逐字节相同。后处理页可以从两个结果目录中选择，结果页同步更新路径、侧栏和模型树。各分支的版本和未验项见 [八页验收表](../06-testing/NATIVE_ACCEPTANCE.md)。完整迁移仍在进行，PySide 回滚入口保留。

2026-11-24 已发布到目录候选的改动包括作业队列的表头对齐、长名称省略和浅色行列线。`ee1f79f` 目录包已用两表各 40 行实测多选、纵向滚动与手动刷新。作业概览原生拖选日志跨刷新、复制、释放和切换作业通过。添加/编辑服务器的单行输入对齐、仅保存及取消编辑通过。结果浏览验证了 508 条分页和 24 列宽表，复制的 456 个单元格与源表一致。[队列与界面](ACTIVE_TASKS/TASK-004-ui-interaction.md) · [结果浏览](ACTIVE_TASKS/TASK-001-postprocessing.md)

上一版 `b85c24b` 已推送 GitHub。原生页面完成了等待组编辑、单组取消、清空待办和保留后台后重开。新候选另已通过正式客户端从包内后台读取资源、队列及分组历史，验证唯一的已发布路径后正常关闭。[操作实测](ACTIVE_TASKS/TASK-001-postprocessing.md)

最新结论（2026-11-20）：原生验收再次受阻。未提交目录保持123、显式读取新目录显示999的用户证据保留；后台一次“当前结果”索引成功，但刷新期间123与提示是否保持仍待人工确认。恢复后的连续三轮点击均失败，当前cua_repl重新绑定也未恢复，截图超时；最近两次续接无新增通过项。前台234192/窗口7078082、后台219004/227524仍在，保持当前目录，不重启。准确续接与唯一问题见[TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)顶部，完整范围及其余环境缺口见[TASK-002](ACTIVE_TASKS/TASK-002-migration.md)顶部。无生产源码变更，完整目标未完成。

以下为历史观察，窗口身份、验收状态和待办以顶部及对应任务最新记录为准。

最新用户接续（2026-11-19 23:31）：按用户要求重开最新0aba前台32412/窗口1706436，复用native-result-context-desktop-20261119/profile，结果浏览已实际加载“当前结果”4范围节点。用户截图此前读取旧fixture，已解释“待读取结果”是新测试目录名称。旧9528/212240已不存在；本轮未操作点击，原生交互仍待。回执与下一步见[TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)顶部。

当前结论（2026-11-19）：完整迁移验收受阻，目标未缩小、未完成。当前源码全量1085项及9子检查通过，独立原生Qt回滚启动也已通过（1项/9.25秒，GPTWork/native-rollback-current-20261119/results.xml）。再次点击旧隔离工作台仍报coordinate input geometry is unavailable，重新绑定后激活仍失败；该障碍已连续至少三轮。剩余实际交互须桌面通道恢复或人工协助；真实远端未连接、无开发环境Windows目标机暂无。准确失败、现存进程与恢复顺序见[TASK-002](ACTIVE_TASKS/TASK-002-migration.md)顶部。

最新复核（2026-11-19）：干净2343765源码（应用负载1d3c981）全量自动回归1085项及9项子检查通过，840.76秒，原会话98987退出0，日志/XML位于GPTWork/result-full-regression-20261119。原生Qt启动用例本轮排除，WinUI业务实操仍待；详见[TASK-002](ACTIVE_TASKS/TASK-002-migration.md)顶部。结束后新前台212240已不存在，后台219004及子进程227524仍在，旧9528仍在；未观察关闭过程、未终止或重开。下方原生窗口“保留”是先前时间点，继续验收须重新定位。

最新续接（2026-11-19，F021）：XLSX按需共享文本和已加载目录身份修复已纳入干净1d3c981完整0aba6269fe34与安装候选9a463a0e6dc8；26项预览/HTTP、40项界面/正式客户端HTTP、53项文档/索引、11项目录/实际导出及11项冻结HTTP通过。最新原生窗口已实际加载4范围节点，点击/视觉仍未验收；详细范围见[TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)顶部。

最新原生补充：同一0aba新窗口2164996已实际加载结果浏览4个范围，前台212240/后台219004使用GPTWork/native-result-context-desktop-20261119/profile，临时与数据均G盘。点击/激活仍失败，已发出唯一待反馈问题核对CSV荷载123及未提交新目录的提示；窗口与旧9528均保留。此前已登录227820不再返回，不称仍连接。准确回执native-observation.json及下一步见TASK-001顶部和[原生验收步骤](../06-testing/NATIVE_ACCEPTANCE.md)。

此前F004/F026：6b4ade1队列修复完整e658a77e8d53与安装1fff69dedb9b的摘要/包内探针及同负载测试身份安装生命周期aa87c2237002通过。此为历史负载范围，不等于最新1d3c981已重验安装生命周期。

6b4ade1队列修复的34项客户端断言、两项真实HTTP和103项回归已有证据；此前5e4ebbb传输观察6项客户端、真实HTTP保持原任务、99项相关检查，以及单步/批量真实后台崩溃恢复、表单/列表54项控件与211项回归保留原范围。实际业务窗口确认待用户反馈，整体WinUI迁移仍未完成。

F009/F023分离连接等待和状态读取限时，区分超时/用户取消，切页保留传输身份并只读恢复。旧问题由生产C#客户端复现后修正；原生页面切换未验，当时的窗口与候选关系见TASK-002历史记录，不作为当前运行状态。

## 11 月 19 日至 24 日的历史版本记录

| 项目 | 当前事实 |
|---|---|
| 已提交完整包源码 | 1d3c981e4392c8d0730a7b2b5c9b6a03d4089756，干净构建，已核对推送；后续文档记录不改应用负载。 |
| 最新完整目录 | GPTWork/release-win-x64-0aba6269fe34/AbaqusTools：1689清单文件、19worker、15应用资源，全摘要、包内依赖及11项冻结HTTP通过，含F021最新修复。 |
| 安装候选 | GPTWork/installer-win-x64-9a463a0e6dc8/AbaqusTools-0.1.0-win-x64-setup.exe，126168153字节，NotSigned、未安装；本轮未重复生命周期，旧aa87对应6b4。 |
| 当前WinUI输出 | 表格修复开发输出GPTWork/queue-table-20261124/app，前台142444/窗口9575816；监视52656等待退出。旧139280已正常关闭，旧234192早已退出。完整0aba仍不含本次修复。 |
| 文档 | README、RepoWiki、功能索引、说明和交接持续同步；未另发GitHub Wiki网站。 |

本轮汇总为GPTWork/result-browser-delivery-20261119/verification-summary.json；冻结HTTP/收尾见native-result-context-20261119，包内探针为result-browser-bundle-probe-20261119/bundle-probe-biygdnek。旧安装生命周期汇总queue-release-lifecycle-20261119保留原范围。

## 已有实际证据

- 三级简单实体链实际求解、串联合并最终3步/15帧、全场/历史/解析值、源摘要及正常后台恢复通过，sequential-result-batch-0983d4f23773/verification.json。
- 真实合并校验worker取消/意外退出通过，real-merge-interruption-74bb9bec2c53/verification.json。另以555b包补验后台崩溃、真实校验进程存活时的保守恢复：单步9597d1bc621d及真实三级小模型批量453005f06383均不重放、不发布、来源/旧目标不变，现场和三次启动记录保留；批量显式继续后失败，第二阶段未提交。回执分别位于GPTWork/real-merge-backend-crash-*和real-batch-backend-crash-*的verification.json。进程短暂停住固定时序，恢复后退出120，未当作校验成功；原生及其他中断时机仍待。
- 用户在新包完成SSH登录；中文空格路径两向传输/覆盖/禁止覆盖、去重、上传/下载取消、范围外拒绝共10项通过，ssh-transfer-fixed-8bd4b86f8d98两份verification回执。测试文件保留，不触碰服务器已有计算。
- 用户此前已确认顶部空白消失、密度合适、侧栏展开收起、按钮对齐和树缩进。最终14号刷新图标的像素与所有业务交互未冒称通过。
- 新表单32 DIP等高/同行对齐/固定宽度内完整显示与无端口箭头、真实ListView连续100次更新、选中/勾选/滚动及重排/删除共54项控件检查通过。业务窗口鼠标与截图仍受工具限制，不能将控件证据等同全页验收。

## 11月19日历史续接点（当前以顶部为准）

应用源码1d3已推送，新完整0aba/安装9a已生成并核对。最新全量及回滚启动会话98987、85097均退出0，没有仍在运行的检查需要等待；既有后台219004/227524不等于活跃验收。恢复桌面/人工验收条件后继续目录提示、预览/导出/取消与八页完整业务；不要重开已收尾的178864或复用已消失的2164996。下列编号项保留历史定位，最新进程状态以上表为准。尚未验收的原生/目标机不因自动检查而通过。

1. 表单/列表修复先前随9a09972推送，后续队列局部刷新见[TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md)顶部。待确认窗口9249544（前台9528，创建时间1795060504.5837119）使用GPTWork/native-queue-dialog-desktop-20261119/compute-resources独立配置；两个合成加号名称候选已通过正式API加入，无异常、无求解。processes.json和queue-fixture.json有精确身份/结果；已请用户核对表单和等待15秒后的候选选择。该窗口为旧开发输出，新完整包尚未另开业务窗口，不重复提问或覆盖其配置。
2. 历史已登录旧SSH窗口5379070及前台227820本轮不再返回，不宣称仍连接，也不转移密码。其profile为native-ssh-fixed-20261119/compute-resources，显示与传输检查使用该版本，不冒称其含新界面修复。旧203708已结束、后台194292/190748经idle协议结束，不能称原生正常关闭；回执在native-ssh-20261119。
3. 首次受限桌面测试218736及其后台已按身份/独立profile确认结束，无残留；其不在CUA清单的失败现场保留于native-server-dialog-20261119/compute-resources/unlisted-launch-cleanup.json。当前CUA仍报coordinate input geometry is unavailable、window capture timed out和failed to activate captured window，已重新定位重试，未绕过工具操作。
4. 本轮检查及打包均终态：54项控件220820退出0、211项回归会话36892退出0、完整构建67369退出0、安装器9f4880b493e0状态compiled。冻结API测试后台219864经idle协议退出0、描述符已移除，回执queue-dialog-frozen-6a644c79bf95/verification.json；未启动求解。只对新变更和失败做定向回归，不重复求解三级链或已通过SSH传输；先核对原句柄再启动长任务。
5. 最新真实单步/批量后台崩溃检查会话40726、28532均退出0，所有记录进程终态、恢复后台经idle退出0；单步校验161188和批量128728恢复后退出120。批量首次7217cd20dc0d未命中故障时序，原任务实际成功后已idle收尾，失败回执保留。两项成功中断现场均留在G盘；不要因保留工作区误认仍运行或重复测试。下一项为其余未验业务，原生确认仍待用户反馈。
6. 最新完整构建40120、三次安装编译39935/86597/49575、生命周期94959均退出0，回执aa87c2237002为verified，无强制收尾/残留。首轮97321因检查器私有目录WinError 5失败，自有后台结束后，经67536仅卸载该测试程序并保留数据；196971a98c8c中的原失败与failed-uninstall-verification.json保留。普通目录检查器预检、缺工具负向检查通过。下一项为原生业务和未验真实环境，不重做此次生命周期或因文档追加重建包。

## 完整迁移范围与约束

完整范围见[交付核对](../06-testing/COMPLETION_AUDIT.md)、[功能索引](../03-features/FUNCTION_INDEX.md)。真实SSH异常/远端任务、GPU/MPI、原生分组/图例/取消/大文件/回收站及复杂草稿、目标机/正式向导与负责人对等确认仍待。用户暂无无Python/.NET SDK目标机。保留PySide6对照和回滚入口，不切换默认入口。

禁止向C盘放任何ODB，TEMP/TMP、basetemp与产物使用G盘GPTWork。原始G:\Job模型只读，不修改集成仓库，不删除日常配置或历史验收；控制面使用项目.venv，worker使用Abaqus解释器。每完成一个功能，立即同步维护功能索引、文档、测试与交接，局部通过不称整体完成。
