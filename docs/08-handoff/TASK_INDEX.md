# 任务索引

2026-12-30 [TASK-002 重启动队列读取](ACTIVE_TASKS/TASK-002-migration.md#重启动队列读取准确续接点)和 [TASK-004 图谱状态](ACTIVE_TASKS/TASK-004-ui-interaction.md#重启动图谱状态)已通过[开发机独立包验收](../06-testing/VALIDATION.md#35a919c-重启动图谱及队列恢复)。[TASK-001 多节点集合](ACTIVE_TASKS/TASK-001-postprocessing.md#多节点预扫描实测)完成真实工程副本对照。

2026-12-30 [TASK-002 等待组状态核对](ACTIVE_TASKS/TASK-002-migration.md#等待组编辑状态准确续接点)及 [TASK-004 编辑窗口](ACTIVE_TASKS/TASK-004-ui-interaction.md#等待组编辑时的状态变化)已完成 [888fe59 打包验收](../06-testing/VALIDATION.md#888fe59-等待组启动时的三个编辑窗口)。

2026-12-30 [TASK-002 自选输出](ACTIVE_TASKS/TASK-002-migration.md#254e2b2-输出自选准确续接点)已完成两份工程验收副本核对，等待组编辑与启动同时发生时的提示已在上项补验。

2026-12-30 [TASK-002 本机采样](ACTIVE_TASKS/TASK-002-migration.md#本机资源与队列完整性)和 [TASK-004 队列不可读](ACTIVE_TASKS/TASK-004-ui-interaction.md#本机队列统计准确续接点)完成[打包版队列文件恢复](../06-testing/VALIDATION.md#254e2b2-队列文件恢复)与[安装核对](../05-development/INSTALLATION.md#开发机候选包-254e2b2)。

2026-12-30 [TASK-002 跨页菜单](ACTIVE_TASKS/TASK-002-migration.md#跨页菜单轮询)与 [TASK-004 刷新](ACTIVE_TASKS/TASK-004-ui-interaction.md#跨页刷新准确续接点)已完成接口、兼容、千行压力测试、[打包版原生窗口复核](../06-testing/VALIDATION.md#1fcd866-跨页刷新)及[测试标识升级与卸载](../05-development/INSTALLATION.md#开发机候选包-1fcd866)。

2026-12-30 [TASK-002 工作区隔离](ACTIVE_TASKS/TASK-002-migration.md#工作区隔离准确续接点)已完成[同名目录往返检查](../06-testing/VALIDATION.md#同名-odb-跨目录切换)，[独立包两批提取](../06-testing/VALIDATION.md#2f7dcbb-分组发布位置)及[本机升级](../05-development/INSTALLATION.md#开发机候选包-2f7dcbb)已通过。

2026-12-30 [TASK-002 动画像素校验](ACTIVE_TASKS/TASK-002-migration.md#动画像素校验准确续接点)与 [TASK-004 方向预设](ACTIVE_TASKS/TASK-004-ui-interaction.md#方向预设与极值列)完成[旧文件回读、性能和原生控件对照](../06-testing/VALIDATION.md#gif-像素校验与方向选择)。另已完成[独立包八批实测](../06-testing/VALIDATION.md#9db0cff-加载点方向和动画校验)及[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-9db0cff)。另通过[同一窗口三批方向导出、资源刷新和两次重启恢复](../06-testing/VALIDATION.md#9db0cff-原生方向切换与资源刷新)。

2026-12-30 [TASK-002 并行绘图](ACTIVE_TASKS/TASK-002-migration.md#并行绘图准确续接点)已完成[单步、四步与取消复测](../06-testing/VALIDATION.md#并行绘图与土体切片核对)，含手动选帧下的一种土体切片、进程复用及 4K 编码交接。另已核对[独立包六对运行](../06-testing/VALIDATION.md#4826f5d-并行绘图对照)和[八页启动及卸载](../05-development/INSTALLATION.md#开发机候选包-4826f5d)。

2026-12-30 [TASK-002 静力场时间轴](ACTIVE_TASKS/TASK-002-migration.md#静力场时间轴准确续接点)已完成[同源验收副本核对](../06-testing/VALIDATION.md#静力场时间轴批读核对)，另完成[独立包四对提取和六步重启动](../06-testing/VALIDATION.md#95ee74d-首次提取对照)与[隔离升级](../05-development/INSTALLATION.md#开发机候选包-95ee74d)。仍需其他真实来源。

2026-12-30 [TASK-002 手动选帧与多变量取景](ACTIVE_TASKS/TASK-002-migration.md#多变量取景准确续接点)已完成[双动画与跨步核对](../06-testing/VALIDATION.md#手动选帧与双动画取景)，[独立包四对计时和多步重绘](../06-testing/VALIDATION.md#87a45e8-双动画复测)、[隔离升级与卸载](../05-development/INSTALLATION.md#开发机候选包-87a45e8)已通过。

2026-12-30 [TASK-002 手动改帧时复用动画](ACTIVE_TASKS/TASK-002-migration.md#手动改帧准确续接点)已完成[单变量动画和两张静图验证](../06-testing/VALIDATION.md#改选静图帧与动画核对)，[独立包双动画与改速](../06-testing/VALIDATION.md#ab337e1-改帧与双动画)和[本机升级](../05-development/INSTALLATION.md#开发机候选包-ab337e1)已核对。

2026-12-30 [TASK-002 工程表单节点配对缓存](ACTIVE_TASKS/TASK-002-migration.md#单节点配对缓存准确续接点)已核对新旧预扫描数据、纯数据输出与缺项回退。[独立后台兼容性](../06-testing/VALIDATION.md#11e79d6-配对缓存与旧版兼容性)和隔离升级已通过。

2026-12-30 [TASK-002 改选变量时复用工程表](ACTIVE_TASKS/TASK-002-migration.md#自选工程表准确续接点)已核对 18 份 CSV、19 张工作表和钢筋直径变化，[独立后台三组实测](../06-testing/VALIDATION.md#a929b3b-改选变量与混合出图)、[四步选帧](../06-testing/VALIDATION.md#四步无纵筋验收副本改选工程表)和开发机升级通过。

2026-12-30 [TASK-002 Excel 长表连续翻页](ACTIVE_TASKS/TASK-002-migration.md#excel-长表连续翻页)已在 [9126d8f 开发机候选包](../05-development/RELEASE.md#开发机候选包-9126d8f)完成[原生长表、工程历程、CSV 与 GIF 复验](../06-testing/VALIDATION.md#9126d8f-原生结果浏览)以及[隔离安装、升级和卸载](../05-development/INSTALLATION.md#开发机候选包-9126d8f)。[计时](../06-testing/VALIDATION.md#长-excel-表相邻翻页)覆盖后台连续读取。独立 Windows、跨屏及其余现场条件详见[交付核对](../06-testing/COMPLETION_AUDIT.md#业务验收)。

2026-12-30 [TASK-002 合并校验顺序与逐帧进度](ACTIVE_TASKS/TASK-002-migration.md#合并校验顺序与逐帧进度)已在 [505950b 开发机候选包](../05-development/RELEASE.md#开发机候选包-505950b)完成[工程合并、逐帧进度、带时间日志和重开](../06-testing/VALIDATION.md#505950b-合并进度与日志)及[隔离升级与卸载](../05-development/INSTALLATION.md#开发机候选包-505950b)。另已复核[按变量分别输出应力静图和位移动画](../06-testing/VALIDATION.md#应力静图与位移动画)、[资源表四种宽度的刷新](../06-testing/VALIDATION.md#资源刷新时的六列表头)。

2026-12-30 [TASK-002 分支图目标与共用步骤](ACTIVE_TASKS/TASK-002-migration.md#分支图目标与共用步骤)已在 [a9dcd91 开发机候选包](../05-development/RELEASE.md#开发机候选包-a9dcd91)完成[原生编辑、GJB-16 双末端合并和重开](../06-testing/VALIDATION.md#a9dcd91-原生分支图与双末端合并)。另已复验[分开选择静图和动画](../06-testing/VALIDATION.md#a9dcd91-分别选择静图与动画)、[资源表刷新](../06-testing/VALIDATION.md#a9dcd91-资源表的列对齐和刷新)及[隔离升级](../05-development/INSTALLATION.md#开发机候选包-a9dcd91)。

2026-12-30 [TASK-002 合并编号与复制中断](ACTIVE_TASKS/TASK-002-migration.md#合并编号与复制中断)已在 [21dc4e9](../06-testing/VALIDATION.md#21dc4e9-合并与复制中断) 的原生窗口及冻结后台复验。同步核对[按变量选择和资源刷新](../06-testing/VALIDATION.md#21dc4e9-自选输出与资源列表)、[合并运行输出](../06-testing/VALIDATION.md#两步合并时的日志选区)。

2026-12-30 [TASK-004 GPU 草稿和队列编辑窗口](ACTIVE_TASKS/TASK-004-ui-interaction.md#执行选项准确续接点)已修复，控件与原生业务窗口复验通过。[最小窗口布局](ACTIVE_TASKS/TASK-004-ui-interaction.md#最小窗口队列编辑准确续接点)已通过 [27f493a 两种窗口复验](../06-testing/VALIDATION.md#27f493a-原生复验)和[隔离安装升级](../05-development/INSTALLATION.md#开发机候选包-27f493a)。

2026-12-30 [TASK-004 作业概览条件读取](ACTIVE_TASKS/TASK-004-ui-interaction.md#概览条件读取准确续接点)已完成协议、开发机和[目录包 STA 重放及选区验证](../06-testing/VALIDATION.md#dfa6d22-作业概览与执行选项)。

2026-12-30 [TASK-002 结果表格定位与放大](ACTIVE_TASKS/TASK-002-migration.md#表格定位准确续接点)已修复最小窗口只显示表头的问题。[两种窗口实测](../06-testing/VALIDATION.md#567d466-结果预览复测)、[八页自检](../05-development/RELEASE.md#开发机候选包-567d466)及[隔离安装](../05-development/INSTALLATION.md#开发机候选包-567d466)通过。

2026-12-30 [TASK-002 运行前提示与多成员等待组](ACTIVE_TASKS/TASK-002-migration.md#多成员等待组)已通过[双模型原生实测与重开](../06-testing/VALIDATION.md#8e073e8-自选变量与多成员等待组)及[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-8e073e8)。

2026-12-30 [TASK-002 展开提取队列时的选择](ACTIVE_TASKS/TASK-002-migration.md#展开提取队列时的选择)完成[五组自选与冲突复测](../06-testing/VALIDATION.md#63a1d91-展开队列时的更新与冲突)及[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-63a1d91)。

2026-12-30 [TASK-002 等待组编辑与会话选择](ACTIVE_TASKS/TASK-002-migration.md#等待组编辑与会话选择)完成[五组自选输出、重开与数值对照](../06-testing/VALIDATION.md#2467d8a-等待组与自选输出)及[开发机隔离升级](../05-development/INSTALLATION.md#开发机候选包-2467d8a)。[TASK-004 资源表三处刷新](ACTIVE_TASKS/TASK-004-ui-interaction.md#2467d8a-资源表表头与刷新)通过。

2026-12-30 [TASK-002 队列取消反馈与交叉色标](ACTIVE_TASKS/TASK-002-migration.md#队列取消反馈与交叉色标)完成七批图像比对、[合并写入后的四轮计时](../06-testing/VALIDATION.md#取消后的窗口恢复计时)、[整批停止](../06-testing/VALIDATION.md#整批停止与已发布结果保护)、[原生图例与自选输出](../06-testing/VALIDATION.md#00558e7-分组图例与自选输出)和[隔离升级](../05-development/INSTALLATION.md#开发机候选包-00558e7)。

2026-12-30 [TASK-002 后处理停止与文件释放](ACTIVE_TASKS/TASK-002-migration.md#后处理停止与文件释放)完成[双模型取消与重试](../06-testing/VALIDATION.md#后处理取消与重跑)及[动画中断、结果树复验](../06-testing/VALIDATION.md#动画中断与结果树)，[d2e7752 原生复测](../06-testing/VALIDATION.md#d2e7752-原生取消与重跑)和[隔离升级](../05-development/INSTALLATION.md#开发机候选包-d2e7752)通过。

2026-12-30 [TASK-002 加载点批读与选帧指引](ACTIVE_TASKS/TASK-002-migration.md#加载点批读与选帧指引)完成[大模型计时、跨步和取消重试](../06-testing/VALIDATION.md#单节点加载点批读实测)、[62de745 桌面复验](../06-testing/VALIDATION.md#62de745-原生选帧与批读)和[隔离升级](../05-development/INSTALLATION.md#开发机候选包-62de745)。

2026-12-30 [TASK-002 荷载分担与截面合选](ACTIVE_TASKS/TASK-002-migration.md#荷载分担与截面合选)完成[大模型对照和中断重试](../06-testing/VALIDATION.md#大模型荷载分担与截面同组实测)、[9f69641 原生窗口](../06-testing/VALIDATION.md#9f69641-原生混合工程表与进程采样)和[隔离升级](../05-development/INSTALLATION.md#开发机候选包-9f69641)。

2026-12-30 [TASK-002 同一模型连续使用 CAE](ACTIVE_TASKS/TASK-002-migration.md#同一模型连续使用-cae)完成[完整与自选输出、取消重试](../06-testing/VALIDATION.md#同一模型连续使用-cae-实测)、[1d5655e 原生窗口](../06-testing/VALIDATION.md#1d5655e-原生进程复用与出图)与[测试标识升级](../05-development/INSTALLATION.md#开发机候选包-1d5655e)。

2026-12-30 [TASK-002 多步时间轴与预扫描进度](ACTIVE_TASKS/TASK-002-migration.md#减少多步模型的重复读帧)已完成[工程副本读帧与数值对照](../06-testing/VALIDATION.md#多步时间轴实测)、[90de91e 原生包验收](../06-testing/VALIDATION.md#90de91e-多步时间轴原生验收)和[开发机安装测试](../05-development/INSTALLATION.md#开发机候选包-90de91e)。

2026-12-30 [TASK-002 自选工程表按帧计算](ACTIVE_TASKS/TASK-002-migration.md#自选工程表按帧计算)完成[自动、手动和全帧时间轴对照](../06-testing/VALIDATION.md#自选工程表按帧对照)、[原生两批](../06-testing/VALIDATION.md#a50e9ce-自选工程表原生复验)和[测试标识升级](../05-development/INSTALLATION.md#开发机候选包-a50e9ce)。

2026-12-30 [TASK-002 截面报告期间的视口刷新](ACTIVE_TASKS/TASK-002-migration.md#截面报告期间的视口刷新)完成[有筋和无筋两种真实模型对照](../06-testing/VALIDATION.md#全程截面报告与后台刷新)。[原生两批输出](../06-testing/VALIDATION.md#86f78a0-原生出图与截面复验)和[开发机升级](../05-development/INSTALLATION.md#开发机候选包-86f78a0)均已通过。

2026-12-30 [TASK-002 纵筋读取和截面方向](ACTIVE_TASKS/TASK-002-migration.md#纵筋逐帧读取与截面方向)完成[分块读取、按节点核对方向与弯矩整理](../06-testing/VALIDATION.md#纵筋全程截面复算)。[原生有筋混合输出](../06-testing/VALIDATION.md#fecf3eb-原生纵筋导出)和[开发机升级](../05-development/INSTALLATION.md#开发机候选包-fecf3eb)通过。

2026-12-30 [TASK-002 自选变量顺序](ACTIVE_TASKS/TASK-002-migration.md#自选变量顺序与混合输出)已完成[直接计划与应用顺序对照](../06-testing/VALIDATION.md#纵筋静图与位移动画混合输出)、[原生五批](../06-testing/VALIDATION.md#1d0a5ee-原生混合输出切换)和[安装升级](../05-development/INSTALLATION.md#开发机候选包-1d0a5ee)。

2026-12-30 [TASK-002 完整提取与损伤峰值](ACTIVE_TASKS/TASK-002-migration.md#完整提取与损伤峰值)已完成[两种分析步布局和实际图像对照](../06-testing/VALIDATION.md#完整提取与损伤分块对照)。开发机已验证工程数值、损伤样例和旧图对照，外部环境见[交付核对](../06-testing/COMPLETION_AUDIT.md)。

2026-12-30 [TASK-002 同组数据预扫描](ACTIVE_TASKS/TASK-002-migration.md#同组数据预扫描进程复用)已完成[首次读取分段计时与四对对照](../06-testing/VALIDATION.md#同组数据预扫描进程复用)。 1,198 项回归和[两种读取方式的轮换及复用](../06-testing/VALIDATION.md#进程轮换与再次读取)通过。 1ff5b11 的[原生五批切换](../06-testing/VALIDATION.md#1ff5b11-五批原生输出切换)和[独立标识安装验证](../05-development/INSTALLATION.md#开发机候选包-1ff5b11)通过。

2026-12-30 [TASK-002 荷载分担全程曲线](ACTIVE_TASKS/TASK-002-migration.md#荷载分担全程曲线)完成可选全程输出、临时同步优化、[18 批计时比对](../06-testing/VALIDATION.md#全程曲线与临时文件同步对照)和原生控件检查。后处理等 1,190 项回归通过。 bc8c4e8 已通过[原生四批切换](../06-testing/VALIDATION.md#bc8c4e8-全程曲线原生切换)及[开发机升级](../05-development/INSTALLATION.md#开发机候选包-bc8c4e8)。

2026-12-30 [TASK-002 数值缓存按来源恢复](ACTIVE_TASKS/TASK-002-migration.md#数值缓存按来源恢复)覆盖同指纹数值缓存、复制完整性和分段计时。[分段计时与恢复](../06-testing/VALIDATION.md#持久数值缓存的恢复与计时)、1,189 项回归和 76 项文档与打包检查通过。 2e84c8b 的[原生双副本复验](../06-testing/VALIDATION.md#2e84c8b-数值恢复与原生输出选择)和[独立标识升级](../05-development/INSTALLATION.md#开发机候选包-2e84c8b)通过。

2026-12-30 [TASK-002 同指纹副本的缓存复用](ACTIVE_TASKS/TASK-002-migration.md#同指纹副本的缓存复用)完成结构、按变量预扫独立存放和新旧各六轮实测。1,149 项回归、[原生窗口复验](../06-testing/VALIDATION.md#02f8bd3-从出图切换到仅保留数据)和[安装与升级](../05-development/INSTALLATION.md#开发机候选包-02f8bd3)通过。首次提取用时增加待定位。

2026-12-30 [TASK-002 后处理日志中的目录和短耗时](ACTIVE_TASKS/TASK-002-migration.md#后处理日志中的目录和短耗时)补充 WinUI 发布事件和毫秒显示。100 项回归及[原生窗口日志复验](../06-testing/VALIDATION.md#6ac9954-后处理日志与结果路径)通过。

2026-12-30 [TASK-002 多模型图像整理与批次耗时](ACTIVE_TASKS/TASK-002-migration.md#多模型图像整理与批次耗时)通过交替对照、两模型 4K 混合请求和 1,125 项回归。[原生双模型整理](../06-testing/VALIDATION.md#de1e218-原生双模型整理)和[独立标识升级](../05-development/INSTALLATION.md#开发机候选包-de1e218)通过。

2026-12-30 [TASK-002 大图编码和整理进度](ACTIVE_TASKS/TASK-002-migration.md#大图编码和整理进度)完成 12 次实绘、双副本并发、1,117 项回归和 76 项文档及打包检查。[原生自选输出](../06-testing/VALIDATION.md#dfe95fe-高分辨率自选输出)和[测试标识升级](../05-development/INSTALLATION.md#开发机候选包-dfe95fe)通过。

2026-12-30 [TASK-002 单模型按帧数分配绘图](ACTIVE_TASKS/TASK-002-migration.md#单模型按帧数分配绘图)完成 12 次同输入对照和双底色完整导出核验。 1,101 项关联测试、[五批原生操作](../06-testing/VALIDATION.md#245af44-并行补画与完整重画)和独立标识升级通过。

2026-12-30 [TASK-002 独立模型补画与视角核对](ACTIVE_TASKS/TASK-002-migration.md#独立模型补画与视角核对)完成 11 组实际图像对照、1,089 项业务回归、C# 检查、[原生连续四批输出](../06-testing/VALIDATION.md#fa21fa8-连续追加与纯数据)和开发机独立标识升级。

2026-12-30 [TASK-002 混凝土损伤积分点读取](ACTIVE_TASKS/TASK-002-migration.md#混凝土损伤积分点读取)完成三模型新旧结果核对、两份人工场及部分集合验收和 978 项回归。 [目录版三批验收](../06-testing/VALIDATION.md#97df377-按变量追加图像)和隔离升级通过。

2026-12-30 [TASK-002 输出选择与长表对照](ACTIVE_TASKS/TASK-002-migration.md#输出选择与长表对照)已验原生控件、三批混合与纯数据提取、独立标识升级和外部点击对照。

2026-12-30 [TASK-002 CSV 深页定位](ACTIVE_TASKS/TASK-002-migration.md#csv-深页定位)已验成品翻页、变更恢复和升级，自动点击期间的句柄变化已补同构建对照，实体鼠标长期操作待验。

2026-12-30 [TASK-002 轮询回归与接续点](ACTIVE_TASKS/TASK-002-migration.md#轮询回归与接续点)完成主套件、Windows 专项和失败用例复测。[分项记录](../06-testing/VALIDATION.md#2026-12-30-迁移回归与轮询复测)。

2026-12-30 [TASK-002 随包运行库来源](ACTIVE_TASKS/TASK-002-migration.md#随包运行库来源)在开发机[目录版及安装版](../06-testing/VALIDATION.md#cc4e485-随包运行库来源)均核对通过。独立净机环境待验。

2026-12-30 [TASK-002 远端长日志结束确认](ACTIVE_TASKS/TASK-002-migration.md#远端长日志结束确认)在 ac616eb 通过[WinUI 与回环 SSH 连续写入、错误复核](../06-testing/VALIDATION.md#ac616eb-远端长日志结束复核)和独立标识安装升级，现场远端长时运行待验。

2026-12-30 [TASK-004 概览日志](ACTIVE_TASKS/TASK-004-ui-interaction.md#概览日志接续点)在 503e2a6 通过[原生切换、选区与两轮自选输出](../06-testing/VALIDATION.md#503e2a6-作业概览与自选输出)和独立标识的九项安装检查，现场长时运行待验。

2026-12-30 [TASK-004 资源节点定位与局部刷新](ACTIVE_TASKS/TASK-004-ui-interaction.md#多节点接续点)在 14da635 通过[首末行定位、双向选择、同 DPI 三屏刷新](../06-testing/VALIDATION.md#14da635-多节点定位与三屏刷新)和九项安装检查，混合 DPI 仍待验证。

2026-12-29 [TASK-002 远端终止记录与重连](ACTIVE_TASKS/TASK-002-migration.md#远端终止记录与重连)在 97ab4a5 通过[原生确认、两次回环断线及退出](../06-testing/VALIDATION.md#97ab4a5-远端终止与两次断线)和九项安装检查，物理断网与远端求解器仍待验。

2026-12-29 [TASK-002 接触力方向与荷载分担](ACTIVE_TASKS/TASK-002-migration.md#接触力方向与荷载分担)在 df23a63 已通过[模型与界面检查](../06-testing/VALIDATION.md#df23a63-接触力方向与队列提示)和[隔离安装验证](../05-development/INSTALLATION.md#开发机候选包-df23a63)，现场待验项目另列。

2026-12-29 [TASK-002 荷载分担与历程补读](ACTIVE_TASKS/TASK-002-migration.md#9801c0e-准确续接点)已通过[五组两版输出对照](../06-testing/VALIDATION.md#9801c0e-荷载分担与历程补读)、原生八页检查、1,087 项回归与[隔离升级卸载](../05-development/INSTALLATION.md#开发机候选包-9801c0e)。[工程表用法](../repowiki/postprocessor.md#怎样减少工程表的等待时间)。

2026-12-29 [TASK-002 单模型并行绘图](ACTIVE_TASKS/TASK-002-migration.md#31a2001-准确续接点)通过[双进程取景修正、逐帧核对、WinUI 自选导出、四轮队列](../06-testing/VALIDATION.md#31a2001-并行绘图视口复验)和[开发机隔离升级卸载](../05-development/INSTALLATION.md#开发机候选包-31a2001)。

2026-12-29 [TASK-002 静图追加动画与逐帧极值](ACTIVE_TASKS/TASK-002-migration.md#b1fee0e-准确续接点)已通过[开发机出图、两模型色标和原生交互](../06-testing/VALIDATION.md#b1fee0e-静图追加动画与分组色标)、全套回归及[隔离升级卸载](../05-development/INSTALLATION.md#开发机候选包-b1fee0e)。

2026-12-29 [TASK-002 改选加载点方向](ACTIVE_TASKS/TASK-002-migration.md#77062d7-准确续接点)已通过[开发机出图、六分量逐帧核对和八页复验](../06-testing/VALIDATION.md#77062d7-加载点换向与图表对照)。[免安装版](../05-development/RELEASE.md#开发机候选包-77062d7)

2026-12-29 [TASK-002 补读普通场复用时间轴](ACTIVE_TASKS/TASK-002-migration.md#补读普通场复用时间轴)已完成[同版本交替计时](../06-testing/VALIDATION.md#同一版本交替核对时间轴)与[两版输出对照](../06-testing/VALIDATION.md#f8e7881-同一模型的两版出图对照)。[组合回归与续接](ACTIVE_TASKS/TASK-002-migration.md#f8e7881-准确续接点)

2026-12-29 [TASK-002 按静图实际帧复用范围](ACTIVE_TASKS/TASK-002-migration.md#按静图实际帧复用范围)已通过[五组预扫描、前后两版出图及原生自选导出](../06-testing/VALIDATION.md#c4a914a-改选静图和动画)。[组合回归与续接](ACTIVE_TASKS/TASK-002-migration.md#c4a914a-准确续接点)

2026-12-29 [TASK-002 提前核对动画与制作透明帧](ACTIVE_TASKS/TASK-002-migration.md#出图期间校验-gif-和制作透明帧)完成同一批图像的交替对照，另通过[3c15b8a 目录包自选和完整导出](../06-testing/VALIDATION.md#3c15b8a-目录包复验)。[测试与接续](ACTIVE_TASKS/TASK-002-migration.md#3c15b8a-准确续接点)

2026-12-29 [TASK-002 逐帧色标与纵筋标签](ACTIVE_TASKS/TASK-002-migration.md#逐帧色标检查与纵筋标签)已完成两类模型对照与内存测试。[af52225 目录包验证](../06-testing/VALIDATION.md#af52225-目录包复验)已核对完整和自选输出，另补充自动刷新再次遇到写锁的回归。 [组合回归 1,119 项通过](ACTIVE_TASKS/TASK-002-migration.md#af52225-准确续接点)。

2026-12-29 [TASK-004 轮询期间手动刷新本机](ACTIVE_TASKS/TASK-004-ui-interaction.md#轮询期间手动刷新本机)已在新包核对后台轮询、按钮可用性、六列表头和手动刷新。

2026-12-29 [TASK-002 完整输出与绘图同步编码](ACTIVE_TASKS/TASK-002-migration.md#完整输出与绘图同步编码)完成两种尺寸对照及原生完整导出。[续接点](ACTIVE_TASKS/TASK-002-migration.md#dc86310-准确续接点)

2026-12-29 [TASK-002 结构读取耗时和缓存等待](ACTIVE_TASKS/TASK-002-migration.md#111950a-准确续接点)已核对三模型读取、锁等待取消、八页启动、原生进度与按变量提取。

2026-12-29 [TASK-002 完整模式逐帧图目录](ACTIVE_TASKS/TASK-002-migration.md#11d0a46-准确续接点)已核对新版八页启动、同一单模型图例变化、跨组复用与全量重绘的一致性。 参数扫描超时已复测通过，负载下时延继续跟踪。

2026-12-29 [TASK-002 分变量重绘](ACTIVE_TASKS/TASK-002-migration.md#分变量重绘)已核对六模型自选输出和单模型完整输出。八页和原生交互已验。[后续检查](ACTIVE_TASKS/TASK-002-migration.md#c222e9a-准确续接点)。

2026-12-29 [TASK-002 跨组复用相同云图](ACTIVE_TASKS/TASK-002-migration.md#跨组复用相同云图)完成开发机六模型对照、原生开关和导出、资源刷新及八页验收。[下一步和证据位置](ACTIVE_TASKS/TASK-002-migration.md#0ca8d73-准确续接点)。

2026-12-29 [TASK-002 93bb131 目录包与连续查询](ACTIVE_TASKS/TASK-002-migration.md#93bb131-目录包与连续查询)覆盖两组逐变量输出、同一后台配对计时、八页和资源刷新。

2026-12-29 [TASK-002 本机查询连接复用](ACTIVE_TASKS/TASK-002-migration.md#本机查询连接复用)记录进度分段计时、空闲关闭修复及 .NET 客户端复验。

2026-12-29 [TASK-002 3302437 原生与分组验收](ACTIVE_TASKS/TASK-002-migration.md#3302437-原生与分组验收)覆盖三次分组运行、资源刷新、日志选区和当前续接点。

2026-12-29 [TASK-002 同组范围预扫描进程复用](ACTIVE_TASKS/TASK-002-migration.md#同组范围预扫描进程复用)记录逐模型回执、调节和取消测试。

2026-12-29 [TASK-002 27b66ea 目录包验收](ACTIVE_TASKS/TASK-002-migration.md#27b66ea-目录包验收)记录工作表逐格比对、GIF 帧数、预扫描、合并恢复与当前边界。

2026-12-29 [TASK-002 批量合并状态查询](ACTIVE_TASKS/TASK-002-migration.md#批量合并状态查询)覆盖保存中的查询、失败保护及重启。

2026-12-29 [TASK-002 结构重扫](ACTIVE_TASKS/TASK-002-migration.md#结构重扫的写盘开销)覆盖临时请求、缓存完整性和六模型实测。

2026-12-29 [TASK-002 78cc970 验收](ACTIVE_TASKS/TASK-002-migration.md#78cc970-验收)记录开发机目录版、升级卸载及新旧两版 97 组核对。关联回归 962 项通过，7 项失败后独立复跑均通过，整套稳定性待复核。N04 表头、选区和三次刷新位置复核见 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md)。

2026-12-29 [TASK-002 分组队列轮询与写入](ACTIVE_TASKS/TASK-002-migration.md#分组队列轮询与写入)对应 F017、F022。已验证写入期间可查上版状态，实测见[同一时段的查询统计](../06-testing/VALIDATION.md#同时运行期间的状态查询)。

2026-12-29 F001 的[草稿写入顺序](../03-features/UI_INTERACTION.md#草稿写入顺序)与分组队列的测试等待条件在 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md#连续分组与采样线程回收)记有两次超时复现和修复后的检查。

2026-12-29 [TASK-002 连续分组与采样线程回收](ACTIVE_TASKS/TASK-002-migration.md#连续分组与采样线程回收)已完成前版[自选输出和窗口核对](../06-testing/VALIDATION.md#三屏版本的自选输出)和[升级安装](../05-development/INSTALLATION.md#开发机候选包-f91c33f)。[句柄回收](../06-testing/VALIDATION.md#采样线程和历史记录)已在管理器复现并修复，[六模型对照](../06-testing/VALIDATION.md#连续六模型重绘与队列查询)通过。

2026-12-29 [TASK-004 副屏与最大化恢复](ACTIVE_TASKS/TASK-004-ui-interaction.md#副屏与最大化恢复)已完成开发输出的[三屏原生检查](../06-testing/VALIDATION.md#三屏重开与工作区边界)。混合 DPI 待验。

2026-12-29 [TASK-002 同批快速读取和原求解状态](ACTIVE_TASKS/TASK-002-migration.md#同批快速读取和原求解状态)已核验原版六模型十二组及新版本动态并发、取消、原生提示和六模型重新出图。[验收记录](../06-testing/VALIDATION.md#原求解未完成时的原生窗口验收)

2026-12-29 [TASK-002 自选输出与空纵筋集合](ACTIVE_TASKS/TASK-002-migration.md#自选输出与空纵筋集合)已通过[新版原生窗口和双模型复测](../06-testing/VALIDATION.md#自选输出的原生窗口复测)。[工程损伤选帧与同条件重绘](../06-testing/VALIDATION.md#免安装版双模型重绘对照)已核验。

2026-12-29 [TASK-002 工程损伤判断与单次读取](ACTIVE_TASKS/TASK-002-migration.md#工程损伤判断与单次读取)已完成开发机预扫对照和免安装包分组发布。

2026-12-29 [TASK-004 后处理日志选区](ACTIVE_TASKS/TASK-004-ui-interaction.md#后处理日志阅读)和 [TASK-002 连续分组与控制面内存](ACTIVE_TASKS/TASK-002-migration.md#连续十六组验收)已通过开发机真实测试。证据见[2873fbd 免安装版](../05-development/RELEASE.md#开发机候选包-2873fbd)。

2026-12-29 TASK-002 [绘图时编码 GIF](ACTIVE_TASKS/TASK-002-migration.md#渲染与-gif-编码并行)通过[取消重试、八批单模型与九批双模型输出核对](../06-testing/VALIDATION.md#动画提前编码与取消重试)、两次原生窗口操作及[随包自检](../05-development/RELEASE.md#开发机候选包-01dc295)。

2026-12-29 TASK-002 [预扫描场目录与首次工程表](ACTIVE_TASKS/TASK-002-migration.md#预扫描场目录与首次工程表)通过 [9 批双模型、工程表首次提取与复用、跨步应力缺场](../06-testing/VALIDATION.md#预扫描场目录与工程表首次提取)、两次原生窗口操作与候选包自检。

2026-12-29 TASK-002 [首次绘图的当前帧检查](ACTIVE_TASKS/TASK-002-migration.md#在当前视口校验绘图变量)已通过[九批双模型核对](../06-testing/VALIDATION.md#当前视口核对与原始帧核对的性能比较)、原生 1500 × 1000 绘图和免安装包自检。

2026-12-29 TASK-002 [减少出图变量时复用原批次](ACTIVE_TASKS/TASK-002-migration.md#减少出图变量时复用原批次)通过开发机双模型核对和原生操作。两份人工 ODB 已通过[断裂前帧和组色标检查](../06-testing/VALIDATION.md#已知损伤场的断裂前帧与静图色标)。TASK-004 [资源列表滚到最右后的刷新](ACTIVE_TASKS/TASK-004-ui-interaction.md#资源列表滚到最右后的刷新)通过窄窗口三处滚动位置与宽窗口实测。

2026-12-29 TASK-002 [静图变量的选帧预扫描](ACTIVE_TASKS/TASK-002-migration.md#静图变量的选帧预扫描)通过[手动选帧、自动判定、完整动画及逐项补读](../06-testing/VALIDATION.md#静图选帧及完整动画的双模型对照)和原生混合输出验收。

2026-12-29 TASK-002 [绘图参数与运行前校验](ACTIVE_TASKS/TASK-002-migration.md#绘图参数与运行前校验)扩展快速读取到完整输出、工程表和自选图片。已完成[双模型四轮绘图、取消和错误检查](../06-testing/VALIDATION.md#绘图参数与强制重绘的四轮对照)以及[安装升级](../05-development/INSTALLATION.md#开发机候选包-ba7b467)。

2026-12-29 TASK-002 [快速读取帧数与跨步时间](ACTIVE_TASKS/TASK-002-migration.md#快速读取帧数与跨步时间)已完成开发机[双模型四轮计时和成品验收](../06-testing/VALIDATION.md#按步读取帧数的双模型对照)，覆盖纯分量帧数协议、旧客户端、实际时间轴、原生选择、新建工作簿和重绘一致性。

2026-12-29 TASK-002 [加载点与接触历程快速读取](ACTIVE_TASKS/TASK-002-migration.md#加载点与接触历程快速读取)已核对完整目录补读、缓存隔离、142 条加载点记录与 1,341 条接触历程。[两版计时及原生操作](../06-testing/VALIDATION.md#加载点和接触历程的首次结构读取)

2026-12-29 TASK-002 [只换数据时复用原图](ACTIVE_TASKS/TASK-002-migration.md#只换数据时复用原图)已核对旧索引兼容、强制重绘和重启复用。[双模型八批和原生更换数据](../06-testing/VALIDATION.md#保留图像更换数据的双模型对照)记录实际计时、表格及图像核对。

2026-12-29 TASK-002 [Excel 首次读取末页](ACTIVE_TASKS/TASK-002-migration.md#excel-首次读取末页)记录分块解析与源码对照。[免安装版验收](ACTIVE_TASKS/TASK-002-migration.md#分块读取成品验收)已核对异常工作簿恢复、连续百万行表、240 轮往返和八页导航。

2026-12-29 TASK-002 [长表优化成品实测](ACTIVE_TASKS/TASK-002-migration.md#长表优化成品实测)对照两个 Windows 包的完整响应，并区分首次进入末页、连续操作和返回首页。[计时和范围](../06-testing/VALIDATION.md#长表翻页计时)

2026-12-29 TASK-002 [019da4c 实窗和安装验收](ACTIVE_TASKS/TASK-002-migration.md#随包自检的实窗和安装验收)已核对免安装和安装版报告、九项安装生命周期和数据保留。

2026-12-29 TASK-002 [结果预览行翻页](ACTIVE_TASKS/TASK-002-migration.md#结果预览行翻页)记录长表首末页、工作表切换、列数保持、文件变化、窄窗口边界及后台耗时。[成品验收](ACTIVE_TASKS/TASK-002-migration.md#表格翻页成品验收)通过 48 次往返、旧版首屏及隔离安装升级检查。

2026-12-29 TASK-002 [同一模型切换输出](ACTIVE_TASKS/TASK-002-migration.md#同一模型切换输出)已核对免安装版八页入口和本机六列表头。混合输出沿用已校验的数据和图像，取消编辑保留原选择。切换到纯数据后，核对 101 行加载点、工作表及无图像输出。 [全套回归及续接](ACTIVE_TASKS/TASK-002-migration.md#归档与输出选择的整套回归)

2026-12-29 TASK-002 [成品归档验收](ACTIVE_TASKS/TASK-002-migration.md#成品归档验收)已核对 76b8c80 的 2 GiB 恢复、取消编号、双客户端中断和安装升级。[文件保护和读取次数](ACTIVE_TASKS/TASK-002-migration.md#恢复归档时的文件保护和读取次数)保留并发写入复现、分段同步和终态显示记录。

2026-12-29 TASK-004 [日志持续回放与成品验收](ACTIVE_TASKS/TASK-004-ui-interaction.md#日志持续回放与成品验收)完成阅读位置、选区、窄屏资源列、部署和全套回归。独立 Windows 及长期真实任务待验。

2026-12-29 TASK-002 [提交中断后的队列恢复](ACTIVE_TASKS/TASK-002-migration.md#提交中断后的队列恢复)完成旧版复现、前后台修复、211 项定向回归及 a365d56 五种恢复状态的原生验收。

2026-12-29 TASK-002 [多变量图像整理候选包](ACTIVE_TASKS/TASK-002-migration.md#多变量图像整理候选包)完成 dc7aec0 原生双动画输出、日志、逐帧核对、独立标识升级和中文安装向导测试。

2026-12-29 TASK-002 [多变量图像整理与取消](ACTIVE_TASKS/TASK-002-migration.md#多变量图像整理与取消)完成控制面修改、并发上限、两种图幅对照和取消检查。

2026-12-29 TASK-002 [预扫描候选包与整体验收](ACTIVE_TASKS/TASK-002-migration.md#预扫描候选包与整体验收)记录 52ce77a 原生窗口、双模型强制重扫和复用、三种分组色标、中文安装向导及升级卸载。 [全套回归](ACTIVE_TASKS/TASK-002-migration.md#回归与准确续接点)及 Qt 回滚启动通过。

2026-12-29 TASK-002 [多变量预扫描与失败重试](ACTIVE_TASKS/TASK-002-migration.md#多变量预扫描与失败重试)完成双模型、两条读取路径、故意失败及 711 项回归。

2026-12-29 TASK-002 [截面报告成品核验](ACTIVE_TASKS/TASK-002-migration.md#截面报告候选包与原生窗口)和[同批自选三类输出](ACTIVE_TASKS/TASK-002-migration.md#自选数据静图与动画同批输出)完成开发机测试，覆盖两份真实 ODB 副本、两次隔离窗口和四种双模型请求。

2026-12-29 TASK-002 [首次截面计算](ACTIVE_TASKS/TASK-002-migration.md#首次截面计算与原生报告对照)记录逐截面计算和原生报告、计时、分段误差与自动回退。已完成源码实测及 697 项回归，待验证候选包。

2026-12-29 TASK-002 [工程表候选包与原生窗口](ACTIVE_TASKS/TASK-002-migration.md#工程表候选包与原生窗口)通过八页导航、本机行刷新、单模型四项自选和两模型工程表对照。已核对完整结果复用与真实截面计算日志。

2026-12-29 TASK-002 [工程表按需计算与完整结果复用](ACTIVE_TASKS/TASK-002-migration.md#工程表按需计算和完整结果复用)已完成源码双模型对照与 663 项相关测试。下一项为候选包和原生窗口验收。

2026-12-28 TASK-002 [首次绘图候选包与全量回归](ACTIVE_TASKS/TASK-002-migration.md#首次绘图候选包与全量回归)记录八页切换、本机资源行、按变量输出与调速、两模型重新提取及复用数值重绘。通过 1,686 项及 13 个子检查，另测原生 Qt 启动 1 项。

2026-12-28 TASK-002 [首次绘图的帧查找与校验](ACTIVE_TASKS/TASK-002-migration.md#首次绘图的帧查找与校验)（F020、F022、F030）记录两模型逐项计时、全量与自选图像对照。[绘图日志](../repowiki/postprocessor.md#怎样看首次绘图的耗时)

2026-12-28 TASK-002 [图像复用候选包与 WinUI 调速](ACTIVE_TASKS/TASK-002-migration.md#图像复用候选包与-winui-调速)完成成品窗口 25 到 37 帧/秒调速、两模型跨后台复用、不可表示的过短时长拦截及文件核对。

2026-12-28 TASK-002 [图像复用与改速实测](ACTIVE_TASKS/TASK-002-migration.md#图像复用与改速实测)（F020、F022、F030）记录源码七组对照及 PNG、GIF 验证。参见[实现](../03-features/POSTPROCESSING.md#图像复用与-gif-改速)。

2026-12-28 TASK-002 [预扫描复用候选包与原生实测](ACTIVE_TASKS/TASK-002-migration.md#预扫描复用候选包与原生实测)记录三次双模型请求及从 WinUI 勾选到两份工作簿的验证，列出对应的进程退出和文件校验记录。

2026-12-28 TASK-002 [自选变量预扫描复用](ACTIVE_TASKS/TASK-002-migration.md#自选变量预扫描复用)（F017、F020、F022、F030）完成源码版回归、加载点和历程补读、分组静图及强制重扫比对。[实测数据](ACTIVE_TASKS/TASK-002-migration.md#双模型分组对照)

2026-12-28 TASK-002 [结构提速候选包](ACTIVE_TASKS/TASK-002-migration.md#结构提速候选包)记录代码提交、随包清单及双模型实测。

2026-12-28 TASK-002 [结构读取提速与单次重扫](ACTIVE_TASKS/TASK-002-migration.md#结构读取提速与单次重扫)（F016、F017、F022）已完成真实双模型及 WinUI 重连验证。[回归和续接](ACTIVE_TASKS/TASK-002-migration.md#扫描回归和续接点)

2026-12-28 TASK-002 [自选输出候选包验收](ACTIVE_TASKS/TASK-002-migration.md#自选输出候选包验收)记录源码版本、包内回执、耗时和独立环境待验项。

2026-12-28 TASK-002 [按变量自选输出](ACTIVE_TASKS/TASK-002-migration.md#按变量自选输出f030)（F030，联动 F017、F020、F021、F022）已完成本机双模型核心对照，待独立环境验收。[使用手册](../repowiki/postprocessor.md#按变量选择数据静图和动画) · [接口](../api-contract.md#自选输出变量)

2026-12-23 TASK-002 [第三阶段实测](ACTIVE_TASKS/TASK-002-migration.md#第三阶段实测)和[集成回归](ACTIVE_TASKS/TASK-002-migration.md#第三阶段回归与复现)通过。后续[提速与输出类型](../03-features/POSTPROCESSING.md#按变量输出f030)已优先实现变量选择。

2026-12-23 TASK-002 的[第二阶段真实环境验收](ACTIVE_TASKS/TASK-002-migration.md#第二阶段真实环境验收)已完成约定的本机、隔离 SSH 和实际节点只读检查。[第三阶段性能与并发](ACTIVE_TASKS/TASK-002-migration.md#第三阶段性能与并发)已实现 F004/F005、F021、F016/F017/F020/F022 三项变更。另见[计算资源行刷新与表头](ACTIVE_TASKS/TASK-002-migration.md#计算资源表头和刷新f007f008)。

2026-12-22 TASK-002 的[第二阶段长任务与恢复](ACTIVE_TASKS/TASK-002-migration.md#第二阶段长任务与恢复)已完成 F016/F022 结构扫描进度与续读、F010 远端异常回执和 F022 分组日志恢复。已核对当前 1,543 项 pytest 用例的通过记录、原生界面及本机结构扫描。远端故障使用模拟服务器，尚未做 P1 重新打包后的独立环境验证。

2026-12-22 TASK-002 的[第一阶段可靠性修复](ACTIVE_TASKS/TASK-002-migration.md#第一阶段可靠性修复)已完成开发、隔离验证和[本机真实环境验收](ACTIVE_TASKS/TASK-002-migration.md#第一阶段真实环境验收)。四项 P0 的初始证据见[项目代码审查与复现记录](ACTIVE_TASKS/TASK-002-migration.md#代码审查复现记录)和[开发路线](../02-architecture/SYSTEM_ARCHITECTURE.md#代码审查与开发路线)。

F017/F020/F022 的 D1000 原队列已发出取消请求。GJA-13 的 U100D、U40D_V20D 已按原组色标单独交付，分组云图、两份工况表和模型历程已回读。[D1000 工程提取与截面积复核](ACTIVE_TASKS/TASK-001-postprocessing.md#d1000-工程提取与截面积复核)

F022 的模型工具栏、分组右键、时间戳以及八个 GJA 模型的 65 分钟运行记录见[现场预扫描与模型操作](ACTIVE_TASKS/TASK-001-postprocessing.md#现场预扫描与模型操作)。

打开结果提取器的操作见[使用手册](../repowiki/user-guide.md#odb-后处理)。2026 年 12 月 3 日对最新版的检查见[两份工程的发布结果与组色标](ACTIVE_TASKS/TASK-001-postprocessing.md#60b4882-成品的工程提取与组色标)。

F001/F004/F005/F012/F013/F022 的启动、收尾及故障恢复见[后台启动和任务收尾的存盘开销](ACTIVE_TASKS/TASK-002-migration.md#后台启动和任务收尾的存盘开销)。数字框的第 2 款布局和第 3 款浅底按钮见[正式窗口截图](../repowiki/images/queue-parallel-limit.png)。

`11f5550` 的使用说明已按失败作业的实际恢复顺序随包验证。两端界面和正式后台的检查见[失败后在原行重试](ACTIVE_TASKS/TASK-002-migration.md#ssd-同名输入及前置文件)，浅底加减键与八页复验见[正式窗口](ACTIVE_TASKS/TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)，安装及升级见[开发机实测](../05-development/INSTALLATION.md)。

F003/F005 验收记录列出了 SSD 工作目录已有不同内容的同名文件时，两代界面的启动行为与重试步骤。[SSD 同名输入及前置文件](ACTIVE_TASKS/TASK-002-migration.md#ssd-同名输入及前置文件)

F003/F004/F005 已核对新建作业、队列及概览的阶段 4 项目。Windows 子进程的四组启动参数、两套前端和反序 24 层依赖的计时见[本机草稿、命令与失败依赖](ACTIVE_TASKS/TASK-002-migration.md#本机草稿命令与失败依赖)。队列文件占用及控制子进程的退出状态见[真实窗口与写入测试](ACTIVE_TASKS/TASK-004-ui-interaction.md)。阶段 5 的最新进展见[作业概览恢复归档](ACTIVE_TASKS/TASK-002-migration.md#在作业概览恢复中断的归档)。

F014/F020/F022 已用旧版实际创建的五个组验证含分号组名的恢复。WinUI 通过组名分别提交两个真实队列，已核对成员和云图上下限。[恢复及提取记录](ACTIVE_TASKS/TASK-001-postprocessing.md#完整组名的恢复和提取)

`bba95d9` 的八页导航、数字框交互、原生控件、完整回归及安装记录见[成品验收](ACTIVE_TASKS/TASK-002-migration.md#含分号组名版本的成品验收)。

F014/F020/F022 的旧版工程导入已核对首次读取、手动确认、取消、缺席成员返回、实际提取和原文件摘要。[操作及回执](ACTIVE_TASKS/TASK-001-postprocessing.md#从-pyside-恢复旧工程)

`741dc4e` 成品的八页导航、正式工具栏图像、开发机回归见[窗口验收](ACTIVE_TASKS/TASK-002-migration.md#旧后处理工程的窗口验收与回归)。上一版 `d427a9a` 的开发机安装升级及分组对照另有[历史记录](ACTIVE_TASKS/TASK-002-migration.md#独立模型和对比组的前端对照)。

F014/F022 已核对大目录反选、正常关闭、新目录默认独立和历史工作区顺序。F017/F020 已用两代前端核对失败重试、数值输出和云图调色板差异。[选择与关闭](ACTIVE_TASKS/TASK-001-postprocessing.md#批量选择与关闭期间的保存) · [分组顺序](ACTIVE_TASKS/TASK-001-postprocessing.md#新发现的模型及历史工作区顺序) · [颜色复验](ACTIVE_TASKS/TASK-001-postprocessing.md#云图颜色与导出调色板)

F017/F020/F021/F022 的双模型分组提取、统一色标、20 个动画和结果实窗逐格核对已完成。[两份工程的输入、输出及复核记录](ACTIVE_TASKS/TASK-001-postprocessing.md#正式窗口双模型分组提取)

F020/F022/F025 的 GIF 时长小数步进、工作区保存和八份双模式动画实测见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md#gif-时长输入与工程动画)。

成品 `d182781` 的 F014 超时查询、跨后台恢复、并发目录发布与中断验收已完成。高于本机版本的 ODB 样例仍待实测。[检查回执与续接点](ACTIVE_TASKS/TASK-001-postprocessing.md#兼容性检查超时和中断恢复) · [八页导航、安装及回归](ACTIVE_TASKS/TASK-002-migration.md#d182781-成品八页导航及回归)

成品 `273d867` 的八页导航顺序、原生 Qt 回滚窗口及 1335 项回归见[成品核对](ACTIVE_TASKS/TASK-002-migration.md#273d867-成品八页导航及回归)。

单目录索引后台继续、重开窗口的进度反馈及发布计数见 [F021 验收](ACTIVE_TASKS/TASK-001-postprocessing.md#单目录索引在关闭前台后继续运行)。使用 Abaqus 2025 实测已有五种兼容性状态，详见 [F014 回执](ACTIVE_TASKS/TASK-001-postprocessing.md#真实-abaqus-2025-兼容性状态)。

成品 `73d4711` 的整队取消、外部进程保留、重启后重复确认见[正式队列实测](ACTIVE_TASKS/TASK-002-migration.md#从作业菜单或正式队列终止整队)。最小窗口和两端浅底按钮见[工具栏测量](ACTIVE_TASKS/TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)。安装器的同名进程复查及后台断线补读分别见[安装位置检查](ACTIVE_TASKS/TASK-002-migration.md#安装器复查同名进程的位置)和[事件重放](ACTIVE_TASKS/TASK-002-migration.md#本机后台的监听范围与事件重放)。

前版应用提交 `175e683` 的 1318 项回归、9 个子检查及原生 Qt 回滚入口见[本版回归](ACTIVE_TASKS/TASK-002-migration.md#175e683-成品与回归)。正式队列窗口的浅底按钮图见[截图与测量](ACTIVE_TASKS/TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)。

F005/F010 作业概览的展开菜单、同名选择、后台增删和日志选区见[下拉列表与轮询](ACTIVE_TASKS/TASK-004-ui-interaction.md#作业概览的下拉列表与轮询)。F014 单个 ODB 的大小、本地修改时间及路径展示见[后处理说明](../03-features/POSTPROCESSING.md)。

成品 `cf58e9e` 的完整回归、独立 Qt 窗口和安装检查见[本轮回归](ACTIVE_TASKS/TASK-002-migration.md#cf58e9e-成品与回归)。迁移前后的 ODB 发现顺序及三个作业入口分别见[发现规则](ACTIVE_TASKS/TASK-002-migration.md#迁移前后发现-odb-的顺序)和[作业定位](ACTIVE_TASKS/TASK-002-migration.md#从三处作业入口定位-odb)。

最新迁移验证涵盖[旧版新建及合并设置](ACTIVE_TASKS/TASK-002-migration.md#pyside-保存的本机设置与-winui-草稿)、[服务器配置往返](../03-features/REMOTE_TRANSFERS.md#旧版保存的服务器配置f008)、[顶栏菜单访问键](ACTIVE_TASKS/TASK-004-ui-interaction.md#四组菜单的键盘访问)和[模型索引损坏后的直接浏览及重建](ACTIVE_TASKS/TASK-001-postprocessing.md#从模型直接浏览并重建索引)。

前版 `cf58e9e` 免安装程序与 1700 个文件的清单见[Windows 发布构建](../05-development/RELEASE.md)，从 `2c06b77` 升级及八项安装生命周期见[开发机安装实测](../05-development/INSTALLATION.md)。上一版的结果图双启动及历史索引兼容记录见[TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)，GJB-16 两条中断记录在成品重开的结果见[TASK-002](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--合并回执已经出现时后台退出)。

F013 大文件最终发布步骤的两次中断和重开见[合并回执与实际目标](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--合并回执已经出现时后台退出)。F021 单目录建索引时的取消、选区、预览及磁盘耗时见[刷新已有索引](ACTIVE_TASKS/TASK-001-postprocessing.md#刷新索引时保留文件列表与预览f021)。

F021 旧索引互读、同目录跨进程争用与写入中断见[索引兼容性](ACTIVE_TASKS/TASK-001-postprocessing.md#迁移前结果索引的互读与写入恢复)。F022 组内顺序与 F023 结果图的会话结束、恢复和正式保存见[编辑器实测](ACTIVE_TASKS/TASK-001-postprocessing.md#组内顺序与结果图的会话结束恢复)。

当前正式队列页的浅底减加键尺寸和数字居中见[工具栏实测](ACTIVE_TASKS/TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)。`2c06b77` 的 1300 项回归、9 个子检查及 PySide 原生启动结果见[本版成品回归](ACTIVE_TASKS/TASK-002-migration.md#2c06b77-成品回归)。上一版的八页草稿绑定及超时后复测另有[历史记录](ACTIVE_TASKS/TASK-002-migration.md#328ad47-成品与回归)。

成品 `328ad47` 的 1699 项文件核对和恢复上次浏览位置的记录见[Windows 发布构建](../05-development/RELEASE.md)。从 `cbe221e` 升级、八项安装生命周期及外层测试配置不受影响的复测见[安装与卸载](../05-development/INSTALLATION.md)。最后一次带历史的 GJB-16 工程合并及在 N06 窗口重开记录见[迁移任务](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--gjb-16-三级结果链保留接触历史)。

作业概览在远端记录写入期间保留日志与选区，实窗见 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md#作业概览在远端记录写入期间更新本机日志f005f010)。GJB 状态表的中文编码和文本截断、正式成品中管理分组与图例范围的会话结束恢复见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。

F001/F004 空配置首次启动、首条记录写入和已有库恢复见[空历史与首次业务写入](../06-testing/VALIDATION.md#空历史与首次业务写入)。

远端提交超时后的重开与核对见 [F010 远端作业](../03-features/REMOTE_JOBS.md)。GJB-16 三阶段生产批次的场帧与原始接触历史核验见 [F013 工程实测](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--gjb-16-三级结果链保留接触历史)。结果浏览在慢启动检查点恢复子目录的基线与修复见 [F021 实窗](ACTIVE_TASKS/TASK-001-postprocessing.md#结果浏览慢启动期间保留直接浏览目录n08f021)。首次从源码启动见[仓库 README](../../README.md#第一次启动)。

F001 在草稿文件被占用、取消或确认系统会话结束，以及应用重开时的结果见[关闭与草稿恢复](ACTIVE_TASKS/TASK-002-migration.md#窗口关不掉或系统结束会话时的草稿)。

F021 的多工作表预览见[后处理任务](ACTIVE_TASKS/TASK-001-postprocessing.md)。运行中队列的菜单与页面对照见[界面交互](ACTIVE_TASKS/TASK-004-ui-interaction.md#运行中队列的菜单与页面命令)。三目标合并在关闭前台、重开和后台中断后的实际恢复见[迁移任务](ACTIVE_TASKS/TASK-002-migration.md#多分支合并的前台关闭与后台恢复)。

逐帧核对两组工程 GIF 的颜色、时间与进程内存，以及有筋、无纵筋工作簿的说明和单元格对照见[后处理任务](ACTIVE_TASKS/TASK-001-postprocessing.md#工程-gif-逐帧编码及工作簿配筋说明)。

本轮队列终态恢复与 GJB-16 三级重启动链见[迁移任务](ACTIVE_TASKS/TASK-002-migration.md)。内部索引只读诊断、万级记录分页与 Windows 发布冲突见[结果浏览任务](ACTIVE_TASKS/TASK-001-postprocessing.md#已建索引的分页内存与只读诊断)。后处理工程菜单与普通标签的返回行为见[原生交互任务](ACTIVE_TASKS/TASK-004-ui-interaction.md)。

F020/F022 在云图像素与毫米之间切换、已有目录尺寸恢复及 GIF 草稿的验收见[后处理任务](ACTIVE_TASKS/TASK-001-postprocessing.md)。

真实 CAE 对均匀应力 C3D8 的三向斜截面，以及力、弯矩和形心的解析核验见[斜截面记录](ACTIVE_TASKS/TASK-001-postprocessing.md#均匀应力实体的三向斜截面)。

F009 远端文件选择、连接切换及本机保存行为见[迁移任务](ACTIVE_TASKS/TASK-002-migration.md#选定服务器与下载目标)。F021 结果页切换时保留文件选区、预览、页码和目录草稿，以及系统目录选择器的实际操作见[后处理任务](ACTIVE_TASKS/TASK-001-postprocessing.md)。

结果浏览页的全范围排序与分页见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。计算资源页的在线筛选、轮询和私钥选择见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md#资源筛选和私钥选择)。

F013 合并覆盖遇到输出占用，以及释放占用后重新预览、重试的结果见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--odb-合并发布时目标被占用)。

F005 作业概览的 STA 增量表、读取范围、工程日志重放及原生滚动、选区检查见 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md#2026-11-28--本机作业的-sta-增量与固定表头)。F026 免安装程序的运行库加载来源见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--随包运行库的实际来源)。

新配置首次建库的启动计时、慢写期间的超时及隔离复测，见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md)。结果浏览中途切页与重连后取消，以及旧版 ODB 从写入临时文件到新版就位的中断核对，见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。

F021 根目录和对比组补建索引、F022 未确认参数恢复以及旧版 ODB 写入中断的证据见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。F011 真实工程的重启动依赖图见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md)。

F001/F004/F005 的后台启动、队列随写入刷新和操作历史创建，以及 F008 的传输切页与重试，见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--队列自动刷新后台启动及传输切页)。

前一版完整运行中的两处超时、独立复测与命令参数测试的回执修正见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--850f753-最终回归与命令参数回执)。

F014/F015 用官方 2021 样例在 WinUI 完成兼容性检查、预览、取消、确认升级及数值对照，并验证文件占用后重试和重命名前中断后重开。[样例与检查记录](ACTIVE_TASKS/TASK-001-postprocessing.md#2026-11-28--官方-2021-odb-的原生升级)

F008 断线资源清除和已保存服务器换钥复核的实现、隔离 SSH 实测及 WinUI 操作见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md)。

F005 工程日志滚动超过后台缓冲后仍能复制当前选区与切换作业的实测，见 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md)。F021 已索引 CSV 的系统回收、还原及重建索引见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。

F026 普通向导安装时逐文件弹错及其修复见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md)，可用候选及对应版本见[安装说明](../05-development/INSTALLATION.md)。

F021 大目录直接浏览页与 12,000 个文件的前后对照见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。

F011 的图谱缩放、依赖校验失败后在原框修改和选中节点已删除时的处理见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md)。F021 的大文件导出取消、部分失败和重试见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。

F029 八页右下角通知、F004 编辑弹窗折叠时的位置以及 F025 最终数字键和说明图标归入 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md)。

F021 缺少有效索引时的直接浏览、导出和目录恢复见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。

F004/F025 的候选和正式作业编辑、批量目录设置、编辑框和工具栏外观归入 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md)。[操作手册](../repowiki/user-guide.md#作业队列)说明单行选中与批量勾选的区别。

F017/F020 混凝土损伤缺失与实测零的区分、GJA 两帧自重步的分组出图和 CSV 核验见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。F004 使用正式目录包重验两表各 40 行的显示，见 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md)。

F022 组间执行顺序的设置、草稿和入队顺序归入 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。F005/F009/F010 历史作业的原服务器归属、目录浏览与输出下载归入 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md)。

11 月 27 日的 Windows x64 候选取自 `9d862b5`。F004 的浅色和深色队列示例已收入[使用手册](../repowiki/user-guide.md#作业队列)，两表各 40 行的原生滚动验收见 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md)。F026 的目录包、从 `98d1bc7` 升级和卸载实测见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md)。

F013 手工合并在真实 restartJoin 运行期间取消，确认无半成品、源文件完整。停止按钮的受理前状态及全量测试记录见 [TASK-002](ACTIVE_TASKS/TASK-002-migration.md)。

F021 的次页筛选及所选导出已在 508 文件的原生页面测试通过。F022 指定 B 组实际出图已从 CAE 的静态与动画视口读回手动范围 1–31。[工程和页面验收](ACTIVE_TASKS/TASK-001-postprocessing.md)

F022 的指定组、独立模型与批量运行已用同一对 GJA/GJB 生产请求核对。成员顺序、云图色标及追加去重的实际证据见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。

F022 的多模型参数对照、稀疏草稿恢复、空组创建与保留归入 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。该记录给出 GJA/GJB 的实际参数和帧序号、64 模型分页与 300 模型草稿的验收，以及解锁桌面后的检查顺序。

F022 分组运行、待办编辑、取消后续行、后台接回及 GJB 工程回执见 [TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md)。[用户使用说明](../repowiki/postprocessor.md)列出各按钮的作用以及重开时的核对步骤。

11 月 24 日晚的续接入口：[TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md) 记录新建作业的保留、清空、保存受阻和实际入队；[TASK-002](ACTIVE_TASKS/TASK-002-migration.md) 记录重启动依赖及发行验证；[批量合并](../03-features/ODB_RESULT_BATCH.md) 记录两阶段原生执行；[TASK-001](ACTIVE_TASKS/TASK-001-postprocessing.md) 记录实体截面、索引及切换已发布目录。用户最新反馈的浅色行列线以及长名对齐的实测也在 TASK-004。

11 月 24 日的目录包 `b4a1453081df` 和安装候选 `69f4b496676b` 含分组队列，源提交 `b85c24b`。目录包 `15bec5c3e691` 已实测两表各 40 行的对齐和分隔线，详见 [TASK-004](ACTIVE_TASKS/TASK-004-ui-interaction.md)。[历次包的实际校验](../05-development/RELEASE.md)

当前验收受阻（2026-11-20）：N08未提交目录保持123和显式读取新目录显示999已有用户证据，刷新期间的界面保持仍待确认。恢复后连续三轮点击失败，当前cua_repl也未恢复；近两次续接无新通过项。234192/窗口7078082及后台219004/227524仍在，保持当前目录和已有人工问题。准确续接见TASK-001顶部，完整范围与未具备环境见TASK-002顶部；未完成迁移，后续历史记录不代表当前进程状态。

2026-11-19 23:31用户接续：已按要求重开最新0aba结果浏览窗口1706436/前台32412，读取新测试“当前结果”4节点；“待读取结果”为同级测试文件夹，旧截图的fixture不是本次目录。准确回执与下一操作见TASK-001顶部，整体原生验收状态未改变。

当前受阻：完整目标仍保留，桌面点击/重新激活在连续至少三轮核对中失败；本轮旧窗口仍可读但未连接远端，新版前台已不存在。独立Qt回滚启动1项通过，结合上一轮1085项及9子检查，不能再以重复自动检查替代原生业务、目标机和负责人对等确认。准确命令、工具错误、进程和恢复条件见TASK-002顶部。

最新自动回归：2343765源码（应用负载1d3c981）1085项及9项子检查通过，840.76秒；原生Qt启动本轮未执行，完整WinUI交互仍待。队列局部刷新实现已再次核对，未重复修改。结束后新前台212240已不存在，其后台219004仍在，旧9528仍在；不把未观察的退出记作通过。准确命令、产物与续接见TASK-002顶部，下方窗口信息保留原观察时间点。

最新原生接续：0aba窗口2164996（前台212240/后台219004）已加载测试结果4范围节点，点击/激活仍受阻，保留G盘独立profile等用户核对CSV/目录提示。两个加号候选及导出目录已准备；准确进程和唯一待反馈问题见TASK-001顶部，八页执行要求见[原生验收步骤](../06-testing/NATIVE_ACCEPTANCE.md)。没有重复打包或求解。

本轮开发：F021已修复大Excel共享文本预览内存与目录草稿混用，26项预览/HTTP、40项界面/正式客户端HTTP、11项目录及实际导出检查和构建通过；已随1d3c981推送并进入完整0aba/安装9a，新增11项冻结HTTP通过，原生交互仍待，详见TASK-001顶部。完整迁移目标未缩小，下方保留既有发布证据。

此前队列交付：F004局部刷新已进入干净6b4ade1完整e658a77e8d53和安装候选1fff69dedb9b；F026同负载测试身份安装生命周期aa87c2237002的8步通过，升级/卸载保留实际数据库及用户文件、无测试登记/进程残留，详见TASK-002顶部。正式标识未安装、NotSigned；原生业务和无SDK目标机仍待。队列源码34项客户端断言、两项真实HTTP及103项回归保留TASK-004记录。

此前工作：F009/F023传输状态读取与页面观察修复随5e4ebbb推送，6项客户端、真实HTTP保持原传输、99项相关检查与构建通过，后续完整候选继续包含此修复。原生切页、现有表单/队列确认仍待，历史记录见TASK-002。

此前9a09972完整555b的服务器表单、队列选区/扫描闪烁、Abaqus名称修复通过54项生产控件、211项回归及包内检查，实际窗口确认待反馈。2c18包10项真实SSH传输、简单实体三级串联及合并校验取消/退出均有证据。无开发环境目标机暂无；总体迁移未完成。

最新补验：555b包的真实GJB单步及三级小模型批量，在真实Abaqus校验进程仍存活时后台崩溃，恢复不重放、不发布、保留旧目标和现场，三次启动记录一致；批量第二阶段未提交。全部本次进程已结束。见TASK-002顶部，不能扩展为其他中断时机或原生页面验收。

编号固定。以下是本次建立的交接任务，不追认所有历史聊天为已经完成的任务。历史证据保留在迁移合同与 RepoWiki。

此前各阶段的实现、失败和精确测试回执统一保留在 TASK-002；此索引只列当前状态，不把历史候选写成新的下载入口。独立配置、CPU 恢复、结果初态及发布资源修复的源码和测试由功能索引定位。

| ID | 任务 | 状态 | 关联功能 | 说明 |
|---|---|---|---|---|
| TASK-001 | 优先恢复结果提取与结果查看 | F020 同组色标、双模型 GIF 两种模式已复核（11 月 18 日），F021分页和宽表已验证；结果选择崩溃已修复，单CSV预览/导出/退出已确认，其他业务交互待验 | F014–F022 | [准确记录](ACTIVE_TASKS/TASK-001-postprocessing.md) |
| TASK-002 | 完整迁移、性能、界面与文档发布 | 开发与验收继续进行。八个页面、安装、独立目标机及远端特殊工况分别登记 | F001–F030 | [范围与顺序](ACTIVE_TASKS/TASK-002-migration.md) · [交付核对](../06-testing/COMPLETION_AUDIT.md) |
| TASK-003 | 建立功能定位和持续维护交接体系 | 本次建档完成；后续维护持续执行 | F001–F024 | [文档记录](COMPLETED_TASKS/TASK-003-documentation.md) |
| TASK-004 | 日志选区、数字输入、参数说明与窗口布局 | 队列表格列线/对齐、日志拖选跨刷新和服务器表单已获得实际窗口证据；跨屏与工程负载继续验证 | F001/F002/F003/F004/F005/F007/F008/F022/F025 | [准确记录](ACTIVE_TASKS/TASK-004-ui-interaction.md) |

每完成一个功能先更新相关任务和功能说明，再改变任务状态。最终完成的任务移入完成任务目录并更新链接；跨越后续开发的文档维护要求不会随本次建档交付结束。
