# TASK-002：后续迁移、完善与整理

## 重启动队列读取准确续接点

2026-12-30，`GPTWork/restart-snapshot-1230/before/observations.json` 记录两项作业中一项重启动。暂移隔离队列文件后，作业和资源接口返回 500，图谱误报 0 个节点，预览和用旧预览请求新批次均报 404。改由[实例队列服务](../../03-features/LOCAL_SCHEDULING.md#队列来源一致性)读取正式作业，保留离线按路径读取入口。`after/observations.json` 中五处均返回队列不可读，原文恢复后图谱和预览有效。有效空列表仍清空图谱。两次检查都未产生合并输出。回归覆盖仅由图谱或预览先看到文件、调度锁占用及新批次拒绝旧预览。隔离路径下 `back1` 146 项、`shell1` 65 项通过，`build1/build.log` 发布成功。补充投影字段及依赖列表独立性测试后，`scope2` 8 项通过，其中 7 项已在 `back1` 中运行。另有后处理选择及复用 `outputs1` 211 项通过。

已完成 [35a919c 三轮原生窗口](../../06-testing/VALIDATION.md#35a919c-重启动图谱及队列恢复)、[开发机隔离升级与卸载](../../05-development/INSTALLATION.md#开发机候选包-35a919c)和[随包数据预扫描](../../06-testing/VALIDATION.md#35a919c-多节点集合与加载点对照)。无测试进程待接管，六个过程脚本移入 `GPTWork/Temp/restart-snapshot-1230-tools` 并核对摘要。保留各次原始回执，脚本为第三次窗口检查时的版本。下一步可核对已打开的合并页在源作业发生有效修改时，旧计划拒绝执行后能否直接重新预览。正式切换仍须完成[迁移验收清单](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

## 等待组编辑状态准确续接点

2026-12-30，针对 [254e2b2 排序时组已启动](#254e2b2-输出自选准确续接点)，将目标计划的身份、版本、运行状态及设置检查提取到 `OdbPendingGroupEdit`。提交前和版本冲突后继续复核，队列更新事件也能向窗口提供原因。未新增后台锁或推迟调度。[编辑期间的调度变化](../../03-features/POSTPROCESSING.md#编辑期间的调度变化)说明行为边界。[888fe59 的七组验收](../../06-testing/VALIDATION.md#888fe59-等待组启动时的三个编辑窗口)通过。三个窗口均在目标组启动后显示提示、禁用提交。已核对提前保存的成员顺序、未提交的修改未进入请求、14 个目录的工作簿和全部图像。对应[开发机安装升级](../../05-development/INSTALLATION.md#开发机候选包-888fe59)九步通过。四个过程脚本已按摘要移入 `GPTWork/Temp/pending-editor-1230-tools`。窗口、后台与测试安装均已退出。后续重启动链的队列读取已在[本次验收](#重启动队列读取准确续接点)核对。

## 254e2b2 输出自选准确续接点

2026-12-30，N07、F030 的[两模型三批复验](../../06-testing/VALIDATION.md#254e2b2-按变量输出实测)核对 17 个目录。原生窗口选择数据、静图、GIF 后，实际输出与预期一致。首轮 `members.py` 在 `queued reversed` 等待超时，先检查 `finished.json` 和进程后确认队列已结束。第二轮 `pair.py` 将两批串行执行，避免等待组被启动影响输出切换。首版 `verify_outputs.py` 假定纯数据目录也有绘图元数据，改成查成员清单、输出配置、公共表格及无图像条件后通过。原生窗口和所属后台均已退出。13 个过程脚本按摘要归档至 `GPTWork/Temp/resource-count-1230-tools`。

`tests/winui_postprocess/OdbPostprocess.Tests.csproj` 在同一 G 盘临时根下 Release 构建零警告、零错误，运行通过。`QueuedGroupSessionChecks.cs` 已验证目标组运行中时拒绝发送、无关组前进后可更新版本以及不重复未知结果的请求。见 `postbuild.log`、`post-host.log`。旧版 `failure-tree.txt` 仅记录队列完成后的窗口，未核实当时的瞬时提示。新版改为在编辑窗口内持续显示原因，已完成上节验证。保留既有[等待组编辑成功记录](../../06-testing/VALIDATION.md#应力静图与位移动画)，本次不将首次脚本超时计为排序成功。

## 本机资源与队列完整性

2026-12-30，固定本机采样线程，短时间内复用硬件读数，队列仍逐请求核对内容。已知队列消失时作业页和资源页报告不可读，同一后台的写事务停止覆盖。重启动结果预览不再忽略队列解码异常。范围和复现数据见[本机资源采样](../../06-testing/VALIDATION.md#本机资源采样与异常统计)及[队列来源一致性](../../03-features/LOCAL_SCHEDULING.md#队列来源一致性)。G 盘 `GPTWork/resource-count-1230/control2` 的资源、队列、调度、重启动和批量结果 215 项通过，`host2` 的主机及 WinUI 103 项、`docs1` 的文档与发布检查 76 项通过。8 个变更 Python 文件的 Ruff 检查通过。[打包窗口](../../06-testing/VALIDATION.md#254e2b2-队列文件恢复)与[开发机九步安装验证](../../05-development/INSTALLATION.md#开发机候选包-254e2b2)已通过。队列缺失记忆局限于同一后台的作业队列服务。后续重点核对长时运行和重启动链直接读取丢失文件的行为。

## 跨页菜单轮询

2026-12-30，N02–N04。完成[队列菜单和服务器状态协议](../../api-contract.md#队列菜单与资源状态)与旧后台回退。已通过[三类读取性能对照](../../06-testing/VALIDATION.md#千行队列交替读取)及 134 项后台和客户端测试。另完成扩展回归 165 项、[原生跨页复核](../../06-testing/VALIDATION.md#1fcd866-跨页刷新)与[安装升级及卸载](../../05-development/INSTALLATION.md#开发机候选包-1fcd866)。准确续接点见 [TASK-004](TASK-004-ui-interaction.md#跨页刷新准确续接点)。

## 后处理工作区隔离

2026-12-30，N07，F022、F030。按[后处理目录切换](../../03-features/POSTPROCESSING.md#后处理目录切换)分开输入路径与已读目录，原列表上方提示切换尚未提交，可以还原。修正旧分组名、筛选词、强制重扫、已结束队列与同名模型跨目录误用。

### 工作区隔离准确续接点

记录位于 `GPTWork/root-switch-1230`。首次原生探测 `before-7721db79` 切换路径时自动化暂未取到输入框，改为等待控件可用。`before2-58496410` 在 9db0cff 独立包复现旧问题。开发版 `build1` 接 9db0cff 随包后台，在 `edit1-7f14ada1` 验证未提交、还原、无效目录、同目录刷新、甲乙往返、分别保存分组和方向。退出码均为 0，控制器、窗口、后台已退出，运行描述文件已移除。见[原生验收](../../06-testing/VALIDATION.md#同名-odb-跨目录切换)。

`logic2` 后处理 .NET 测试通过，含 16 项来源隔离与 16 项队列显示检查。WinUI 与相关后端回归 `regression` 通过 269 项。随后补充关闭时的分组输入保护和长路径悬停显示。调整后 `docs-ui` 通过 151 项（包含重复核验的 WinUI 测试）。

[2f7dcbb 独立包两次正式提取](../../06-testing/VALIDATION.md#2f7dcbb-分组发布位置)已通过。记录在 `GPTWork/root-switch-1230/frozen-21eb6bba`。原生控制器、应用和控制面均确认退出，运行描述文件已移除。[隔离升级与八页自检](../../05-development/INSTALLATION.md#开发机候选包-2f7dcbb)通过。9 份临时测试脚本已按摘要迁入 `GPTWork/Temp/root-switch-1230-tools`。未更改用户模型和正式安装。

下一项可用[业务验收表](../../06-testing/COMPLETION_AUDIT.md#业务验收)核对 N02、N03、N04 联动时的性能与交互，优先复用隔离后台和已有作业记录，分开记录模拟负载与现场证据。未在本轮制造物理断网或启动新求解。

## 动画像素校验与加载点预设

2026-12-30，N07，F017、F020、F022、F030。按图宽调整 RGBA 摘要每次处理的行数，保持旧版图像摘要兼容，首个不一致的播放帧即报告。输出选择支持三个方向的 U 和 RF 成对替换，主按钮仍选方向 3，极值列可整选。见[控件操作](../../repowiki/postprocessor.md#按变量选择数据静图和动画)和[实测结果](../../06-testing/VALIDATION.md#gif-像素校验与方向选择)。

### 动画像素校验准确续接点

`GPTWork/gif-verify-1230` 存放本轮记录。首次读取上轮隔离输出被沙箱拒绝，授权后仅复制五份测试 GIF 与清单并核实图像摘要。初次 pytest 列出了不存在的 `test_gif_playback.py`，未执行用例。按索引改用 `test_animation.py` 及 `test_render_reuse.py` 等实际套件，`focused-real` 通过 247 项。四轮旧版文件交替校验均通过。原生检查详见 [TASK-004](TASK-004-ui-interaction.md#方向预设与极值列)。 后处理、分组接口、旧入口及 WinUI 回归 `backend-regression` 通过 1,458 项。文档、安装清单和 README 通过 76 项。

[9db0cff 独立包控制面与出图](../../06-testing/VALIDATION.md#9db0cff-加载点方向和动画校验)覆盖 4 批数据与 4 批图像。按方向提取与强制重读对比 222 个分量值一致。4K 逐帧校验中位数缩短 24.5%。另读回 5 份旧动画。首次改速验收把两种尺寸的同名位移动画放入同一目录，测试在创建副本前被防覆盖断言拦住。已核实此前三个副本全部恢复原摘要，随后按分辨率分目录复测全部 5 份，见 `retime-proof.json`。

[目录包](../../05-development/RELEASE.md#开发机候选包-9db0cff)和[开发机升级与卸载](../../05-development/INSTALLATION.md#开发机候选包-9db0cff)通过。三个测试控制面均空闲退出，临时脚本按摘要归档于 `GPTWork/Temp/gif-verify-1230-tools`。未移动 ODB，未替换正式安装。

[同一窗口验收](../../06-testing/VALIDATION.md#9db0cff-原生方向切换与资源刷新)通过。分离按钮、保存与取消、重开对话框、正式队列和磁盘发布按方向 2、1、3 连续执行。两份同源副本共 444 个加载点数值核对一致。直接在沙箱读取发布目录内的 `metadata.json` 报 PermissionError，随后以获准的只读方式核验输出并写入独立回执。记录目录 `native-axis-81d185dd`，桌面控制器 129372、WinUI 192256 和后台 184156 均已退出，三份过程脚本按摘要归档至 `GPTWork/Temp/gif-verify-1230-desktop-tools`。

两次完整重启后已核验同一目录的输出选择。第一次恢复方向 3，另存五个混合选项。第二次逐个核对十二个选项，并恢复测试前选择。原路径下 124 份文件的 SHA-256 不变。回执见同一目录的 `workspace-proof.json`。桌面控制器、窗口、后台进程两组分别为 179556、197096、196588 和 200132、62268、133672，均已退出。过程脚本存放在 `GPTWork/Temp/gif-verify-1230-reload-tools`。文档导航、安装清单和 README 复查通过 76 项，65 份文档内核对 2,707 处锚点。GitHub 主分支已核实先前的 `9db0cff`、`d38f85e` 和 `ae0843b`。下一项可验证切换不同根目录时的选择隔离。其他现场项目见[业务验收](../../06-testing/COMPLETION_AUDIT.md#业务验收)。

## 并行绘图与土体切片

2026-12-30，N07，F017、F020、F022、F030。修复单模型并行绘图时提前释放本模型 CAE、单个土体切片与桩身动画集中在一路，以及两路共用 GIF 编码线程时等待整个绘图阶段结束的问题。见[分配与取景](../../03-features/POSTPROCESSING.md#单模型并行绘图)和[操作说明](../../repowiki/postprocessor.md#单模型并行绘图)。

### 并行绘图准确续接点

[两份模型的串并行验证](../../06-testing/VALIDATION.md#并行绘图与土体切片核对)均使用 `GPTWork/hires-render-1230`。第一轮 `stop.py` 在取消后要求后台自身的控制台也立即退出，断言失败。核对 `stop/closed.json` 及记录的创建时间，后台正常关闭后 7 个进程均已退出。复测 `stopboth.py` 分开检查取消时的 CAE 与空闲关闭后的全部登记进程，核对两路确已写帧、动态调低上限和重试。 随后 `stop4.py` 验证 4K 交接过程中取消不会改动既有成果。相关后台均已按空闲协议关闭。

后处理、分组队列和 API、旧入口及 WinUI 回归通过 1,439 项，含模拟 4K 单线程时另一条绘图任务仍在运行的交接检查。文档导航、安装清单和 README 通过 76 项。五个 Python 文件通过语法和 Ruff 检查。测试记录见 `encoder-regression/result.xml` 和 `docs-code/result.xml`。

[独立包六对正式队列](../../06-testing/VALIDATION.md#4826f5d-并行绘图对照)均未命中缓存。1500 × 1000 三变量整批中位数缩短 18.2%，4K 两变量缩短 16.1%，峰值工作集分别增加约 193 和 475 MiB。4K 旧版回退到单进程，不能把差异都归因于编码交接。[目录包](../../05-development/RELEASE.md#开发机候选包-4826f5d)和[开发机隔离升级与卸载](../../05-development/INSTALLATION.md#开发机候选包-4826f5d)通过。12 个验收后台已核对退出，10 份过程脚本按摘要核对后移至 `GPTWork/Temp/hires-render-1230-tools`，未移动 ODB，未替换正式安装。下一项可测 4K 逐帧解码校验的耗时与内存，保留原有像素、顺序和时长核验。独立 Windows、真实 GPU/MPI 及网络异常仍按[业务清单](../../06-testing/COMPLETION_AUDIT.md#业务验收)执行。

## 静力场时间轴批读

2026-12-30，N07，F017、F020、F022、F030。此前即使批读加载点也需要为每帧打开原始对象取步内时间和增量。现将 CAE 实际保存时刻与同一 ODB 的收敛增量核对。按步回退，保留原始场、缺项及取消规则。适用范围见[功能说明](../../03-features/POSTPROCESSING.md#静力场时间轴批读)。不从描述文字推算时间。

### 静力场时间轴准确续接点

已完成[源码正式队列验证](../../06-testing/VALIDATION.md#静力场时间轴批读核对)。仅使用 `GPTWork/first-render-1230` 内的 G 盘副本和临时目录。单步、四步、含损伤的两版、混合选择共五批。四个控制面均按空闲协议退出，各有 `closed.json`。只读诊断发现原始帧序列不支持切片，按时刻逐个调用也仍消耗时间，故未采用。对照脚本读取数值目录时遇到沙箱权限不足，改为仅在隔离目录授权核对，见 `real-compare.json`。后处理、分组 API、旧入口及 WinUI 相关回归 1,429 项通过，文档、安装清单与 README 检查 76 项通过。修改文件通过 Python 3.10 语法检查，Ruff 与基线比较未新增告警。

[95ee74d 独立包四对强制重扫](../../06-testing/VALIDATION.md#95ee74d-首次提取对照)的帧目录和加载点中位数缩短 58.3%，整批缩短 10.7%。重复用同一输出目录时，已发布的公共数值仍会复用，最初的 `equal.py` 在第 158 行因验收假设有误而中止。已确认两版正常退出。改用 `fresh.py` 以空目录复测，八批都没有阶段缓存命中，工作簿与图像逐项一致。两份六步重启动验收仅只读访问 `GPTWork/odb-pass-1230/mixFast` 下已有隔离副本，新旧工作脚本输出逐项一致。四个 CAE 验收进程退出码均为 0。上述十个验收脚本已按摘要核对并归档至 `GPTWork/Temp/first-render-1230-tools`。测试记录与副本仍在原位。

[目录包](../../05-development/RELEASE.md#开发机候选包-95ee74d)和[开发机升级卸载](../../05-development/INSTALLATION.md#开发机候选包-95ee74d)已核对，未替换正式安装。下一步关注缺诊断记录的真实 ODB、损伤与土体切片的绘图耗时，独立 Windows 与真实 GPU/MPI 验收仍按[业务清单](../../06-testing/COMPLETION_AUDIT.md#业务验收)执行。

## 手动选帧与多变量取景

2026-12-30，N07，F017、F020、F022、F030。原先 CAE 从用户选中帧初始化，静图绘制后还会改变下一变量的取景依据。现在[按完整时间轴定位](../../03-features/POSTPROCESSING.md#改选静图帧后复用全程动画)，在静图输出后恢复该变量首个有效帧。控制面在数值发布后设置私有标记，逐路校验。修改手动选帧时仍核对完整时间轴、原始批次和选帧表。升级后因工作脚本签名变化需要重绘一次，公开协议和数值资产身份保持不变。

### 多变量取景准确续接点

`GPTWork/dual-speed-1230` 的 `source` 与 `multi` 共完成[九批源码验证](../../06-testing/VALIDATION.md#手动选帧与双动画取景)，两个验收后台正常退出。初步回归 `timeline-cases/result.xml` 166 项通过，随后增加恢复取景和并行回执用例。对照 d23d9f1，10 个 Python 文件的 Ruff 检查没有新增告警，旧版工作脚本和图像清单校验保留 31 条原有建议。Python 3.10 语法检查通过。扩展回归 `post-extended/result.xml` 包含后处理、五个控制面测试文件和 WinUI 契约，共 1,406 项通过。`docs-before/result.xml` 76 项通过，65 份文档的 2,604 个章节链接均可定位。[独立包 87a45e8](../../05-development/RELEASE.md#开发机候选包-87a45e8)通过[改帧及并行复测](../../06-testing/VALIDATION.md#87a45e8-双动画复测)和[本机升级](../../05-development/INSTALLATION.md#开发机候选包-87a45e8)。新旧包共十批的图像和 CSV 已逐项复读并比对。四对改帧的中位耗时为 5.660 秒和 2.382 秒。另有四批独立包跨步验证。五个测试后台均已确认退出，四个过程脚本已按 SHA-256 核对并归档到 `GPTWork/Temp/dual-speed-1230-tools/dual-speed-1230`。下一步可分开核对绘图进程首次启动、打开模型和实际绘图的时间，并扩展到土体切面、损伤缺场和纵筋等取景组合。其他待验内容见[迁移核对](../../06-testing/COMPLETION_AUDIT.md#业务验收)。

## 手动改帧时复用动画

2026-12-30，N07，F017、F020、F022、F030。改选静图末帧后，原流程按选帧表摘要拒绝整个批次。现在[从完整时间轴核对两次手动选择](../../03-features/POSTPROCESSING.md#改选静图帧后复用全程动画)，可只重绘静图及受前序取景影响的动画。不更改 Abaqus 脚本、公开协议、原始批次或用户开关。

### 手动改帧准确续接点

[旧目录包和源码对照](../../06-testing/VALIDATION.md#改选静图帧与动画核对)位于 `GPTWork/plot-speed-1230` 的 `baseline` 和 `source`，各批次 `checked*.json` 含图像逐帧摘要、时长及阶段计时。源码启动时虚拟环境的启动器与后台进程编号不同，首个验收脚本在发送请求前退出。已核对两者父子关系、入口和描述文件，用原后台完成验收，两个目录均有正常退出的 `closed.json`。用例重写期间 CSV 换行误写为字面转义字符，导致 `selection-cases` 八项在读取测试时间轴时报错。纠正样例后 `selection-repeat` 八项通过。后处理、五个控制面测试文件和 WinUI 契约共 1,386 项通过，文档、安装清单与发布说明 76 项通过。记录在 `post-extended/result.xml` 和 `docs-before/result.xml`。四个代码和测试文件通过 Ruff、Python 3.10 语法检查。65 份文档共检查 2,575 个章节链接。[ab337e1 独立包](../../05-development/RELEASE.md#开发机候选包-ab337e1)通过[七批单动画和双动画核对](../../06-testing/VALIDATION.md#ab337e1-改帧与双动画)及[八页启动和升级](../../05-development/INSTALLATION.md#开发机候选包-ab337e1)。第二批只画静图，第六批还重画了受前面静图影响的应力动画。第六批 CAE 绘图时间高于第七批，尚不能证明双动画提速。

首轮交替试验 `baseline/paired` 与 `package/paired` 的预扫条件不同。随后在全新目录 `equal-baseline/paired` 和 `equal-package/paired` 完成[四对复测](../../06-testing/VALIDATION.md#相同预扫描条件下的改帧耗时)，同一模型的子任务耗时中位数从 6.77 秒降至 4.30 秒。原始、源码、独立包和两轮交替试验的七个后台均已确认退出。六个过程脚本已核对并归档至 `GPTWork/Temp/plot-speed-1230-tools/plot-speed-1230`。下一步可独立测量双动画场景的视口重放、应力图输出和预扫等待，继续[尚缺现场条件的迁移验收](../../06-testing/COMPLETION_AUDIT.md#业务验收)。

## 工程表单节点配对缓存

2026-12-30，N07，F017、F020、F022、F030。上次加选反力和接触历程时，重复逐帧读取场目录花费较多时间。现已在纯数据预扫描中[随工程表缓存单节点位移和反力](../../03-features/POSTPROCESSING.md#工程表随同加载点配对缓存)。不改变输出选择契约或最终文件列。新增日志提示配对向量，未选向量任一帧不合格时整组放弃。

### 单节点配对缓存准确续接点

[分段计时与新旧对照](../../06-testing/VALIDATION.md#工程表与单节点配对读取)均完成。位于 `GPTWork/prescan-cost-1230` 的 `pairs/result.xml` 58 项新测试通过。五个文件与 98b1e26 的 Ruff 结果逐条对照无新增告警，原有九条格式建议位于 cache.py 和 test_output_selection.py。已用 3.10 语法检查并实际调用 Abaqus 2025。`post-extended/result.xml` 的后处理、五个控制面测试文件与 WinUI 合计 1,378 项通过，`docs-before/result.xml` 76 项通过。65 份文档的 2,548 个锚点均可定位。旧候选包 a929b3b 已在 `seed` 目录生成无配对数据的缓存并正常退出。[候选包 11e79d6](../../05-development/RELEASE.md#开发机候选包-11e79d6)已通过[正式后台三组对照](../../06-testing/VALIDATION.md#11e79d6-配对缓存与旧版兼容性)和[隔离升级](../../05-development/INSTALLATION.md#开发机候选包-11e79d6)。`current` 第三批用时 4.600 秒，其中组记录发布占 1.585 秒，未启动 Abaqus。等待安装检查退出后在 `solo` 复测 0.450 秒。前后台、工作进程和安装测试均已退出。四份脚本归档至 `GPTWork/Temp/prescan-cost-1230-tools/prescan-cost-1230`。后续可在有真实多节点模型时核验跳过配对的路径，继续追踪并发写出时各段耗时和[迁移剩余事项](../../06-testing/COMPLETION_AUDIT.md#业务验收)。

## 改选变量时复用工程表

2026-12-30，N07，F020、F022、F030。[工程表查找与校验](../../03-features/POSTPROCESSING.md#工程表的计算与复用)已扩展到同一模型已发布的自选数据。之前只有变量完全相同或匹配完整数值数据时能取表。先运行轴力、弯矩、纵筋分层内力与 U3，再改选 RF3 和 H_CFN3，原先会再次调用工程表 worker。现在可复用同一版里已有的全部所需工程表，仍按当前预扫描生成加载点、接触历程和荷载分担。沿用 WinUI 输出变量选择框、HTTP 契约和静图、动画路径。

### 自选工程表准确续接点

[正式执行入口对照](../../06-testing/VALIDATION.md#自选工程表跨组合复用)保存在 `GPTWork/render-pass-1230`。两次执行进程均退出，七批只有数据，无求解。普通沙箱读取隐藏元数据返回 PermissionError，已在同目录获准复核全部数值资产，结果见 `verified.json`。针对选择、来源与完整性的 `smoke/result.xml` 219 项通过。扩大回归覆盖后处理目录与五个控制面测试文件，`suite/result.xml` 1,246 项通过。四个相关 Python 文件经 Ruff 检查通过。文档、安装清单与发布说明检查 `docs-before/result.xml` 76 项通过，65 份文档内 2,521 个锚点均可定位。已从 a929b3b [构建独立候选包](../../05-development/RELEASE.md#开发机候选包-a929b3b)，[正式组队列三次运行](../../06-testing/VALIDATION.md#a929b3b-改选变量与混合出图)及[隔离升级](../../05-development/INSTALLATION.md#开发机候选包-a929b3b)通过。普通沙箱单独打开 GIF 时也出现同样的权限错误，已获准在相同 G 盘目录完整解码。队列和升级进程正常退出，未启动求解。两份验收脚本归档至 `GPTWork/Temp/render-pass-1230-tools/render-pass-1230`。另在同提交完成[四步选帧与荷载分担缺项验收](../../06-testing/VALIDATION.md#四步无纵筋验收副本改选工程表)。四次后处理均已退出，记录见 `GPTWork/render-pass-1230/multi-verified.json`，脚本归档至 `GPTWork/Temp/render-pass-1230-multiframe-tools/render-pass-1230`。下一轮可针对有独立工程依据的其他截面和材料补测。跨显示器缩放和独立电脑等仍按[迁移缺口](../../06-testing/COMPLETION_AUDIT.md#业务验收)追踪。

## Excel 长表连续翻页

2026-12-30，N08，F021。修改[表格预览](../../03-features/POSTPROCESSING.md#预览长表的首末页f021)，在不多读工作表或共享文本块的条件下复用已解析的相邻完整页。重新选择文件后禁止迟到的旧页回写。保持工作簿和 CSV 预览协议。首次跳末页仍需读取整张工作表。

### 连续翻页准确续接点

路径相对于 `GPTWork/result-read-1230`。旧版 `before/test.log` 新增四个用例失败，重现末页及中间页重选后写回旧值，以及定位相邻页全部重读。修改后，首次回归发现接口错误详情在 `details.reason`，第二次发现稀疏测试跳过了 621 行，实际末行为 620。修正测试后 `after3/result.xml` 91 项通过。扩大到 `result-suite/result.xml` 255 项通过，另有 `host/result.xml` 的 WinUI 客户端联调 1 项通过，四个 Python 文件 Ruff 检查通过。

首次旧版对照的临时脚本加载顺序造成循环导入，预加载控制面后再替换三个旧模块。见[同表交替计时](../../06-testing/VALIDATION.md#长-excel-表相邻翻页)和 `compare.json`。工作区 WinUI 配合项目控制面通过同样 23 个位置，每处核对指定行的五列，再回首页和切换至「概览」。见 `native-4e47f47d/real.json` 和 `verified.json`，前后台均已退出，工作簿摘要不变。

[开发机候选包 9126d8f](../../05-development/RELEASE.md#开发机候选包-9126d8f)的文件清单、26 个脚本和 7 份 Wiki 正文已核对，见 `bundle-verified.json`。[原生结果浏览](../../06-testing/VALIDATION.md#9126d8f-原生结果浏览)和[隔离安装](../../05-development/INSTALLATION.md#开发机候选包-9126d8f)通过。`docs-before/result.xml` 中 76 项文档、安装清单和 README 检查通过。

- 打包版首次准备最小窗口测试时，`minimum-de23d9ac` 在启动前因临时脚本重用输出路径变量而停止，单独命名 CSV 写入器后修正。另一条测试命令准备时参数尚未写入，均未启动应用。复验见 `minimum-eb831590` 和 `native-d0f1b5c9` 的 `real.json`、`verified.json`。两套环境中 23 个位置的行号与值一致。最小窗口复核 GJA 隔离样例的 12 行历程数据、长 CSV 末条和 GIF。
- `mixed-cell-check` 首次构造坏引用时，首页已返回预期异常，未完成全部对照。改从文件属性取测试版本，`mixed-compare/check.json` 记录 954 个对照结果，含 360 个预期错误。
- 测试前后台及检查进程均已确认结束。10 个过程脚本和旧版模块副本核对摘要后归档于 `GPTWork/Temp/result-read-1230-tools/result-read-1230`，恢复时将脚本复制回测试根目录，在新的子目录写回执。安装回执见 `GPTWork/installer-lifecycle-e3e17ea3e2da/verification.json`。后续从[业务验收](../../06-testing/COMPLETION_AUDIT.md#业务验收)中 N08 的实体鼠标长时间操作和其他实际结果格式接续。

## 合并校验顺序与逐帧进度

2026-12-30，N06，F012/F013。[先查历程与逐帧计数](../../03-features/ODB_MERGE.md#历程预检和场输出计数)消除因历程需重建而丢弃的副本上的场读取。调换校验顺序不减少最终发布结果需要核对的内容。合并日志在后台接收时记录时间，保留已有前缀。读取旧记录不回填。

### 校验顺序准确续接点

下列路径均相对于 `GPTWork/merge-check-1230`。旧版 `before/test.log` 中新增检查 8 项失败，包括首个额外零点遮住其他通道错误、日志漏计保留帧及进度。修复后 `after/result.xml` 的 86 项通过。日志改动前 `time-before/test.log` 两项失败。修改后 `regression/result.xml` 的 252 项通过，包含旧库重读、最近 200 行、只收到帧计数不能发布、取消清理与进度。七个 Python 文件通过 Ruff 及格式检查。

[两轮只读实测](../../06-testing/VALIDATION.md#合并校验顺序对照)完成。使用 G 盘上一轮 GJB-16 输入的副本和重建结果。未启动求解。[开发机候选包 505950b](../../05-development/RELEASE.md#开发机候选包-505950b)已通过[原生操作和独立回读](../../06-testing/VALIDATION.md#505950b-合并进度与日志)及[隔离升级和卸载](../../05-development/INSTALLATION.md#开发机候选包-505950b)。首次启动检查引用了过期路径变量，未启动程序。随后 `execute1/failure-tree.txt` 记录侧栏与主面板均有同一步骤，验收脚本按全窗口计数误判为两步。确认未提交，输出目录为空，相关进程已退出。将脚本限定为主面板后用独立目录 `execute2` 验收。

- `execute2/receipt-checked.json` 对应一次完成的批次。UI 采集到 40 个递增进度值。另见 `terminal.json`、`graph-ui.json` 和 `recheck-ui.json` 的 43 行时间日志。四份文件和原批次保持不变，见 `restored-verified.json`。
- 用 Abaqus Python 只读核对结果并将 `execute2/readback.json` 与 `GPTWork/graph-native-1230/execute1/readback.json` 的首个结果逐步比较，帧时间、通道与采样匹配。手工合并的重名保护及 12 行时间日志见 `manual1/verified.json`、`manual1/merge.json`。合并相关窗口、后台与回读进程均已退出。

同一候选包的[图像选项交换和资源表刷新](../../06-testing/VALIDATION.md#505950b-按变量输出与资源表)已通过。见 `native-members-24721c44/assets-confirmed.json` 和 `grid1/alignment.json`。初次只读核验受共享数据目录的访问权限限制，取得读取权限后完成全部文件比对，没有重复提取。`selection-resources/result.xml` 的 325 项通过，覆盖变量选择、渲染、组队列和资源。`docs-checked/result.xml` 中导航、安装清单与 README 共 76 项通过。安装回执见 `GPTWork/installer-lifecycle-eec29cc720e6/verification.json`。

本轮原生窗口、进程及验收脚本均已结束。21 个过程脚本按摘要核对后归档到 `GPTWork/Temp/merge-check-1230-tools/merge-check-1230`，原工程输入和验证产物保留原位。后续从[业务验收](../../06-testing/COMPLETION_AUDIT.md#业务验收)的现场条件接续。在具备独立 Windows 和混合 DPI 设备前保留 PySide6 回滚入口。

## 分支图目标与共用步骤

2026-12-30，N06，F012。修复当前编辑节点改变后仍然能够执行旧目标的情况。显式勾选与全部末端计划可保留。预览、执行及重新读取按[同一顺序列出独立步骤](../../03-features/ODB_RESULT_BATCH.md#选择目标与共用步骤)，进度轮询避免反复重建侧栏。节点名称变动同步更新两个辅助名称，检查和执行过程中限制键盘误操作。

### 分支图准确续接点

回执相对于 `GPTWork/graph-native-1230`。在 21dc4e9 中由空图录入 GJB-16 四个阶段，保存，未勾选时检查 U100D，再切换 U40D_V20D。`before1/graph-ui.json` 记录执行仍可用，目标仍为 U100D。`before1/failure-tree.txt` 记录两个末端的计划重复列出共享阶段。试验脚本第一次用 ItemsControl 查找步骤失败，窗口正常退出，未执行合并。复测改为读取公开文本控件。修复前 `switch-before` 和 `batch-before.log` 分别记录行为约定缺失和展示函数尚未定义。

`ui-graph.log` 的 WinUI Release 编译 0 警告、0 错误。`graph-first/result.xml` 的 233 个相关 Python 测试、`batch-after.log` 的 14 个 C# 检查均通过。开发版 `work1/graph-ui.json` 覆盖无勾选切换、显式勾选后查看其他节点、变更勾选，以及检查全部末端后查看根节点。实际三个步骤与预期一致，检查结束后输出目录为空，测试前后台已退出。[a9dcd91 的 GJB-16 合并与只读复核](../../06-testing/VALIDATION.md#a9dcd91-原生分支图与双末端合并)通过。全部 ODB 均留在 G 盘，未启动求解。

首次运行 `graphc.py` 的原生窗口检查和合并已成功，但脚本在窗口退出后立即核对两个 PID 的断言失败。复查窗口、后台和控制进程均已退出，连接描述已清除。未重复合并。由 `recheck.py` 在退出后限时等待，并只重开原配置。图、批次、两个结果与 12 份文件均一致。前后两次关闭及其他测试实例的退出均已核实。见 `execute1/graph-ui.json`、`execute1/recheck-ui.json`、`execute1/restored-verified.json`。

同包已复验[按变量分开选择静图与动画](../../06-testing/VALIDATION.md#a9dcd91-分别选择静图与动画)及[三屏表头对齐](../../06-testing/VALIDATION.md#a9dcd91-资源表的列对齐和刷新)。首次读取独立运行的数值子目录时遇到 WinError 5，改用同一测试目录只读核对，未再次提取。安装流程见[9 项升级及卸载验证](../../05-development/INSTALLATION.md#开发机候选包-a9dcd91)。

后处理选择回归 `selection-matrix/result.xml` 的 416 项和构建前文档与打包检查 `docs-before/result.xml` 的 76 项通过。无运行中的测试任务。19 份一次性检查脚本已校验 SHA-256 并迁入 `GPTWork/Temp/graph-native-1230-tools`，所有回执和副本留在原处。下一步用独立 Windows 验证随包运行库，在不同缩放比例的显示器上检查图谱和表格。其余现场条件见[交付核对](../../06-testing/COMPLETION_AUDIT.md#业务验收)。

## 合并编号与复制中断

2026-12-30，N06，F012/F013。重复预览自动编号结果时，执行器会再添加 `_joined`。旧结果图仅用一位起始编号。已修正预览、结果图和执行的一致性，保留旧编号及旧回执恢复。覆盖期间重新核对目标和两份备份，撤回时保留被其他程序替换的文件。普通和批量进度显示当前副本写入量，日志保留选区。详见[功能规则](../../03-features/ODB_MERGE.md#输出编号和复制进度)。

### 合并编号准确续接点

记录相对于 `GPTWork/merge-path-1230`。复现见 `before/names.json`、`names-before/test.log` 和 `mutation-before/test.log`。修正后 `merge-all/result.xml` 的 224 项通过，覆盖复制三阶段取消、备份被替换、回滚、手工预览、图计划、历史恢复及 WinUI 页面约定。`ui-merge.log` 为 Release 构建，0 警告，0 错误。相关 Python 功能文件通过 Ruff。两个真实中断脚本将已有目标改为规范的 `existing-result_joined.odb`，以免只核对未参与合并的其他文件。旧回执不能证明这个新路径的覆盖保护。本轮测试进程已结束。

21dc4e9 已完成[手工合并、复制中断与两次重开](../../06-testing/VALIDATION.md#21dc4e9-合并与复制中断)。首轮 `exercise.py` 未捕获半秒内完成的第一段复制，按正常接口取消并核对原件。第二轮 `ioexercise.py` 因 Windows 控制台宿主拦下中断，已按原操作编号取消并正常关闭。最终 `hostexercise.py` 核对目标进程、系统控制台宿主和本次准备标记后，仅中断测试后台。中断现场保留在 `protectedhost/output`，旧目标和输入摘要一致，重开后不重跑。原生窗口两次预览和执行时重名通过。未启动求解。

同期完成[自选输出和计算资源实测](../../06-testing/VALIDATION.md#21dc4e9-自选输出与资源列表)、416 项后处理回归及[隔离升级卸载](../../05-development/INSTALLATION.md#开发机候选包-21dc4e9)。本轮测试窗口、控制端与后台已退出，无活动任务需要等待。12 份一次性检查脚本已按摘要归档到 `GPTWork/Temp/merge-path-1230-tools`，原测试回执与副本保留。[批量合并日志复验](../../06-testing/VALIDATION.md#两步合并时的日志选区)已完成。首次 `batch.py` 的日志比较错误在 `batch1/batch.json`，仅重开同一历史记录，通过 `again.py` 验证 14 行文本、两份回执和文件摘要，见 `batch1/verified.json`。两次测试进程均已退出，追加的 6 份脚本归入 `GPTWork/Temp/merge-batch-1230-tools`。后续实测见[分支图准确续接点](#分支图准确续接点)。独立 Windows、物理断网、异缩放显示器和工程现场的剩余范围见[交付核对](../../06-testing/COMPLETION_AUDIT.md#业务验收)。

## 新建作业、队列和概览

2026-12-30，N01 至 N03。新增[草稿重开与队列编辑检查](../../06-testing/VALIDATION.md#队列编辑窗口和-gpu-草稿)，同时完成[概览条件读取和 STA 重放](../../06-testing/VALIDATION.md#dfa6d22-作业概览与执行选项)。复现记录与实际进度见 [TASK-004](TASK-004-ui-interaction.md#执行选项准确续接点)。未在计算节点提交作业。

## 结果表格定位和放大预览

2026-12-30，F021、N08。使用已有版本化预览请求，行号换算为页首偏移，列标映射到一组八列。目标页返回后才替换预览。界面按实际行高及列宽滚动到目标。放大时沿用预览控件，隐藏范围、筛选或目录工具栏和文件列表。详见[操作](../../repowiki/user-guide.md#跳到某一行或单元格)、[实现](../../03-features/POSTPROCESSING.md#按行列定位f021)和[定位索引](../../03-features/FUNCTION_INDEX.md)。

### 表格定位准确续接点

过程目录为 `GPTWork/table-jump-1230`。运行 `dotnet run --project tests/winui_results/ResultBrowser.Tests.csproj --no-restore -c Release` 通过，新增 22 项目标解析及范围校验，见 `cs-final.log`。项目解释器运行结果 API、缓存、XLSX、WinUI 宿主、导出与壳层测试 144 项通过，见 `expand-reg/test.log`。初测 `native-e6a21551` 读取了工作表中 AA99 的值，但自动化使用了未暴露的父控件名，无法获取边界。改用 `ColumnsScroll` 和 `RowsScroll` 后，`native-c53a5a5e` 对照原工作簿和含引号内换行的 500,003 条记录 CSV 通过，窗口及后台均已退出。[初版目录包复验](../../06-testing/VALIDATION.md#结果表格定位与预览放大)通过常规窗口测试，但 1258 × 673 的普通预览没有可见行。预览区改为至少 192 个逻辑像素。开发机复测 `minimum-da570358` 中列表 616 × 144，表格数据区高 62 像素，还原后高 56 像素，AA99 和跨行 CSV 末条均完整可见，GIF 预览可放大与还原。进程和运行描述均已清理。构建零警告零错误，相关回归 144 项通过，见 `min-ui.log` 和 `min-reg/test.log`。已核验[两种窗口尺寸](../../06-testing/VALIDATION.md#567d466-结果预览复测)、[程序包及随包自检](../../05-development/RELEASE.md#开发机候选包-567d466)和[两轮独立标识升级](../../05-development/INSTALLATION.md#开发机候选包-567d466)。新目录包位于 `GPTWork/release-win-x64-4f7ccff33345/AbaqusTools`。原生回执见 `minimum-1c84a361`、`native-99d35dbe` 的 `verified.json`。此前首次成品测试遇到脚本日志共享冲突，窗口、后台均已退出。重试时等到脚本结束再读日志。相关自检、安装验收及原生窗口均已结束，七个过程脚本已核对摘要并归档到 `GPTWork/Temp/table-jump-1230-tools`。文档、发布清单和安装测试 76 项通过，见 `min-doc/test.log`。

后续在不同有效 DPI 下核对最小窗口、放大后还原与单元格定位，在独立 Windows 上运行随包检查。其他未验条件见[交付核对](../../06-testing/COMPLETION_AUDIT.md#业务验收)。

## 多成员等待组

F017、F022。原编辑窗口只能勾选，调整顺序需要从工作区同步所有设置，且只显示文件名。现在允许在单个等待组内独立移动成员、批量勾选与还原。使用[成员说明](../../repowiki/postprocessor.md#只调整队列中的成员)及[代码定位](../../03-features/FUNCTION_INDEX.md)。

### 运行前原因定位

`native-members-370ec78f` 的原生窗口已读完两份结构，第二个模型的行内显示「请重新选择纵筋集合」，运行区仅提示「尚未就绪」，导致测试等待可运行超时。旧进程和控制面已退出。当前由行模型单独保存首条参数错误，运行范围、单选摘要和请求复查复用。修复重新发现相同文件时丢失校验所用输出选择的问题。客户端 6 项就绪检查通过，Release x64 编译无警告和错误，见 `cs2.log` 和 `second.log`。在 8e073e8 的 `native-ready-b04624a6` 中，原生窗口显示「“GJB-10_V40D.odb” 请重新选择纵筋集合」。去掉纵筋分层内力即恢复，重新发现文件后再勾选仍能阻止运行。仅一次双模型结构读取。两个源副本哈希不变，前后台均正常退出。

### 多成员编辑准确续接点

2026-12-30，在 `GPTWork/group-members-1230` 隔离环境中，C# 客户端验证同名文件分辨、排序、参数副本、还原及跳过边界，见 `cs.log`。WinUI x64 Release 构建零警告零错误，见 `build-ui.log`。项目解释器运行 `python -m pytest tests/control_plane/test_postprocess_group_queue.py -k edit_members` 通过，在 G 盘合成样例上验证新增、改序、移除和跳过后重新读取队列，见 `members-first/test.log`。Ruff 通过。`members-reg` 中队列、后处理、运行中并行、工具栏、HTTP 与关闭等 160 项通过，`doc-edit` 中文档、发布与安装 76 项通过。回归 `members-reg/test.log` 160 项通过。运行前提示改动后文档、安装清单、README、WinUI 壳层和工具栏测试 `reason-check/test.log` 140 项通过，部分用例重叠。

初版 da5a41c 的 `members.py` 在 `native-members-370ec78f` 因缺纵筋集合等待超时，原因与修复见上。调整到两模型共有的变量后，`native-members-e5537913` 已执行上移、下移、全选、全不选、从跳过确认返回及还原设置，第四组保存时已转为运行。脚本等待删减超时，实际该组按原配置处理两模型，最终发布 8 个结果目录。两次均已检查原进程退出，没有重启未结束的任务。

正式复测在 8e073e8 的 `native-pair-cc55f5b0` 先保存必要更改，省去已检验的重复交互。第四组在第二组运行时保存，七个结果目录、输出内容和重开均符合预期。详见[双模型实测](../../06-testing/VALIDATION.md#8e073e8-自选变量与多成员等待组)及[两次隔离升级](../../05-development/INSTALLATION.md#开发机候选包-8e073e8)。本轮 12 个过程脚本已移入 `GPTWork/Temp/group-members-1230-tools/group-members-1230` 并核验摘要。原生窗口和后台均正常退出。续接时按[交付核对](../../06-testing/COMPLETION_AUDIT.md)补独立 Windows、实际跨屏和现场长时验收，保留 PySide 回退。

## 等待组编辑与会话选择

F017、F022、F030。修复更新组时重扫开关被旧值覆盖、同路径 ODB 替换后被重新登记、工作区缺失时同步清空成员、队列版本前进导致未变组编辑失效和重开丢选中项。见[功能定位](../../03-features/FUNCTION_INDEX.md)、[操作](../../repowiki/postprocessor.md#如何核对等待组的设置)及[接口](../../api-contract.md#修改等待组)。

### 等待组编辑准确续接点

2026-12-30，项目解释器执行 `python -m pytest tests/control_plane/test_postprocess_group_queue.py -k "test_pending_settings or test_pending_edit or test_fifo_live" --basetemp=GPTWork/pending-group-1230/after/temp`。修改前 4 项失败，开关两个方向、实际派发及文件替换检查均复现，修改后 4 项通过。仅改写 G 盘合成样例。日志为 `GPTWork/pending-group-1230/before/test.log` 和 `after/test.log`。原生后处理客户端检查覆盖重开恢复、并发修改保护和有界重试，x64 Release 构建通过。

`pending-reg` 队列、后处理接口、动态并行、工具栏、原生 HTTP 与关闭等 159 项通过（82.31 秒）。`variable-regression` 的完整后处理测试目录、后处理接口、分组队列、动态并行和界面契约 1,270 项通过（170.74 秒）。按两份 `result.xml` 的类名和用例名去重后共 1,298 项。Ruff 通过。文档路径检查首次把带参数的文件名当成完整路径，已在任务记录写明 pytest 调用，`docs2` 路径、发布与安装检查 76 项通过。[2467d8a 的五组实测与上版对照](../../06-testing/VALIDATION.md#2467d8a-等待组与自选输出)、[隔离安装升级卸载](../../05-development/INSTALLATION.md#开发机候选包-2467d8a)和[资源表三处刷新](TASK-004-ui-interaction.md#2467d8a-资源表表头与刷新)均通过。

本轮在 `GPTWork/pending-group-1230` 运行 `edit.py`、`reopen.py` 和 `cells.py`。校验公共数值时受限环境读取测试目录返回 WinError 5，已由创建文件的同一本机身份只读复查，未改权限。两个后处理窗口、三个资源窗口、安装检查及对应控制面均退出。八份过程脚本按 SHA-256 核对，归档在 `GPTWork/Temp/pending-group-1230-tools`。接着测试原生编辑窗口与同机第二个 HTTP 客户端同时修改同一组的情况。独立 Windows、混合 DPI、现场断线和长时作业等条件见[迁移核对表](../../06-testing/COMPLETION_AUDIT.md)。

### 展开提取队列时的选择

在 2467d8a 的 `native-race-72c2c9bd` 中，原生窗口编辑第四组，第二个本机客户端先改为 U3、RF3，旧窗口保存时收到冲突提示，重新编辑正确显示数据 2、静图 0、GIF 0。随后切到「仅保留数据」，展开提取队列准备选第五组。在第一组结束时，自动化取得的选项失效，`race.ps1` 第 234 行的 Select 抛出 ElementNotAvailableException。见 `ui.log`、`failure-tree.txt`。后台五组自行完成，旧测试窗口停在关闭确认。核对队列完成后，已撤销该弹框并正常关闭。即时退出检查过早，随后确认窗口、后台和连接描述均已消失，源文件摘要不变。见 `after-close-choice.json`。第五组的修改在本轮未执行。

F017、F022 改用稳定的选项集合，轮询只通知发生变化的标签。新增客户端检查，验证状态变化保留选项对象、新队列替换对象，Release 构建和客户端通过。`stable-tests` 中 104 项通过、1 项仍在要求旧版整体数组比较，已改为检查单次绑定与下拉展开保护。`stable-rerun` 105 项通过，`stable-docs` 文档、安装与发布 76 项通过。[63a1d91 再验](../../06-testing/VALIDATION.md#63a1d91-展开队列时的更新与冲突)中，`popup.ps1` 在菜单展开时取得第五组的选项，等第一组结束后再次读取旧对象并完成选择，未重新定位第五组。原生窗口和同机第二个客户端的并发编辑检查通过，[开发机升级卸载](../../05-development/INSTALLATION.md#开发机候选包-63a1d91)通过。测试进程与连接描述均已清除，另 8 个脚本在 `GPTWork/Temp/pending-conflict-1230-tools` 按清单归档。未提交求解或移动原 ODB。

后续可在工作区与已排队组成员不同的情况下，继续验证添加、删减、跳过和恢复多成员组。当前原生冲突验证使用的是一个 WinUI 前台和一个本机 HTTP 客户端。仍需独立机器、混合 DPI、现场断线等条件才能完成全部迁移验收，详见[迁移核对表](../../06-testing/COMPLETION_AUDIT.md)。

## 队列取消反馈与交叉色标

F020、F030 [七批交叉色标](../../06-testing/VALIDATION.md#按变量交叉复用色标)通过。F017、F022 修复读子任务期间错过取消通知、退出后仍等待下一轮刷新和当前组取消期间仍显示运行中的问题。见[功能定位](../../03-features/FUNCTION_INDEX.md)与[取消操作](../../repowiki/postprocessor.md#取消后处理再继续)。

### 取消反馈准确续接点

开发机原生包 d2e7752 在 G 盘隔离副本中完成四轮预扫取消，记录在 `GPTWork/legend-eval-1230/native-time-16d076a9/timing.json`。从观察到整批已取消至窗口按钮恢复分别为 671、674、671、631 ms。Windows 自动化 Invoke 本身耗时 2007–2018 ms，单独列出。旧包测试实例与后台已退出。

本轮项目解释器执行后处理及相关组合测试 1,339 项通过（`lg-regression`），补入取消竞态和图例控件名称检查后，重跑队列与原生界面契约 102 项通过（`lg-current`），两组存在重叠。WinUI x64 Release 构建零警告零错误，`tests/winui_postprocess` 客户端检查通过。Ruff 首次检查在既有队列测试发现多余空行与两处字典构造格式，整理后修改过的四个 Python 文件均通过。文档与安装检查 76 项通过。

`831282c` 清单通过，原生 `timing.py newLatency` 完成四轮。详见 `native-time-5d1a7d99/timing.json`，前三轮中间状态导致[恢复时间反而延长](../../06-testing/VALIDATION.md#取消后的窗口恢复计时)。该版不作为交付候选。改为最后一组和队列统一提交，保留对旧后台两次提交的显示兼容。原生进程及控制面已退出。修复后 `lg-terminal` 的分组、接口、运行中调并行度和界面检查 120 项通过，后处理客户端和 Release 构建再次通过。另运行原生 HTTP 客户端、分组与工具栏检查 15 项通过，见 `lg-host-final`。

[00558e7 目录包](../../05-development/RELEASE.md#开发机候选包-00558e7)完成[四轮同条件计时](../../06-testing/VALIDATION.md#取消后的窗口恢复计时)、[三组接续、图例、八页、数据与独立读回](../../06-testing/VALIDATION.md#00558e7-分组图例与自选输出)和[独立标识升级与卸载](../../05-development/INSTALLATION.md#开发机候选包-00558e7)。旧验收目录的部分桌面输出在受限环境读取时出现 PermissionError，本轮在创建文件的原 Windows 环境核对新三组数据，未改动权限。五个隔离窗口和对应控制面退出，运行标识已撤销，未遗留验收作业。13 份过程脚本按清单核对后归档到 `GPTWork/Temp/legend-eval-1230-tools`，原始模型及验收副本均未移动。

[整批停止与已发布结果保护](../../06-testing/VALIDATION.md#整批停止与已发布结果保护)也已实测。`whole.py` 退出后重读第 8 版队列记录，结果树只列首组。第六个测试窗口和后台已退出，新增 3 份过程脚本核对后归档到 `GPTWork/Temp/legend-stop-1230-tools`。下一步优先核对跨页返回和恢复后手动调整等待组时的选中项、图例和执行顺序。独立 Windows、混合 DPI、真实网络中断及长时工程作业仍按[迁移核对表](../../06-testing/COMPLETION_AUDIT.md)保留。

## 后处理停止与文件释放

F014、F016、F017、F020、F022、F030 增加[进程归属与停止收尾](../../03-features/POSTPROCESSING.md#取消后处理与临时文件)和[使用说明](../../repowiki/postprocessor.md#取消后处理再继续)。旧控制器丢弃外部停止命令的退出码及错误。前轮 `GPTWork/odb-pass-1230/stopLoad/stopped.log` 显示两模型在收到取消后仍读完时间轴。在当前隔离环境另用自建短时进程树复现拒绝访问，普通桌面对照可停止，旁路进程未受影响。

### 取消测试准确续接点

本轮在 `GPTWork/odb-stop-1230` 用项目解释器执行 `cancel.py after numInFlight large mixed 1`，首轮仅等待管道结束。在第一个截面力计算开始时取消，清理遇到 WinError 32，详情见 `numInFlight.log`。8 个进程均已退出，未发布工作簿或成员，失败现场保留一份被占用过的临时 CSV。现由每个会话分开等待相应写入进程退出。初验 `stopQuick`、`numJoin` 通过，最终按相同参数分别运行 `scanSafe` 和 `numSafe`，完成[双模型取消、重跑及文件比对](../../06-testing/VALIDATION.md#后处理取消与重跑)。不改动原始 ODB 或求解队列。

追加 `render.py after drawSafe large shift 1`。动画第一帧后中断，重试仅重绘图像。[F021 实际中断目录复核](../../06-testing/VALIDATION.md#动画中断与结果树)发现文件目录树和直读列表对未完成标记处理不一致，已统一。首次直调检查遗漏请求版本，补入现有 schemaVersion 后复现并核对修复。测试仅使用 G 盘工作区与已独立复制的验收模型，原件只读。

项目解释器的 `stopped-check1` 聚焦测试 120 项、`stop-regression` 组合回归 1,339 项（199.74 秒）、`browser-results` 结果接口与索引 112 项、`stop-docs` 文档和安装检查 76 项均通过。各组有重叠。修改过的 Python 文件已通过 Ruff。结果接口调整后重跑 112 项通过，见 `results-verified/test.log`。动画重跑后测试副本摘要仍一致，见 `source-check-after-render.json`。

[d2e7752 目录包](../../05-development/RELEASE.md#开发机候选包-d2e7752)完成[八页、资源刷新、运行中取消和自选输出](../../06-testing/VALIDATION.md#d2e7752-原生取消与重跑)及[隔离安装升级](../../05-development/INSTALLATION.md#开发机候选包-d2e7752)。本次工作台、后台、Abaqus 验收和安装检查均已结束。三组接续已复核，测试窗口显示 2 个已发布目录，下一组按原计划自动启动。首次在受限环境校验三组的桌面文件时，读取 GIF 和解析预览路径被拒绝。在生成文件的同一 Windows 环境复核了清单、工作簿、图像和预览接口，没有重跑任务或更改文件权限。11 份过程脚本按清单归档到 `GPTWork/Temp/odb-stop-1230-tools`，详见其中的 `test-tools.json`。下一步按相同模型核对不同分组色标下的取消接续、图像复用边界及界面刷新耗时，继续保留 PySide 回滚入口。独立 Windows、混合 DPI、正式签名及现场网络中断仍按[验收表](../../06-testing/COMPLETION_AUDIT.md)追踪。

## 加载点批读与选帧指引

F017、F020、F022、F025、F030。核对原帧与场目录的独立计时，完成[加载点批读、原始场回退及选帧说明](../../03-features/POSTPROCESSING.md#单节点加载点批读)。保留原时间轴与高开销工程表的取帧范围。WinUI 用同一说明按钮展示选帧影响，仅在手动模式显示序号框，保持草稿与原输入。全部帧截面计算开关标明适用范围。[两模型交叉计时和重试](../../06-testing/VALIDATION.md#单节点加载点批读实测)已完成。

试验目录为 `GPTWork/odb-pass-1230`。最早用 `nodeSets` 调用 XY 在两个模型上均返回 `VisError: No xy data was extracted`，见 `xyGJA-1_U100D/exception.txt` 等。改用核实后的装配节点标签、活动视口与帧范围后，先比对 66 点，再排除后续步首帧，得到 61 个有效点。初次完整验收脚本仍要求输入位于新测试目录，`mixNew.log` 中的路径断言在链接文件前拒绝运行。改为严格核对上一轮隔离输入和源标识后才开始正式计时。

### 批读与原生选帧准确续接点

项目虚拟环境下通过 247 项预扫描和时间轴聚焦检查，新增异常路径测试后运行后处理、控制面、WinUI 与公共组件组合回归，1,304 项通过，耗时 193.58 秒。加入选帧提示及切换测试后另跑 `tests/winui/test_shell_contract.py`、`tests/postprocessor/test_worker_frames.py` 和 `tests/postprocessor/test_cae_load_series.py`，107 项通过。三组结果有重叠，分别见 `xy-focus`、`pass-regression` 和 `pass-ui` 的 `test.log`。新增读取模块和测试文件 Ruff 检查通过。WinUI Release x64 构建零警告和错误，见 `build-ui.log`。首次文档检查将一段同时含三份测试路径的文本当成单一路径。分开标注后通过 76 项。另用项目的 .NET 后处理测试程序复核参数比较、选帧草稿、工作区恢复和输出设置，见 `cs-check.log`。两份大模型测试副本运行后摘要均与原记录一致，见 `source-check.json`。

`b073711` 首次打包后，隔离桌面在 `Wait-For` 查找「提取帧选择：查看说明」时超时。`native-new-51d64a08/failure-tree.txt` 只有下拉框，缺独立帮助按钮。窗口与控制面已退出，没有执行导出。已将按钮移到下拉框前的标题行，保留控件名称和辅助说明。旧测试包升级验收通过，只适用于该次构建。修复后的 `62de745` 构建无警告或错误，界面、读帧、帮助和文档组合复测 183 项通过，见 `build-ui2.log` 和 `pass-ui2/test.log`。[原生选帧及导出](../../06-testing/VALIDATION.md#62de745-原生选帧与批读)与[9f69641 至 62de745 隔离升级](../../05-development/INSTALLATION.md#开发机候选包-62de745)已在开发机通过。测试窗口、后台、安装验证和 Abaqus 采样进程已退出。21 份临时脚本和基准文件按清单迁入 `GPTWork/Temp/odb-pass-1230-tools`，核对结果见 `test-tools.json`。模型副本和结果留在原测试目录。

下一步排查两路预扫描的停止响应。先对照 `stopLoad/stopped.log`、`stopped-samples.json`、`stopped.json` 和 `modules/postprocessor/runner_parallel.py` 的 `MultiProcessController.cancel`，查明请求取消后仍有 6.435 秒进度的原因。分别记录终止请求、受控工作进程退出和临时结果清理的时间，仅用自有隔离任务。另见[完整迁移核对](../../06-testing/COMPLETION_AUDIT.md)。

## 荷载分担与截面合选

F017、F020、F022、F030。原先同时勾选荷载分担与截面力会回到整套数值计算，再读全帧的时间轴、加载点和接触历程。现在[预扫描收齐分担输入](../../03-features/POSTPROCESSING.md#荷载分担与历程补读)，数值工作进程只读取工程表所需帧。临时配置的工程表清单与工作进程请求一一对应，保留加载点选择、原始历程和正式输出配置。整理分担表时保留已校验的纵筋单元数、截面统计与计时。完整输出路径不变。新增[进程采样日志](../../repowiki/postprocessor.md#怎样看进程读取量和内存)，以整批数据区分峰值与累计量。

[两模型对照、取消及重试](../../06-testing/VALIDATION.md#大模型荷载分担与截面同组实测)已完成。开发过程中第一次运行组合测试准备命令时未传入脚本前导，报 `NameError: name 'undefined' is not defined`，尚未进入模型读写。补齐前导并验证编译通过后再运行。首轮无筋模型耗时增加，保留原始记录并于大文件复制结束后交叉重测。工作目录为 `GPTWork/odb-scale-1230`，初始聚焦回归 `mixed-focus/test.log` 通过 233 项。七份 Python 文件相对 ac33caa 的 Ruff 报告从 15 项降至 13 项，无新增问题，见 `lint-check.json`。

### 混合工程表的准确续接点

使用项目虚拟环境执行 `pytest tests/postprocessor tests/control_plane/test_postprocess_group_queue.py tests/control_plane/test_odb_result_graphs_api.py tests/control_plane/test_postprocess_scan_changes.py tests/control_plane/test_postprocessing_api.py tests/control_plane/test_live_parallelism.py tests/winui/test_shell_contract.py tests/common/test_shared_infrastructure.py`，在 G 盘隔离环境中通过 1,285 项，用时 224.47 秒，回执为 `scale-regression/test.log` 和 `result.xml`。文档、安装清单和发布说明检查通过 76 项。取消与重试结束后，已核对全部采样的自有进程均已退出，原模型的大小、标识和修改时间不变，两份独立副本的 SHA-256 仍一致。[目录包 9f69641 的原生七项数据、静图及动画](../../06-testing/VALIDATION.md#9f69641-原生混合工程表与进程采样)和[隔离安装升级](../../05-development/INSTALLATION.md#开发机候选包-9f69641)已在开发机通过。首次验收时原生窗口已正常退出，桌面验收账号跨目录读取旧基准的 `timeline_alignment.csv` 遇到 `PermissionError`。保留访问权限，在基准目录核对八份文件与已记录的摘要，再用独立桌面的输出匹配这组摘要。只重跑结果核对，记录为 `native-final.log` 和 `native-new-155e2fa5/native-verification.json`。原生应用、后台及安装验收进程均已退出。12 份过程脚本和对照代码已逐份校验并迁入 `GPTWork/Temp/odb-scale-1230-tools`，见 `test-tools.json`。

下一步在相同两模型和组色标下拆分约 19 秒的预扫描耗时，先核对每项输出实际访问的帧和场，再决定哪些读取可以省略。保留手动选帧、历程缺失提示及取消重试对照。独立 Windows 和长时间运行验收仍见[迁移核对表](../../06-testing/COMPLETION_AUDIT.md)。

## 同一模型连续使用 CAE

已接入[一次启动执行多阶段](../../03-features/POSTPROCESSING.md#同一模型连续使用-cae)，组内多模型保留先预扫描、统一色标、再按名额提取的顺序。补充启动和打开 ODB 日志，修正沿用进程后提取阶段峰值计数以及累计读取量重复归入两个阶段的问题。[新旧组内输出和取消重试](../../06-testing/VALIDATION.md#同一模型连续使用-cae-实测)已核对。

在 `GPTWork/cae-reuse-1230` 重现过以下测试问题。首轮 `qa_go.py once scan numeric render` 未考虑 CAE 过滤参数分隔符。下一次删除当前视口引发 CanvasError。随后先激活原视口，核实无持有 ODB 和新增视口才返回唯一编号。旧的独立测试还错误地对照了工程表整理前后的合力 CSV，改为比较相同阶段。首次直接计划 `qa_plan.py warmA` 和原生记录的透明底选项不同，白底图像像素一致但文件摘要不同。正式对照改用相同选项，核对完整数值目录内的七份 CSV（含时间轴），且单独验证各自副本路径。后续使用 `qa_pipeline.py` 和 `qa_verify.py`。

### CAE 连续处理的准确续接点

完整输出逐项核对 2,255 份图像文件、14 份 CSV 和 27,593 个工作簿单元格。`focused/test.log` 初次聚焦检查 117 项通过，`limits/test.log` 进程、并发和资源统计 26 项通过。14 份 Python 文件相对 7c440e6 无新增 Ruff 报告，已有 32 项保留，见 `lint-check.json`。首次组合回归中的 12 个取消测试仍通过最后一个位置参数调用取消，加入可选的 CAE 会话参数后，该位置已改变。`cancel-case/test.log` 复现 `NoneType.cancel`。模拟渲染入口已显式核对并调用控制器，原有的未完成标记、禁止发布和旧版参数比对继续执行。`cancel-corrected/test.log` 全部 36 个对照场景通过。修正后 `cr-final/test.log` 的 1,277 项组合回归全部通过，用时 272.31 秒。

从干净提交 `1d5655e` 构建[目录包](../../05-development/RELEASE.md#开发机候选包-1d5655e)。[原生验收](../../06-testing/VALIDATION.md#1d5655e-原生进程复用与出图)首批 10.777 秒、仅数据 0.320 秒，逐一复核文件、截面和复用日志。[隔离安装升级](../../05-development/INSTALLATION.md#开发机候选包-1d5655e)九项通过，宿主预检 64 项通过。测试窗口和受控后台均已退出，未修改正式安装。十份验收脚本已按摘要归档至 `GPTWork/Temp/cae-reuse-1230-tools`，清单为 `test-tools.json`。文档、安装清单与发布说明检查 76 项通过，见 `cr-final-docs/test.log`。README 和文档共 65 份，2,110 处本地标题链接全部可定位。下一步在更多大型模型和高并发长任务中核对内存、取消和时间波动，保留其他版本的原有处理流程。独立净机及签名验收仍单列。

## 减少多步模型的重复读帧

Abaqus 2025 预扫描及数值提取可从同一视口读取前置步实际末帧时间。保留原始目标帧的时间、增量和场输出核对，其他版本及无效目录仍回读原始帧。纯数据和绘图预扫描加入[时间轴进度](../../repowiki/postprocessor.md#预扫描读到了哪一帧)。[11 种起点、8 对数值导出及两种扫描入口](../../06-testing/VALIDATION.md#多步时间轴实测)已复核。

工作目录 `GPTWork/frame-access-1230`。初次 `qa_compare.py compare oldP` 和 `qa_timing.py clock oldP newP` 的测试计时插桩未适配调用形式，弃用该计时。改为直接计时未插桩的两版进程，完成 `production` 与 `finalcheck`。首次 `qa_progress.py` 将混合输出特有的三项空损伤字段也纳入纯数据对照，断言失败。保留两份响应，按共同字段逐帧校验并确认三项差异的键名，同步核对原始历程和源摘要。复用扫描进程的四个请求另存于 `reuse`，两次启动均正常退出。全程没有提交求解。

### 多步模型准确续接点

聚焦回归 125 项通过。与 e66807d 比较，四个 Python 文件的 Ruff 报告由 79 项降至 78 项，无新增诊断，详见 `lint-check.json`。后处理、动态并发、队列、控制面和原生界面契约组合回归 `fa-regression/test.log` 1,260 项通过，文档及打包契约 `fa-docs/test.log` 76 项通过。已用干净提交 90de91e 构建[目录包](../../05-development/RELEASE.md#开发机候选包-90de91e)，完成[八页、六列、两批原生导出和截面校验](../../06-testing/VALIDATION.md#90de91e-多步时间轴原生验收)和[独立测试安装](../../05-development/INSTALLATION.md#开发机候选包-90de91e)。窗口记录在 `native-new-3956db38`，九项安装检查见 `GPTWork/installer-lifecycle-9509e74661a7/verification.json`。测试进程均退出，248 份过程脚本和测试脚本副本经摘要比对归入 `GPTWork/Temp/frame-access-1230-tools`，目录内的 `test-tools.json` 记录原路径与摘要。没有移动 ODB 或安装正式版。

后续性能核对先将绘图请求、缓存情况及并发固定，分开测量 CAE 启动和首次打开 ODB 的耗时。混合输出首批用时未明显缩短，不能把局部读帧提速作为整批收益。独立净机、签名、长期求解并发、不同 DPI 跨屏、物理断网和真实 GPU/MPI 仍见[整体交付核对](../../06-testing/COMPLETION_AUDIT.md)。

## 自选工程表按帧计算

已实现[自选表按帧读取](../../03-features/POSTPROCESSING.md#自选工程表按帧读取)，完成[两种工程模型对照](../../06-testing/VALIDATION.md#自选工程表按帧对照)。控制面只向临时作业传七列时间。目标帧重新取场，时间轴按实际分析步检查，最终 CSV 和工作簿沿用原校验。完整数据、同时请求荷载分担和截面力的数值流程不变。

在 `GPTWork/mixed-scan-1230` 中，首次 `msbench.py profile oldP` 计时语句误插到多行调用中，未产生预扫描结果。修正测试副本并增加编译检查，`msmeasure.py baseline oldP` 正常读取两模型。使用 `msnumeric.py` 完成 original、newtest、cross 三组进程，均已退出。第一轮负例拒绝了错误的帧号，但测试期望文案未包含“时间轴不符”。按每种错误分别核对文案后，`focus2/test.log` 89 项通过。

### 本次准确续接点

三批正式入口检查通过，`modes/verified.json` 记录单独纵筋、轴力和分担、缓存复用。后处理、并发、控制面、原生界面契约等组合回归 `ms-regression/test.log` 1,244 项通过，`ms-docs/test.log` 文档导航与构建契约 76 项通过。七个 Python 文件与 8b07f84 逐文件比较没有新增 Ruff 报告，原有 67 项保留，见 `lint-check.json`。已用干净提交 a50e9ce 构建[自包含包](../../05-development/RELEASE.md#开发机候选包-a50e9ce)。[两批原生导出和截面复核](../../06-testing/VALIDATION.md#a50e9ce-自选工程表原生复验)与[九项隔离安装检查](../../05-development/INSTALLATION.md#开发机候选包-a50e9ce)通过。原生输出在 `GPTWork/mixed-scan-1230/native-new-89dbf25b`，本轮进程均已退出。257 个过程脚本及测试副本按摘要迁至 `GPTWork/Temp/mixed-scan-1230-tools`，清单为 `test-tools.json`。未移动 ODB。未部署正式版。

继续优化时，先在同一批隔离副本上测量首次预扫描中帧和场目录读取，以及多模型 CAE 进程复用的成本。维持初扫的原始场检查。当前验收仅覆盖开发机，独立净机、签名、混合 DPI、物理断网和实际 GPU/MPI 任务仍单列。

## 截面报告期间的视口刷新

开发机测试目录为 `GPTWork/cut-viewport-1230`，基线来自 ce460a0。前次全程 101 帧试验中，截面阶段约 12.73 秒，其中报告约 3.56 秒、读表及合成 0.52 秒。本次在隔离脚本增加切帧计时，直接比较显式设置视口帧、仅给报告指定帧、暂停重绘和两者组合。

两模型共 138 帧，每帧 5 个切面时，每种试验与基线的 158 份 CSV 均逐字节相同。只指定报告帧后，有筋模型切帧从约 8.64 秒变成接近零，但报告本身从 3.43 秒增加至 11.45 秒。无筋模型也出现同样的耗时转移。组合暂停重绘无明显额外收益。保留显式切帧，在默认 100 个截面下单独验证暂停刷新。

初步选择第 0、50 帧。在同一 G 盘副本上，截面阶段原版 1.747 秒、仅指定报告帧 1.594 秒、保留切帧并暂停刷新 1.099 秒。两种试验与基线的 12 份 CSV 相同。实现见 `freebody_reports.report_viewport`。只有配置为 2025、截面数量为 100、有报告目标且专用视口同时提供暂停和恢复方法时才启用。

`cp-focus` 的 57 项专项测试通过。真实[全程截面报告对照](../../06-testing/VALIDATION.md#全程截面报告与后台刷新)的 158 份 CSV 完全相同，读取前后核对源摘要。组合回归 `cp-regression` 通过 1,233 项，`cp-docs` 的文档、打包和专项复测通过 107 项。更新记录后 `cp-final` 的 76 项文档与打包检查通过，65 份 Markdown 的 2,024 处片段链接均能解析。干净提交 86f78a0 完成[原生混合导出](../../06-testing/VALIDATION.md#86f78a0-原生出图与截面复验)及[安装升级](../../05-development/INSTALLATION.md#开发机候选包-86f78a0)。原生测试、安装测试、组合回归和所有提取进程均已退出。9 份过程脚本及 96 份对照源码核验摘要后转入 `GPTWork/Temp/cut-viewport-1230-tools`。ODB 只在 G 盘隔离目录读取，未启动求解。

准确续接点为有筋模型首次预扫的分项计时。以六项数据、纵筋静图与位移动画的同一组变量为基准，分别核对加载点、接触历程、纵筋标签、位移范围和混凝土损伤覆盖，避免将数据缓存命中或仅处理末帧的耗时视为全程提速。外部环境事项见[完整迁移交付核对](../../06-testing/COMPLETION_AUDIT.md)。

## 纵筋逐帧读取与截面方向

`GPTWork/rebar-cost-1230/timed` 对 e23c2b8 增加隔离计时。纵筋阶段共 8.439 秒，其中读取积分点值 3.929 秒，分层及明细行构造和写入 4.105 秒。采用作用于已筛选钢筋集合的分块读取、固定单元列复用、按截面目标帧保留节点和力。主程序逐行汇总弯矩。先用 `quick1`、`manual2`、`bars2` 证明纯提速不改变导出，随后独立更正了节点场的范围。

`raw-probe.log` 可复现旧版以单元集查节点场为空。新版本在各自实例内按节点号查找，按节点优先用 COORD 或参考坐标加 U，最后才用参考坐标。隔离旧的有筋截面缓存。第一次独立复算脚本假设切面不经过节点，在 12,250 mm 处触发断言。改用参考构形半开区间，核对该高度仅命中 16 根纵筋。结果见[全程复算与计时](../../06-testing/VALIDATION.md#纵筋全程截面复算)。旧版、新版、独立复算和弯矩计时进程均已结束。原始 ODB 未移动。

主程序格式化工具默认按 Python 3.14 改写异常语法，已对后处理脚本单独指定 3.10。构建前检查语法。`syntax.log` 记录 Abaqus 3.10.5 实际编译全部 24 份脚本。首轮 140 项定向测试、1,230 项组合回归通过。新增的 3.10 语法测试另随文档、打包与纵筋定向检查运行，共 103 项通过。65 份 Markdown 的 1,985 处本地片段链接均能解析。

[fecf3eb 目录包](../../05-development/RELEASE.md#开发机候选包-fecf3eb)和[独立标识安装检查](../../05-development/INSTALLATION.md#开发机候选包-fecf3eb)通过。原生脚本选中一份 G 盘有筋隔离副本，完成混合导出与仅数据两批。[原生结果](../../06-testing/VALIDATION.md#fecf3eb-原生纵筋导出)在 `GPTWork/rebar-cost-1230/native-new-869af97e`。复核程序 `validate_run.py` 误用 101 帧判断 CFN3 长度，第二版 `validate_mixed.py` 读取选帧变量早于赋值。第三版 `verify_export.py` 已按 505 个历程采样和独立的 101 帧时间轴分别检查，并与上一版摘要对照。未重新执行原生队列。原生程序和验收进程已退出。14 份过程脚本、70 份基线与对照源码经路径和摘要复核移入 `GPTWork/Temp/rebar-cost-1230-tools`。保留所有测试模型和结果。补入原生结果后重跑 76 项文档与打包测试，全部通过。65 份 Markdown 中的 2,000 处本地片段链接均已核对。

准确续接点为检查首次预扫和全时程截面报告的剩余成本。原生自动选帧首次预扫 6.15 秒，单独的 101 帧全程截面试验中报告与合成用时 12.729 秒。优先确认报告位置及力和力矩分量一致，再测是否可减少重复访问。外部环境待验项见[交付核对](../../06-testing/COMPLETION_AUDIT.md)。

## 自选变量顺序与混合输出

`GPTWork/frame-cost-1230/mixed1.log` 中，直接创建计划时按 REBAR、U3、RF3、H_CFN3 顺序传入变量，旧版保存数值前误报「自选数据重复或缺少时间轴」。HTTP 和队列原本已先整理变量顺序。现在直接计划也在构造时进行相同的校验和复制，已发布数值仍严格检查顺序、唯一性和时间轴。

`mixed2` 按应用顺序处理，`mixed3` 用更正后的直接计划，均调用 8595660 包内脚本。第一次外部检查错误地将未排序的原列表作为回执期望值，改用实际计划的 `options.selection` 重验已发布结果。详细检查见 `mixed3/consistent.json` 和[混合输出核对](../../06-testing/VALIDATION.md#纵筋静图与位移动画混合输出)。提取与校验进程均已退出。

`plan-focused` 的 148 项计划、表格、预检和并发测试及 `plan-docs` 的 76 项文档打包检查通过。改动涉及的三份 Python 文件与 8595660 相比，Ruff 提示同为 9 条，无新增。`plan-regression` 最终 1,215 项全部通过。

[1d0a5ee 目录包](../../05-development/RELEASE.md#开发机候选包-1d0a5ee)完成[五批原生切换](../../06-testing/VALIDATION.md#1d0a5ee-原生混合输出切换)和[独立标识升级](../../05-development/INSTALLATION.md#开发机候选包-1d0a5ee)。`GPTWork/frame-cost-1230/native-new-ef482d5b` 留存四次资源刷新采样、两成员五批回执及窗口退出证据。父目录的 `native-verification.json` 核对两套缓存、工作表、日志时间、GIF 及静图。`mixed4/consistent.json` 为最终版纵筋混合输出复核。所有检查、桌面程序及其后台均已退出，无遗留测试注册项。未启动新求解。原始模型未移动，ODB 测试位置均在 G 盘。16 份临时脚本及 22 份基线源码已按路径和 SHA-256 核对后转入 `GPTWork/Temp/frame-cost-1230-tools`。

准确续接点为进一步量出有筋模型 `rebarValues` 中 S11 读取、坐标回退、截面与分层统计各自耗时。101 帧全帧一次运行中该阶段 8.482 秒。保持实例、单元、截面面积和拉压符号一致，先对照旧版再决定是否采用批量读取。外部事项继续见[完整迁移核对](../../06-testing/COMPLETION_AUDIT.md)。

## 完整提取与损伤峰值

正式提取和旧别名直接执行同一份计算脚本。结构扫描与绘图通过相邻模块运行。预扫描和完整提取共用时间轴和损伤块检查。分组绘图若已取得请求编号后中止，保留该请求的失败状态。发布脚本核查新增依赖。见[实现定位](../../03-features/FUNCTION_INDEX.md)和[真实工程及样例](../../06-testing/VALIDATION.md#完整提取与损伤分块对照)。

本轮过程材料在 `GPTWork/frame-cost-1230`。`access.json` 记录两种步布局逐帧读取，`bulk.json` 记录积分点访问开销。`old1` 至 `old3` 与 `next1` 至 `next3` 为选帧对照，`wideOld` 和 `wideNew` 为全帧对照，`bars1`、`bars2` 和 `singleRebar` 为工程表检查。初版 `draw1` 的桩身投影有差异，已改正。`drawold` 与 `draw2` 对照通过。摘要在 `comparison.json`。真实合成样例脚本使用 `--abaqus D:\SIMULIA\Commands\abaqus.bat`，见 `GPTWork/damage-ring-gghqg7dy`。早期未改绘图入口时另有 `GPTWork/damage-ring-7gcpt_8s`。

`loader-tests` 的 191 项针对性检查和 `final-regression` 的 1,211 项组合回归通过，`docs-pack` 的 76 项导航与打包检查通过。65 份文档的 1,947 处章节链接已核对。对照 `a12ff56` 检查 19 份 Python 变动，Ruff 提示从 132 条减至 93 条，无新增规则或消息。真实读取、样例和测试进程均已结束。

目录包与混合输出复验已完成，直接计划的变量顺序问题及后续检查见[本次接续记录](#自选变量顺序与混合输出)。

## 同组数据预扫描进程复用

2026-12-30。F017、F020、F022、F030。按上轮续接点将加载点、接触历程和启动分开计时。[实测分段与六份副本对照](../../06-testing/VALIDATION.md#同组数据预扫描进程复用)发现逐帧访问和启动占主要时间。保留逐帧读取，用同组的空闲进程接续读取所选数据。与 CAE 共用并发上限、回执和取消逻辑，按读取类型单独计数。界面提示、日志含义和适用范围见[Wiki](../../repowiki/postprocessor.md#为什么读取的模型比-cae-启动次数多)。

`GPTWork/scan-measure-1230` 中的 `mixed-oldall10` 试用两个同时间戳输入各自的三个路径，预扫描六次但数值阶段复用四次，零命中断言失败。换成六份修改时间不同的验收副本，`mixed-all11` 核对通过。查找现有副本时仅结束了本轮只读目录枚举，随后才进行第 12 到 15 对正式计时。八批均已结束，来源、缺项、CSV、工作表和总计时均已复核。`focused` 的 205 项通过，后续增加取消、并发缩减与旧回执测试。

[单并发轮换、双并发 CAE 和再次读取](../../06-testing/VALIDATION.md#进程轮换与再次读取)均通过。当前 `suite` 的 1,198 项后处理、控制面、WinUI 外壳及共享设施回归通过。`docs-core` 的 76 项文档导航和打包检查通过。测试进程均已退出。六份改动的 Python 文件经 Ruff 复核，旧版已有的 18 条提示仍在。与 2cb830a 按文件核对规则、条数和消息，无新增，见 `lint-diff.json`。

[1ff5b11 目录版](../../05-development/RELEASE.md#开发机候选包-1ff5b11)已完成[五批原生切换](../../06-testing/VALIDATION.md#1ff5b11-五批原生输出切换)和[独立标识升级](../../05-development/INSTALLATION.md#开发机候选包-1ff5b11)。临时脚本与对照源码共 13 份，经检查路径和 SHA-256 后移至 `GPTWork/Temp/scan-measure-1230-tools`。正式安装未变，未求解，未修改或移动原始模型。

五批切换中将并发由 2 调至 1 后有一次即时查询未读到摘要。单独复测切换 8 次，24 次采样均读到同一控件和完整摘要，重新打开选项仍为勾选。复测脚本三份已归档至 `GPTWork/Temp/scan-measure-1230-observer`。两个桌面、各自后台、观察脚本、构建和安装验证均已退出，未留测试注册项。

准确续接点为分开核对 `selected_values.py` 的 `timeline` 跨分析步取帧与重复访问场目录的耗时。先以 `mixed-all1` 的两种步布局验证序号、场分量和时间轴，保留多步首帧去重及来源检查，不以减少帧数换取速度。另按[迁移审计](../../06-testing/COMPLETION_AUDIT.md)保留独立净机、签名与正式标识、混合 DPI、真实断网、GPU/MPI 和长期作业等待验项。

## 荷载分担全程曲线

2026-12-30。F017、F022、F030。新增[按需全程曲线](../../03-features/POSTPROCESSING.md#全程曲线与自动选帧)，默认关闭。工作区保存偏好，提交时只改自动选帧的请求副本。数据变量、模型原参数与控制面协议保持不变。先对照原版自动和全部帧的四次提取，确认工作簿与曲线一致，选定时间轴随请求变化。随后取消私有荷载分担的重复元数据写入，将自选数据元信息与来源合并保存，数值作业配置在确定最终路径时同步。

G 盘 `GPTWork/curve-path-1230` 已完成[18 批交替试验](../../06-testing/VALIDATION.md#全程曲线与临时文件同步对照)。`targeted` 129 项通过，`post-test.log` 包含 59 项运行范围测试，`dialog-tests/verification.json` 的 202 项原生控件检查通过，覆盖深浅主题、布局、添加动画、取消和失败重试。

`suite` 的 1,190 项后处理、控制面和 WinUI 外壳等回归通过。[目录版 bc8c4e8](../../05-development/RELEASE.md#开发机候选包-bc8c4e8)的 1,704 个文件和 22 份 Abaqus 脚本已核对。[四批原生切换](../../06-testing/VALIDATION.md#bc8c4e8-全程曲线原生切换)、八个页面和[独立标识升级与卸载](../../05-development/INSTALLATION.md#开发机候选包-bc8c4e8)均通过。两份来源各自的自动与全程数值缓存均有效。

`docs-final` 的文档导航、安装清单和随包说明 76 项通过。README 与 docs 下共 65 份 Markdown 的 1,905 处本地锚点通过核对。

本轮原生窗口、后台、工作区观察、计时与安装检查均已结束。未启动求解，未改动原始模型。4 份测试脚本和 4 份对照源码副本核验 SHA-256 后移至 `GPTWork/Temp/curve-path-1230-tools`。测试记录仍在 `GPTWork/curve-path-1230` 和 `GPTWork/installer-lifecycle-97bd540b6c38`。

准确续接点为分开计量仅数据预扫描的工作进程启动、打开 ODB、加载点场值和接触历程读取。强制重读的结构占 2.471 秒、预扫描占 5.347 秒，先核对各段实耗再调整，保留方向、缺项和时间轴对照。另按[迁移核对](../../06-testing/COMPLETION_AUDIT.md)保留独立净机、正式标识和签名、跨 DPI、远端断网、GPU / MPI 工程验收与切换评审。

## 数值缓存按来源恢复

2026-12-30。F016、F017、F020、F022。接续上一轮首次运行分段排查。修改时间不同的同指纹副本各自有公共结果，但第二份会把第一份有效缓存移入 `_numeric_staging/invalid-*`。对照中 14f2df4 和 1adbc3e 都有此行为，无法据此解释两版的首次运行差值。沿用[结构与预扫描的来源选择](../../03-features/POSTPROCESSING.md#同指纹的多份-odb)，将持久副本制作移出共用写锁，锁内重查归属，复制两端均核对清单。不改变用户结果目录或选择变量的方式。

`GPTWork/input-reuse-1230/targeted` 的 244 项通过，含并发准备、分开恢复、损坏重建、拒绝多余文件、锁取消、发布前改写路径与分段状态。 `backoff` 的 87 项通过，新增覆盖独立缓存串入其他来源、复制中源文件变化、短锁退避及非争用错误。两次专项测试有重叠。

[实测记录](../../06-testing/VALIDATION.md#持久数值缓存的恢复与计时)在 G 盘隔离目录。历史版本四对复查、双副本与不同工程各四对、两种等待方式四对和 12 对短暂争用测试均已结束。首轮汇总假定每次都有 `finalizeWait`，未发生等待时出现 KeyError。仅修正可选计时的读取逻辑后重查已有回执，未重跑成功批次。中间版本 16 份及递增重试版 8 份分别恢复到空结果目录，CSV 与工作表一致。

`suite` 的后处理、控制面并行与队列、结构变更、WinUI 外壳、共享文件锁及结果图接口 1,189 项全部通过，文档、安装清单与随包说明 76 项通过。

[目录版 2e84c8b](../../05-development/RELEASE.md#开发机候选包-2e84c8b)的 1,704 个文件和 22 份 Abaqus 脚本逐一核对。开发机[原生复验](../../06-testing/VALIDATION.md#2e84c8b-数值恢复与原生输出选择)、[独立标识升级与卸载](../../05-development/INSTALLATION.md#开发机候选包-2e84c8b)通过。原生实例、后台、各对照批次和安装检查均已结束，未留测试注册项或进程。4 份过程脚本及 17 份历史对照源码核对 SHA-256 后归档于 `GPTWork/Temp/input-reuse-1230-tools`，证据留在 `GPTWork/input-reuse-1230` 及安装核验目录。未安装正式标识，也未移动原始模型。

准确续接点为从 `same-fixed*` 和 `same-fast*` 的 `metrics.json` 查首次处理的结构与预扫文件同步波动。分开记录每次同步所对应的目标文件和等待时间，核对不同工程及结构报告，保留原子发布、取消检查和同步保证。受控短锁改善不能抵消实测整批增加。另按[迁移核对](../../06-testing/COMPLETION_AUDIT.md)保留独立净机、正式标识、跨 DPI、远端断网、GPU / MPI 工程验收与切换评审。

## 同指纹副本的缓存复用

2026-12-30。F016、F017、F020、F022。上轮对照中，两个副本因修改时间不同而反复覆盖同一指纹和配置的记录。在主记录锁内区分写入路径，另存其他来源的结构和预扫描。按变量补读使用同一路径选择，锁等待支持取消。详见[实现与边界](../../03-features/POSTPROCESSING.md#同指纹的多份-odb)。

`GPTWork/scan-isolation-1230` 中[新旧版各六轮](../../06-testing/VALIDATION.md#同指纹双副本的重复提取)已结束。重复提取中位数减少 94.5%，仅适用于同指纹相互覆盖问题。首次提取这次多用 4.534 秒，不能推断首次变快。

本轮专项初测 170 项通过。增加私有记录检查后，`suite` 含后处理、控制面 API、并行调度、队列、结构变更和 WinUI 外壳，1,149 项通过。覆盖不同来源同时写入、采样区外差异、同路径文件替换、兼容复制与改名、缓存破损、按变量取接触历程、锁等待取消及指纹失效。文档与打包测试 76 项通过。[目录包](../../05-development/RELEASE.md#开发机候选包-02f8bd3)、[原生双成员混合输出切换](../../06-testing/VALIDATION.md#02f8bd3-从出图切换到仅保留数据)和[九项独立测试标识安装升级](../../05-development/INSTALLATION.md#开发机候选包-02f8bd3)通过。后续 4 对空缓存与 12 对双线程写入对照均结束。原生程序及后台正常退出，未遗留测试注册项或进程。六份过程脚本和两份旧版源码按摘要归档在 `GPTWork/Temp/scan-isolation-1230-tools`，回执在 `GPTWork/scan-isolation-1230`。没有修改正式安装。

当轮接续项为定位[首次运行增加的 0.736 秒](../../06-testing/VALIDATION.md#首次运行与缓存写入分开计时)。核对 `empty-verified.json` 与 `write-timings.json`，下一次对照分别记录结构工作进程启动、读取、公共数值版本选择与组结果发布的等待和实际用时。使用同样本的空工作目录和正常不同模型交叉验证，不能因增加用时绕开文件同步、来源或清单校验。独立净机、正式标识、跨 DPI、真实断网及 GPU / MPI 工程作业仍按[验收审计](../../06-testing/COMPLETION_AUDIT.md)单列。

## 后处理日志中的目录和短耗时

2026-12-30。F017、F020、F022、F030。在 `de1e218` 的 `first-history.txt` 中可复现原始 `INDEX_INCREMENTAL` 与 2 毫秒显示为 0.00 秒。新实现只改展示和耗时摘要，保留接口事件、队列检查点及时间戳。详见[功能说明](../../03-features/POSTPROCESSING.md#多模型图像整理与批次耗时)。

`GPTWork/log-display-1230` 中的 `logs` 共 100 项通过，含结构和并行预扫描、API、分组队列及原生客户端请求。`dotnet run --no-restore --project tests/winui_postprocess/OdbPostprocess.Tests.csproj -c Release` 成功，含 38 项恢复和日志检查。[目录版 6ac9954](../../05-development/RELEASE.md#开发机候选包-6ac9954)和[八页与两轮实际输出](../../06-testing/VALIDATION.md#6ac9954-后处理日志与结果路径)验证通过。核对 8 条路径和 5 条计时，原生程序正常退出，3 份过程脚本按摘要归档到 `GPTWork/Temp/log-display-1230-tools`。`docs-final` 文档导航、安装清单及发布说明共 76 项通过，65 份文档中 1,821 个页内链接核对无误。未重做安装测试。

当时待办的副本缓存问题已在[后续开发](#同指纹副本的缓存复用)处理。见 `GPTWork/parallel-finish-1230/cache-recheck.json`。要求不放宽来源校验，保留旧缓存兼容与来源变化失败测试。现场缺口见[验收审计](../../06-testing/COMPLETION_AUDIT.md)。

## 多模型图像整理与批次耗时

2026-12-30。F017、F020、F022、F030。普通整理锁把已编码的成员挡在另一成员的完整编码之后。现在借用仍持有的提前编码名额，资源充足时多运行一个独立成员的整理任务，数值报表仍使用普通锁。更新了输出目录冲突检查、实时提示和实际耗时日志。[实现与资源条件](../../03-features/POSTPROCESSING.md#多模型图像整理与批次耗时) · [对照与两模型结果](../../06-testing/VALIDATION.md#双模型图像整理对照)。

`GPTWork\parallel-finish-1230` 内，`old1` 是首次提取，`old2` 至 `old4` 与 `new1` 至 `new3` 为同一对 37 帧副本的交替实绘。按先旧后新、强制重扫、保持数值配置、两进程、4K 位移与混凝土应力动画重现。另有 `mixed` 使用 37 帧和 101 帧独立来源。普通沙箱读取历史验收目录的分担表遇到 WinError 5，取得只读访问后核对了旧表和新表所有共用列。上述脚本均已正常结束，未启动求解。

`targeted` 专项 81 项通过。加入耗时汇总后，`suite` 中后处理、控制面后处理 API、分组队列、动态并行和 WinUI 外壳共 1,125 项通过。[原生双成员分组](../../06-testing/VALIDATION.md#de1e218-原生双模型整理)、[目录包](../../05-development/RELEASE.md#开发机候选包-de1e218)与[九项独立标识升级检查](../../05-development/INSTALLATION.md#开发机候选包-de1e218)通过。两轮分别耗时 53.94 秒与 8.49 秒。第二轮整批进程峰值 1，仅提取与渲染阶段为 0，结构和预扫描各有一次未命中。`docs-final` 中导航、安装清单和发布说明 76 项通过。65 份文档的 1,807 个页内链接检查未发现错误。原生验证结束，前后台均退出，未终止用户进程。5 份过程脚本和 6 份旧源码副本已按摘要归档至 `GPTWork/Temp/parallel-finish-1230-tools`，结果保留在 `GPTWork/parallel-finish-1230`。

准确续接点为检查同指纹不同写入时间的副本缓存共用位置问题。复现方式见原生验收记录，保留来源校验，检查两份结果的来源与时间是否仍正确。运行日志中 2 毫秒会显示为 0.00 秒，`INDEX_INCREMENTAL` 仍以原始标记显示。独立净机、远端断网和 GPU / MPI 等现场项目仍须另验。

## 大图编码和整理进度

2026-12-30，F017、F020、F022、F030。原先 4K 估算单路就超出 256 MiB，2560×1440 双路合计也超出。相邻帧按条比较后保守调整提前编码估算。4K 双路可共享编码线程，保留两路独立通知、原图回退与完整校验。后台单独记录 GIF 收尾及整理锁等待时间，等待可取消。说明见[后处理](../../03-features/POSTPROCESSING.md#大图编码和整理进度)和[接口](../../api-contract.md#后处理运行中调整并行上限)。

专项测试 72 项通过。开发机 [12 次实绘及双副本验收](../../06-testing/VALIDATION.md#大图提前编码对照)已结束。证据目录 `GPTWork\large-gif-1230`，含 `baseline.log`、`trial.log`、`repeat-*.log`、`again-*.log`、`multi\report.json`、`multi\progress.jsonl`。重现时选择同一已有 37 帧的测试副本，自选桩身位移静图与动画、混凝土 Mises 应力动画，开启单模型并行绘图，进程上限 2，按两种像素尺寸分别强制重绘。只读原测试数据，未启动求解。

回归结果保存在同目录的 `targeted`、`suite`、`docs-prep`。项目虚拟环境运行 `tests/postprocessor`、控制面后处理 API、分组队列、动态并行和 WinUI 外壳测试共 1,117 项通过。文档导航、安装清单和 README 测试 76 项通过。

代码提交 `dfe95fecabadeba11b2e7567daa31c5d559df415` 已完成[原生窗口复验](../../06-testing/VALIDATION.md#dfe95fe-高分辨率自选输出)及[测试标识升级](../../05-development/INSTALLATION.md#开发机候选包-dfe95fe)。原生记录在 `GPTWork\large-gif-1230\native-new-b8f1e018`，对应 `native-check.json` 和 `missing-contact.json`。普通沙箱直接读取隔离目录的 `summary.xlsx` 报 WinError 5，使用相同项目解释器取得该测试目录的只读访问后，核实接触力缺项标记和表中空值。开发机的旧版、候选、安装验收均已结束。临时脚本及基线源码副本 9 份按摘要归档至 `GPTWork\Temp\large-gif-1230-tools`。

准确续接点为使用有完整方向接触历程的独立样本补验 4K 混合请求，并在独立 Windows 环境核对随包运行库。若继续优化，优先对照图像校验和多模型同时整理的时间，保留逐帧和发布前的完整校验。本次没有重跑工程求解或修改正式安装，未覆盖现场远端断网、混合 DPI 和 GPU / MPI 作业。

## 单模型按帧数分配绘图

2026-12-30，F017、F020、F022、F030。旧版即使勾选并行，位移、拉伸损伤与压缩损伤也都分在同一路。现在按实际动画帧数寻找满足桩身起画、纵筋同路、静图同路、每路至少 12 帧和固定范围的分法。双路编码改为先预留两路编码器，再申请辅助校验线程，第二路不可用时渲染前释放首路名额。保持全局 256 MiB 上限和可用内存八分之一的更小值。补画合并时保留本次两路绘图回执，不继承来源批次的进程记录。参见[分配和校验规则](../../03-features/POSTPROCESSING.md#单模型并行绘图)。

测试目录为 `GPTWork\balance-1230`。项目解释器运行 `study.py long oldut:utgif:dualforce oldtc:tc:dualforce oldfour:four:dualforce ref4:four:force` 取得基线，见 `prior-long.log`。以 `b56c0fd` 为参照。首次调整分配后的 `abba.log` 显示两路已经均分，仍有一段动画需收尾时串行校验。确认原因是独立申请辅助线程时重复预留另一路已经取得的编码器名额。修正后 `replay.py` 用固定的两版调度和编码实现运行 `fut`、`ftc`、`ffour` 各四次，编号 0、3 为旧版，1、2 为新版。计时在 `final-abba.log`，逐项校验在 `ab-proof.json`。对照 9 个变量的完整输出用 `study.py full fs:u:force fp:u:dualforce`，见 `full-batch.log`、`fs-fp.json`。两处输入均来自已有 G 盘隔离样本，核对源文件完整摘要，未启动求解。[结果与计时边界](../../06-testing/VALIDATION.md#单模型并行绘图的帧数分配)。

`all-code/result.xml` 记录项目解释器执行 `pytest tests/postprocessor tests/control_plane/test_postprocessing_api.py tests/control_plane/test_postprocess_group_queue.py tests/winui/test_shell_contract.py`，1,101 项通过。先前的 113 项专项包含于其中。六个 Python 文件的 Ruff 检查通过，文档、安装清单与 README 76 项见 `doc-prep/result.xml`。

[245af44 连续五批输出](../../06-testing/VALIDATION.md#245af44-并行补画与完整重画)已核对八页、计算资源表头和选中行、原生勾选、开启与关闭并行、补画与完整重画、纯数据及关闭。在 `native-new-23f0c8e2` 检查 `ui.log`、`resource-rows.json`、`verified.json` 和 `first`、`extra`、`force`、`solo`、`data` 的 `-child.json` 与 `-queue.json`。汇总回执在 `native-check.json`，串行与补画、并行比较为 `ui3-ui1.json` 和 `ui3-ui2.json`。已检查 [245af44 目录包](../../05-development/RELEASE.md#开发机候选包-245af44)及[开发机独立标识升级](../../05-development/INSTALLATION.md#开发机候选包-245af44)。

准确续接点为[跨页与发布验收](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。上述测试与专用前后台均已退出。六个过程脚本已核对摘要，存放在 `GPTWork\Temp\balance-1230-tools`，原位置和摘要见 `test-tools.json`。如需重复计时，在新的 G 盘隔离目录按实际路径设置脚本的目录校验，不覆盖原回执。下一步可核对更大图幅下的内存退回、运行中改变并发及多模型竞争，保留原始模型只读、测试临时目录和产物在 G 盘的约束。

## 独立模型补画与视角核对

2026-12-30，F020、F022、F030。[按变量补画](../../03-features/POSTPROCESSING.md#独立模型按变量补画)覆盖未分组的独立模型。限定实际文件、源指纹、逻辑模型、绘图版本、帧与已应用色标相符，只复用有原始绘制记录的项。部分补画、并行绘图与缩减输出共用视角顺序约束，保留完整重画路径。界面说明、Wiki、接口说明和功能索引同步更新。

本轮在 `GPTWork\render-more-1230` 验收。基线源码为 `7efc854`。先跑 `compare.py paired` 的双进程与单进程对照，`images.py` 在 `d4-d1.json`、`f6-b4.json`、`n1-n0.json` 检出损伤帧不同。用 `positions.py` 的 `serial`、`firstfit`、`replay` 目录保留视口日志和编码前差异，确认重复首个取景仍有误差。修复后执行 `check-final.log` 和 `new-subset.log`，复核 `b0:r0 b1:r1 b2:r2 d4:r3 n1:r4 n1:r5 f6:r6 d5:r7 d4:m0 n1:m1 n1:m2`，每组证据为连字符连接的两批标识加 `.json`。详见[实际差异与耗时](../../06-testing/VALIDATION.md#独立模型补画与视角核对)。

项目虚拟环境运行 `pytest tests/postprocessor tests/control_plane/test_postprocessing_api.py tests/winui/test_shell_contract.py`，1,052 项通过，证据在 `all-current\result.xml`。

补充运行 `pytest tests/control_plane/test_postprocess_group_queue.py`，37 项通过，记录在 `group-cases`。离线构建并运行 `tests/winui_postprocess/OdbPostprocess.Tests.csproj`，见 `dotnet-build.log` 和 `dotnet-checks.log`。文档导航、安装清单与 README 检查 76 项通过，记录在 `docs-code`。

[fa21fa8 四批桌面核验](../../06-testing/VALIDATION.md#fa21fa8-连续追加与纯数据)见 `native-new-2b9d8121` 的 `verified.json`、`resource-rows.json`、`ui.log` 和四组队列及子任务回执。`native-check.json` 汇总输出及 CSV 摘要。首次逐格比对发现两份测试副本的路径不同，逐一验证 Summary!B1 和源文件摘要，再比较其他格。使用 `compare.py paired g1:both:force` 强制串行绘制包含两项损伤输出的参照，见 `both-ref.log`。三批逐帧证据为 `b0-ui0.json`、`b1-ui1.json`、`g1-ui2.json`。安装验收与证据见[独立标识升级](../../05-development/INSTALLATION.md#开发机候选包-fa21fa8)。

准确续接点为[交付核对](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。本轮进程已结束，未更改正式安装。12 个临时脚本在 `GPTWork\Temp\render-more-1230-tools`，保留 `test-tools.json` 核对归档路径和摘要。复现实验需另建 G 盘隔离目录并更新相应脚本中的目录校验，勿覆盖现有批次。若要评估提速比例，应在统一缓存、相同负载和相同输出下重复测量。

## 混凝土损伤积分点读取

2026-12-30，F017、F020、F022。实测 CAE 的耗时集中在生成已筛选子集的数据块。改为逐帧核对子集点数、原场点数、块位置与单元归属，合格才复用原场块。形状异常、数据不完整或读取失败全部回退。保持 CAE 活动显示组峰值、每帧的损伤阈值、自动选帧和缓存判据。实现见[功能说明](../../03-features/POSTPROCESSING.md#损伤预扫描与选帧记录)。

- `GPTWork/scan-timing-1230` 中 `damage/result.xml` 的 64 项专项通过，已包含在 `post-tests/result.xml` 的 978 项中。项目解释器执行 `-B -X utf8 -m pytest tests/postprocessor tests/control_plane/test_postprocessing_api.py --tb=short -q`，缓存和临时目录均位于测试区。
- [分段与成对扫描](../../06-testing/VALIDATION.md#混凝土损伤积分点读取对照)在测试区用 Abaqus 2025 执行 `cae noGUI=profile_scan.py --` 后接任务名。首次找不到分隔符，见 `errors.log` 与 `profile.log`。改为读取任务参数后通过，见 `timings.jsonl`、`pairs.log` 和 `more.log`。按 `pass0` 至 `pass9` 对应旧、新、新、旧、旧、新、新、旧、旧、新，使用 `gjb.json`。补验用 `m12.json` 和 `m13.json`，分别旧后新、新后旧。受限进程不能读历史 `ranges.json`，授权只读比对后 `same-frame-check.json` 核对 14 份回执与 82 个独立计数。三个模型均使用已有 G 盘副本。
- 项目解释器执行 `-B -X utf8 tests/abaqus/verify_damage_fixture.py --abaqus D:\SIMULIA\Commands\abaqus.bat` 通过。见 `damage-ring.log` 和 `GPTWork/damage-ring-wzevo_c8/verified.json`。各测试进程已正常结束。目录版核对见下文。独立电脑等缺口见[迁移清单](../../06-testing/COMPLETION_AUDIT.md#业务验收)。
- 首次文档检查将以脚本路径开头的整条命令当成文件名，见 `docs-before/test.log`。补齐实际执行的解释器参数，复测记录见 `docs-code/result.xml`。

### 97df377 准确续接点

[目录版验收](../../06-testing/VALIDATION.md#97df377-按变量追加图像)已通过。项目解释器以 `-B -X utf8` 依次运行 `cold.py` 和 `choice.py`，第一轮在 G 盘测试区新建隔离副本，第二轮使用该副本。回执位于 `GPTWork/scan-timing-1230` 的 `native-new-7043fb05`、`native-ui-1eea814d`，参见各自的 `verified.json`、`ui.log`、`resource-rows.json` 和各批次的 `*-child.json`。数值核对在 `output-check.json`、`mix-check.json`，逐帧比对见 `image-check.json`。[安装升级记录](../../05-development/INSTALLATION.md#开发机候选包-97df377)对应 `lifecycle.log`。两次前后台均关闭，未残留运行描述。十个过程脚本按摘要归档至 `GPTWork/Temp/scan-timing-1230-tools`，按 `test-tools.json` 还原时使用新测试目录，避免覆盖已有回执。

2026-12-30 补验部分集合。运行[已知场命令](../../06-testing/VALIDATION.md#已知损伤场的断裂前帧与静图色标)，`GPTWork/scan-timing-1230/partial-field.log` 和 `GPTWork/damage-ring-w2odncc2/verified.json` 已核对。五帧覆盖率、选帧、跨步缺场、静图定标、追加全程范围与源文件摘要全部通过。进程已退出。只扩展了测试脚本，97df377 的应用构建不变。

现场仍缺少无开发环境的独立 Windows、跨显示器缩放和真实网络中断等记录。后续性能复验可选取混凝土集合只覆盖部分损伤单元的已授权工程副本，核对回退时的逐帧结果和耗时。人工场样例没有测量工程模型的回退耗时。未动原始 ODB，未发布安装器。

## 输出选择与长表对照

2026-12-30，F030。WinUI 输出选择框抽出 `OutputSelectionDialog`，实时统计当前草稿。只留数据不影响工程选项和历程。回调写入成功后才更新页面，取消或写入失败不覆盖原选择。`GPTWork/display-1230` 下 `app-compile.log` 构建通过，`posttests.log` 含 46 项范围请求与 48 项草稿检查。`check-01.json` 首次在深色弹窗的位置检查失败。测试改用布局完成后的同行坐标。`check-02.json`、`check-03.json` 在独立通知测试的首次显示时失败，后者记录右下留白均为 12。测试改为等待宿主 Loaded 再测基准。`check-04.json` 和 `check-05.json` 连续两次通过全部 194 项，包含新增的 21 项输出检查。`choices/result.xml` 的 183 项后处理、控制面、界面约定和文档测试通过。未修改通知实现。

F021 的[同构建对照](../../06-testing/VALIDATION.md#长表翻页的句柄对照)见 `matched.json`。首次 `series.py direct query invoke observe peer` 的三个外部 UI 自动化场景在定位按钮前失败，另两个完成。核实三组窗口、控制器和后台退出后，改为按进程及 `WinUIDesktopWin32WindowClass` 查找，`again.py query invoke observe` 三组完成。五组共用 `probe/AbaqusTools.WinUI/Pages/PageProbe.cs`，所有通过的 `verified.json` 都核对了进程退出和描述清理。尚需现场物理输入的长时复验。

[feab37e 成品验证](../../06-testing/VALIDATION.md#feab37e-仅保留数据)通过。回执均在 G 盘项目 `GPTWork/display-1230`。项目解释器以 `-B -X utf8` 运行 `choice.py`、`cold.py`，前者使用已有 G 盘测试副本，后者在该次独立测试目录制作了同摘要的 G 盘副本。两者均通过原生窗口操作发现、编辑、取消、保存、重开、分析和运行。见 `native-ui-13533d7c` 与 `native-new-68674251` 中的 `verified.json`、`ui.log`、`resource-rows.json`、`fast.json` 和各批次的 `*-child.json`。五份 CSV 和工作簿四张数据表核对见 `output-check.json`。安装、升级、卸载见[开发机记录](../../05-development/INSTALLATION.md#开发机候选包-feab37e)。

本轮自有窗口和控制面均已退出，运行描述已清除。14 个过程脚本归档到 `GPTWork/Temp/display-1230-tools`，复现前按 `test-tools.json` 核对摘要及原路径，不覆盖已有回执。正式安装器未安装、未签名。后续继续[现场核对](../../06-testing/COMPLETION_AUDIT.md#业务验收)。性能方面，新目录的自动选帧核对占预扫的大部分时间，若调整需保持断裂前帧、已选时间轴与数值复用条件，不能仅凭无图跳过选帧。

## CSV 深页定位

2026-12-30，F021。原来从末页退过相邻三页后，每个未缓存页都要重新解析长 CSV 的前缀。现在按[逻辑记录保存文本位置](../../03-features/POSTPROCESSING.md#预览长表的首末页f021)，保留文件访问、版本复核和页面错误处理。测试由 `tests/control_plane/test_result_preview_cache.py` 覆盖读取字节量、多种编码、字段内换行、极深空页、重新选择和并发读取。

项目解释器以 G 盘 `GPTWork/csv-nav-1230` 为临时根目录。`base-tests/result.xml` 的 54 项结果预览与客户端测试通过。补充新用例后，`deep-case/result.xml` 的 22 项通过，包含同一张 1,100,034 条记录表的并发读取。

首版 48aa7cf 与 cc4e485 对照时，未缓存页请求中位耗时从 288.22 降至 4.09 毫秒，首次末页从 296.47 增至 345.99 毫秒，见 `compare.json`。首版实窗在 `native-e988ea00/verified.json` 完成 96 次连续翻页和文件变更恢复。为降低首次扫描成本，普通短行延后拆列，增加 16 项边界和长字段测试。`plain-check/result.xml` 共 220 项通过。

修订版 8fb3527 用两版共 456 个请求核对，见 `final-compare.json`。自动化在 `native-c7c1d14b` 前翻第 36 页，读取新摘要后没有立即取得第 499560 行的单元格，`failure-tree.txt` 随后显示 ID 为 0499560，RF3 为 499560，进程已正常退出。现改为先更新单元格再发布摘要，同一布局复用实际控件。原生 `Explorer.Tests` 离屏窗口 173 项检查通过，包括新增的 9 项，见 `explorer/verification.json`。

b96d9ce 的 Release 构建无警告、无错误，`native-source/result.xml` 的 220 项和 `legacy/result.xml` 的 57 项通过。前者覆盖控制面、客户端、分页、WinUI 约定和导航，后者补测 PySide 浏览、结果索引及发布清单。通过[长表对照](../../06-testing/VALIDATION.md#b96d9ce-长表预览)和[独立标识安装升级](../../05-development/INSTALLATION.md#开发机候选包-b96d9ce)九项检查。原生目录包 `native-3125cc42` 和静置对照 `native-99f3ae2f` 的 `verified.json` 均通过，窗口、后台和运行描述已退出或清除。

首次对照。`native-3125cc42/samples.json` 中自动点击 96 次后前台句柄增加 158，静置 220 秒未复现。`probe/AbaqusTools.WinUI/Pages/PageProbe.cs` 是隔离源码副本中的测试入口，没有编入候选包。以项目解释器运行 `probe.py` 后，`native-666a0125/measure.csv` 记录了 113 次采样，无 UI 自动化客户端的 768 次完整翻页未复现持续增长，窗口、后台均已退出。十个过程脚本按摘要归档到 `GPTWork/Temp/csv-nav-1230-tools`，如需复跑，按其中 `test-tools.json` 核对并复制回原测试目录。后续[同构建对照](#输出选择与长表对照)已完成。另需继续[现场验收](../../06-testing/COMPLETION_AUDIT.md)。

## 轮询回归与接续点

2026-12-30，F004、F005、F010。主套件从 cc4e485 启动，项目解释器运行 `-m pytest tests --ignore=tests/common/test_workbench_check.py --ignore=tests/submitter/test_native_window_startup.py --tb=short --durations=18 -q`。临时目录、输出及 basetemp 均在 G 盘项目 GPTWork。两组单列的 Windows 测试在修正安装验收器后另跑。[分项结果及 XML 路径](../../06-testing/VALIDATION.md#2026-12-30-迁移回归与轮询复测)。

复现可运行 `tests/winui_host/test_queue_poll_api.py`。服务端开始传递 `after_revision` 或 `log_for` 后，两个测试观察函数仍按旧签名接收请求，触发 TypeError，导致 3 个本机锁场景与 1 个远程记录写入场景没有走到显式读取。观察函数现仅检查 `wait`，原样传递其余选项给真实实现。连同 `tests/winui_host/test_shutdown_api.py` 共 25 项复测通过。保留原超时、锁竞争时序及断言，无生产轮询代码变更。

本轮构建、自检、升级和回归会话均结束，隔离自检前后台已退出，无需重启历史任务。下一步用独立、无 Python 或 .NET SDK 的 Windows x64 设备复核目录版和安装版，记录主机环境及自检结果。仍需混合 DPI、系统实际注销或重启、物理网络长时 SSH 与中断恢复、有设备或多进程证据的 GPU/MPI 工程、正式标识和签名验收。保留 PySide6 兼容入口。

## 随包运行库来源

2026-12-30。F026 旧自检清理了开发环境变量，但未检查进程实际加载的运行库。现按[发布自检约定](../../05-development/RELEASE.md#随包自检)核对两进程模块，安装后验收还会拒绝缺项、数量不符和布尔值冒充整数。通过同名外部模块、只有兼容库、缺失扩展等反例覆盖误判。

使用项目 Python 在 `GPTWork/runtime-origin-1230` 运行 `tests/common` 下的 `test_workbench_check.py`、`test_installer_manifest.py`、`test_release_readme.py` 和 `test_documentation_navigation.py`。首次沙箱运行因 Windows PowerShell 禁止脚本导致 9 失败、78 通过，见 `first/test.log`。在当前用户权限下不改策略重跑，`native/result.xml` 为 87 项通过。开发期脚本仅将包根目录指向原 ac616eb，在原包没有变化的情况下打开八页并观察到 27 个 Python 扩展，见 `preview/workbench-check-9645476c5d4f4dbe85c1280a0101b7ee/report.json`。本次前后台退出、描述文件清理，未启动求解。

目录包 cc4e485 在中文和方括号路径完成两种自检。首轮升级的八页检查也通过，安装验收器随后误判失败。复现入口为 `packaging/verify_installer.py` 的 `--check-desktop`。安装器返回的文件表有 1,705 个文件，含清单本身。启动报告单独记录清单摘要，仅对表内 1,704 个文件计数。现在直接按 `verified_bundle` 的原始清单比较。新增回归使用真实清单解析器，要求错误的 1,705 口径被拒绝。

首轮完整现场保留在 `GPTWork/installer-lifecycle-9215c2eac50c/verification.json`。核对实际路径、标识、注册、摘要并使用修订的验收器复核报告后，仅卸载该轮独立测试标识，保留 15 份用户数据和额外文件，见同目录 `owned-uninstall.json`。更新后的 Windows 专项 12 项通过，见 `GPTWork/runtime-origin-1230/fixed-extra/result.xml`。

4628950 使用原测试包重跑，见[九项升级与卸载结果](../../05-development/INSTALLATION.md#开发机候选包-cc4e485)和[目录版与安装版的自检记录](../../06-testing/VALIDATION.md#cc4e485-随包运行库来源)。所有自检前后台均已退出，两轮测试注册均已移除。开发期脚本已按原摘要归档到 `GPTWork/Temp/runtime-origin-1230-tools`。

## 远端长日志结束确认

用项目隔离配置和真实 Windows PowerShell、SSH、SFTP 回环复现。MSG 中 `***ERROR` 后写 240 行，LOG 输出本作业完成。修复前返回 succeeded，见 `GPTWork/remote-evidence-1230/before/test.log`。现在返回 failed 和 ABAQUS_REMOTE_ERROR，记录 MSG 来源。仅测试启动脚本，未提交求解。[结束复核机制](../../03-features/REMOTE_JOBS.md#完成证据)。

第一版将复核并入第三次状态脚本，长路径下命令过长，断线测试的轮询计数也被改变（`first/test.log`）。改为两条独立命令，最终仍验证启动身份、锁和全部输出签名。补测发现 PowerShell 在含方括号目录下查询缺失文件可能返回空值（`history/test.log`），改用文件属性明确区分缺失与读取失败。

过程目录 `GPTWork/remote-evidence-1230`。综合回归 267 项通过（`regression/result.xml`）。文件存在判断调整后再次执行远端证据、状态探测、回环及断线专项，40 项全部通过（`end-check/result.xml`）。64 MiB 模拟 MSG 含开头错误及 524,288 行后续输出，LOG 完成行后另有 180 行。Windows PowerShell 本地单次补查 1.03 秒，响应 153 字节。前后两次普通探测分别为 0.535、0.386 秒，响应均为 11,185 字节，见 `cleanBench/measured.json`。该项含进程启动时间，未计入远端网络。

2026-12-30 从 ac616eb 构建，完成[原生窗口持续追加与错误复核](../../06-testing/VALIDATION.md#ac616eb-远端长日志结束复核)及[独立标识安装升级](../../05-development/INSTALLATION.md#开发机候选包-ac616eb)。使用本机固定指纹端点、测试启动器和 G 盘隔离配置。观察到 42 次选区保持、后台 40 次状态轮询、一次结束复核。API 和 WinUI 均确认失败并显示 MSG 来源。

准确续接点在 `GPTWork/remote-evidence-1230`。首次 `live1.log` 记录了窗口成功退出后立即断言描述文件已清除的失败。复查原会话而未重启，见 `live1/verified-later.json`。窗口和后台 PID 均已退出，连接文件已清除。后续脚本应在窗口退出后等待对应后台和描述文件清理。构建、测试和安装检查均已结束，6 个过程脚本按摘要核对后归入 `GPTWork/Temp/remote-evidence-1230-tools`。仍需独立 Windows 净机、混合 DPI、实体服务器大日志和物理断网、GPU/MPI 现场、系统重启及签名发布验收。

## 远端终止记录与重连

[功能与状态](../../03-features/REMOTE_JOBS.md#远端终止请求与重连) · [用户操作](../../repowiki/user-guide.md#断线后怎样终止远端作业)

2026-12-29。G 盘 `GPTWork/remote-resume-1229` 使用模拟作业与独立 127.0.0.1 SSH/SFTP 端点，未访问用户计算节点。项目解释器运行 `pytest tests/control_plane/test_remote_job_recovery.py -k "offline_cancel or rejected_cancellation or pending_cancel"`，修复前 `pre/test.log` 三项失败。旧代码在事务提交前设置线程信号，写入失败返回 503 时模拟服务器收到一次终止。另有离线提示不明确和已请求终止仍接受暂停。现先提交记录后通知线程，恢复分支保留已受理的意图，排队取消不等待线程空闲。

`focused` 67 项、`waiting` 5 项针对性测试通过，两者有重复。WinUI Host 编译 0 警告 0 错误，运行含 10 项远端显示契约检查的测试程序退出 0。`ssh` 测试用生产 SSH 与 SFTP 客户端、固定指纹、白名单命令和本机测试启动器。首次状态探测时关闭连接，离线请求终止，关闭控制面并从同一记录重开。第二次连入后执行终止，在返回回执前再次断开。第三次连接后连续三次确认原任务已结束。输入上传、启动、终止各一次，原 PID 与启动回执一致，允许安全退出。控制面重开在同一测试进程内，使用模拟作业。无现场物理断网或真实 Abaqus 终止。

### 远端终止接续点

代码提交 `97ab4a5`。项目解释器在 `remote-all` 运行 `pytest tests/control_plane/test_remote_*.py tests/winui/test_overview_selector.py tests/winui/test_shell_contract.py tests/winui_host/test_remote_submission_api.py tests/common/test_documentation_navigation.py`，224 项通过。另在 `outputs-resources` 运行 `tests/postprocessor/test_output_selection.py` 与 `tests/control_plane/test_resources_api.py`，43 项通过。每次分别以 G 盘的独立目录作为临时目录和 pytest 根目录，回执为各目录的 `test.log` 与 `result.xml`。

`app1` 中 Windows PowerShell 读取无 BOM 的 UTF-8 验收脚本时发生 5 处解析错误，未启动窗口和作业。补齐编码标识后解析错误清零。`app2` 通过[两次实际断线及原生确认](../../06-testing/VALIDATION.md#97ab4a5-远端终止与两次断线)。前后台正常退出，目录包 1,704 项校验通过。三份一次性脚本与摘要存入 `GPTWork/Temp/remote-resume-1229-tools`。另以独立标识验证[安装升级卸载](../../05-development/INSTALLATION.md#开发机候选包-97ab4a5)，无残留测试进程。

接续工作需独立的现场条件。真实节点仍需核对断网恢复及 MPI 子进程，干净机和混合 DPI 也待复验。不要为验收在用户计算节点提交或终止生产作业。

## 接触力方向与荷载分担

[实现与缓存](../../03-features/POSTPROCESSING.md#按加载方向核对荷载分担) · [读表](../../repowiki/postprocessor.md#荷载分担有空白怎么办)

### 修复与重现

在 G 盘 `GPTWork/contact-axes-1229` 以既有模型副本和隔离结果复现。未启动求解。用 `axes.py prior` 读取 `range-check-1229/directOld` 的加载点与接触表，修复后改用 `axes.py first`。GJB-15 V40D 末帧只记录了第 3 方向和幅值，旧算法把 KEY_1_1 的 CFNM 当成第 1 方向有符号力，写入 +11.343845 kN。组合方向 1+3 则只用了 CFN3 的 10.300458 kN。两项均缺方向 1，不能据此推算其分量。旧成果未改写。

新版在以上两组参数下各有 41 帧标明仅可参考幅值。诊断用方向 3 的原有单元格中 4,879 个一致，123 个零反力占比改留空。对 V40D 最后 10 帧模拟缺一根键、缺整步和重复末帧，分别得到 10 帧部分缺项、10 帧无记录和明确拒绝。源数据、情况构造与新旧结果分开保存。用户原始模型未参与改写。

使用 `reinforced.py steelOld steelNew bars1` 只读复验 GJA-1-R U100D 测试副本。Abaqus 2025 两次实际读取均有 20 个接触列、2,688 个纵筋单元。对照 `bars1/compare.json`，两套读取结果的 CSV 与来源清单摘要一致，预扫描分担表与完整读取后生成的分担表相同。与上轮旧表逐项对照，方向 3 的 101 帧共 3,535 个原有单元格均一致。

### 接触力修复接续点

首次相关测试 `first-focused` 224 项及 `added` 15 项通过。扩大范围后 `suite/test.log` 为 1,093 通过、9 失败。并行测试的模拟公共目录没有 `metadata.json`，补入两份不同状态的记录并验证日志只标记正确来源，`parallel-logs` 2 项通过。另外 8 项受 PowerShell 脚本执行限制，未生成检查报告，在隔离目录重跑整个 `tests/common/test_workbench_check.py`，`ps-check` 10 项全部通过。

干净提交 `df23a631be2ec402d5c3b320c0629e19bfabc439` 复核通过。项目解释器执行 pytest，`suite-final` 中 1,092 项通过，范围为后处理、控制面分组队列、请求与结构增量、旧设置、资源、WinUI 工具栏、文档和发布说明。加独立的 10 项 PowerShell 包检查，共 1,102 项，未叠加子集重跑。原生命令行 `tests/winui_postprocess/OdbPostprocess.Tests.csproj` Release 编译 0 警告、0 错误，测试程序退出 0，记录为 `dotnet-build.log` 与 `dotnet.log`。

[目录包](../../05-development/RELEASE.md#开发机候选包-df23a63)已完成[五轮自选、资源刷新、日志选区和两段动画](../../06-testing/VALIDATION.md#df23a63-接触力方向与队列提示)及[隔离升级](../../05-development/INSTALLATION.md#开发机候选包-df23a63)。五轮请求使用 `rounds.py current <目录版> <完整提交> Axes <清单摘要> 5`，随后 `verify.py Axes`。运行目录和回执保留在项目 `GPTWork`。两组后台、原生窗口和自检均已退出，无待接回进程。11 份专用脚本按原相对目录移入 `GPTWork/Temp/contact-axes-1229-tools` 并核对 SHA-256，清单为 `test-tools.json`。重测需另建隔离输出，不能覆盖旧回执。

后续按[迁移核对表](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)补独立 Windows 环境、真实远端中断与恢复、混合缩放屏幕、系统会话恢复和既有 GPU/MPI 运行证据，正式签名与切换另行验收。保留回滚入口。本次没有修改工程结果或启动新求解。

## 荷载分担与历程补读

[实现边界](../../03-features/POSTPROCESSING.md#荷载分担与历程补读) · [使用步骤](../../repowiki/postprocessor.md#怎样减少工程表的等待时间)

### 诊断与源码验证

全部证据位于本项目 G 盘 `GPTWork/range-check-1229`。使用已有测试副本，未运行求解。旧包 31a2001 在 `Original-prior` 的 GJB-15 V40D 先取 U1、RF1、荷载分担、CFN3 共 25.041 秒，换成仅荷载分担仍需 15.342 秒。在 `base2` 的逐项计时中，41 帧的帧对象访问累计 3.283 秒。换迭代器无提速，`slice1` 报 ODB 序列不支持切片。保留原逐帧访问，消除重复读取。

- 早期 `probe.py` 注入位置不唯一，未启动 Abaqus，改用 `timing.py`。`tabletest.py` 在仅数据任务的图像目录查找数值记录失败，改从成员清单读取公共数值目录。`Original-prior` 第三项及 `Contact-again` 的 CFN1、CFS1 缺列负例均失败且输出为零份，检查旧进程退出后改用存在的 CFS3，`Shear-again` 完成后三组。
- `directOld`、`directNew` 使用两个版本的 CAE 工程表入口。初次 `stage1` 的派生表与旧包不一致，`diff.py` 定位到中间 CSV 的十进制精度。私有输入改用 15 位有效数字后 `stage2` 的 5 份自选 CSV 摘要与旧包完全一致，含 836 条原始 CFN3。原始列不改精度。
- `reinforced.py steelOld steelNew bars1` 使用 G 盘 `p23-1223/real-input` 内已核对 SHA-256 的 GJA-1-R U100D 测试副本，101 帧、2,688 个纵筋单元。两版合选纵筋和荷载分担得到 7 份 CSV 与接触来源清单，摘要全部一致。`bars1/compare.json` 还核对了新路径单独生成的荷载分担表，摘要相同。CFN3 含 505 条原始采样。
- 用项目解释器执行 `-m pytest`，覆盖 `test_output_selection.py`、`test_prescan_reuse.py`、`test_engineering_selection.py`、`test_load_resistance.py` 和 `test_layout.py`。首轮 156 项通过，1 项仍在旧文件中搜索函数文本。改为检查入口和调用实际列名映射，增加历程补读及错误输入测试，`second/result.xml` 中 176 项通过。

### 9801c0e 准确续接点

[五组对照](../../06-testing/VALIDATION.md#9801c0e-荷载分担与历程补读) · [原生自选与缺失变量](../../06-testing/VALIDATION.md#9801c0e-原生自选与缺失变量) · [开发机候选包](../../05-development/RELEASE.md#开发机候选包-9801c0e)。路径均从 G 盘项目的 `GPTWork` 开始。

- `range-check-1229/suite/result.xml` 对应后处理模块、分组队列、后处理 API 和文档导航 1,042 项。`extra` 额外 45 项中 8 个 PowerShell 自检因沙盒 SecurityError 未运行至断言，使用原系统策略在 `outside` 完整复测 45 项通过。覆盖原有后处理兼容、计算资源、扫描增量、分组 HTTP、工具栏、发布说明与随包检查。两份成功回执逐一按类与名称去重，1,087 项，无失败、错误、跳过。
- `rounds.py` 检测到 `Before-prior` 是早期单项试验目录，启动前拒绝复用。核对该进程已退出，改用 `Baseline-prior` 和 `Candidate-current`。两次五组任务分别在 `blankrun.log` 与 `candidate.log`，子任务、请求、进程采样与退出回执在对应目录。`compare.py` 的逐文件和逐单元格检查通过。`Negative-again` 首轮测试器对错误响应中的空 result 取字段失败。重新核对 CFS1 失败、零份输出和退出回执，在 `Absent-again` 只补测 CFN1。两次均无后台残留。
- 实际桌面记录为 `native-range-1229/native-ui-39fb6d87` 下的 `resource-rows.json`、`log-proof.json`、`only-child.json`、`verified.json` 和上级的 `native-proof.json`、`check.log`。随包文件和八页导航检查为 `range-pages-1229/pages/run-2e3024f/workbench-check-4eab3e9755c14e7e8f64e1e7904dba65/report.json`。前后台正常退出，描述文件移除。旧版运行中断的工程模型未重新求解。
- 已完成[隔离安装升级与卸载](../../05-development/INSTALLATION.md#开发机候选包-9801c0e)。源码 9801c0e，后续 2c54fc6 只更新说明。确认本轮前后台、验收与安装器进程退出后，29 个专用过程脚本及测试副本移入 `Temp/range-check-1229-tools`，摘要清单见 `test-tools.json`。其余回执、G 盘隔离样本及结果保留原位。
- 下一步优先对照多向加载及不同分析步接触输出不齐的工程样本，另以相同模型重复测量大批量追加出图。独立 Windows 净机、混合 DPI、真实网络中断、GPU/MPI、系统注销重启及签名仍按[迁移核对](../../06-testing/COMPLETION_AUDIT.md)分别验收。保留 PySide 回滚入口。

## 单模型并行绘图

F017、F020、F022、F030。增加按工作区保存的可选项，默认关闭。[使用方法](../../repowiki/postprocessor.md#单模型并行绘图) · [调度与校验](../../03-features/POSTPROCESSING.md#单模型并行绘图) · [控制面约定](../../api-contract.md#单模型并行绘图)

### 视口和分配方案试验

开发机 `GPTWork/frame-profile-1229` 使用 G 盘 GJB-15 V40D 已有测试副本，未启动求解。先运行 `first` 分离绘图计时，9 个变量各 41 帧和 1 张静图。纯绘图 23.943 秒，土体 4 项合计 16.936 秒，静图再次定位累计 0.049 秒。关闭颜色编码更新的 `colors` 为 23.810 秒，未采用。把土体应力单独交给新视口的 `splitA` 耗时 21.422 秒，但 SOIL_S33_XZ 第一帧有 15 个像素差异，未采用。

两侧都从桩身变量开始的试验按帧核对通过。480 × 360 像素的 `singleA`、`pairsA` 分别 27.241 和 17.171 秒，1500 × 1000 的 `singleHi`、`pairsHi` 分别 48.940 和 31.084 秒。两种图幅的 378 对 PNG 均逐文件摘要相同。时间包含 CAE 启动，未含预扫和 GIF 编码。接入正式绘制与编码函数的首轮 `dualShort` 核对 83 张原图，`serialAll` 与 `dualAll` 各交付 387 个图像文件，摘要、帧率和色标一致。各进程已退出。

### 开发验证

新增分配与合并测试 18 项通过。既有回归与控制面请求检查 208 项通过。`dotcheck/dotnet.log` 中的 46 项请求作用域、37 项恢复状态及工作区兼容检查通过。后处理、控制面两份相关套件及文档导航共 1,017 项通过，首轮 WinUI 编译通过。随后更新并行进程悬浮说明和实时进程与模型计数，目录包见下方复验。

### 38e11b9 准确续接点

[候选包](../../05-development/RELEASE.md#开发机候选包-38e11b9)、[正式队列与原生复验](../../06-testing/VALIDATION.md#38e11b9-单模型并行绘图)和[隔离安装](../../05-development/INSTALLATION.md#开发机候选包-38e11b9)的过程资料均在本项目 G 盘 `GPTWork`。没有启动求解、操作用户原始模型或替换日常安装。

- `frame-profile-1229/Motion-prior` 中的 `round-001` 至 `round-004` 为随包后台发起的分组队列，分别执行双进程、单进程、跨组复用及勾选双进程但上限为 1 的操作。每轮提交内容、子任务、峰值、结果与退出证据在该目录下。对照文件 `frame-profile-1229/package-results.json` 已复核四批的数值、清单与色标。普通沙盒读取隔离输出 PNG 遇访问拒绝，使用同一隔离权限只读核对通过。
- `native-frame-profile-1229/native-ui-524566ac` 首轮自动化在写测试脚本自身的 ui.log 时遇共享冲突。确认进程退出后在新目录重跑，期间避免读取该日志。`native-ui-b8ba2d60` 完成双动画发布后，验收脚本仍按单动画检查“同步编码 37 帧”，导致“查看最新”的文本等待超时。后台实际明确记录 74 帧和两条各 37 帧的校验。确认窗口和后台正常退出，修改测试脚本检查两种变量与合计帧数。

- `native-ui-e7cb072d` 完成八页原生交互并正常退出。六列表头和选中行在三次刷新时保持不动。24 字符的日志选区保留到点击「查看最新」。前后台均已退出。发布两段动画后，独立核对发现混凝土应力 GIF 与 b1fee0e 同名动画摘要不同。该候选包只保留为对照。
- 三组互不重叠的 `pytest` 记录在 `frame-profile-1229`。用项目解释器执行 `-m pytest`，`postprocess` 运行 `tests/postprocessor`、`tests/control_plane/test_postprocess_group_queue.py`、`tests/control_plane/test_postprocessing_api.py` 和 `tests/common/test_documentation_navigation.py` 共 1,017 项。另用 `all-native` 运行 `tests/common/test_workbench_check.py`、`tests/submitter/test_native_window_startup.py` 共 11 项。`other` 在 `tests` 排除前述六个路径，1,154 项及 13 个子测试通过。逐组比对 JUnit 的类名和用例名，合计 2,182 项及 13 个子测试通过。

### 修正双进程视口定位

同一份 GJB-10 V40D 输入和同样的双动画变量，在 `frame-profile-1229/serialCompare`、`dualCompare` 复现 13 帧共 15 个像素不一致。前者最初的过程脚本按精简清单核对保留全部中间帧的输出，报告变量选择不符。改用完整清单验证并独立比对选择与色标，复核原文件通过。`primeView` 先按桩身位移定位视口后再绘应力，37 张均与串行一致。

正式代码从实际绘图顺序中选择首个桩身变量。在另一路只执行该变量的首个有效帧定位和末帧切换，记录并核对视口回执。开发版 `dualAnchor` 与上述串行对照的 75 张白底 PNG、75 张透明 PNG 和 2 段 GIF 摘要逐一相同。原模型和求解状态不变。候选包重建后的核对结果见下节。

### 31a2001 准确续接点

[视口修正验收](../../06-testing/VALIDATION.md#31a2001-并行绘图视口复验) · [候选包](../../05-development/RELEASE.md#开发机候选包-31a2001) · [隔离安装](../../05-development/INSTALLATION.md#开发机候选包-31a2001)。路径均从项目 G 盘 `GPTWork` 开始。没有启动求解，没有移动或写入任何用户原始模型。

- 原生桌面 `native-viewport-1229/native-ui-2222a52a` 中的自动化脚本因复制时丢失 UTF-8 BOM，Windows PowerShell 5.1 解析报告 16 处错误，未启动应用。确认测试控制器退出、隔离配置为空，按字节恢复原脚本并通过语法解析。`native-ui-1edcd6ff` 重新操作八页通过。`native-viewport-1229/native-proof.json`、该次的 `resource-rows.json`、`log-proof.json`、`only-child.json` 记录了原生操作、两路回执和图像核对。前后台已退出，连接描述已移除。
- `frame-profile-1229/anchor-focused` 的 225 项通过。增加定位分支用例后，`anchor-worker` 的 63 项通过。与 38e11b9 相比仅后处理模块及其测试有代码变化。用项目解释器在 `anchor-suites` 重跑前述 `postprocess` 全组，1,023 项通过。与本轮 `other`、`all-native` 的 JUnit 用例逐一比对，无重叠，共 2,188 项及 13 个子测试通过。其中 1,154 项、13 个子测试和 11 项原生启动检查沿用视口修正前的记录。未将重复运行的定向测试累加到总数。 文档更新后另跑 `tests/common/test_documentation_navigation.py`，52 项通过。README 和文档共 65 份，1,470 个本地标题链接无失配。
- `frame-profile-1229/Anchor-current` 为 31a2001 随包后台操作记录，`round-001` 至 `round-004` 使用同一份 GJB-15 测试副本，未修改原件。四次都复用数值，逐批检查图像清单、色标、时长、布局、原始输入摘要和进程峰值。`anchor-package-results.json` 记录计时。后台已正常退出，描述已移除。两套八页自检及安装升级回执路径见本节开头。39 份本轮临时脚本及其测试副本在进程退出后移入 `Temp/frame-profile-1229-tools` 并逐一核对摘要，清单见其中的 `test-tools.json`。
- 接续检查可优先覆盖工程模型的混凝土损伤、纵筋、全程缺场、仅土体切片和非默认视角。仅土体切片继续串行。另按[迁移核对](../../06-testing/COMPLETION_AUDIT.md)补独立 Windows 净机、混合 DPI、真实网络中断、GPU/MPI 记录、注销重启恢复和签名。保留 PySide 回退入口。

## 静图追加动画与逐帧极值

F017、F020、F022。核验同一份 ODB 上静图预扫描的真实覆盖，按变量补齐全程缺少的范围。详见[合并和校验](../../03-features/POSTPROCESSING.md#从静图补齐全程范围)及[追加方法](../../repowiki/postprocessor.md#有了静图如何追加动画)。

### 全程范围开发验证

`GPTWork/image-upgrade-1229` 的 `existing` 中 305 项已有回归通过，新增测试后的 `focused` 中 87 项预扫描复用检查通过。开发版实测在 `candidate`，先对 GJB-15 V40D 工程副本完整读取 41 帧位移和应力的上下限，再从空缓存选择两段静图、追加应力动画、补选末段静图、追加位移动画和逐帧极值。逐项比较时间轴、加载点和有效帧范围。待补应力只测量 31–40 号帧，位移动画及逐帧极值无新进程。

`tests/abaqus/verify_damage_fixture.py` 的新增跨步检查使用 G 盘人工场，运行参数为 `--abaqus D:\SIMULIA\Commands\abaqus.bat`。在 `GPTWork/damage-ring-5344n97n`，既有 0、2 号帧取值 10 和 12，缺口为 1、3、4。补读回执 `stress-gaps-reply.json` 仅有 3 号帧的应力值 14，1、4 仍明确缺场，合并结果与全扫一致。两份样例的损伤、断裂前帧和组色标检查通过。未启动求解。上述进程已退出。

### b1fee0e 准确续接点

[免安装版](../../05-development/RELEASE.md#开发机候选包-b1fee0e)、[隔离安装升级](../../05-development/INSTALLATION.md#开发机候选包-b1fee0e)、[两版各五组出图、两模型统一色标及 WinUI](../../06-testing/VALIDATION.md#b1fee0e-静图追加动画与分组色标)已在开发机复验。程序和安装器均为候选，未替换用户安装，未启动求解，未触碰原始 ODB。

- `GPTWork/image-upgrade-1229` 下，`candidate` 和 `peer` 对照 GJB-15、GJB-12 的独立全扫与补读。`peer/two-model.json` 的两组上下限已与完整逐帧极值和成员倒序核对。两模型均只补测 10 帧应力，再次获取位移动画及逐帧极值时无需启动预扫描进程。
- 同目录 `ImageOld-prior`、`ImageNew-current` 为 77062d7 和 b1fee0e 的正式分组请求、回执和退出记录。`comparison.json` 记录各阶段计时、图表与范围。每版各五组，时间不含应用启动和客户端轮询。
- `GPTWork/native-image-upgrade-1229/native-ui-0d26a61a` 保存六列表头和刷新位置、选择与日志记录，上级的 `native-proof.json`、`full-vs-selected.json` 核验 GJB-10 的 37 帧自选输出和完整模式。实际测试为本机资源刷新，未增加真实断网测试。
- `GPTWork/image-upgrade-1229/focus-final` 中 274 项针对性回归通过。最终以项目解释器运行 `-m pytest tests --ignore=tests/submitter/test_native_window_startup.py --ignore=tests/common/test_workbench_check.py --durations=12`，`all-main` 中 2,152 项及 13 个子测试通过，耗时 725.72 秒。单独运行这两个 Windows 测试文件，`all-native` 中 11 项通过，耗时 9.24 秒。两组共 2,163 项，未重复计入针对性回归。原始记录为各目录下的 `test.log`、`result.xml`。验收进程均已退出，11 份专用脚本已移入 `GPTWork/Temp/image-upgrade-1229-tools`，逐份核验摘要并保存 `test-tools.json`。没有移动测试 ODB 或用户模型。
- 文档导航回归在 `GPTWork/image-upgrade-1229/docs-final` 通过 52 项。README 和 Wiki 等 65 份 Markdown 文件共检查 1,433 处内部章节链接，未发现锚点不匹配。

下一项在相同模型、相同选帧和图幅下拆分 CAE 切帧、显示组和场变量切换的开销。以同帧图像、固定色标、完整帧数和时长为对照，避免从预扫描提速推断绘图提速。现场缺口见[迁移核对表](../../06-testing/COMPLETION_AUDIT.md)，保留旧版回退入口。

## 改选加载点方向

F017、F020、F022。在 Abaqus Python 和 CAE 预扫描中，保留同一加载点向量的其他完整分量，修改方向时只补读缺少的向量。[功能约定](../../03-features/POSTPROCESSING.md#改选加载点方向) · [操作说明](../../repowiki/postprocessor.md#改选加载点方向还要重读吗)

### 加载点方向开发验证

`GPTWork/vector-scan-1229/focus` 中 257 项通过。覆盖节点集求和、单双精度、四种向量、跨步帧去重、缺分量、非数、有限性、完整性、换集合、强制重扫及补读。前置对照在 `GPTWork/first-read-1229/Run1*`。第一次视口探测未注册 visualization，在绑定 ODB 时报类型错误。仅修正测试程序的模块导入，在 `GPTWork/vector-scan-1229/RechecksessionView` 重测通过，四种路径 41 帧一致。旧版五组出图在 `VectorOld-prior`，后台已正常退出。

### 77062d7 准确续接点

[目录包](../../05-development/RELEASE.md#开发机候选包-77062d7)和[五组图表核对](../../06-testing/VALIDATION.md#77062d7-加载点换向与图表对照)通过。G 盘 `GPTWork/vector-scan-1229` 的 `paired` 保存纯数据比对，`cold` 保存相同调用方式的四次计时，`parts` 保存同进程按帧交替的取值耗时。`VectorOld-prior` 和 `VectorNew-current` 包含两版正式分组接口的请求、结果、源文件摘要和关闭回执。第一次比较 `jobLimits` 失败，发现两版独立组名不同。修正验收脚本，逐个断言原组名与本批组名相符，再比对其余全部范围和缺场记录。`comparison.json` 核对通过，不需要重跑出图。

`GPTWork/native-vector-selected-1229/native-ui-ea6b8c1f` 记录实际资源刷新和日志选区，上级的 `native-proof.json` 和 `full-vs-selected.json` 保存原生自选、前版自选与完整模式的对照。八页原生和依赖报告见发布记录。实际操作限开发机隔离目录和测试副本，无新增求解，未操作用户原始 ODB。

`suite/result.xml` 覆盖后处理、选定控制面模块、WinUI、原生客户端和公共设施，1,190 项通过，零失败、零错误、零跳过，pytest 用时 345.72 秒。文档初检 `docs-initial` 和交接复查 `docs-final` 各通过 52 项。65 份说明中的 1,411 处锚点引用均可定位。Ruff 比对六份变动的 Python 文件与改动前的诊断，既有 25 条提示，无新增。

三个窄窗口的验证目录见[资源列复测](TASK-004-ui-interaction.md#77062d7-资源列复测)。本轮后台、窗口和测试进程均已退出。20 个单次验收脚本已核对 SHA-256 并归入 `GPTWork/Temp/vector-scan-1229-tools`，与本轮模型和结果分开。下一步可测量新增动画时补齐普通场范围与渲染各自占用的时间，继续核查首次访问原始帧的成本。仍需按[现场与发布清单](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)补验，保留 PySide6 回退入口。

## 补读普通场复用时间轴

F017、F020、F022。控制面只对同路径、同源身份的有效预扫描提供时间轴。工作进程核对步和序号，逐帧查视口，未确认的帧回查原始仓库。时间轴列由 `selected_values.py` 统一定义。详见[功能边界](../../03-features/POSTPROCESSING.md#补读普通场时复用时间轴)和[分段实测](../../06-testing/VALIDATION.md#分离时间轴和场输出的开销)。

### 时间轴开发验证

`GPTWork/timeline-1229` 的 `profile.log` 和 `trial.log` 为旧版计时与隔离实验，`candidate` 保存开发版五组对照，`focus` 有 231 项通过。首次执行 `tests/abaqus/verify_damage_fixture.py` 并传入 `--abaqus D:\SIMULIA\Commands\abaqus.bat` 时，脚本按模型名匹配已改为数字编号的工作目录，无法找到扫描结果。原始记录在 `fixture.log` 和 `GPTWork/damage-ring-9jvwdhll`。现通过实际 ODB 路径和成员对应，拒绝重复、缺失或未知成员。复测在 `fixture-fixed.log` 和 `GPTWork/damage-ring-dg3jjnlc/verified.json`，两份样例通过且源文件 SHA-256 不变。以上进程已退出。同版本八次交替计时已退出，记录在 `paired/summary.json`。初次文档测试把命令行参数连同脚本名识别为路径，已将两者分开。

### f8e7881 准确续接点

[目录包](../../05-development/RELEASE.md#开发机候选包-f8e7881)完成[两版各五组出图与原生自选](../../06-testing/VALIDATION.md#f8e7881-同一模型的两版出图对照)。`GPTWork/timeline-1229/TimeOld-prior` 和 `TimeNew-current` 均有五组提交、结束状态、后台退出与源文件摘要，`comparison.json` 记录逐项比对。另验 `GPTWork/native-timeline-selected-1229/native-ui-68514970`，上级目录 `native-proof.json` 和 `full-vs-selected.json` 保存界面导出与数值对照。各进程已退出并移除后台连接描述，15 个专用脚本核对摘要后归档到 `GPTWork/Temp/timeline-1229-tools`。仅用测试副本和人工场，未操作用户源模型。

`suite/result.xml` 有 1,164 项通过、零错误、零失败、零跳过，耗时 365.21 秒。文档路径复测 `docs-fix` 通过 52 项。对照八份变动的 Python 文件，Ruff 报告原有 26 项提示，无新增。下一步可单独测量首次读取和加载点提取时获取原始帧的代价，保留完整帧号、时间、增量和加载节点集取值对照。现场与发布仍见[迁移验收清单](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

## 按静图实际帧复用范围

F017、F020、F022、F030。原先只有表达式、模式和断裂前帧设置相同的静图才能复用局部范围。用同一模型依次选择 `0-20`、`10-5，10`、`10-30`、`0-30`，最后增加应力动画可复现重复读取。现由控制面核验来源并计算每个静图变量的缺帧清单，扫描进程只在相应帧测量该变量。[用法和一致性检查](../../03-features/POSTPROCESSING.md#静图变量的选帧预扫描) · [实测](../../06-testing/VALIDATION.md#改选静图帧的预扫描对照)

### 选帧复用开发验证

证据在 `GPTWork/scan-fields-1229`。首批 `focus` 通过 198 项，随后增加同帧冲突、来源选帧完整性和补读时视口切帧检查。`baseline` 和 `updated` 两轮五组只读比对已退出，`times.json` 记录耗时和实际范围数量，各组 `proof.json` 保存对照值，`verified.json` 记录源文件摘要。

### c4a914a 准确续接点

[开发机目录包](../../05-development/RELEASE.md#开发机候选包-c4a914a)通过[五组后台与原生自选复验](../../06-testing/VALIDATION.md#c4a914a-改选静图和动画)。在 `GPTWork/scan-fields-1229` 中，`FrameOld-prior` 和 `FrameNew-current` 各保存五组请求、子操作、源摘要和关闭证明，`comparison.json` 记录文件比对和计时。受限环境无法枚举旧包测试输出的数值目录，经授权读取通过。使用既有 G 盘测试副本，未移动用户源文件，未求解。

`GPTWork/native-fields-selected-1229/native-ui-5361509b` 保存资源行、日志选区和导出记录。同级 `native-proof.json`、`full-vs-selected.json` 记录与完整输出及前一版自选导出的对照。隔离测试进程已退出，后台连接描述已移除。10 个专用脚本已核对摘要，归档到 `GPTWork/Temp/scan-fields-1229-tools`。

组合回归 `suite/result.xml` 记录 1,146 项通过，零失败、零错误、零跳过，耗时 373.06 秒。专项复测 `focused-final` 87 项通过，文档导航 `docs-pre` 52 项通过。对照四份改动的 Python 文件，Ruff 仍报告扫描脚本原有的 16 项提示，无新增。后续性能检查优先看仍需启动 CAE 时的全程场可用性检查，单独统计启动、帧目录和出图。完整迁移仍需[现场与发布核对](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。

## 出图期间校验 GIF 和制作透明帧

F020、F022、F030 的[绘制与回放对照](../../06-testing/VALIDATION.md#动画和透明图的提前处理对照)在 `GPTWork/render-ahead-1229`。`A1`、`B1` 各保存 CAE 计时、负载和文件摘要对比。`ReplayA1`、`ReplayB1`、`ReplayB2`、`ReplayA2` 的 `proof.json` 记录相同帧图的定时回放。初次受限环境读取测试 GIF 被拒绝，经授权重试成功，四轮均已退出。原型 224 项相关测试通过。新增的透明帧损坏测试最初把红色像素重新写成了相同的红色，导致没有触发拒绝发布。改为绿色并先断言文件内容已经改变，34 项复测通过。新增负载控制和容量边界后，图像准备专项 53 项通过。 预留其他模型编码内存后，图像、分组、结果批次和后处理接口组合检查 `integrated` 315 项通过，文档 `docs-pre` 52 项通过。

### 3c15b8a 准确续接点

[开发机候选包](../../05-development/RELEASE.md#开发机候选包-3c15b8a)的文件、七项随包检查和八页启动均通过。G 盘 `GPTWork/render-ahead-1229/Ahead-current` 隔离运行两个分组，结果见同级 `verified-outputs.json`，与 af52225 的同名输出共 1,152 对图像一致。首次准备窗口检查时沿用旧目录断言，在创建窗口前就已停止。核对新路径后，`GPTWork/native-ahead-selected-1229/native-ui-1116f1ee` 覆盖资源刷新、日志选区与真实自选导出，同级 `native-proof.json`、`full-vs-selected.json` 记录文件与数值核对。测试窗口与隔离后台已全部退出，连接描述已清除。

后处理、WinUI、原生客户端及相关控制面组合回归 `suite/result.xml` 共 1,135 项通过，零错误、零跳过，耗时 407.37 秒。文档导航 `docs-qa` 52 项通过。变更的 Python 文件与上次提交比较，Ruff 未发现新增问题。两项既有告警仍在原位置。

补测同一版本下的开关对照时，`B2` 的测试脚本未导入 `shutil`，在磁盘空间预检处停止，未运行 CAE。确认测试进程已结束、目录仅留下配置文件后补上导入，保留失败目录，用新目录运行后续对照。

[四次真实出图](../../06-testing/VALIDATION.md#同一版本交替开启和关闭提前处理)的记录为同目录中 B4、A4、A5、B5 的 `comparison.json` 与 `cpu.csv`。二次文件核查见 `actual-pairs.json`，同样本出图和整理均值 96.41 → 80.29 秒。全部测试进程与会话已结束。11 份本轮过程文件已转入 `GPTWork/Temp/render-ahead-1229-tools`，逐项核对 SHA-256。后续需按[验收清单](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)在独立无 SDK 的 Windows 环境、真实网络与不同缩放的物理显示器上验收。

## 逐帧色标检查与纵筋标签

2026-12-29。F020、F022、F030 的[绘图核对](../../06-testing/VALIDATION.md#固定动画色标与纵筋表内存)在 `GPTWork/legend-draw-1229`。试验 `First` 核对九项变量的实际色标属性。旧版 `A1`、新版试验 `B1`、`B2` 和旧版 `A2` 顺序运行，每轮保留 `comparison.json`、`splits.json` 和 `cpu.csv`。合并纵筋读取后 `Combined` 的 378 张图全部相同。含纵筋模型 `Rebar` 比较脚本因历史记录没有 `cae_render_ms` 抛出 KeyError。已确认 CAE 和测试进程均退出，直接对现有产物重新核对来源、请求标识、色标和 1,122 个文件，旧版时间留空。内存实测见 `rebar-memory.json`，仅压力测试重复 CSV 行。专项测试 `focused` 227 项通过。补充中文错误信息后，文档与绘图回归 `doc-headers` 95 项通过。

### af52225 准确续接点

[开发机目录包](../../05-development/RELEASE.md#开发机候选包-af52225)通过文件、依赖与八页启动检查。G 盘 `GPTWork/legend-draw-1229` 的 `Shipped/comparison.json` 记录含纵筋的 1,122 张图片核对。无纵筋模型由 `Plain-current` 随包后台执行，两种尺寸共 1,152 对文件，结果见 `verified-outputs.json`。原生 `GPTWork/native-legend-selected-1229/native-ui-9fb19b7b` 实测本机资源三次刷新和按变量导出，同级 `native-proof.json` 与 `full-vs-selected.json` 记录退出、摘要和精度。测试窗口、随包后台与出图进程已结束，未启动新求解。已将 31 份试验文件按清单迁至 `GPTWork/Temp/legend-draw-1229-tools` 并核实 SHA-256。[数值与图像核对](../../06-testing/VALIDATION.md#af52225-目录包复验)

组合回归初次 `suite` 通过 1,117 项，`tests/winui_host/test_queue_poll_api.py` 中本机运行锁参数失败，单文件复测 3 项通过。旧断言无法区分手动读取错误、下一次自动读取忙碌和自动读取数据过期。用 `queue-contention-reproduce` 在严格读取成功后安排另一次写入取锁，稳定重现相同错误，首次失败时具体分支无记录。调整测试客户端，仅对自动读取明确返回的 `refreshPending` 做有限重试，手动读取与第一次确认的快照必须直接匹配。产品协议与刷新周期未改。新增交替取锁场景后，队列轮询与增量快照共 9 项通过，记录在 `queue-contention-fixed`。

同目录 `suite-final/result.xml` 记录后处理、WinUI、原生客户端与相关控制面组合回归 1,119 项全部通过，耗时 325.96 秒，零错误、零跳过。包含交替持有两把锁的用例。文档导航 52 项通过。各验收命令均已结束。后续按[现场验收清单](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)在不带 Python 和 .NET SDK 的独立 Windows 环境复测，继续保留 PySide 回滚入口。

## 完整输出与绘图同步编码

首次出图用 GJB-15 V40D 的隔离副本核对。过程目录为 `GPTWork/render-pass-1229`。同一时间轴 41 帧，共 9 个变量，各有 41 张帧图和 1 张静图。按相同视口将变量放在同一帧连续绘制，`candidate1` 减少了切帧，却增加了切换变量的开销。与原版 `baseline1` 的纯绘图 28.509 秒相比，合并变量为 32.504 秒，交替顺序 `alternating1` 为 27.927 秒。三者均逐张匹配原始 378 张 PNG。试验 `refresh1` 全程禁用刷新，378 张图全部出现像素差异。`defer1` 每次打印前恢复刷新，图像一致，用时 29.624 秒。以上均未合入，保留原来的绘图次序和视口操作。

完整模式已在绘图期间同步编码，沿用原有按变量模式的名额和内存预算。基准 `GifBefore-prior` 使用 111950a 后台、禁用跨组图像复用、复用正式数值，分别输出 1500 × 1000 双底色和 480 × 360 白底。两个组校验 765、387 个文件，后台已退出。原有 151 项专项通过，新增完整模式后 201 项图像相关回归通过。完整模式通过显式工作进程参数开启帧通知，旧版入口无需接收通知。后续 334 项回归首次 333 项通过。`tests/postprocessor/test_numeric_publication.py` 的测试替身 `change` 未透传新增关键字参数 `notify_frames`，触发 TypeError。已改为向被包装的当前阶段原样转发参数，保留来源变化后禁止发布的断言。修复后 61 项关联测试通过。

### dc86310 准确续接点

[两种尺寸的实测对比](../../06-testing/VALIDATION.md#dc86310-完整模式同步编码验收)与[目录包](../../05-development/RELEASE.md#开发机候选包-dc86310)核对完毕。基准和同期复测位于 `GPTWork/render-pass-1229` 的 `GifBefore-prior`、`GifAfter-current`、`GifRepeat-prior`、`GifPair-current`。逐图核对分别见 `verified-outputs.json`、`verified-pair.json`。两次分别适用各自的测量负载，不能从任意两次单独运行推算所有模型的加速比。

`GPTWork/native-gif-full-1229` 首个窗口 `native-ui-20d9a8ac` 在本机刷新时遇到按钮禁用，见 [TASK-004](TASK-004-ui-interaction.md#轮询期间手动刷新本机)。第二个窗口 `native-ui-a0d2bd5e` 因验收脚本调用了不存在的下拉框选择接口而退出。已修正为 `SelectionPattern.Current.GetSelection()`，保留两个现场记录。第三个窗口 `native-ui-f5929651` 完成自选切回完整输出、真实导出、选区与完整结构浏览。三次验收进程均已退出。

后续 [dd3394a 开发机复验](../../06-testing/VALIDATION.md#dd3394a-本机刷新按钮)的选取记录为 `GPTWork/native-selected-1229/native-ui-6b0d8749`。首次按 CSV 原文逐单元格核对未通过。检查后定位到时间与位移的末位小数显示差异，未调整输出精度，在原始值上记录最大差值及 15 位有效数字对照结果。37 行的共同分量均已核对。

`GPTWork/render-pass-1229/suite/result.xml` 记录 1,097 项后处理、控制面、WinUI 与原生宿主等测试全部通过。文档导航 52 项通过，回执为同目录上一级的 `docs-final/result.xml`。八页、原生操作、四次两图幅对照与组合测试的进程均已退出。本轮 35 份临时脚本及方案片段已按清单转入 `GPTWork/Temp/render-pass-1229-tools` 并复核 SHA-256。复用脚本前先检查记录中的绝对路径与测试版本，不要在旧回执上重跑。下一步在固定整机负载下按交错顺序采样绘图和编码耗时，继续按[完整迁移核对](../../06-testing/COMPLETION_AUDIT.md)执行尚需现场环境的条目。

## 结构读取耗时和缓存等待

上轮参数扫描超时时，操作已经记录 `SCAN_START`，进度仍为「等待执行」。这次从开始核对来源起就报告正在进行的工作。结构扫描单独记录 worker、核验、缓存与报告发布耗时。重复扫描时比较报告内容，继续验证来源。等待文件锁支持取消。

过程目录 `GPTWork/scan-timing-1229`。首次测试收集发现新增 import 与上一行相连，已修复。新增专项 `steps2` 4 项通过，`scan` 120 项通过，包括 3 个单模型缓存等待取消用例。上轮超时用例本轮 1.75 秒。原生服务测试日志 `dotnet.log` 通过增量结构进度和日志时间戳检查。另在 `prior` 使用上一目录包 11d0a46 做同一组三个 GJB 隔离副本的基准，已正常退出并复核源文件。

### 111950a 准确续接点

开发机[结构读取和缓存等待](../../06-testing/VALIDATION.md#111950a-结构读取和缓存等待)与[八页检查](../../05-development/RELEASE.md#开发机候选包-111950a)通过。在 `GPTWork/scan-timing-1229` 对照 `prior` 与 `current` 的 `rounds.json`、`final-0.json` 及 `closed.json`。新版另有 `current/interruptions.json` 和三组等待及取消回执。原生证据在 `GPTWork/native-scan-1229` 的 `scan-proof.json`、`native-proof.json` 和 `native-ui-2199df16`，含 `pending-report.json`、`quick-log.txt`、`fast.json`、`resource-rows.json`、`log-proof.json` 与 `verified.json`。八页报告在 `GPTWork/scan-pages-1229/pages/run-3bcef55` 下。两个比较后台、八页检查和原生测试窗口及其后台均已正常退出。全程在 G 盘测试副本内进行，未移动原模型或启动求解。

本轮合并回归 1,085 项全部通过，用时 319.71 秒。上轮超时的参数扫描用例保留原 5 秒等待上限，本轮用时 1.358 秒。该用例模拟 worker，实际 Abaqus 时长以三模型记录为准。采用项目解释器，以 G 盘独立临时目录运行 `-m pytest`，覆盖后处理、WinUI、原生客户端、共享基础组件，以及结构扫描、队列、取消、恢复、通知和接口相关的控制面测试。合并日志及逐项耗时见 `GPTWork/scan-timing-1229/suite` 的 `test.log` 和 `result.xml`，测试进程已退出。可单独运行 `-m pytest tests/control_plane/test_postprocess_scan_changes.py -q` 复测。文档导航 52 项通过。10 份一次性测试脚本已移入 `GPTWork/Temp/scan-timing-1229-tools`，逐份核对 SHA-256，清单为 `test-tools.json`。

后续若再次出现等待，先核对 `progress.scanDetail`、`activeTasks` 和每阶段 `taskMs`，将工作进程、缓存写入和报告发布分别计时。若只是查询变慢，记录本机 HTTP 往返和阶段时间，勿重复启动任务。高磁盘负载、独立无 SDK 机器和异 DPI 跨屏等见[完整核对](../../06-testing/COMPLETION_AUDIT.md)。保留旧版回滚入口。

## 11d0a46 准确续接点

本次只调整逐帧图的准备与移入方式。包内八页和退出检查见 `GPTWork/transfer-1229/pages/run-5998bbc`。沿用 [c222e9a 版实测](#分变量重绘)的 WinUI 界面，未重复全套鼠标和输入操作。GJB-15 V40D [完整输出对照](../../06-testing/VALIDATION.md#11d0a46-完整输出复验)记录在 `GPTWork/field-models-1229/Fast-current`。两轮均已结束。开启、关闭跨组复用分别为 15.956 秒、49.873 秒。同名图像与动画的 387 组 SHA-256 全部一致。复查 `GPTWork/field-cache-1229/verified-fast.json`、`verified-full.json`、`field-verified.json`、`tables-verified.json` 和 `GPTWork/native-fields-1229/native-proof.json` 可区分三组验收及原生交互。已将 24 份本轮临时脚本核验转存到 `GPTWork/Temp/field-cache-1229-tools`，清单为 `test-tools.json`。未移动用户模型，未启动求解。

11d0a46 合并回归共 1,079 项，1,078 项通过。唯一失败项为 `tests/control_plane/test_postprocess_scan_changes.py` 中的 `test_parameter_scan_is_opt_in_for_plots_and_full_output`。首次 `counts` 请求 17:16:33 创建，5 秒内仍在运行，缓存内容和元数据分别于 17:16:42、17:16:46 写入。同一文件以原参数复测，16 项全部通过，其中该用例 1.91 秒。合并回归中先前的 9 个批次、2 个通知与 2 个分组队列超时用例均通过。没有放宽超时或跳过断言。高负载下响应时间仍需跟踪。 日志和 XML 位于 `GPTWork/field-cache-1229/final-suite` 和 `final-scan`，两次会话都已退出。可用项目解释器和独立的 G 盘临时目录运行 `-m pytest tests/control_plane/test_postprocess_scan_changes.py -q`。下一步在可控的高磁盘负载下分别记录参数扫描等待、工作进程结束和写入缓存的时间，复核取消和失败处理。另见[外部环境待验项](../../06-testing/COMPLETION_AUDIT.md)，保留 PySide6 回滚入口。 文档导航首次检查将文件名和 pytest 用例名连读为路径。已分开标注文件和用例，保留路径校验。 `GPTWork/field-cache-1229/docs-verified` 的 52 项文档检查通过。

## 分变量重绘

原生分组执行先尝试复用整批，未命中时对照每一个变量的静图和动画。完整模式保留逐帧图，原始任务选择不受临时绘制请求影响。回执会区分本次重绘变量和各原始批次的贡献。原有 186 项关联测试、分变量专项 20 项通过。隔离 G 盘副本 6 份均已通过 SHA-256。

[c222e9a](../../05-development/RELEASE.md#开发机候选包-c222e9a) 八页自检通过，记录为 `GPTWork/field-cache-1229/pages/run-4324847`。原生交互记录见 `GPTWork/native-fields-1229/native-ui-87ca5e22`。六模型四组结果见 `GPTWork/field-models-1229/Check-current`，完整模式三组结果见同级 `All-current`。两批均正常退出并复核源文件。[自选图像](../../06-testing/VALIDATION.md#c222e9a-六模型分变量重绘实测)逐一相同，[完整模式](../../06-testing/VALIDATION.md#c222e9a-完整模式与磁盘开销)同样保持一致，但本次复用较慢。

### c222e9a 准确续接点

验证记录在 `GPTWork/field-cache-1229`。用 `verified-full.json` 核对完整模式三批图像。已按 8 个变量交替测量 344 份原图的复制与移动。原始记录在 `file-test/timing.jsonl` 和 `pool-test/timing.jsonl`。按变量移动目录可把 344 次移动减至 24 次，四路复制没有稳定优势。保留单路复制。合并前核对暂存目录，不允许夹带文件或覆盖已有目标。

扩大回归 `suite` 共 1,075 项，首轮 1,064 项通过，9 项 ODB 批次测试和 2 项通知接口测试等待超时。原参数复测这两个文件，`retry-batches-events` 40 项通过。目录移入改动后的 `transfer` 首轮 208/210，24 项分变量测试均通过，2 项分组队列测试分别在 30 秒内未观察到进度、5 秒内未进入验收阶段。单独复测队列文件 `retry-groups` 36 项通过。未修改等待限制。记录都在 `GPTWork/field-cache-1229` 下的对应目录，含 `test.log` 和 `result.xml`。原会话均已结束。保留高负载时的等待风险。

文档导航 52 项通过。两个变动的 Python 文件通过 Ruff 格式及静态检查。[11d0a46 目录包](../../05-development/RELEASE.md#开发机候选包-11d0a46)通过 1,704 份文件、后台依赖和八页启动退出检查。记录见 `GPTWork/transfer-1229/pages/run-5998bbc`。

## 跨组复用相同云图

已实现 WinUI 工作区开关、恢复草稿、分组请求、跨组原图核验与来源记录。无需改动数值计算或 Abaqus worker。专项回归 `GPTWork/visual-cache-1229/reuse2` 145 项通过，.NET 草稿和运行范围检查通过。首次故障为 Windows 测试准备直接覆盖隐藏的 job_config.json 被拒，改用原位打开写入，保留隐藏属性和破坏配置后的拒用断言。

[0ca8d73 目录版](../../05-development/RELEASE.md#开发机候选包-0ca8d73)通过八页启动、自检、资源刷新和按变量输出。六模型对照保持各组独立色标，原图来源可追溯。预扫描与数值均命中时，跨组重绘 28.538 秒，复用 0.920 秒。改变位移色标后 6 个模型均重绘。详见[四轮验收](../../06-testing/VALIDATION.md#0ca8d73-跨组复用与色标变化)。

### 0ca8d73 准确续接点

- `GPTWork/visual-cache-1229/` 下的 `pages/run-56792e5` 为自检，`tables-verified.json` 和 `verified-visual.json` 为图像、表格和计时核对。原生桌面记录见 `GPTWork/native-visual-1229/native-ui-53977caa` 及同级的 `native-proof.json`。模型对照记录在 `GPTWork/visual-models-1229/Check-current` 和 `Changed-current`，均有关闭与源文件校验记录。所有本轮测试窗口、独立后台均已退出，15 个过程脚本已核对散列并移至 `GPTWork/Temp/visual-cache-1229-tools`。
- 首次扩大回归的 `suite/test.log` 记录 1,054 项通过和 1 项超时。复现入口为项目解释器执行 `-m pytest tests/postprocessor/test_compatibility_publication.py -q`，使用独立 G 盘基准目录。并发检查用例在 `first.result(timeout=10)` 超时，当时有另一项大文件复制在进行。隔离复测 `publication/test.log` 9 项通过，该例用时 1.24 秒。尚不能据此认定唯一原因，未更改超时或断言。 在大文件核对和原生测试退出后按相同测试范围、相同超时重跑，`suite-recheck/result.xml` 记录 1,055 项全部通过，耗时 289.59 秒，该用例用时 0.394 秒。
- 下一步按[完整迁移核对](../../06-testing/COMPLETION_AUDIT.md)保留独立净机、混合 DPI、物理断线、真实 GPU/MPI、正式安装与签名等未验项目。原图复用按模型核验，变量级部分重绘尚未实现。保留旧前端回滚入口，不在用户模型上启动新求解。

## 93bb131 目录包与连续查询

2026-12-29，F008、F017、F020、F022、F023、F026。完成[开发机目录版](../../05-development/RELEASE.md#开发机候选包-93bb131)和[六模型分组对照及原生验收](../../06-testing/VALIDATION.md#93bb131-分组查询与输出核对)。两组输出共 12 份，数据及图像的核对无差异。轮询实测覆盖复用和逐次建连，两种方式均没重现之前接近两秒的单次延迟。

### 准确续接点

- 随包启动和退出报告在 `GPTWork/latency-1229/pages/run-0cda590`。实际窗口记录在 `GPTWork/native-latency-1229/native-ui-f4f41c3a`，同级 `native-proof.json` 核对了进程退出、日志、资源刷新和按变量输出。
- `GPTWork/latency-frozen-1229/Check-current` 保存两组输入、逐模型输出索引和计时。后台与验收进程均已退出。开发模式的独立核对首次受输出访问权限限制，改用已授权的只读核对后通过。共 24 个过程脚本核对摘要后移到 `GPTWork/Temp/latency-1229-tools`，原位置见其中的 `test-tools.json`。
- 下一次发生长等待时，需在该次运行内记录首次建连、请求发出到首个响应头、正文读取，并与后台准备及磁盘写入对时。持续负载、混合 DPI、独立净机、物理断网和真实 GPU/MPI 等仍按[迁移核对](../../06-testing/COMPLETION_AUDIT.md)分项验收。保留 PySide 对照及回滚入口。

## 本机查询连接复用

2026-12-29，F023、F022。原后台逐次关闭 HTTP 连接，WinUI 在每次进度查询之前还会检查后台身份。现按[本机查询连接约定](../../api-contract.md#本机查询连接)保留鉴权及实例核对，对无请求体的 GET 复用空闲连接。未改变轮询间隔、排队、缓存或文件校验。已完成[分段计时](../../06-testing/VALIDATION.md#本机进度查询分段计时)。

### 准确续接点

- 诊断中虚拟环境启动器 PID 与实际进程不同，首次在提交前停止。第二次已提交组，采样脚本因局部变量遮蔽退出，按原进程及队列编号接回，未重复提交。首次关闭准备租约过期后，两个隔离后台都已按空闲流程退出。见 `GPTWork/latency-samples-1229/Trace-current` 和 `Observed-current`，后者有 6 份成功回执。
- 首轮 `GPTWork/latency-1229/http` 44 项通过，空闲关闭一项失败。Windows 单向关闭读取时对端未及时收到 EOF。改为双向关闭并处理空闲读取中断，`http2` 复验 22 项全部通过，包含真实 .NET 进度客户端。
- `suite` 关联测试 1,034 项通过，`docs-code` 文档导航 52 项通过。部分关闭场景用例总耗时接近 8 秒，另在 `closure-*` 对照启用及禁用连接复用各两轮，覆盖空闲退出、留在后台、放弃关闭、停止任务四种选择。16 次均通过，.NET 客户端进程最长 0.204 秒，后台 `close` 最长 0.114 秒，没有复现固定等待 8 秒。开发验收的 6 份模型摘要、30 个图像文件和 24 个 CSV 与基准相同。接续验证打包后的六模型连续查询与原生窗口。

## 3302437 原生与分组验收

2026-12-29，F017、F020、F022、F026、F030。[候选包 3302437](../../05-development/RELEASE.md#开发机候选包-3302437)已通过[原生操作和三次分组运行](../../06-testing/VALIDATION.md#3302437-原生操作和三次分组运行)。前两组的配置只改变对比组和强制重扫设置，第三组重启后使用首组名称普通运行。已确认原组的独立批次和逐文件校验。

### 准确续接点

- `GPTWork/ranges-1229/pages/run-b4444c0` 为随包自检。原生窗口验收在 `GPTWork/native-ranges-1229/native-ui-f98afc9a`，同级 `native-proof.json` 为核验摘要，进程均已退出。
- `GPTWork/kernels-1229/Check-current` 保存前两组的回执、轮询记录和输入摘要。组内绘图方式和工作表核对见 `GPTWork/ranges-1229` 的 `frozen-check.json` 和 `tables-verified.json`。回到首组的命令首次因过程脚本缩进错误在启动前退出，确认未生成批次后修正。最终 `GPTWork/kernels-1229/Repeat-current/checked.json` 记录六份复用及原批文件核对，两个后台均正常关闭，描述文件已移除。
- 21 个一次性脚本已按哈希核对迁入 `GPTWork/Temp/ranges-1229-tools`，原位置和摘要见其中的 `test-tools.json`。下一项优先结合 `Check-current/samples.jsonl` 定位首组准备及结构校验时的轮询长等待。不得默认解除原组图像目录约束。仍需按实际环境补齐净机、多 DPI、断网和加速设备的验收。

## 同组范围预扫描进程复用

2026-12-29，F017、F020、F022、F030。确认既有逻辑已经能够按变量补读和跨组复用。针对仍需要打开 ODB 的任务，新增本组内的 CAE 进程复用，调整「并行 Abaqus 进程」帮助说明和运行日志。见[原理和异常处理](../../03-features/POSTPROCESSING.md#同组范围预扫描进程复用)、[实测耗时和内存](../../06-testing/VALIDATION.md#同组预扫描双向对照)。

续接点位于 `GPTWork/ranges-1229`。现有 CAE 三个模型的试验记录在 `pilot`，正反顺序测试在 `single1`、`pooled1`、`pooled2` 和 `single2`，动态调节及取消分别在 `resize` 和 `cancel`。所有自有 CAE 已退出。首轮 `existing` 的两个用例因隔离执行扫描函数时缺少视口名称常量失败，已补齐测试环境，`prescan-ipc` 的 45 项均通过。最终 `ipc-final` 的 167 项专项测试通过。`range-suite` 覆盖后处理、相关控制面、WinUI、原生客户端、共享设施和文档导航，一次通过 1057 项，用时 247.67 秒，两个测试进程均已退出。下一步复测打包版。

## 27b66ea 目录包验收

2026-12-29，F012、F016、F017、F022、F026、F030。干净提交 `27b66ea` 的[目录包](../../05-development/RELEASE.md#开发机候选包-27b66ea)已通过[三级真实链与中断恢复](../../06-testing/VALIDATION.md#27b66ea-三级链与冷启动)、[四组自选输出与重复预扫描](../../06-testing/VALIDATION.md#27b66ea-自选输出与重复预扫描)。当前程序的测试均在 G 盘 GPTWork 内，未启动新求解。每组仍有约半分钟用于读取场范围。继续优化时应分开统计范围读取和渲染，保留强制重扫语义。

### 准确续接点

- `GPTWork/refresh-1229/final-suite` 为 1049 项关联回归，`pages/run-577bc70` 为八页启动和退出，`tables-verified.json` 为工作簿及逐帧核对。部分目录由隔离进程创建，沙箱读取被拒后已在原环境按只读方式复查。普通自检只覆盖启动与退出。
- `GPTWork/sequential-result-batch-e5668fffea9f/verification.json` 与 `GPTWork/frozen-batch-interruption-55c780703516/verification.json` 分别是已算完的三级模型合并及中断夹具。前者两次冷启动，后者三次。均已退出。
- `GPTWork/rescan-groups-1229/Check-current` 的 `observations.json`、`times-verified.json`、`closed.json` 和 `verified-sources.json` 记录分组、耗时、退出和来源。监督会话 62665 正常结束，后台 189184 退出码 0，连接描述已移除。后续检查应先看组记录和源文件哈希，不必重新求解。
- 本轮 10 个一次性检查脚本已移至 `GPTWork/Temp/refresh-1229-tools`，按 `test-tools.json` 记录原路径和哈希并逐项复核。脚本绑定当时的目录和清单，复查优先看现有回执。
- 开发机其他验收沿用下方列明的版本。独立净机、混合 DPI、物理断线、真实 GPU/MPI 和签名尚无新增证据。

## 批量合并状态查询

2026-12-29，F012。将批次的可变工作记录与只读进度分离。[保存中查询](../../06-testing/VALIDATION.md#批量合并保存中的进度查询)在 `GPTWork/refresh-1229/batch-blocked` 复现两次超时，修改后 `work-lock` 的合并与扫描测试共 61 项通过。未改恢复条件和批次文件格式。子任务的独立查询仍需等待它自己的锁。

同目录 `docs-prescan` 的文档及预扫描测试 89 项通过，`regression` 的 974 项通过，后者早于本批次查询修改。上述进程均已退出。最终代码的 `final-suite` 包含后处理、关联控制面、WinUI、原生客户端、合并恢复、共享设施和文档导航，共 1049 项一次通过，耗时 240.59 秒，进程已退出。Ruff 按文件和规则与 def73e5 对照无新增问题，原有 10 条仍保留。下一步核对冻结后台恢复与真实模型。

## 结构重扫的写盘开销

2026-12-29，F016、F017、F022。原先每个模型的临时请求和内容不变的两份缓存都强制同步。现在只对一次性输入省去显式同步，新缓存和报告仍持久化。修改前新增用例有 3 项失败，修改后 4 项通过，关联测试 147 项通过。[六模型对照](../../06-testing/VALIDATION.md#六模型结构重扫)检验了源文件和结果。

续接点在 `GPTWork/refresh-1229` 的 `before`、`after`、`focused`。两次对照和关联测试均已退出。下一步核对目录版分组重复运行、原生页面和完整关联回归。

## 78cc970 验收

2026-12-29。F001、F017、F022、F026、F030。[目录包](../../05-development/RELEASE.md#开发机候选包-78cc970)和两份[安装包](../../05-development/INSTALLATION.md#开发机候选包-78cc970)已构建。八页和三屏窗口检查通过。在[队列查询对照](../../06-testing/VALIDATION.md#写盘期间查询队列)中复现写入等待。原生资源行与自选输出见[结果核对](../../06-testing/VALIDATION.md#78cc970-自选输出与资源刷新)。验收窗口 `native-ui-f39e7958` 首次等待预扫描日志超时，已接回同一隔离桌面并核对原队列成功。原进程 167644、190004 已退出，未再次提交该任务。

`GPTWork/soak-1229/full-recheck` 是应用查询锁改动前已开始的 967 项回归，960 通过、7 项超时。详见 `result.xml`。超时为分组冷启动 `[none]`、结构扫描范围 `[data6-still6-gif6-False]`、参数范围、同名文件缓存，以及结果批次的父项共享、取消和重启 `[final-3]`。此次运行尚未包含后加的两个查询测试，不能代表最终包。WinUI 草稿用例已通过。

[两套连续重绘](../../06-testing/VALIDATION.md#连续六模型重绘与队列查询)均已结束，原控制面 177304、184908 和监控 174636、112720 已退出。旧版 72 组、新版 25 组，输出与基准一致。新版 1,655 次同时段状态查询中没有一次达到 1 秒。复测 [GJB-10 原生日志选区](../../06-testing/VALIDATION.md#78cc970-自选输出与资源刷新)和[隔离标识升级卸载](../../05-development/INSTALLATION.md#开发机候选包-78cc970)均按原时限通过，窗口与安装验收进程均正常退出。

第一次独立回归 `GPTWork/soak-1229/final-regression` 中，先前 7 个超时样例全部通过，合计 968 通过、1 项命令冲突。复现位置为 `tests/control_plane/test_postprocess_group_queue.py` 的 `test_clear_pending_keeps_current_and_source_changes_fail_only_affected_group`。模拟执行器开始只代表任务已启动。此时查询可能读到已提交的版本 2，子任务编号在版本 3 才可见，清空命令按预期拒绝版本 2。测试改为等待子任务编号发布，再清空等待组，清理时总是释放事件。另在阻塞保存用例验证提交完成后拒绝过期命令且状态不变。服务代码仍为 `78cc970`。三轮独立执行两种保存结果和清空等待组，各 3 项均通过，见 `published-1` 至 `published-3`。

第二轮 `release-regression` 为 968 通过、1 失败。原生契约测试 `tests/winui_host/test_postprocess_group_queue_api.py` 在 `PostprocessGroupQueueChecks.cs` 等待首次队列结束时达到 15 秒限时，数据库随后显示 A 取消、B 成功、C 跳过。单独运行 `http-queue-isolated` 按原时限 4.16 秒通过。

最后一轮 `confirmed-regression` 为 962 通过、7 失败，耗时 1728.73 秒。其中 6 项涉及重叠扫描、同名文件缓存、批次取消、实时并发调整、重试范围和远程保存期间本机轮询，均在等待时超时。原生分组队列契约在取消 A 时收到 409。该测试模拟 A 最多等待取消 20 秒，数据库最终记为 A 失败、B 成功、C 跳过。未将整套测试标为一次通过。按 XML 报告逐项重跑同一批 7 个用例，`retry-isolated` 13.94 秒全部通过，版本和时限未变。已按类和用例名确认两份报告恰好覆盖 969 个不同用例。

复测命令在项目根目录运行。将 TEMP、TMP、TMPDIR、ABQ_TMPDIR 和测试数据目录均指向本项目 G 盘 GPTWork 的独立目录，预先核对盘符和实际路径。完整报告在 `GPTWork/soak-1229/confirmed-regression/result.xml`，单项复测在同级的 `retry-isolated/result.xml`。下例的 `--basetemp` 须使用新的空目录。

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m pytest tests/postprocessor tests/control_plane/test_shutdown_protocol.py tests/control_plane/test_shutdown_guard.py tests/control_plane/test_region_extraction_api.py tests/control_plane/test_postprocess_scan_changes.py tests/control_plane/test_postprocess_group_queue_http.py tests/control_plane/test_postprocess_group_queue.py tests/control_plane/test_postprocessing_api.py tests/control_plane/test_operation_journal.py tests/control_plane/test_odb_result_batches.py tests/control_plane/test_live_parallelism.py tests/control_plane/test_legacy_postprocess.py tests/winui tests/winui_host -q --durations=14 --basetemp=GPTWork/next-queue-check
```

文档检查首次将 pytest 用例标识误识别为文件路径，导航测试 51 项通过、1 项失败。文件名和用例名已分开标注。复测 52 项通过，报告存放在 `GPTWork/soak-1229/docs-release.xml`。

准确续接点。上述进程均已退出。未提交新求解，未在 C 盘生成或暂存 ODB。下一步应在稳定的存储环境单独复测整套用例，记录请求、文件落盘与模拟执行器等待时序。不能仅凭一次复跑判定长时间并发下的全部等待问题消失。独立净机、不同有效 DPI、物理断线、GPU/MPI、签名和正式切换仍待核对。

临时验收脚本共 41 个，已按原目录结构存放于 `GPTWork/Temp/soak-1229-tools`，迁移前后核对摘要，清单为 `test-tools.json`。需要复查时直接读取对应测试目录的回执。脚本引用原测试目录和特定的包摘要，重放前须另设 G 盘隔离目录。

## 分组队列轮询与写入

在持续重绘和大组回归同时运行期间，定向重试 `queue-publication` 有 6 项通过、2 项超时。失败项为 `test_fifo_live_append_update_skip_and_stale_commands` 与 `test_cold_restart_verifies_original_outputs_and_never_resubmits_attempt[none]`，均在 30 秒内未观察到下一次状态进展。同一时段在 G 盘新建七个独立 5 KiB 文件，单次 `os.fsync` 耗时 76.9 至 3907.9 毫秒，详见 `GPTWork/soak-1229/durability/latencies-ms.json`，列依次为创建、写入和刷新用户缓冲、系统刷盘、关闭。该对照只说明同期存储延迟，不排除其他因素。停滞上限保留，单独复测见本页的 78cc970 验收记录。文档导航 `docs-queue` 52 项通过。

2026-12-29，F017、F022。旧目录包的持续测试出现一次耗时约 18.2 秒的状态查询。源码中查询与持久化共享同一把锁。该现象能通过阻塞保存复现，单次实测的全部耗时无法归因到某一次写入。现有调度锁继续保护写命令和关闭判断，新增短锁只保护已提交记录的发布和获取。[读取契约](../../03-features/POSTPROCESSING.md#队列状态读取)不引入新字段。

在 `GPTWork/soak-1229` 下，`queue-lock-before` 两个测试均在挂起写入时等查询超时，`queue-lock-after` 两项通过。检查覆盖单条、列表、按版本查询、读者改动副本、保存成功后切换版本和失败后拒绝查询及安全退出。测试用事件控制保存，读取期限保持 2 秒。

`queue-coverage` 的 FIFO 样例在等待 A 发布时超时。该次首个工作簿和数值清单、GIF、成员清单分别到 11:45:59、11:46:05 和 11:46:13 才落盘。真实写入的 FIFO 和冷启动样例采用与成品复核测试相同的 30 秒停滞上限，模拟状态测试仍为 10 秒。等待期间不会用无进展的轮询或日志续期。未改变服务中的超时、写盘要求或结果检查。

## 连续分组与采样线程回收

后续回归 `handles-broad` 962 通过、2 失败。分组测试 `test_fifo_live_append_update_skip_and_stale_commands` 在版本 13 达到整队 10 秒等待期限，数据库在版本 14 显示 A、B、D 成功且 C 已跳过。再次运行 `review-timeouts` 时，模拟 A 的 8 秒等待先失败，更新 B 收到版本冲突。测试现按子任务登记和组结束检查是否持续推进，默认 10 秒没有进展仍失败，绝对期限为初始组数的两倍加一再乘以停滞时限。新增三项模拟时钟测试，覆盖缓慢推进、只有心跳和越过总时限。模拟 A 通过事件等待命令处理完，在异常退出时也释放，另保留 60 秒上限。生产队列版本校验、持久化和调度超时不变。

另一项为工作台草稿测试。在 `handles-broad` 和 `review-timeouts` 中，64 份连续快照遇到 40 秒测试超时，最后已提交的输入分别为 31 和 26。新实现只合并相邻且尚未写入的例行快照，明确保存保留独立任务。测试继续提交 64 份快照，用实际日常保存入口检查最终值 63，另外阻塞写入器检查先后次序、失败传播和恢复。保留原生宿主的 40 秒期限和刷盘。开发机 `--session-checks` 三次为 2498、2009、2298 毫秒，见 `checkpoint-times.txt`。仅表示连续写入检查，不能换算成日常界面提速比例。宿主与 WinUI 编译均零警告零错误。未触发操作系统注销。

2026-12-29。F001、F026、F030 的 [f91c33f 目录版](../../05-development/RELEASE.md#开发机候选包-f91c33f)和[测试标识安装升级](../../05-development/INSTALLATION.md#开发机候选包-f91c33f)已在开发机通过。原生八页、窗口恢复、资源行刷新、日志、原求解状态及[自选输出核对](../../06-testing/VALIDATION.md#三屏版本的自选输出)已完成，测试应用正常退出。核对工作簿时先比较文件摘要，发现不同后逐格对照，唯一不同项为 Summary 的副本路径。

回归位置为 `GPTWork/soak-1229`。首次 `output-review` 在 `tests/control_plane/test_postprocess_group_queue.py` 的 `test_cold_restart_verifies_original_outputs_and_never_resubmits_attempt[versioned]` 等待 10 秒超时，87 通过、1 失败。关闭后测试库记录第一组成功、第二组取消。未改超时值，单项 `queue-versioned-check` 1.72 秒通过，整组 `output-check-2` 88 项 46.44 秒通过。尚不能从单次超时判断原因。

F016、F017、F020、F022、F023。原包连续重绘期间观察到每组新增一个 Windows 句柄。先保留历史记录单独复现，再用真实管理器和模拟扫描器复现，见[两组对照](../../06-testing/VALIDATION.md#采样线程和历史记录)。`handles-baseline` 两项新增测试均能复现，修改 `ParallelActivity.finish`、`track` 和 `PostprocessOperationManager._worker_done` 后 `handles-fixed` 两项通过。原有任务结果、重放和日志继续保留。

旧版 `819e884` 连续验收从 11:00:20 起使用 `GPTWork/soak-1229/Long-current`。结束时核对 `summary.json`、`closed.json` 及 `verified-sources.json`。同路径 `handles-broad` 保留第一次关联回归记录，后续目录包核对见本页的 78cc970 验收记录。

## 同批快速读取和原求解状态

2026-12-29。[六模型十二组实测及基准](../../06-testing/VALIDATION.md#六份工程模型的连续分组与首次读取)记录原包连续运行和新旧版快速读取。原包对 GJB-10 的 37 帧正确发布，但模型行未提示原求解外部终止。新版从诊断数据取得求解状态，在侧栏、模型行和运行日志区分原求解中止与当前提取成功，保留可用帧。扫描进程只在同一批快速读取中复用，按任务逐项关闭文件、检查身份和写入缓存，最多 8 份后轮换。[实现与限制](../../03-features/POSTPROCESSING.md#快速读取的进程复用与求解状态)

测试证据在 `GPTWork/engineering-1229`。首次 `sessions` 回归 108 通过、1 失败，模拟的 9 份文件只含两种不同字节串，按内容定位的缓存只保留两份。已在测试内容中加入唯一编号，未改变程序缓存策略。`broad` 覆盖后处理、WinUI、控制面接口、并发、扫描和分组队列，866 项全部通过。`docs` 76 项通过。`contracts.log` 记录 .NET 项目通过新增 4 项检查。Ruff 检查新增模块与相关测试通过，旧扫描入口和 runner 仍有既有格式、导入和宽泛异常等告警。

[819e884 免安装包](../../05-development/RELEASE.md#开发机候选包-819e884)已完成[原生窗口与分组复测](../../06-testing/VALIDATION.md#原求解未完成时的原生窗口验收)。首次窗口脚本在 GJB-10 仍等待旧模型的 41 帧日志，实际为 37 帧，应用发布并正常退出。改用实际帧数后，快速读取、发布和补全目录的提示均通过，结果与参考一致。Ruff 按文件对照 5482e6b，7 份 Python 文件未新增告警，原有 22 项见 `lint.json`。

准确续接点。原包队列、只读探测、8 轮对照、并发调整与取消、2 次原生窗口、随包自检和新包 6 份重绘均已退出。26 份过程脚本及对照代码转入 `GPTWork/Temp/engineering-1229-tools`，核对清单为 `GPTWork/engineering-1229/test-tools.json`。下一步可复核多组持续运行中的资源回收和不同缩放设备上的状态可见性。此次约六分钟的连续分组未覆盖数小时工程运行。独立净机、跨屏缩放、物理断线、GPU/MPI 与签名仍待验，保留 PySide 回滚入口。

## 自选输出与空纵筋集合

2026-12-29，F017、F020、F022。开发机 4b2ec34 的工程模型对照批次成功，使用配置中显式的无纵筋模式。改用实际 WinUI 窗口的扫描默认值后，GJB-12_V40D 选择 U3、RF3、位移静图及混凝土 Mises 动画，界面提示「请重新选择纵筋集合」，运行按钮不可用。复现见 `GPTWork/prefracture-1229/native-ui-89af89e8` 的 `fast.json`、`failure-tree.txt` 和 `real.json`。前后台已退出，未发起后处理。

[按输出检查纵筋参数](../../03-features/POSTPROCESSING.md#按输出检查纵筋参数)同步修改行状态、批量参数对照、请求解析、运行前检查。选择改变时不写回模型配筋状态。`bars` 的 HTTP、结构预检、队列和 WinUI 工具栏 69 项通过。`bars-contracts.log` 新增 12 项 .NET 配筋依赖检查通过，构建零警告零错误。`bars-broad` 执行 849 项，其中 848 项通过。旧版 Qt 目录变更用例在固定 225 毫秒后仍未收到信号，读取空列表触发 `IndexError`，单独复跑通过。`tests/postprocessor/test_enhancements.py` 现用 `QSignalSpy` 等待实际信号并核对完整路径，2 秒仍无信号则失败，关闭流程移到 `finally`。`signal` 两个目录用例通过，未调整产品的 200 毫秒防抖。`bars-docs` 76 项通过。重跑同一套回归 `final-broad`，849 项全部通过。

[6b1039f 候选包](../../05-development/RELEASE.md#开发机候选包-6b1039f)通过随包自检和[相同原生操作流程](../../06-testing/VALIDATION.md#自选输出的原生窗口复测)，并核对新加纵筋图的阻止和撤销后的就绪状态。`native-ui-34ac43f0` 确认原生客户端和后台均已退出，随后 Windows 将已退出的后台进程号重新分配给另一个测试任务。验收助手改为核对创建时间、程序身份及连接文件后通过，未终止任何其他进程。另行重跑未命中数值缓存的双模型，选帧、图像及数据核对通过。

准确续接点。本轮 7 个独立后台实例、两次随包自检及两次原生窗口操作均已结束。保留 `GPTWork/prefracture-1229` 的运行证据，测试脚本归档至 `GPTWork/Temp/prefracture-1229-tools`。下一步可使用混合 DPI 设备或独立净机补验。仍需物理网络中断、长时间工程并发、GPU/MPI 和正式签名验证。保留 PySide 对照与回滚入口。

## 工程损伤判断与单次读取

2026-12-29，F017、F020、F022。[工程模型的选帧结果及性能对照](../../06-testing/VALIDATION.md#工程模型的自动选帧与对照) · [实现与记录](../../03-features/POSTPROCESSING.md#损伤预扫描与选帧记录) · [日志读法](../../repowiki/postprocessor.md#怎么看自动选择了哪些帧)。

测试区 `GPTWork/prefracture-1229`。只读核查两份原件，隔离副本的哈希记录在 `copies.json`。未启动求解。仅替换逐点循环的方案见 `timing`。在所有场上提前统计积分点的方案见 `onepass`，低损伤样本两轮从约 4.77 秒增到 7.27 秒，未采用。最终方案先在同一帧读 CAE 显示峰值，达标后复用已过滤的积分点子集，分块读取，遇到块不可用或不完整时整帧回退。选帧日志区分手动覆盖、无须判断、缺失、未达标及达标。保留现有色标、静图和 GIF 规则。

`pipeline` 101 项聚焦测试通过。`broad` 覆盖整个后处理测试目录、控制面兼容性、并发、预扫描、分组队列、API 和 WinUI，839 项通过，包含上述聚焦范围。`docs-pre` 文档导航、发布说明及安装清单 76 项通过。`contracts.log`、`log-check.log` 的两个 .NET 项目均零警告零错误并通过运行检查。`tests/abaqus/verify_damage_fixture.py` 在 `GPTWork/damage-ring-2vijps_t` 复验早晚阈值、跨层覆盖、跨步缺场、所选静图和实际色标。旧免安装版 2873fbd 双模型基线在 `OlderA-prior`，已正常退出。[4b2ec34 测试包](../../05-development/RELEASE.md#开发机候选包-4b2ec34)已验证重扫、复用、补读与覆盖。记录在 `CurrentA-current`、`comparison.json` 和 `selfcheck/run-891e369`。`OlderB-prior`、`CurrentB-prior`、`CurrentC-prior`、`OlderC-prior` 按顺序复测重绘，结果见 `warm-results.json`。进程均已退出。

## 连续十六组验收

2026-12-29，F022、F030。已使用 01dc295 免安装版和 G 盘两份测试副本完成[连续十六组任务核验](../../06-testing/VALIDATION.md#连续十六组任务的发布与资源占用)，15 组正式发布、1 组按计划取消。无求解，没有搬移或修改工程原件。后台进程 157604 已退出，1,074 份采样和核对结果在 `GPTWork/sustained-1229`。

F023 在独立进程中复现导入 openpyxl 时 NumPy 加载的线程池带来的私有提交量增高。对照记录见 `import-cost.json` 和 `preload.json`。仅在 Windows 控制面启动阶段设置默认值，导入后恢复调用者环境。[线程设置](../../02-architecture/SYSTEM_ARCHITECTURE.md#控制面数值库)的入口、异常、显式配置和子进程测试及相关回归 49 项通过，见 `numeric/test.log`。[2873fbd 包](../../05-development/RELEASE.md#开发机候选包-2873fbd)完成[六组对照和四轮交替实测](../../06-testing/VALIDATION.md#控制面线程池和私有提交量)。第三组动态并发、第五组按请求取消、第六组成功、60 个测试子进程环境、原图和动画均已核对。私有提交量峰值从 833.8 降至 95.0 MiB，实际常驻内存峰值无明显变化。长队列与短队列运行负载不同，使用相邻版本的单独重绘对照核查速度。

两次自检助手配置不匹配分别在摘要检查和工作目录核对时退出。后者目录 `finalselfcheck/run-6698c3c`，未启动工作台。使用本轮清单和独立目录后，`finalselfcheck/run-f9271ba` 通过。新包在独立桌面核对日志阅读、八页、加载点和混合图像，见 [TASK-004](TASK-004-ui-interaction.md#后处理日志阅读)。

准确续接点。两个连续队列后台、四个独立对照后台、原生测试前后台与随包自检都已退出。证据在 `GPTWork/sustained-1229`，测试脚本归入 `GPTWork/Temp/sustained-1229-tools`，清单见 `test-tools.json`。下一步仍需多份不同工程模型长时间并发、真实损伤触发、远程物理断线、混合 DPI、GPU/MPI、独立净机与签名验收。继续保留 PySide 兼容和回滚入口。

## 渲染与 GIF 编码并行

2026-12-29，F020、F022、F030。按[绘制期间编码 GIF](../../03-features/POSTPROCESSING.md#绘制期间编码-gif)优化自选动画。从 CAE 当前渲染请求接收每帧通知，控制面提前编码。核对源文件及原图摘要，保留完整动画解码和回执检查。原版、毫米图幅和资源不足时仍支持渲染后编码。

证据位于 `GPTWork/gif-cost-1229`。生产脚本初次试跑 `initial` 使用 GJA-1-R_U100D，1500 × 1000，101 帧。提前编码累计 1.933 秒，渲染结束后等候小于 1 毫秒，完整解码校验 1.711 秒。与 1870b46 原生输出的三份图像摘要一致。原有 181 项图像相关测试及新增 14 项通过。本轮仅用 GPTWork 中既有测试副本，不改动工程原件，不启动求解。

[01dc295 免安装包](../../05-development/RELEASE.md#开发机候选包-01dc295)通过八页自检与[新旧版对照](../../06-testing/VALIDATION.md#动画提前编码与取消重试)。在 `Large1229c` 及 `Interrupt1229c` 对照八次成功输出和一次实际取消，在 `Pair1229c` 与 `Six1229c` 对照九次双模型输出。保留中止时八张源图、未完成标记和 `cancel-summary.json`。正常重跑只发布新批次。核对两次原生 WinUI 的六列表头与刷新、快速参数和完整目录、混合选择、加载点、图像和退出。高分辨率单模型总时间中位数缩短 23.0%，低分辨率双模型两轮均值缩短 6.1%。统计包含重新预扫，均复用数值表。

回归见 `broad/test.log`（806 项），`contracts-build.log`（0 警告、0 错误）、`contracts.log` 和 `docs-final/test.log`（文档导航、发布和安装清单）。复测入口见上方验收记录。

准确续接点。13 个对照后台、原生界面 `final-ui-1589d780`、`forced-ui-61a6e2ad` 和 `selfcheck/run-e1b1b26` 已正常退出。22 个过程脚本归入 `GPTWork/Temp/gif-cost-1229-tools`，对应 `test-tools.json`。无待重启提取任务。下一步在可用的独立环境中复核安装、混合 DPI 和物理断线。后处理需补真实损伤触发和长批次资源受限时的验收，保留 PySide 回滚入口。

## 预扫描场目录与首次工程表

2026-12-29，F017、F020。按[逐帧读取与重试](../../03-features/POSTPROCESSING.md#逐帧读取与重试)减少 CAE 场仓库访问。编制帧目录时保留原帧时间和增量号，检查全部目标变量。仅在实际采用加载点、损伤或视口信息不足时读取原始场。土体切片按给定 y 定位，按需计算混凝土单元中心。自选变量、缺失原因、组内极值和缓存格式不变。

本轮证据在 `GPTWork/scan-cost-1229`。旧包 c6f4068 在 `Eng1229b-prior` 首次提取工程表，三阶段均未命中缓存，21.265 秒。原核验脚本按出图任务查找组成员的 metadata.json 报文件缺失，子任务和队列均已成功，后台已退出。改为读取组成员清单后，用同一配置在 `Eng1229b-hot` 复用，0.612 秒。两份工作簿的 7 张数据表与 CSV 逐格核对，见 `Eng1229b-checked.json`。核对范围是表格一致性，不涵盖每个力学量的独立推导。

开发版试跑 `trialA-0`、`trialA-1` 同 `Pair1229b-prior` 的两份原始预扫描 JSON 逐字段一致。已知损伤样例在 `GPTWork/damage-ring-o6nst2z0`，新增缺应力场的跨步样例，5 帧中序号 1 和 4 不提供应力，3 帧有值，见 stress.json 和 verified.json。

代码提交 `1870b46`，见[开发机候选包](../../05-development/RELEASE.md#开发机候选包-1870b46)。完整变更范围的后处理、五组控制面和 WinUI 回归 791 项通过。测试收集之后补充不规范变量列表防护，重跑相关三份测试文件 58 项通过，包含新增样例。WinUI 后处理契约构建零警告零错误并执行通过。文档导航、发布说明和安装清单 76 项通过。Ruff 对比无新增问题。最终人工样例重跑见 `GPTWork/damage-ring-cr1r0mp1`。

新旧版[九批双模型检查、首次工程表和原生窗口](../../06-testing/VALIDATION.md#预扫描场目录与工程表首次提取)通过。新版工程表三阶段均未命中缓存，21.716 秒，复用为 0.480 秒。两版按共同四帧比对。原生窗口 `final-ui-1512cc7d` 复用组图，`forced-ui-b3b7b94d` 重新勾选强制重扫并重绘，三个图像文件摘要分别一致。两次检查本机资源行和六个列标题均通过。

准确续接点。测试后台、两次原生窗口和自检均已退出，24 份过程脚本经摘要核对转入 `GPTWork/Temp/scan-cost-1229-tools`，清单见 `GPTWork/scan-cost-1229/test-tools.json`。本轮未修改工程原件或启动求解。六变量图像仍以绘图及整理耗时为主，后续可分开测量 PNG 写出和 GIF 编码，继续核验像素与时长。其余迁移验收见[业务验收](../../06-testing/COMPLETION_AUDIT.md#业务验收)，保留 PySide6 回退。

## 在当前视口校验绘图变量

2026-12-29，F020、F022、F030。已实现[当前帧变量检查](../../03-features/POSTPROCESSING.md#首次绘图的帧查找)。只在带预扫缺场信息、步名和渲染请求编号的分组任务使用。未知视口类型、未找到精确变量名时沿用原始 ODB 核对。保留混凝土区域缺场、成员参与色标、文件完整性及取消保护。以下试验记录相对 G 盘 `GPTWork/first-read-1229`。

- `bench-python`、`bench-cae` 分解逐帧读取耗时。Abaqus 2025 不支持帧序列切片，直接迭代仍要构造帧对象。`display-cae` 和 `listview-cae` 记录对变量列表直接取长度和下标失败，`vlist-cae` 通过视口的 `variableList` 取得变量。两份工程副本全 153 帧，U、S、DAMAGET、DAMAGEC、PEEQ、PEMAG 共 918 次判断与原始场名一致。仅比较绘图器需要的变量。
- `check-visible` 为 GJB 单模型预试，不能代表两版并发性能。两份已知损伤场测试件复验通过，记录见 `ring.log` 与 `GPTWork/damage-ring-_pqannug/verified.json`。专项回归 144 项通过，契约构建无警告或错误。变动文件的 Ruff 既有报告 30 项，已消除新增项。
- `broad/result.xml` 的 782 项后处理、控制面和 WinUI 回归通过。期间细化了视口接口异常类型和测试写法，调整后另跑的 `field-final/result.xml` 144 项通过，计数不累加。`contracts.log`、`lint.log` 及 `docs-final/result.xml` 分别记录后处理契约、Ruff 对照和文档发布检查。
- 在两版成品上按旧、新、新、旧顺序完成强制重扫，并额外核对六项静图与动画、缩减图像选择及改速。[9 批 18 份输出比较](../../06-testing/VALIDATION.md#当前视口核对与原始帧核对的性能比较)见 `comparison.json`，6 个隔离后台均已退出。保留源 ODB 全文件摘要，未启动求解。
- [c6f4068 免安装版](../../05-development/RELEASE.md#开发机候选包-c6f4068)在 `final-ui-7288c309` 通过八页操作、资源六列表头和三次刷新、U3 与 RF3 加静图及 GIF 正式输出、补全结构并保留选择。原生任务用时 11.242 秒，实际运行 CAE 绘图。101 行 CSV 已对照独立读数和工作簿。1500 × 1000 白底、透明底静图与 101 帧动画均与 52effda 的实际发布文件摘要及色标一致。见 `final-proof.json` 与 `native-comparison.json`。随包自检回执在 `selfcheck/run-dcdbb10`。两次前后台均已退出。

准确续接点。27 份过程脚本已转入 `GPTWork/Temp/first-read-1229-tools`，记录见 `test-tools.json`。本次未涉及实际远程断网、多显示器缩放、独立净机或签名。预扫描仍要取得真实时间、增量和各变量范围。下一步按阶段测量这些读取，保留逐帧选取及缺场语义，并用未命中过公共数值资产的任务补测首次工程表提取。

## 减少出图变量时复用原批次

2026-12-29。F017、F020、F022、F030。原来改变任意图像变量都会启动绘图。现按[两类图各自的选择](../../repowiki/postprocessor.md#减少出图变量)核对同组原始自选批次，校验完整清单后只发布需要的结果。移除的图也参与原件检查。旧批次、数值资产和强制重扫行为不变。过程材料见 G 盘 `GPTWork/motion-1229`。

- 新增[已知损伤场的独立验收](../../06-testing/VALIDATION.md#已知损伤场的断裂前帧与静图色标)。第一轮创建分析步时遗漏 `description`，见 `ring1.log`。补齐参数后两次通过，见 `ring2.log`、`ring3.log` 及 `GPTWork/damage-ring-pk5rsogt/verified.json`。人工写入场值，无求解。真实工程损伤阈值正例仍待验。
- 回归首轮的两个损坏配置用例因 Windows 隐藏属性无法覆盖文件，改为原位写入测试件。`broad/result.xml` 记录后处理与控制面 703 项通过。WinUI 后处理契约构建无警告和错误，检查结果见 `contracts.log`，变动 Python 文件 Ruff 检查通过。文档与发布初检 76 项通过。
- [八批双模型核对](../../06-testing/VALIDATION.md#缩减静图和动画的双模型对照)通过，逐文件结果见 `comparison.json`。先运行新版缩减，再运行旧版生成精确匹配原图。已核对缓存来源、正式清单和实际像素。试验改变视图刷新时机没有稳定收益，未改 CAE 绘图器。
- [79381bc 免安装包](../../05-development/RELEASE.md#开发机候选包-79381bc)完成 `native-55ec69e1` 原生操作和 `selfcheck/run-65ad469` 八页自检。原生选择 U3、RF3、桩身位移静图与混凝土 Mises 动画，通过正式队列复用原图。101 行 CSV 与工作簿、既有独立源记录一致。白底与透明 PNG、101 帧 GIF 均为 1500 × 1000，GIF 总长 4.04 秒。补全结构时使用已有完整目录，选择保留。参阅 `native-proof.json`。四次后台、原生窗口及自检均正常退出。后续窄窗口资源刷新转交 [TASK-004](TASK-004-ui-interaction.md#资源列表滚到最右后的刷新)。

## 静图变量的选帧预扫描

2026-12-29。F017、F020、F022、F030。手动及自动选帧共用序号解析和断裂前帧判断，按[变量用途](../../03-features/POSTPROCESSING.md#静图变量的选帧预扫描)减少 CAE 色标计算。缓存区分静图与全程序列，保留缺场和逐帧数据检查。README 先列启动步骤，再按用途查找输出选项。以下记录位于 G 盘 `GPTWork/field-pass-1229`。

- `broad/result.xml` 记录项目虚拟环境下 686 项后处理和控制面测试通过，已包括 159 项专项检查。WinUI 后处理契约构建零错误零警告，`contracts.log` 记录 18 项结构、40 项多模型参数对照等检查通过。变动文件的 15 项既有 Ruff 提示未增加，见 `lint.log`。文档和安装清单等 76 项检查见 `docs-final/result.xml`。本次未重跑全仓测试。
- `S1229a-comparison.json` 记录五轮静图强制运行和一次复用。第 4 轮与随包自检时间重叠，保留该轮原数据，另用独立的第 5 轮对照。`A1229a-comparison.json`、`F1229a-comparison.json`、`incremental.json` 覆盖自动选帧、完整动画和逐项补读。[时间、选帧、图片校验及试验取舍](../../06-testing/VALIDATION.md#静图选帧及完整动画的双模型对照)
- 过程脚本 `verifyall.py F1229a prior current` 首次核对时按源帧数断言解码幅数，在旧版土体 PEEQ 失败。按编码明细核验每幅画面、持续时间及源帧总数后通过。两项未采用的候选试验只在 `soil-first` 和 `held-view` 运行，未覆盖正式成果或改动原渲染器。
- `native-9018e1d3` 的原生窗口遍历八页，核对六个资源表头、本机行选中状态和三次刷新的位置。选 U3、RF3、位移静图和混凝土 Mises 动画，先读参数，再发布并补全目录。该次运行复用已核验的数值及图片。结果 `native-proof.json` 核对 101 行载荷、CSV 和工作簿、1500 × 1000 白底和透明底静图以及 101 帧 GIF。八页随包自检见 `selfcheck/run-9b4bb16/workbench-check-613fc140932f426a8054974b3f93faf4/report.json`。

准确续接点。10 个隔离后台、原生窗口及随包自检均已退出，核对两个测试副本摘要。24 个过程文件归档在 `GPTWork/Temp/field-pass-1229-tools`，摘要见 `test-tools.json`。未启动求解，未移动用户 ODB 或在 C 盘创建 ODB。下一步优先核对能实际触发断裂前自动选帧的已授权模型。全动画仍需逐帧处理。跟踪独立净机、物理断线、混合 DPI、正式签名和工程长时运行。保留 PySide6 回滚入口。

## 绘图参数与运行前校验

2026-12-29。F016、F017、F022。原先带图片的请求在用户编辑参数和运行校验时均可能遍历全部场目录。`job_scan_issues` 只检查角色、集合、实际单元类型、分析步和帧数。现在按[结构请求协议](../../api-contract.md#结构读取与分组回执)显式区分参数读取与完整浏览。预扫描、分组计算、渲染和成果校验沿用原流程。

以下位置相对于 G 盘 `GPTWork/plot-read-1229`。项目虚拟环境下 `broad/result.xml` 记录 677 项后处理和控制面测试通过。`docs-final/result.xml` 记录文档导航、安装清单及发布说明 76 项检查。`contracts-build.log` 记录零警告零错误，`contracts.log` 记录 18 项结构检查和 40 项多模型参数对照等 C# 检查通过。变动的 Python 文件已有 11 项 Ruff 提示，未增加，见 `lint.log`。本次未重跑全仓库测试。

- `Plot1229a-prior`、`Plot1229a-current`、`Plot1229a-again`、`Plot1229a-render` 依次为 59fbd47、ba7b467、ba7b467、59fbd47。`comparison.json` 汇总四次强制重绘和一次复用。采用同两份只读测试副本及相同输出选项，检查时间轴、逐帧极值、表格、PNG、GIF、渲染请求和组内色标。见[实测数据与限制](../../06-testing/VALIDATION.md#绘图参数与强制重绘的四轮对照)。
- `native-a052ccc6` 保存六个表头和本机行采样、原生快速读取、运行、带时间戳日志、完整目录补读和关闭回执。`native-proof.json` 核对实际成品。另用 `Preflight1229a-current` 验证取消、重试、错误集合拒绝和不发布。复现时只在测试请求的第二个模型把 `pileDisplaySet` 设为 `NO_SUCH_TEST_SET`。
- [免安装包](../../05-development/RELEASE.md#开发机候选包-ba7b467)自检见 `selfcheck/run-72459b6/workbench-check-25403aa462564a8281d9bc60184f4f9c/report.json`。[隔离升级](../../05-development/INSTALLATION.md#开发机候选包-ba7b467)用 `GPTWork/installer-win-x64-ea37939afa65` 和 `GPTWork/installer-win-x64-24fc3b5af36f` 两份测试标识包。九项检查见 `GPTWork/installer-lifecycle-9dc8ba0f1cbd/verification.json`，同目录 `workbench-check-cdda91b046644c79aa92be235daeb363/report.json` 记录安装后八页自检。

准确续接点。五个独立后台、原生窗口和两次随包自检均已退出，测试标识已卸载。16 个过程脚本已归档至 `GPTWork/Temp/plot-read-1229-tools`，摘要在 `test-tools.json`。未启动求解、移动模型或向 C 盘写入 ODB。下一步分别检查预扫描和 CAE 实际绘图中的场查找，保留缺场处理、逐帧色标和分组回执核验。开发机测试仍无法覆盖独立净机、物理断线、混合缩放和签名。保留 PySide6 回滚入口。

## 快速读取帧数与跨步时间

2026-12-29。F016、F017、F022。G 盘 `GPTWork/single-read-1229/raw` 的两份测试副本探针记录中，打开 ODB 约需 0.022 和 0.102 秒，读取帧数约需 0.009 和 0.030 秒，仅访问 3 和 6 个分析步的末帧已需 0.85 和 5.11 秒。WinUI 纯分量请求新增 [acceptFrameCounts](../../api-contract.md#结构读取与分组回执)，减少读取结构时的逐帧访问。实际提取按[时间轴约定](../../03-features/POSTPROCESSING.md#结构读取与单次重扫)读取原始时刻。保留参数确认、运行前源文件检查与完整目录补读。

同目录 `reg/result.xml` 记录 361 项专项回归通过，`broad/result.xml` 为后处理及其控制面扩展检查 677 项通过。按测试类和用例名去重共 683 项。另有 76 项文档、安装清单及 README 检查。`contracts-build.log` 和 `contracts.log` 记录零警告零错误及 C# 检查，含 16 项结构、40 项参数对照。Ruff 与修改前对比无新增提示，已有 30 项，见 `lint.log`。本轮没有重跑全仓库测试。

[59fbd47 免安装包](../../05-development/RELEASE.md#开发机候选包-59fbd47)使用原有 `GPTWork/scan-1228` 两份只读副本。下列路径相对 `GPTWork/single-read-1229`。解释和实测数值见[双模型对照](../../06-testing/VALIDATION.md#按步读取帧数的双模型对照)。

- `Frame1229a-prior`、`Frame1229a-current`、`Frame1229a-again`、`Frame1229a-render` 分别是旧版、新版、新版、旧版。此处 render 是第二次旧版纯数值对照。见 `comparison.json` 和 `audit.json`。独立原值在上轮 `GPTWork/struct-1229/raw`，已核实两份测试源摘要不变。
- `Fresh1229c-prior` 与 `Fresh1229d-prior` 均用新版，分别复用 RF3 与 CFN3、首次生成 U3 与 CFN3。见 `fresh-results.json`、`freshu-results.json`。首次生成的三阶段缓存命中均为零。重现首次生成前应先核对数值资产，勿清理已有成果。
- `Retry1229a-current` 记录取消、重试及正常退出。`R1229b-render` 和 `images.json` 记录强制重绘的两个独立请求、工作簿、图像摘要和 GIF 帧时长，基准是 `GPTWork/visual-keys-1229/review-8.json` 的 render/force。
- `native-c3cf282c` 下 `resource-rows.json` 为本机行四次采样，`fast.json`、`only-child.json`、`full.json` 和 `verified.json` 为原生操作。随包自检见 `selfcheck/run-9b1e73c/workbench-check-aa60fe893ebb4dd1b787f3d89ead8a86/report.json`。

准确续接点。八次独立后台、原生窗口及随包自检已退出，描述文件已撤销。临时脚本按摘要归档至 `GPTWork/Temp/single-read-1229-tools`，清单见 `test-tools.json`。未启动求解或搬移 ODB。本次没有重建安装器。后续优化应单独测量完整结构和第一次绘图。保留参数确认与执行前源文件核对，当前两个请求仍分别打开 ODB。发布前继续按[迁移核对](../../06-testing/COMPLETION_AUDIT.md)补齐外部环境。

## 加载点与接触历程快速读取

2026-12-29。F016、F017、F022。纯分量提取原先在读取数值前也会枚举每帧全部场输出并逐节点计算包围盒。现在仅加载点与接触历程使用[快速结构](../../03-features/POSTPROCESSING.md#结构读取与单次重扫)，保留分析步、帧、集合与实际单元类型，完整缓存可供快速读取，反向隔离。WinUI 按需补全单模型结构。见[使用说明](../../repowiki/postprocessor.md#如何更快地读取加载点和接触历程)及[接口](../../api-contract.md#结构读取与分组回执)。

项目 `GPTWork/struct-1229` 下 `reg/result.xml` 记录项目虚拟环境运行 350 项回归通过，含首轮 104 项。C# 后处理检查通过，构建零警告零错误，见 `contracts.log`、`contracts-build.log`。Ruff 逐文件对照修改前后，原有 22 项提示，无新增，见 `lint.log`。测试隔离在 G 盘。未提交求解或移动 ODB。

旧版 b3cff7f 使用 `GPTWork/scan-1228` 的 GJA、GJB 两份测试副本，记录在 `L1229a-prior`。纯数据队列成功后，外部脚本误读仅绘图批次才有的成员 metadata.json，导致脚本在启动下一次复用前退出。已核对 `run-child.json`、`closed.json` 和两份源副本 SHA-256，改读成员清单及共享数值目录。该次没有旧版复用队列计时。

新版 [e5943e1 免安装包](../../05-development/RELEASE.md#开发机候选包-e5943e1)的双模型回执为 `L1229a-current`，与旧版同组对照见 `comparison.json`。独立结构请求 29.812 → 15.279 秒。强制后处理子任务 50.336 → 35.460 秒。两版在最后整理时均命中数值资产。另一次加入 CFN3 的请求见 `L1229a-again`，三阶段均未命中缓存，33.673 秒。独立 Abaqus 只读核验在 `raw` 和 `audit.json`。详见[分阶段计时与逐项核对](../../06-testing/VALIDATION.md#加载点和接触历程的首次结构读取)。

两个原生窗口使用 `native-05a02285` 和 `cold/native-e9a8e261`，查看各自的 `ui.log`、`fast.json`、`only-child.json`、`full.json`、`real.json`、`verified.json`。后者的 `audit.json` 还核对了未建缓存时的首次读取和补全。没有清除旧缓存，改用同一文件的上级夹具目录 `GPTWork/scan-1228/desktop-56bf95cf`，其 `cache` 是本轮生成。完整报告和快速报告均保留。

随包自检 `selfcheck/run-f273dc3/workbench-check-8122421824334ade8b95a7d271fdb384/report.json` 通过。三个隔离后台、两个原生窗口及随包自检均确认退出，描述文件已移除。独立读取进程退出码 0。20 份过程脚本经摘要复核后转入 `GPTWork/Temp/struct-1229-tools`，清单见 `test-tools.json`。回放需按清单还原相对路径、更换批号，并为首次读取选择另一处未建缓存的已授权测试根目录。文档、安装清单和发布说明 76 项检查通过。

下一步优先测加载点预扫描中重复打开模型及逐帧取值的耗时，保留各步的原始时间和接触区域，不用加载点帧号替代历程时刻。独立净机、混合 DPI、物理断线与正式签名待验。

## 只换数据时复用原图

2026-12-29，F020、F022、F030。数据清单变化后，原索引即使图片输入不变也会失配。自选图像新增独立的第 2 版索引，仍按静图、动画、实际帧序和组色标等核对。原始批次经完整校验后才可复用。每个新批次仍保存本次选择及数据位置。选择窗口增加「清空数据勾选」，保留已选图片。见[图像复用条件](../../03-features/POSTPROCESSING.md#图像复用与-gif-改速)、[操作](../../repowiki/postprocessor.md#只换数据保留静图和动画)和[回执](../../api-contract.md#图像复用回执)。

过程记录在 `GPTWork/visual-keys-1229`。项目虚拟环境运行图像、按变量输出、预扫描、数值资产、后台队列和 HTTP 等 265 项测试通过，见 `reg/result.xml`。其中包含第一轮 91 项。测试涵盖数据项变化、旧索引、图像或色标变动、缺场、动画改速、文件损坏及取消。C# 的 `tests/winui_postprocess/OdbPostprocess.Tests.csproj` 构建零警告、零错误，检查通过，见 `contracts-build.log` 和 `contracts.log`。

旧版 bdbed97 使用 `GPTWork/scan-1228` 的两份既有 ODB 测试副本，保留 480 × 360 桩身位移静图及混凝土 Mises 全程动画，仅从 U3 和位移逐帧极值变为只取 U3。见 `R1229b-prior`，两次均启动绘图。最初脚本在 `R1229a-prior` 用错历史队列编号，启动后台前失败。核对历史 SQLite 的 operation_id 后修正。两份源副本 SHA-256 已在验收前后比对，临时目录均在 G 盘，未提交求解。

新版 [b3cff7f 免安装包](../../05-development/RELEASE.md#开发机候选包-b3cff7f) 在同一组分别运行旧配置、加选、减选及更换变量，四批均无绘图进程。强制重扫启动两个进程重绘，重启后命中新绘制的原批次。[八批计时和校验](../../06-testing/VALIDATION.md#保留图像更换数据的双模型对照)对应 `R1229b-prior`、`R1229b-current`、`R1229b-render`、`R1229b-again` 及 `review-8.json`。各轮 `closed.json` 均为退出码 0 且已移除运行描述文件，`verified-sources.json` 记录源副本核验。

同目录 `native-748865d4` 中，`real.json`、`ui.log`、`buttons.json`、`verified.json`、`review.json` 和 `only-ui-log.txt` 记录了八页导航、按钮位置、两次真实原生队列和图表核对。六列标题及本机行初始和刷新三次的记录见 `resource-rows.json`。四次选中状态、行标识、坐标 (313, 308)、宽高 1443 × 52 和表头位置均一致。仅验证了当前屏幕下的本机行。

独立配置的随包自检见 `selfcheck/run-554b996/workbench-check-a140fc1419e94493b3b66f6f181927d1/report.json`。两个原生窗口、私有后台及检查进程均已退出。文档导航、安装清单和发布说明共 76 项检查通过，见 `docs-final/result.xml`。10 份过程脚本经摘要复核归档到 `GPTWork/Temp/visual-keys-1229-tools`，回放时按 `test-tools.json` 还原相对路径，更换运行与核验脚本中的批号，保留原证据目录。

下一步在具备条件的独立 Windows 设备核对无开发工具启动、不同显示缩放下的选择窗口与远程连接中断恢复。首次绘制和新增数据需实读时应分阶段计时。仍保留 PySide6 回退入口。

## Excel 首次读取末页

2026-12-29，F021。从 `68245e5` 的 100,003 行合成工作表定位到每个 XML 节点的起止事件开销。改为标准 XML 解析器分块构建工作表行和共享文本，只有完整子节点才能进入原有分页流程。压缩包不完整、未知编码和 XML 损坏统一返回带操作建议的 422。未变更预览请求参数、页面大小或结果目录结构。见[预览规则](../../03-features/POSTPROCESSING.md#预览长表的首末页f021)。

本轮临时目录和回执在 `GPTWork/tail-scan-1229`。使用项目虚拟环境，临时路径和测试配置在 G 盘，未操作用户 ODB 或运行求解。

- `reg/result.xml` 和 `reg/test.log` 记录 87 项预览、缓存、目录、索引和宿主相关测试通过。分块覆盖 1、19、16,384 字节，检查 UTF-16、带前缀的命名空间、长中文和富文本、稀疏行、公式缓存、跨块共享字符串、工作表尾部附加元素及截断文件。HTTP 用例先读损坏表的可用首页，连续两次请求末页均失败，修复后旧版本请求被拒绝，重新选择才能看到新增记录。四份 Python 文件的 Ruff 检查通过。
- `differential.json` 为新旧源码逐页比对。既有验收工作簿副本的 10 张可见表共 48 次查询一致。另对 50 份固定种子的合成工作簿，用 1、12、25、50、100 行页大小做 1,250 次查询，结果与相邻页一致。对照检查可确认与旧版行为相符，单元测试另核对指定单元格期望值。

### 分块读取成品验收

从干净的 `bdbed97` 使用项目解释器运行 `packaging/build_release.py --no-restore`，得到[Windows 免安装版](../../05-development/RELEASE.md#开发机候选包-bdbed97)。下列记录均相对 `GPTWork/tail-scan-1229`。

- `compare.json` 汇总四个 `fresh-*` 和两个 `http-*` 的本地接口回执。旧版为 e9c5f18。每次测试校验包来源、同一文件的摘要、各页预期值与新旧响应摘要。两版 20 轮缓存往返结果有波动，改用两个隔离后台交替读取。详见[计时](../../06-testing/VALIDATION.md#excel-分块读取实测)。
- `paired-2cd0bbfd/summary.json` 和 `timings.json` 保存交替的 12 轮和每轮 20 次往返，以及单次连续 1,048,576 行表的读数。`0memory.json`、`1memory.json` 分别为旧版和新版的后台私有内存采样。两份 `closed.json` 均确认通过 API 正常关闭。
- `native-e088a530` 已显示工作簿错误，但隔离桌面上的测试脚本找不到 `Get-FileHash`。用 .NET 直接核对合成文件摘要。第二次 `native-c3b9fb47` 因过程脚本改写后缺少 UTF-8 BOM，Windows PowerShell 未写出应用启动日志。核对启动控制器已退出、未见应用进程或后台描述文件，恢复 BOM 并用 Windows PowerShell 5.1 解析通过后重试。
- `native-fb3e38ef/verified.json` 与 `real.json` 验证通过。1258 × 850 窗口核对了预览控件边界、34 列工程工作表第 9–16 列的末行、切换短表、CSV 末行和改动后版本检查。另选含 2,000 行和未结束单元格的合成工作表。请求末页显示解析错误，第一页的值 7 和行号保留。校验合成文件摘要后仅补齐测试副本，重新选择可见第 2,001 行的值 8。开发机实窗前后台均已正常退出。
- `selfcheck/run-c98afb7/workbench-check-c65db9fbc30f476eb7217abcc1430d7c/report.json` 的范围为 `files-and-startup`，状态为 `passed`。仅验证开发机上的目录包，独立净机状态为 `not-assessed`。本次核对 87 项功能测试及 76 项文档、发布和安装清单测试，另有打包、实窗与接口对照。上轮 1,799 项全量回归属于 e9c5f18。

准确续接点。本轮验收进程已退出，未遗留活动描述文件。首次查看末页仍顺序扫描到表尾，巨大宽表或共享文本可继续分开计时。真实多小时会话、独立机器及正式安装仍按[迁移核对表](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)跟踪。过程脚本归档到 `GPTWork/Temp/tail-scan-1229-tools`，证据目录保留。

## 长表末页和相邻页复用

2026-12-29，F021。读末页时保留近期的完整逻辑记录和工作表列宽信息。每个后台各自限制总页数和序列化字节数。翻页前后校验版本，命中也复核文件访问。WinUI 行翻页在收到新表之前保留当前表，慢请求只改标题。详见[实现边界](../../03-features/POSTPROCESSING.md#预览长表的首末页f021)与[协议](../../api-contract.md#表格预览翻页f021)。

本次证据位于 `GPTWork/fast-preview-1229`。控制面用项目虚拟环境执行。临时路径、独立配置、测试数据和构建文件均在 G 盘，未使用原始 ODB 或运行求解。

- 复用 `GPTWork/table-pages-1229/long-528c72a3` 内 500,003 条 CSV 和 100,003 行 Excel 合成样本。旧版服务函数计时见 `baseline.json`。初次增加相邻页复用后，`initial.json` 记录 Excel 100 轮操作私有内存由 43,642,880 增至 63,516,672 字节。检查 Python 3.14 解析器代码后显式关闭提前返回的 XML 迭代器。随后 `closed.json` 覆盖两个样本各 1,000 轮，每轮上一页、下一页、首页、末页各一次。Excel 首尾样本约 41.0 和 42.0 MiB，句柄均为 156。这是独立 Python 进程的短时采样，不代表长期桌面内存。
- `build.log` 为 WinUI Release x64 零警告、零错误。`native-4133e2a7/verified.json` 核对开发窗口。读取 350,003 行 Excel 时原表第 9–10 列仍可见，标题提示正在读取末页。核对末行 J 列值 700006。CSV 先访问末页后退回，向隔离副本追加第 500,004 行，再点末页被拒绝并保留原页。重新选取文件后读到追加的记录。前后台和连接文件均已退出或清除。
- `reg.log` 首次扩大回归时引用了不存在的测试名，改为 `tests/postprocessor/test_result_browser.py`。`reg2.log` 中新增 XML 测试的尾部有一个重复函数声明，删除后 `reg3.xml` 共 119 项通过，含客户端、控制面、预览、旧版浏览器和导出检查。
- 随包后台使用默认页大小，关闭走正式 C# 客户端的 idle 模式。

### 长表优化成品实测

2026-12-29，[免安装版 e9c5f18](../../05-development/RELEASE.md#开发机候选包-e9c5f18) 与[升级后的安装版](../../05-development/INSTALLATION.md#开发机候选包-e9c5f18)均为自包含程序。使用开发机 G 盘的 `GPTWork`，下列长表证据位于其中的 `fast-preview-1229`。

- `package-verified.json` 核对 1,704 个清单项和 1,618 个本地文档链接。测试标识安装报告从 `installer-win-x64-2634d573fc73` 到 `installer-win-x64-ea37939afa65`。九项升级及卸载检查在 `GPTWork/installer-lifecycle-565dcddc985f/verification.json`，安装后完整八页报告在其中的 `workbench-check-9c993b5b9e1d4720b105c5ecca977c97/report.json`。确认提交、清单、依赖、八页、连接文件清除及退出。测试标识已卸载。
- `http-019da4c-b9fca0d/timings.json` 与 `http-e9c5f18-7bda228/timings.json` 使用同一对文件，依次请求首页、末页，随后七轮上一页、下一页、首页和末页。另用 `fresh-*` 目录核对每版 12 次重新选取后的末页，`home-*` 目录核对每版 240 次首页。每个目录的 `timings.json` 保留完整回执的摘要、耗时和关闭结果。`compare.json` 为汇总。[计时条件及结果](../../06-testing/VALIDATION.md#长表翻页计时)
- `native-ec74a50b/verified.json` 在 1258 × 850 成品窗口核对既有工程表副本及 CSV 的 101 行数据。实际检查 34 列工作表的第 9–16 列、末行八个值、切回短表时隐藏按钮、窄窗口两排控件边界和 CSV 末行。向额外的合成 CSV 副本追加一行后，旧版本请求得到提示，重新选择后可读第 102 行。
- 计时副本在 `instrumented`，由已跟踪的 WinUI 源文件复制后加入计时，仅用于区分自动化和界面耗时。第一次 `native-6d49c512` 被测试器误判为自包含包而拒绝连接。改回开发模式后，`native-776770a4` 和成品 `native-1ec4042d` 的临时脚本在重新选文件后多执行了一次要求保留第 9–10 列的循环，实际已按设计回到第 1–8 列。移除重复循环后 `native-872e7655` 的页面切换完成，但测试读取第 499,992 行过早，取到空的自动化列表。增加等待全部五个单元格可读的检查。
- `native-143503d3/verified.json` 通过。计时明细在 `profile/render.jsonl`，取 350,003 行工作表的 5 轮共 20 次翻页。自事件处理开始至服务返回、表格更新返回、下一次渲染回调的中位耗时分别为 4.86、7.11、31.30 毫秒。同批 UI Automation 调用返回中位数 2,011 毫秒。渲染回调不代表物理屏幕已经显示，计时代码没有进入成品。

- `native-2db97d62/verified.json` 和 `samples.json` 记录未经插桩的免安装版。连续 34 轮共 136 次 Excel 翻页，逐次核对行区间和第 9–10 列，核对第 350,003 行 J 列为 700006。CSV 在缓存已有末页时追加一行，旧请求被拒绝并保留原页。重新选择后确认第 500,004 行的新增值。自动化循环耗时 282.844 秒，含工具调用和等待。第 1 轮和第 34 轮的前台私有内存分别为 152.23、162.88 MiB，最高 164.88 MiB。后台为 44.18、45.65 MiB。前台句柄 1,493 到 1,461，后台 216 到 214。仅此短测无法判定长期内存趋势。

### 长表优化全套回归

使用项目虚拟环境运行 `tests`，正常 Windows 环境下单独执行 `tests/common/test_workbench_check.py` 和 `tests/submitter/test_native_window_startup.py`。主套件 1,788 项和 13 个子检查用时 688.46 秒，另 11 项用时 10.78 秒。总计 1,799 项及 13 个子检查，均无失败、错误或跳过。回执在 `GPTWork/fast-preview-1229-suite/suite.xml` 与 `GPTWork/fast-preview-1229-extra/extra.xml`。前者的 XML 用例数 1,801 已包含子检查。

## Windows 随包自检与安装后复核

### 随包自检的实窗和安装验收

2026-12-29，[构建 019da4c](../../05-development/RELEASE.md#开发机候选包-019da4c) 和[安装候选](../../05-development/INSTALLATION.md#开发机候选包-019da4c)已在开发机验过。使用项目虚拟环境调起独立桌面，桌面内以系统自带 Windows PowerShell 5.1 直接执行随包脚本。下列路径相对项目的 `GPTWork`。

- `portable-smoke-1229/package-verified.json` 记录程序清单和文档校验。`portable-smoke-1229/portable/workbench-check-55a3f68e8d27417bab14404eae05ffa9/report.json` 记录免安装版自检。核对 1,704 份文件、7 项依赖、8 个选项卡及各自两个控件，复核连接、前后台退出和连接文件清除。随后运行 `-FilesOnly`，见 `portable-smoke-1229/recheck/workbench-check-7c1855782f2e48d6b61d49bd44816d76/report.json`，清单一致。
- 测试安装报告来自 `installer-win-x64-66f2a02f6621` 和 `installer-win-x64-2634d573fc73`。`packaging/verify_installer.py` 启用 `--check-desktop`，在 `installer-lifecycle-1572addb4410/verification.json` 记录九项通过。安装后启动报告在同目录 `workbench-check-0a4c94a647254e76988741ceb18f8726/report.json`，与免安装版的提交、清单摘要、文件数、依赖、八个页面和退出状态一致。开发机本次重定向的控制台日志使用代码页 936，JSON 为带 BOM 的 UTF-8。测试安装已卸载，注册、快捷方式、测试进程均无残留，未强制清理进程。未运行正式标识安装器。
- 测试进程及启动它们的验证会话均已退出。只读复核时正常账号无权访问沙箱的 `pre-docs`，分开按各自账号检查。免安装目录、测试安装工作区、启动检查及回归目录未见 ODB。未启动求解。六份临时脚本已转存 `Temp/portable-smoke-1229-tools`，摘要见 `portable-smoke-1229/test-tools.json`。

准确续接点为[独立 Windows 环境验收](../../05-development/INSTALLATION.md#在目标机检查随包程序)。当前没有不含开发环境的独立 Windows 设备，仍需在目标机核对首次安装、升级与卸载、签名和组织策略。该工具不会自动判定净机。不同 DPI 跨屏、整机关闭、物理断网、长期在线及 GPU/MPI 工程仍按[验收表](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)跟进。本次没有改动八页业务逻辑，也未切换默认入口或移除旧版。

### 脚本开发与故障回归

以项目虚拟环境运行 `tests/common/test_workbench_check.py`、`tests/common/test_installer_manifest.py`、`tests/common/test_release_readme.py` 和 `tests/common/test_documentation_navigation.py`，共 86 项通过，见 `GPTWork/portable-smoke-1229/release.xml`。覆盖两次独立目录、相同大小内容被替换、额外文件、缺文件、越界清单、空页面、非法摘要、非干净来源、拒绝向程序目录内写报告，以及不接受缺项或其他版本的启动报告。安装验收客户端已在 `host` 构建完成，零警告和错误。

2026-12-29，F026 补充[随包自检](../../05-development/RELEASE.md#随包自检)和[安装后检查](../../05-development/INSTALLATION.md#在目标机检查随包程序)。此前净机验收需要开发环境的测试驱动。现可从程序目录直接运行 Windows PowerShell。报告分别记录文件、依赖、八个页面和前后台退出，安装验收可选 `--check-desktop` 比对升级后实际负载。

开发机在 `GPTWork/portable-smoke-1229` 隔离临时路径和配置。未操作日常配置、真实作业或用户模型。首次脚本在沙箱内受执行策略限制，使用正常 Windows 会话按现有策略执行。开发副本首次实窗检查在 `try1/ui.log` 提示找不到 `Get-FileHash`，改用 .NET 文件流计算 SHA-256 后，`try2` 和 `try3` 用 Windows PowerShell 5.1 核对了八页。后一次额外检查结束前仍连接及关闭后连接文件清除。两次均为 e6cc542 的测试副本，正式构建须另验。独立 Windows 目标机尚无实测。

本轮十个接口计时进程、所有成功和未通过的自有窗口、后台及桌面控制进程均已核对退出，连接文件已清除。临时脚本 19 份按摘要转存至 `GPTWork/Temp/fast-preview-1229-tools`，记录为 `GPTWork/fast-preview-1229/test-tools.json`。未向 C 盘放置 ODB，未启动求解或操作原始模型。

准确续接点为大表首次跳末页的顺序读取开销、长期现场运行及[迁移验收清单](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。多次跳转的结果不能用于推断首次读取或原始 ODB 提取耗时。独立净机、正式安装标识及签名、不同 DPI 显示器、物理断网、整机关闭与真实 GPU/MPI 工程仍未完成，不切换默认入口或删除 PySide6。

## 结果预览行翻页

### 表格翻页成品验收

2026-12-29，`e6cc542` 在开发机通过[目录包](../../05-development/RELEASE.md)和[隔离安装升级](../../05-development/INSTALLATION.md)检查。使用项目虚拟环境在 G 盘 GPTWork 下隔离配置、临时目录、测试缓存和输出。

- `table-pages-1229/native-de2bcceb/verified.json` 记录正式免安装版 1258 × 850 实窗。验证发布清单的 EXE、DLL、结果页、表格 XBF 及随包后台。读取工程工作簿及 CSV 副本，核对末页数据和切表。另向独立合成 CSV 追加第 102 条记录，直接点末页出现「无法读取预览页」并保留旧第一页。切到其他文件再选回后，末页显示 101–102 行，新增值核对一致。窗口和后台已退出，原始测试表摘要不变。
- `table-pages-1229/reg.log` 首次扩大回归时，文档路径检查将带双冒号的用例名识别为路径。分开书写路径与名称后，同组 164 项通过，18.19 秒，见 `reg2.xml`。随包校验见 `package-verified.json` 和 `probe.log`。四份临时脚本完成后移入 `GPTWork/Temp/table-pages-1229-tools`，对应摘要见 `test-tools.json`。
- 使用 `installer-win-x64-97a238fb599b` 和 `installer-win-x64-66f2a02f6621` 的测试标识安装报告，实际安装、升级、占用保护、卸载和数据检查见 `GPTWork/installer-lifecycle-452bd3d11a56/verification.json`。8 项完成，无强制清理进程、残留注册或未退出进程。未操作正式安装。

- `table-turns-1229/native-df84bead/samples.json` 记录同一免安装版前进、末页、后退、首页共 12 轮 48 次翻页。每次范围与第 9–16 列的摘要一致。119.322 秒包含桌面自动化查找、等待、记录的开销。按每轮回到首页取样，前台私有字节折合从 166.55 到 184.22 MiB，最高 184.78 MiB，句柄从 1,507 到 1,472。后台相同采样的私有字节为 45.76–47.42 MiB。此短测不足以判断长期内存趋势。已核对末页数据及进程退出，见同目录 `verified.json`。三个测试脚本转存至 `GPTWork/Temp/table-turns-1229-tools`。
- 项目虚拟环境的 PySide6 结果窗口以离屏方式加载同一工程表和 CSV。核对 Excel 首张工作表 10 行 6 列及 A1 内容，CSV 前 50 行 9 列共 450 个值逐项一致。见 `table-pages-1229/native-de2bcceb/qt/receipt.json`。旧版仍使用首屏预览。

### 翻页版本全量验证与续接

在 `e6cc542` 的代码上用本项目解释器运行 `-m pytest tests --ignore=tests/submitter/test_native_window_startup.py -q --tb=short --durations=18`，1,775 项及 13 个子检查通过，657.26 秒。Windows 原生回退启动单列 1 项通过，3.21 秒。两份 XML 的错误、失败和跳过均为零，见 `GPTWork/table-pages-1229-suite/suite.xml` 和 `GPTWork/table-pages-1229-qt/qt.xml`。定向测试与其重叠，不累加。

准确续接点见[迁移验收清单](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。全部自有测试窗口、安装进程、后台和验证会话已退出。下一次应在长期现场使用中复测翻页的内存趋势和大文件深页延迟。独立无 SDK 设备、真实不同 DPI、整机关闭、物理断网和 GPU 或 MPI 工程验收仍待补齐。PySide6 回退入口保留。

### 读取器和开发窗口对照

2026-12-29，F021。CSV 和 XLSX 从首屏预览扩展到首、上、下、末页。保留文件列表分页、表格列组、工作表选择和旧版单页接口。见[使用说明](../../repowiki/user-guide.md#怎么直接看最后一级荷载)、[实现](../../03-features/POSTPROCESSING.md#预览长表的首末页f021)、[接口](../../api-contract.md#表格预览翻页f021)。全部证据在 G 盘 `GPTWork/table-pages-1229`。

- 首次新增的 `tests/control_plane/test_results_api.py` 的 `test_result_preview_row_navigation_and_file_identity` 在旧接口缺失 rowOffset，见 `before.log`。接入后首轮 40 项通过。第一次 C# 客户端与 HTTP 对照验出未声明总列数的工作簿翻到末页由 9 列缩为 2 列，见 `native-checks.log`。读取时记录已扫描的列范围，丢弃整页行节点时不保留共享文本引用。修复后同组 105 项通过，覆盖 1,048,576 行号处稀疏数据，见 `native2.xml`。追加编码和同长度替换用例后，11 项预览通过，见 `extra.xml`。C# 表格、目录、回收与异步检查见 `cstable.log`。
- Release 构建 `winui3.log` 零警告零错误。实窗 `native-475a8edc` 的 UI 自动化树没有外层 PreviewTable，首个检查脚本在已显示 101 行时查找父节点失败，窗口和后台均已退出。改用单元格可访问名称，单行末页显示「第 101 行（末页）」。第二次 `native-212a6d69/verified.json` 通过。实际 1258 × 850，核对标题、工作表、四个翻页按钮及第二排控件的边界。已有 GJA-32_V40D 工程表副本的 Pile_Axial 从首页第 9–16 列前进到 51–100 行、末页 101 行，再后退和回首页，列组保持不变。末行八个数同 openpyxl 对照。切到短表隐藏行按钮，加载点 CSV 第 101 条前八列同独立 csv 读取一致。两个输入文件摘要不变。仅复制已有测试表，未操作原始模型。
- `long-528c72a3/verified.json` 在同一开发机按默认页大小直接调用预览服务。500,003 条 CSV（含引号内换行），首页 12 行耗时 1.32 毫秒，末页 11 行耗时 277.71 毫秒。100,003 行 XLSX 单工作表测试文件，首页 25 行耗时 9.11 毫秒，末页 3 行耗时 907.01 毫秒。两份都核对了起始行和尾值。单次测量不含桌面绘制、网络和 Excel 进程，深页仍按顺序读取。

## 同一模型切换输出

2026-12-29，F030、F008、F026，`76b8c80` Windows x64 免安装包。在独立桌面实测八个页面的导航和控件定位、计算资源刷新、两次原生提交及关闭。使用 `GPTWork/scan-1228/desktop-56bf95cf/fixture` 中的单份 G 盘测试副本。输出和缓存均在该测试目录。没有启动求解。核对前后 ODB 的 SHA-256 一致。原生窗口与自有后台均退出。操作步骤见[从混合输出切换到只取荷载和位移](../../repowiki/postprocessor.md#从混合输出切换到只取荷载和位移)。

- 计算资源页选中本机，读取初始值并手动刷新三次。四个不同时间戳下，六列表头内容、横纵坐标和宽度一致。选中行保持同一标识和选择，左上角 (313, 308)，宽 1,443，高 52 像素。此次没有连接用户服务器。窄窗口滚动另见[前版实测](TASK-004-ui-interaction.md#窄窗口资源列)。
- 同[前版混合输出](#自选数据静图与动画同批输出)，选择 U3、RF3、桩身轴力、桩身内力与弯矩、桩身位移大小静图及桩身混凝土 Mises 应力 GIF。预扫描和数值命中缓存并沿用同一数值目录，复用已校验的图像。子任务 772 毫秒。5 份 CSV 摘要和 5 张表的值与前版一致。两张 480 × 360 位移 PNG 和 101 帧 GIF 的文件摘要及各帧像素相同。GIF 保留 101 个不同画面，共 4.04 秒。
- 在选择窗口点「清空」再「取消」，核对摘要仍为「数据 4 · 静图 1 · GIF 1」。改选「仅 U3 + RF3」并保存，显示「数据 2 · 静图 0 · GIF 0」。新批次复用预扫描，单独生成数值，跳过绘图和编码。子任务 878 毫秒。工作簿只含 Summary、Timeline、Load_Raw。时间轴和 101 行加载点值逐行相同，加载点 CSV 摘要相同，没有 PNG、GIF 或截面计算表。耗时均为该次后台子任务记录，不包含启动、交互和发现模型，也不代表首次处理。
- 证据在 `GPTWork/repick-1229/native-352af147`。见 `comparison.json`、`verified.json`、`resource-rows.json`、`real.json`、两组 `*-child.json` 和 `*-ui-log.txt`。四份过程脚本已按摘要转存至 `GPTWork/Temp/repick-1229-tools`，记录在 `GPTWork/repick-1229/test-tools.json`。

### 归档与输出选择的整套回归

用源码 `76b8c80` 和文档提交 `1eb90a8` 对应的代码执行项目解释器 `-m pytest tests --ignore=tests/submitter/test_native_window_startup.py -q --tb=short --durations=18`。临时目录、配置、缓存和 `--basetemp` 均设在 G 盘 GPTWork 独立子目录。1,768 项和 13 个子检查通过，用时 603.57 秒。单列的 Windows 原生 PySide6 启动回退检查 1 项通过，用时 3.34 秒。两份 XML 的失败、错误、跳过均为零。见 `GPTWork/archive-guard-1229-suite/suite.xml` 和 `GPTWork/archive-guard-1229-qt/qt.xml`。定向测试与全套有重合，不累加。

准确续接点见[跨页与发布验收](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。本轮测试会话均已结束。开发机仍有 SDK，独立净机、真实跨 DPI、物理断网、整机关闭和多小时真实 GPU 或 MPI 作业待验，保留原回退入口。新操作示例在成品构建后加入仓库手册。

## 恢复归档时的文件保护和读取次数

### 成品归档验收

2026-12-29，`76b8c80` 在开发机完成[免安装包](../../05-development/RELEASE.md)与[隔离安装](../../05-development/INSTALLATION.md)核验。以下目录都在项目的 `GPTWork`。所有归档输入均为 G 盘合成件，未启动求解。下面各小节保留早期版本的故障复现和修复顺序。

- `archive-guard-1229/case-2a770d1c`。从原生「作业概览」恢复 2 GiB 文件，确认取消后 4.813 秒恢复可操作。13 次等待采样中，1 次显示「正在请求取消归档」，12 次显示「正在取消归档」，按钮均禁用。保留 8 MiB 和 128 MiB 两个中断件。各版本的取消时点和磁盘负载不同，不能据此承诺固定响应时间。
- 再次恢复期间发送同一作业和求解编号、上次归档编号的取消请求。收到 HTTP 409，新归档仍在运行。恢复约 149.76 秒，595 次进度采样覆盖复制、校验副本、复核原件和归档，纵向位置未变。取消时显示「归档已取消」，完成时显示 100%。302 份归档文件的 SHA-256、原始输入、已完成文件复用、清理和重开后三条通知均通过。见 `ui.log`、`rejected-old.json`、`comparison.json`、`verified.json`。
- `archive-recovery-live-2f70709fdb4b/verification.json`。两个正式 C# 客户端与随包后台，两个 128 MiB 合成件竞争单一槽位，忙碌重试 10 次。复制及清理中断后重开两次，已完成文件复用、残件保留、全量摘要、原执行编号及跨进程占用释放通过。此轮为同卷。`archive-notice-live-588ff0965512/verification.json` 核对队列条目已移除时找回遗漏的回调通知，正式客户端确认已读，再次启动仍为已读。
- `archive-guard-1229/package3-verified.json` 与 `probe3.log` 核对清单和随包自检。安装测试用 `installer-win-x64-7baad066d472` 与 `installer-win-x64-97a238fb599b` 两份独立标识构建报告，`installer-lifecycle-70509175a68f/verification.json` 的八项检查通过。注册已清除，没有强制清理或遗留的自有进程。
- 归档及接口等定向检查 220 项。另验自选数据、工程表、预扫描、图像复用及计算资源表头和增量更新 102 项，见 `archive-guard-1229/selection-resources.xml`。后续见[同一模型切换输出](#同一模型切换输出)。九份过程脚本按摘要移至 `Temp/archive-guard-1229-tools`，见 `archive-guard-1229/test-tools.json`。复现实窗时按该清单恢复脚本相对位置，另建隔离样例。

准确续接点是[阶段 7 清单](../../winui-migration.md#阶段-7整体验收与切换评审p0)。本批窗口、后台、安装程序及验证会话均已结束。待独立无 SDK 环境、物理断电或断网、长期真实任务及正式切换评审，保留 PySide6 回退入口。

### 单次取消的归档编号

2026-12-29，`7b86e48` 在 `GPTWork/archive-guard-1229/case-c742291e` 使用 2 GiB 合成文件核对。确认取消到恢复按钮可用为 1.857 秒，保留了原 8 MiB 和本次 256 MiB 残件。再次恢复的 314 个实窗采样覆盖复制、校验副本、复核两侧文件和最终状态。已核对 302 个文件和冷启动。前次取消时副本已完整写入，两次取消的时点不同，不换算固定加速倍数。见 `comparison.json` 和 `verified.json`。

该次四个采样显示后台已取消中，界面仍显示旧百分比和可用按钮。检查发现前台等待命令响应时可能遇到更新的轮询，旧接口也只按条目编号终止。新增[单次归档取消](../../api-contract.md#取消单次归档f005)，请求发送时提前禁用按钮。原执行的旧恢复编号不能取消同作业的新归档。非归档阶段不响应此请求。HTTP 专项 4 项和包括正式客户端、关闭保护、队列轮询的 220 项检查通过，后者 105.60 秒。见 `identity.xml` 和 `identity-wide.xml`。后续见[成品归档验收](#成品归档验收)。

### 取消与清理后的显示

2026-12-29，成品 `3ab9a36` 在 G 盘 `GPTWork/archive-guard-1229/case-a08c234c` 使用 2 GiB 合成文件和 301 个配套文件。测试工具第一次等待连接超时，实际原后台在运行，改按本次进程和 WinUI 窗口类定位，接回原窗口继续，没有再建任务。正式窗口完成「恢复归档 → 取消归档 → 再次恢复 → 关闭 → 冷启动」。原始输入、8 MiB 中断件、302 个已发布文件摘要和三条提醒均通过。自有进程已结束。

该次 `ui.log` 从确认取消到恢复按钮重新可用为 55.405 秒。后台已收到取消，进度停在 98%。随后 `cancelled-ui.json` 仍显示复制中，`final.json` 的总进度为 100，详情却仍是「复核原件 92%」。检查代码发现大文件仅在末尾同步磁盘，终态没有清除上次详情。没有单独计量 Windows 写入调用，不能将 55.405 秒全归于该调用。

改为每 128 MiB 同步并处理余量，保持完整校验。明示取消等待及实际终态。原 7 个边界检查中 4 项失败，见 `sync-before.log`。分段同步后 169 项回归通过，见 `sync-after.xml`。修复终态显示后含整队终止、关闭保护和队列增量的 195 项通过，59.66 秒，见 `sync-terminal.xml`。后续见[成品归档验收](#成品归档验收)。

### 原件与副本的保护

2026-12-29，F005/F011/F027。修复前在清理中完成归档文件摘要后、移除计算文件前插入写操作。原归档由 8 字节变成 17 字节，原件仍被删掉。另有缺失、短副本两例，记录到恢复前多读整份原文件。四项复现见 `GPTWork/archive-guard-1229/before-guards.log`。仅使用合成输入。

- Windows 在归档校验到清理当前原件期间按文件限制写入和替换，以已核对的原件句柄标记删除。取消、打开失败、摘要或身份错误均保留该原件。相同大小的副本仍核对完整摘要。即使临时清单丢失，也不能用新内容替换已记录的待发布清单。详见[归档规则](../../03-features/LOCAL_ARCHIVE.md#恢复大文件与清理保护)。
- 早期四项修复和归档单测共 46 项通过。随后扩充为 92 项通过。测试回执为 `first-lock.xml` 和 `guards.xml`。正式 C# 客户端构建无警告或错误。源码后台两个客户端竞争一个槽位，两个 128 MiB 合成文件，分别在复制 8 MiB 和清理首个文件后中断。忙碌拒绝 23 次，随后各恢复一次。第二次冷启动核对执行身份、清单和四条通知，全部一致。见 `GPTWork/archive-recovery-live-d9be994e7642/verification.json`，所有自有进程均已退出。后续增加了阶段进度中的文件名和同长度损坏副本检查。
- 归档、队列、作业执行和 WinUI 定向测试最终 162 项通过，42.88 秒，见 `GPTWork/archive-guard-1229/archive-full.xml`。各次回归存在重叠。后续见[成品归档验收](#成品归档验收)。尚未验证物理断电、所有文件系统和工程规模的外部并发写入。

## 提交中断后的队列恢复

2026-12-29，F022。对应[操作说明](../../repowiki/postprocessor.md#刷新后仍找不到原提取队列)和[撤回接口](../../api-contract.md#撤回未受理的提取请求)。证据目录相对 `GPTWork/queue-recovery-1229`。

- 旧包 dc7aec0 在独立配置中预置只有目录和请求编号的恢复文件，后台历史为空。`native-f82999a7/proof.json` 核对原生八页导航、两次手动刷新后根目录及发现按钮依然锁定。首次验收工具 `native-1b6494d4` 因隔离桌面缺少 Get-FileHash 中止，已改为读取原文件内容并在 Python 对照字节。两个窗口与专用后台均确认退出。
- 新增手动确认、后台锁内复核、当前会话迟到请求拦截和原记录备份。查询命中时先核对身份，不能凭超时或单项 404 解除。没有修改队列库结构。
- `queue.xml` 的 35 项覆盖真实 HTTP、原生 C# 客户端、校验期间迟到的创建、暂停和重启。执行 `tests/control_plane/test_postprocess_group_queue.py`、同目录 `test_postprocess_group_queue_http.py` 及 `tests/winui_host/test_postprocess_group_queue_api.py`。`winui.xml` 的 65 项通过，`drafts.log` 含 44 项恢复草稿检查，`build.log` 的 x64 Release 为 0 警告、0 错误。
- 源提交 `a365d565abc7ee66c3be76a8f4d5b831f450acff` 的自包含候选位于 `GPTWork/release-win-x64-afaee577feae/AbaqusTools`。`package-verified.json` 记录 1,703 份包内文件的大小和摘要、1,500 处本地链接。另比对 10 份随包脚本。`probe.log` 记录 22 份工作脚本和 7 项自检。
- `adjacent.xml` 包含操作历史、后处理 API、关停协议及原生关闭客户端的 57 项。`docs.xml` 的导航和 README 共 54 项。与前述 35 项和 65 项对照 XML 用例名，合计 211 项，零失败、零错误、零跳过。文档最终复核另见 `docs-final.xml`，不重复计数。

| 隔离窗口 | 初始状态 | 实际结果 |
|---|---|---|
| `native-77aca9fb` | 后台无记录，前台只有请求编号 | 保留时原文件不变。随后明确解除，备份一份，根目录和发现按钮恢复可用 |
| `native-d1623123` | 已有队列编号，单项请求 404，完整列表为空 | 同样能取消或确认解除。归档与原文件逐字节相同，确认后能触发发现 |
| `native-920dd2e1` | 第一组处于执行检查点，第二组等待 | 启动后暂停，刷新未提供解除。在核对中断组对话框返回后，第一组仍中断，第二组未启动 |
| `native-b5123206` | 后台已受理，前台尚未记下队列编号 | 按原请求接回唯一队列并补记正确编号，中断组与等待组保持原状 |
| `native-cb506710` | 队列编号命中，请求编号不符 | 拒绝套用，未提供继续或解除操作，保留原记录 |

每份 `real.json` 均记录八个页面导航和正常退出，`proof.json` 记录操作检查、原记录比对及进程退出。没有新提交。后面三种状态由 G 盘隔离模拟文件与检查点构造，未派发工作进程，未使用用户模型。成品窗口和随包后台均为真实程序，未修改安装版。

准确续接点为[跨页与发布验收](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)。本次六个已通过窗口及专用后台均已退出，临时脚本归档在 `GPTWork/Temp/queue-recovery-1229-tools`。不以模拟检查点代替真实断电、远端掉线或独立净机验收。上次全量回归仍为 52ce77a。

## 多变量图像整理候选包

2026-12-29，F020、F022、F026、F030。源提交 `dc7aec0c1f7b12acfa1cc5e1eba5a279b5b6262a`。以下记录相对项目 `GPTWork/render-flow-1229`。详见[实现和两种分辨率的比较](#多变量图像整理与取消)。

- [免安装包](../../05-development/RELEASE.md)通过 1,703 份文件的大小及摘要、1,476 个本地链接、10 份随包脚本与源码逐字节核对。`package-verified.json` 与 `probe.log` 记录 22 个工作脚本及 7 项自检。
- `native-f34ff594` 从未注入测试代码的 WinUI 成品启动，访问八个页面，选择本机资源后采样四次，行身份、位置、选中状态与六列表头均正常。真实操作见 `real.json`、`resource-rows.json`、`ui.log`、`base-ui-log.txt`。本轮未连接远端。
- 在「ODB 后处理」选择 GJA-1-R_U100D 的已有 G 盘副本。选择 U3、RF3、轴力、弯矩、桩身位移静图及位移和混凝土 Mises 两种动画，手动勾选本次强制重扫。结构读取 14.530 秒、预扫描 13.912 秒、提取与渲染 14.951 秒，子任务 43.395 秒，数值复用，重新出图。实际 UI 显示发布 1 个目录。GIF 整段 712 毫秒，编码累计 850 毫秒、校验累计 528 毫秒。日志按变量显示中文名称、代码及各 101 个源帧。工作簿 5 张表，两种背景的静图、混凝土动画与上个候选的对应输出字节相同。两份 480 × 360 的 GIF 各有 101 个不同画面，25 帧/秒，单轮 4.04 秒。详见 `verified.json`、`decoded.json`、`base-child.json`。源文件摘要未改变，前后台进程已退出，连接描述文件已清除。
- [安装检查](../../05-development/INSTALLATION.md)采用独立标识从 52ce77a 升级。八项检查通过，运行期间阻止覆盖和卸载，升级前 2 份、卸载前 15 份用户数据的摘要均保留，未强制清理进程。中文向导验证前进、退回后保留 G 盘中文目录、安装和完成。核对随包说明中「GIF 实际用时」「动画校验累计」等条目。首次安装、升级及向导日志均未出现异常或被抑制的对话框。回执在 `installer-verified.json`、`GPTWork/installer-lifecycle-b8e0c31dc747/verification.json` 和 `wizard-032f85bcbe/stages.json`。测试登记和快捷方式均已清除。正式标识只编译。
- 续接点。上述构建、测试及安装验收进程已正常退出。四份临时脚本核对摘要后归档至 `GPTWork/Temp/render-flow-1229-tools`，见 `test-tools.json`。本次执行相关回归，前一版全量记录不顺延。未测试独立无开发环境的机器、物理中断、跨不同 DPI 屏幕操作、长时工程求解及正式标识安装。保留 PySide6 对照和回滚。下一步继续按[切换评审清单](../../06-testing/COMPLETION_AUDIT.md#跨页与发布验收)逐项补验。

## 多变量图像整理与取消

2026-12-29。F020、F022、F030。[实现和限制](../../03-features/POSTPROCESSING.md#多变量图像整理) · [使用说明](../../repowiki/postprocessor.md#怎样看首次绘图的耗时)。已有 G 盘 ODB 副本 GJA-1-R_U100D、GJB-15_V40D，分别为 101 和 41 帧。控制面使用本项目虚拟环境，绘图使用 Abaqus 2025。只读原测试副本，前后核对 SHA-256，无新求解。以下相对路径以 `GPTWork/render-flow-1229` 为准。

每次按相同 CAE 原图与相同输出请求，分别测量旧版 `e730ff4` 和新版的图像整理阶段。含透明底、GIF 编码、完整解码、清单和必要清理，不计启动、结构、预扫描、数值、CAE 绘图与整理锁等待。耗时为各模型单次墙钟时间，系统和磁盘负载会变化。不能将两行相加当作并行批次耗时。

| 图幅与输出 | 模型 | 旧版秒数 | 新版秒数 | 逐文件核对数量 |
|---|---|---:|---:|---:|
| 480 × 360，完整双背景 | GJA | 22.217 | 9.832 | 2,255 |
| 480 × 360，完整双背景 | GJB | 9.235 | 4.764 | 765 |
| 1500 × 1000，三个变量自选 | GJA | 30.429 | 18.022 | 9 |
| 1500 × 1000，三个变量自选 | GJB | 15.983 | 8.272 | 9 |

- `base1/timings.json` 和 `exp1/timings.json` 使用 `GPTWork/cold-1228/frozen/pack1/legacy.json` 指向的原图。两份清单中除耗时外所有内容一致，含每个文件的 SHA-256、分段和时长。另通过 `runner_parallel.render_group_contours` 重绘完整两模型 20 份动画共 1,480 个源帧、20 张静图，同时保留两种背景。色标和 3,020 个文件与旧版整理结果一致，见 `real1/verified.json`。首次实验 `probe.log` 记录 3、1、4 路对照。
- `large1/verified.json` 对桩身位移、混凝土 Mises 应力、土体竖向应力切片重新出图。相同原图依次交给新版和从 Git 读取的旧版处理。6 份 25 帧/秒 GIF、12 张双背景静图的清单和字节摘要一致。两份模型自选均按配置清理逐帧 PNG。保留了整理阶段以外的计时，不在上表混用。部分时段并行执行了回归测试。
- `cancel-receipt.json` 记录在隔离测试副本上观测到实际 GIF 写入后通过控制器取消，12 毫秒后返回，11 份已有 GIF 摘要不变，1,122 张原图保留，没有完成清单、临时编码目录或遗留图像线程。此为控制器实测，未测断电或系统关机。
- 后处理、控制面和 WinUI 相关回归通过 723 项，见 `GPTWork/render-flow-1229-reg/reg.xml`。随后补充中文变量名日志和断言，重新跑图像调度、复用、完整性与动画共 83 项，通过，见 `label.xml`。测试覆盖单路和多路相同画面、帧时长、透明阈值、内存估算、分段取消、单变量失败时保留已有 GIF。两轮覆盖有重叠。两模型首次整理和对照检查进程均已退出。

## 预扫描候选包与整体验收

2026-12-29。源提交 `52ce77a`，Windows x64 开发机、Abaqus 2025。下列相对路径从 `GPTWork/fields-1229` 起算。使用 G 盘已有测试副本，输入摘要前后相同，未提交求解。回执只证明对应样例，不能据此预计整批模型的耗时。

### 原生窗口和分组结果

- [免安装包](../../05-development/RELEASE.md)的 `package-verified.json` 核对 1,703 项文件大小、SHA-256 和 1,448 个文档本地链接。另抽查 10 份工作脚本与源码逐字节一致。`probe.log` 记录 7 项检查与 22 个 Abaqus 脚本。
- `native-d0deac89` 真实 WinUI 窗口经过八页，见 `ui.log`、`resource-rows.json`。六个资源列标题顶部对齐，四次采样本机选中行标识、位置和尺寸相同，时间戳正常变化。此次未连接远端。发现并读取结构后勾选「本次强制重扫」，提交后勾选自动清除。运行日志可见 3 个变量各自的名称、代码、缺场数、用时和 101/101 帧进度。见 `base-ui-log.txt` 和 `verified.json`，窗口和后台已退出。
- `native-d0deac89/comparison.json` 核对 U3、RF3、轴力和弯矩，桩身位移白底及透明 PNG，混凝土 Mises 动画。单模型子任务 41.131 秒，含重新读取结构 14.070 秒、预扫描 12.581 秒、提取与渲染 14.480 秒。数值复用，核对 5 份 CSV 和 5 张工作表。图像重新生成，与 `GPTWork/mixedui-1229/native-bbf2f76d` 逐字节一致。图幅 480 × 360，GIF 为 101 张不同画面，25 帧/秒，共 4.04 秒。
- `frozen/pair1` 使用包内后台处理同组 GJA-1-R_U100D、GJB-15_V40D。选择 U3、RF3、H_CFN3、位移大小和混凝土拉伸损伤极值，静图选位移和土体竖向应力切片，动画选混凝土 Mises。两次子任务的阶段计时来自 `forcecombo-child.json`、`combo-child.json`。

| 双模型相同请求 | 结构读取（秒） | 预扫描（秒） | 提取与渲染（秒） | 子任务总时长（秒） | Abaqus 进程峰值 |
|---|---:|---:|---:|---:|---:|
| 强制重扫，三个阶段均未命中 | 33.097 | 39.661 | 19.244 | 92.005 | 2 |
| 原样重跑，三个阶段均命中两份模型 | 0.273 | 0.078 | 0.559 | 0.911 | 0 |

- `comparison.json` 和 `legend-check.json` 核对 142 帧加载点、505 + 836 条接触历程、工作表、4 张 PNG 与 2 份 GIF。图像与 `GPTWork/cold-1228/frozen/pack1/legacy.json` 所指基准文件逐字节一致。按 `mixPrior` 中各帧独立复算，位移静图采用手动 0 至 110，土体静图取两模型各前三帧的共同极值，动画取两模型全部 142 帧的共同极值。两份模型、旧基准和两次运行的观测值及生效范围均一致。
- 首次核对误将透明静图计入上述双模型预期。检查两个 `job_config.json` 及渲染清单确认只启用了白底，按每模型 2 张 PNG、1 份 GIF 复核原文件通过，见 `pair-check2.log`。透明图另有上述原生窗口实测。窗口验证脚本归档至 `GPTWork/Temp/fields-1229-native`。

### 安装和升级

独立测试标识从 `60b4882` 升级到 `52ce77a`。[安装记录](../../05-development/INSTALLATION.md)对应 `installer-verified.json`。两份安装包的清单、源提交与负载标识相同，分别复核安装包字节数和 SHA-256。向导、首次安装与升级日志均无异常或被抑制的对话框。未安装正式标识，未发布二进制文件。

- `GPTWork/installer-lifecycle-9574509433e9/verification.json` 记录八步，覆盖拒绝无关非空目录和目录联接、首次安装、运行中阻止升级及卸载、升级后保留旧版本、安装版控制面接口与退出、卸载后保留用户文件和隔离数据。升级前 1 份、卸载前 14 份用户数据逐一核对摘要。测试进程、快捷方式和测试登记均已清除，无强制终止。生产控制面宿主预检通过 57 项共享命令状态检查。
- `wizard-9a40ddc009/stages.json` 记录中文向导前进、退回、保留含空格的中文 G 盘目录、完成及卸载。安装后核对 1,704 份文件（含清单）、67 份说明、1,448 个文档本地链接、工作目录冲突处理步骤和按变量选择输出说明。沙箱无法读取用户开始菜单路径，已在桌面环境复核卸载状态。临时向导脚本归档至 `GPTWork/Temp/fields-1229-installer`。

### 回归与准确续接点

- `52ce77a` 使用项目解释器运行 `-m pytest tests --ignore=tests/submitter/test_native_window_startup.py`，1,726 项与 13 个子检查通过，用时 642.96 秒。另在 Windows 桌面单独运行被分离的原生 PySide6 启动测试，通过 1 项。两个 XML 回执均为零失败、零错误、零跳过，分别见 `GPTWork/fields-1229-suite/suite.xml` 和 `GPTWork/fields-1229-qt/nativeqt.xml`。前期 711 项相关测试、文档导航及 README 的 54 项检查与上述覆盖有重合，不重复计数。
- 本轮构建、测试、向导和安装检查句柄均已正常退出。源提交已核对 GitHub main。后续仅记录验收结论的文档提交不改变包内程序。开发机未重新连接远端，保留 PySide6 对照与回滚。下一步按[阶段 7](../../winui-migration.md#阶段-7整体验收与切换评审p0)在具备条件时核对独立无 SDK Windows、真实网络及系统中断、不同 DPI、长时 GPU/MPI 工程作业和切换评审。独立环境先验证启动、八页与退出，遵守 ODB 只读和非 C 盘约束。

## 多变量预扫描与失败重试

2026-12-29。F017、F020、F022、F030。开发机 G 盘已有 GJA-1-R_U100D 与 GJB-15_V40D 测试副本，分别有筋与无筋，Abaqus 2025。两份并行读取，运行前后各自 SHA-256 相同。无新求解。下列证据相对于 `GPTWork/fields-1229`。每行按进程启动至本次预扫描结果读回计时，不含其他后处理阶段，不能把并行的两行时间相加当作批次墙钟时间。

| 预扫描范围 | 模型 | 旧版秒数 | 新版秒数 | 数值对照 |
|---|---|---:|---:|---|
| 全场 | GJA | 63.519 | 22.675 | 101 帧，11 项，共 1,111 个范围 |
| 全场 | GJB | 87.653 | 44.440 | 41 帧，9 项，共 369 个范围 |
| 只补混凝土 Mises 应力 | GJA | 11.910 | 10.230 | 101 帧 |
| 只补混凝土 Mises 应力 | GJB | 19.521 | 16.895 | 41 帧 |
| 四个场加 U3、RF3、CFN3 | GJA | 31.530 | 14.918 | 404 个范围及加载点与历程 |
| 四个场加 U3、RF3、CFN3 | GJB | 59.358 | 32.722 | 164 个范围及加载点与历程 |

### 实测与实现依据

- 旧基准来自提交 `3026bdb`。全场 `original`、单变量 `one` 只在试验脚本加入分段计时。全场重查帧与可用性分别耗时 44.443 和 52.636 秒。试验版本 `pilot` 先确认逐帧读取可以保持数值。源码从 `scan_legend_worker.py` 直接调用同目录扫描器和时间轴读取器，去掉启动时的源码文本替换。帧目录、可用性与所选加载点共用一次场仓库访问，显示分区与极值仍分别由 CAE 计算。运行日志显示各变量进度、耗时、缺场和环向覆盖率检查。
- 原生脚本 `current`、`selected` 分别与 `original`、`one` 比较。再通过共用控制面入口 `finalFull` 对照全场，表中全场用时来自该次，运行期间另有自动化回归。四场组合为桩身位移、混凝土 Mises 应力、拉伸损伤和土体竖向应力切片，见 `mixPrior`、`mixNow`。核对结果 JSON 全部字段，去掉试验专用计时字段后相同，包括分析步、范围、缺失记录和损伤判定。仅载荷与历程使用 Abaqus Python，`readers` 用时 9.160、17.855 秒，提取内容与四场组合中对应列和原始采样相同。
- 初次异常测试 `focus.log` 发现无效分析步只返回通用索引错误。现在错误含具体名称。对两份模型在 CAE 和 Python 两条路径上分别先成功后以不存在的 `Absent-Step` 重试，四次均失败且旧文件摘要未变，临时目录已清理。见各运行目录的 `stats.json`、对应模型的 `events.log`。模拟退出码为零却没有新文件、文件损坏、错源、乱序、诊断及取消的用例见 `tests/postprocessor/test_process_output.py`。不以模拟测试代替现场进程结果。
- 18 份验证脚本已按摘要归档至 `GPTWork/Temp/fields-1229-probes`，清单 `probe-tools.json`。

专项 91 项通过，扩大到后处理、控制面相关接口、WinUI 与安装清单共 711 项通过，147.87 秒。两组重叠，不累加。见 `focus2.xml`、`reg.xml`。下一步从干净提交构建自包含候选包，在窗口强制重扫并对照已验收的混合输出。

## 自选数据、静图与动画同批输出

2026-12-29。使用同一个 da78c08 候选包，独立启动第二个隔离 WinUI 窗口，沿用[首次截面试验](#截面报告候选包与原生窗口)的 GJA-1-R_U100D 测试副本、相同选帧及纵筋根数。将 U3、RF3、桩身轴力、桩身内力与弯矩，和桩身位移大小的静图、桩身混凝土 Mises 应力的 GIF 一起保存。保存后界面显示「数据 4 · 静图 1 · GIF 1」。已通过实际运行按钮提交，窗口显示完成并发布 1 个结果目录。

- 子任务用时 24.427 秒。复用结构，预扫描补读混凝土 Mises 应力耗时 11.230 秒。提取与渲染阶段共 13.079 秒，含 CAE 绘图 8.055 秒。沿用前一轮的同一份公共数值结果，5 份 CSV 摘要和 5 张表的单元格值对照一致，未再次计算截面。该时间对应已存在所选数值的情形。
- 图像清单与所选变量一致。核对 480 × 360 像素的原始与透明位移 PNG 各 1 张。逐帧解码混凝土应力 GIF，101 帧均有内容且各帧像素摘要互不相同，时长 4.04 秒，每秒 25 帧。静图取第 100 帧，动画保留 101 帧。未额外发布其他场图和逐帧 PNG。
- 最初额外检查左上角是否为不透明纯白时未通过。复核 `contours/PILE_U_MAG_LAST.png`，保留的 Abaqus 原图有 160,096 个不透明纯白像素，第一行的 480 个像素为透明。与透明版逐像素比较，RGB 完全相同，透明版按三个通道均不小于 250 的条件移去近白色，透明像素共 160,576 个。见 `png-alpha.json`。原图按当前约定原样保留，已在[使用说明](../../repowiki/postprocessor.md#按变量选择数据静图和动画)说明边界。
- 证据在 `GPTWork/mixedui-1229/native-bbf2f76d`，包括 `real.json`、`base-child.json`、`base-ui-log.txt`、`verified.json` 和 `comparison.json`。已核对源文件摘要和窗口、后台退出。三个测试脚本按摘要归档到 `GPTWork/Temp/mixedui-1229-native`，清单在 `GPTWork/mixedui-1229/native-tools.json`。
- 本轮仅在开发机实测。已完成 697 项相关回归和 54 项文档与 README 检查，两者不重复累加。未改动用户原始工程，也未启动求解。继续按[阶段 7 清单](../../winui-migration.md#阶段-7整体验收与切换评审p0)补充独立净机、真实网络中断、系统关机、长任务等场景和切换评审。现有 PySide6 回退入口保留。

## 截面报告候选包与原生窗口

2026-12-29。项目虚拟环境用干净提交 [da78c08](https://github.com/Tch02w/abatool/commit/da78c083704e7fe079f483622faaad8dcd2d5505) 执行 `packaging/build_release.py --no-restore`，开发机候选包位于 `GPTWork/release-win-x64-7dc6aef7710b/AbaqusTools`。核对清单中的 1,703 个文件大小和 SHA-256、1,430 处本地链接、8 份包内关键脚本与源码一致。包内后台 7 项自检通过。证据路径除另注外相对于 `GPTWork/sections-1229`。见 `bundle.log`、`package-verified.json`、`probe.log`。

### 四项自选和本机资源行

在隔离桌面通过 WinUI 逐页核对八个导航项及每页两个控件。本机资源初始及三次刷新时间各不相同。六个表头位置不变，顶边均为 281 像素。行左 313、上 308、宽 1,443、高 52 像素，标识和选中状态保持不变。此次没有连接远端服务器。窗口记录见 `native-593d083d/real.json`、同目录的 `resource-rows.json` 和 `ui.log`。

在「ODB 后处理」发现 GJA-1-R_U100D 测试副本，选「仅 U3 + RF3」，加选桩身轴力和桩身内力与弯矩。界面显示数据 4、静图 0、GIF 0。读取结构后显式指定 16 根纵筋，与原生对照自动识别的根数相同，触发新计算。已发布 1 个结果目录，子任务用时 13.198 秒，未计之前的发现和读结构。自动选取第 100 帧，100 个截面，带时间戳的窗口日志记录核对 8 个位置，报告 1.065 秒。工作簿共 5 张表。与 `native/GJA-1-R_U100D` 原生流程同帧逐项对照如下。

| 输出 | 对照结果 |
|---|---|
| 轴力及内力弯矩 | 各 100 行，除纵筋根数来源 `configured` 与 `odb_detected_bar_count` 外，另 47、57 列完全相同 |
| U3、RF3 | 101 帧及步、帧编号一致，最大绝对差分别为 5.69 × 10⁻¹⁴ mm 以内、2.12 × 10⁻²² N 以内。相对容差 10⁻¹³，未设绝对容差 |

见同目录的 `base-child.json`、`base-ui-log.txt`、`comparison.json` 和 `verified.json`。已确认窗口、后台退出，连接描述文件移除。

### 两个模型的包内后台检查

使用包内后台和 Abaqus 2025，并行上限 2。每次均命中结构缓存，关闭静图和 GIF。各阶段计时来自子任务回执，已包含在总用时内。复用时采集到的各阶段进程峰值都为 0。见 `frozen/pack1/` 下的各请求、`*-child.json`、`comparison.json`、`verified.json` 以及 `pack1.log`、`comparison.log`。

| 请求 | 预扫描（秒） | 提取与发布（秒） | 子任务合计（秒） | 文件与计算核对 |
|---|---:|---:|---:|---|
| early，两个模型各选 0、1、2 帧，完整数值 | 13.512 | 28.032 | 41.786 | 重新计算数值。与原流程对照的 32 份 CSV 字节相同，两份工作簿共 19 张表所有单元格值相同 |
| repeat，重复原请求 | 0.081 | 0.579 | 1.021 | 复用同一对完整数值结果 |
| tables，原选帧改选轴力、弯矩、U3 及 RF3 | 0.085 | 1.747 | 2.165 | 从两份完整数据生成，轴力、弯矩各 600 行与原流程逐字节一致 |
| late，改选中段和末帧，轴力、弯矩及荷载分担 | 13.217 | 24.998 | 38.453 | 两个模型重新计算。轴力、弯矩各 400 行，荷载分担共 142 行，六份 CSV 均与原生流程一致 |

前三帧的截面计算阶段分别用时 4.043、8.962 秒。中段和末帧分别用时 2.553、5.021 秒。每帧核对 8 或 6 个位置，合计 10 帧均通过。原生参照分别为 `GPTWork/cold-1228/frozen/pack1/legacy.json` 指向的数值目录和本轮 `native` 对照目录。参照计算及不匹配时恢复整帧计算的实验证据见[首次截面计算与原生报告对照](#首次截面计算与原生报告对照)。

窗口及后台按正常关闭流程结束，两份 G 盘测试副本运行前后 SHA-256 相同。60 份临时试验脚本及 3 份窗口脚本分别按摘要归入 `GPTWork/Temp/sections-1229-probes`、`GPTWork/Temp/sections-1229-native`，清单为 `probe-tools.json` 和 `native-tools.json`。程序提交已推送并核对 GitHub 的 main 分支。

## 首次截面计算与原生报告对照

2026-12-29。F020、F022、F030。使用 G 盘两份既有只读测试副本，计算环境为 Abaqus 2025。单帧先分解耗时。GJA-1-R_U100D 和 GJB-15_V40D 调用 `writeFreeBodyReport` 分别耗时 20.309、52.729 秒，读表均低于 1 毫秒，逐行纵筋和截面整理分别耗时 125、1 毫秒。对照文件见以下相对 `GPTWork/sections-1229` 的路径。

### 计算方式的取舍

- `split/stats.json` 是首帧分段计时。该试验只处理第 0 帧，与三帧基准的表行数自然不同。另用该帧作为整帧回退对照。
- `scale/stats.json` 和对应模型的 CSV 显示，50 行报告用时约 4.9、13.9 秒。仅关闭切片显示对 100 行报告无明显收益。尝试分段时高程有差异，力和弯矩也出现差别，放弃该路径。
- `position/stats.json`、`mirror/stats.json` 及对应 CSV 是逐截面位置试验。从下边界按单精度步长、乘法和加法定位才在这两份模型上复现原值。两个模型的原生报告均为 100 行、99 个不同的中间及端部位置，保留中间重复的两行。逐帧另取 9 行原生报告，比较所有精确重合位置，分别有 8 和 6 个。详见[计算范围、校验与回退](../../03-features/POSTPROCESSING.md#桩身截面报告)。
- `fallback/stats.json` 的测试副本故意使末端校验不符。恢复原切面及 100 个截面后，重算输出的 14 份 CSV 与 `split/GJA-1-R_U100D` 字节相同。校验不符时重算整帧，I/O 或进程异常仍报错。

### 开发机数值对照

前两行原值来自 `GPTWork/numeric-1229/primary/stats.json`，新值为 `candidate/stats.json` 的第一版逐截面试验。增加帧时间与高程检查后，另外选择两组中段和末帧，使用提交 e02be48 的旧脚本及新脚本分别重跑，记录为 `native/stats.json`、`late/stats.json`。每次两个模型并行，单模型进程的时间不相加。所有截面数量保持不变。

| 模型及帧序号 | 原截面阶段（秒） | 新截面阶段（秒） | 原 CAE 数值进程（秒） | 新 CAE 数值进程（秒） | CSV 字节一致 |
|---|---:|---:|---:|---:|---:|
| GJA，0、1、2 | 63.527 | 4.708 | 74.383 | 15.443 | 16/16 |
| GJB，0、1、2 | 161.289 | 8.379 | 179.508 | 26.415 | 16/16 |
| GJA，50、100 | 40.841 | 2.549 | 52.324 | 12.742 | 15/15 |
| GJB，20、40 | 107.741 | 6.181 | 125.523 | 21.634 | 15/15 |

共检查 10 帧、1,000 行原始截面报告；输出比较覆盖整套数值表，未更改原始 ODB。进程时间包括 CAE 启动和数值计算，另有控制面预扫描、整理和发布用时，不代表完整批次加速比。该次对照未重绘图像。

专项测试 76 项通过，扩大至后处理、相关控制面、WinUI 和安装清单后 697 项通过，145.53 秒。两套有重叠，不重复累计。见 `focus.xml`、`reg.xml`。下一步从干净提交构建成品，核对包内侧的两模型早期及后期帧、完整结果复用和原生交互。其他 Abaqus 版本及其他截面数保留原流程。

## 工程表候选包与原生窗口

2026-12-29。程序 [34a5e84](https://github.com/Tch02w/abatool/commit/34a5e8478f83685506ce4376f4dc9343818b7e4c) 已推送并核对远端主分支。项目虚拟环境从干净提交运行 `packaging/build_release.py --no-restore`。开发机候选包 `GPTWork/release-win-x64-9bfeffb32d24/AbaqusTools` 校验 1,702 个文件的摘要和大小、1,415 处本地文档链接及 7 份关键脚本与源码一致。包内后台 7 项自检通过。以下证据相对于 `GPTWork/numeric-1229`，构建与打包记录见 `bundle.log`、`package-verified.json`、`probe.log`。源码相关回归 663 项和文档测试 54 项通过。

### 原生窗口与完整数据对照

隔离桌面核对八页导航和控件。计算资源页六个表头顶边均在 281 像素。本机行初始及三次刷新后均为左 313、上 308、宽 1,443、高 52 像素，行标识不变并保持选中。本轮只检查本机节点。见 `native-523ff696/real.json`、`resource-rows.json`、`ui.log`。

在成品窗口选择 GJA-1-R_U100D 测试副本，核对「工程计算」新提示，点击「仅 U3 + RF3」后加选纵筋分层内力和荷载分担。保存后界面显示数据 4、静图 0、GIF 0。读取结构、自动选帧、执行并检查完成提示和带时间戳的跳过记录。包内后台另跑完整数据，静图、动画均关闭。两次任务的数值配置除所选数据外一致，选中序号 100。

| 请求 | 预扫描（秒） | 数值进程（秒） | 提取与发布阶段（秒） | 子任务总时间（秒） |
|---|---:|---:|---:|---:|
| 窗口自选 4 项 | 10.269 | 10.238 | 11.065 | 21.406 |
| 后台完整数据 | 0.060 | 29.825 | 32.600 | 32.743 |

数值进程包含在提取与发布阶段内。完整数据的 100 个截面耗时 19.29 秒。两次预扫描缓存状态不同，不以总耗时计算固定加速比。完整工作簿与自选工作簿结构不同。自选工作簿只有 Summary、Timeline、Load_Raw、Load_Sharing 和 Rebar_Depth，已逐格对照对应 CSV。纵筋 168 行和荷载分担 101 行与完整数据 CSV 字节相同。U3 与 RF3 共 101 个时刻，最大绝对差分别为 5.69×10⁻¹⁴ mm 以内、2.12×10⁻²² N 以内，各值相对容差 1e-13 内一致。见 `native-523ff696/verified.json`、`comparison.json`、`base-ui-log.txt` 和 `frozen/auto1/fullauto-child.json`。

### 包内后台的手动选帧

同[工程表验收记录](#工程表验收记录)的两份副本和三个手动帧，改变加载点分量以核对新选择。见 `frozen/pkg/checked.json`、`verified.json`、相应的子任务记录及 `pkgverify.log`。各请求均核对源摘要、工作簿及 CSV 清单。下表所有工程表与早期完整数据逐字节一致。

| 请求 | 预扫描（秒） | 提取与发布（秒） | 总时间（秒） | 工程表数据行 |
|---|---:|---:|---:|---|
| 双模型荷载分担与 RF2 | 21.320 | 15.241 | 36.738 | 101、41 |
| GJA 纵筋与 U3 | 0.046 | 6.898 | 7.020 | 504 |
| GJA 纵筋、荷载分担与 U3 | 0.048 | 10.596 | 11.181 | 504、101 |
| 双模型轴力、弯矩与 RF1 | 21.533 | 1.753 | 23.462 | 每模型两表各 300 |

前三项的新数值任务均跳过截面力。最后一项预扫描需要补读 RF1，提取阶段复用两份已验证的完整数据，未启动新 CAE 进程。

### 续接点与未验范围

窗口、后台及各测试进程已核对退出，连接描述文件已移除。28 份试验脚本和 3 份窗口检查脚本已核对摘要并归入 `GPTWork/Temp/numeric-1229-probes`、`GPTWork/Temp/numeric-1229-native`。见 `probe-tools.json`、`native-tools.json`。未移动原始 ODB，未启动求解。尚未发布正式安装版。后续可针对首次请求轴力和弯矩时的 FreeBody 报告耗时进一步验证，保留单元类型、截面数、帧号与工程表对照。独立净机、长作业、真实网络或系统中断及切换评审仍按[阶段 7](../../winui-migration.md#阶段-7整体验收与切换评审p0)推进。

## 工程表按需计算和完整结果复用

2026-12-29。F020、F022、F030。先按[双模型绘图对照](#首次绘图的帧查找与校验)继续计时，再调整计算范围。以下回执均相对项目 `GPTWork/numeric-1229`。只读两份已有 G 盘副本，Abaqus 2025，核对源文件 SHA-256。手动帧序号 0、1、2，每帧 100 个截面。对照为 `GPTWork/cold-1228/frozen/pack1/legacy.json` 指向的完整数值结果。

| 模型 | 全时程帧数 | 原截面力阶段（秒） | 新版保留完整计算的截面力阶段（秒） | 新版完整 CAE 进程（秒） |
|---|---:|---:|---:|---:|
| GJA-1-R_U100D | 101 | 61.696 | 63.527 | 74.383 |
| GJB-15_V40D | 41 | 164.573 | 161.289 | 179.508 |

一次对照只能定位到截面力阶段。上述数值不支持以全时程帧数预测截面计算耗时，也不支持宣称完整计算加速。禁用视口刷新的一帧试验没有可靠提速证据，未采用。最初试验脚本直接调用 `postprocess_core.finalize_numeric_output` 导致 GJA 表格差异和 GJB 的 `KeyError: 0`。改用生产入口 `postprocess.finalize_numeric_output` 从已有临时数据重建，对照 32 份 CSV 字节相同。新版全程重跑也是 32 份一致。见 `corrected/stats.json`、`primary/stats.json`、`channel/stats.json`。

### 工程表验收记录

在源码控制面通过真实分组队列执行。下表为子任务耗时，包含结构和预扫描命中检查、提取及发布，不能与单个阶段相除换算提速倍数。

| 请求 | 耗时（秒） | 核对结果 |
|---|---:|---|
| GJA 纵筋分层内力和 RF3 | 8.010 | 504 行，未读数值阶段加载点，未计算截面力 |
| GJA 纵筋分层内力、荷载分担和 RF3 | 9.922 | 504、101 行，未计算截面力 |
| 双模型荷载分担和 U3，GJA 已命中 | 12.258 | 101、41 行，GJB 未计算截面力 |
| 双模型轴力、弯矩、U3，已有匹配完整数据 | 2.183 | 4 份工程表各 300 行，峰值进程数 0 |
| GJA 改选 0、2 帧，轴力、弯矩和 U2 | 52.944 | 重新计算，两帧各 100 个截面，19.57、20.45 秒。轴力和弯矩各 200 行与原表对应行一致 |

完整工程表的 CSV 均与参考逐字节一致。检查工作簿表名及逐单元格读回，核对输出清单中只含所选表和时间轴。见 `src/test1/steelonly-child.json`、`src/test2/checked.json`、`src/reuse1/checked.json`、`src/cut1/checked.json` 和对应子任务回执。完整数据复用校验结果记录在 `derived_from_full`，不把旧耗时写作本次计算耗时。

首次 GJB 运行在 `test1.log` 报 WinError 32。预扫描 JSON 与 CAE CSV 时间值末位有舍入差异，异常清理时迭代器持有文件。修复为时间列相对容差 1e-13，校验中断时关闭输入。原始错误数据和真实时间错位仍拒绝发布。临时表测试覆盖上述问题、空历程、缺帧、单元丢失、重复高程、取消及复制期间变更。首次专项 63 通过、1 条源码缩进断言失效，改为检查加载点和接触历程先于选帧、纵筋按选帧生成。随后后处理、WinUI、控制面相关测试 663 通过，149.67 秒，见 `reg.xml`。下一步从干净提交构建候选包，分别核对 WinUI 工程表选择和包内后台回执。尚未在独立净机或长作业环境验证。

## 首次绘图候选包与全量回归

2026-12-28。程序提交 [0c34ac7](https://github.com/Tch02w/abatool/commit/0c34ac7d24d3462a28992d82bf01ee7be558e719) 已推送，核对过远端主分支。项目虚拟环境从干净提交执行 `packaging/build_release.py --no-restore`，开发机候选包为 `GPTWork/release-win-x64-a61a911af2ef/AbaqusTools`。核对清单 1,702 份文件的字节数及 SHA-256、1,402 处包内文档链接、5 份关键脚本与源码一致。后台自检 7 项通过。下列路径除另注外相对 `GPTWork/cold-1228`。构建见 `bundle.log`、`package-verified.json`、`probe.log`。

### 成品窗口的页面与资源刷新

通过 Windows UI 自动化在隔离桌面逐页选中八个导航标签，核对选中项、标题和每页两个控件。计算资源页选中本机，记录初始状态及三次点击刷新后的不同读数时间。六个表头顶边均为 281 像素，四次记录的行边界均为左 313、上 308、宽 1443、高 52 像素，元素标识与选中状态不变。此项只覆盖本机行，未连接服务器。见 `native-53c13fbb/real.json`、`resource-rows.json` 和[之前的多行对照](#计算资源表头和刷新f007f008)。

同一窗口选取 GJA-1-R_U100D 副本，选择「仅 U3 + RF3」并加选桩身位移大小 GIF，读取结构，设为 480 × 360 像素。首次 25 帧/秒用时 11.814 秒，界面日志显示 CAE 渲染 7.189 秒，包含场检查 4.061、切帧 0.740、色标 0.061、帧图写出 2.266 秒。改成 37 帧/秒后用时 1.145 秒，未调用 Abaqus。两份动画均为 101 帧，时长 4.04 和 2.73 秒，逐帧像素、顺序相同，原动画未变。已核对数据行数、清单、源文件摘要、前后台退出与连接描述文件移除。见同目录 `comparison.json`、`verified.json`、`base-ui-log.txt`、`retime-ui-log.txt`。

### 包内后台的双模型输出

沿用[双模型绘图对照](#首次绘图的帧查找与校验)中的模型与参数。自选 U3、桩身位移大小极值和静图、混凝土 Mises 动画，首次绘图、同设置复用与调为 37 帧/秒的子任务总时间分别为 18.496、0.975 和 1.217 秒，峰值进程数为 2、0 和 0。已验证图像、色标、逐帧像素、播放时间及数值清单，见 `frozen/pack1/comparison.json`。

默认完整输出，结构缓存命中两份，重新预扫并提取数值，两模型后台子任务合计 324.584 秒。结构 0.279 秒、预扫描 86.731 秒、提取及渲染 237.573 秒，独立取整。与原结果对照，1,520 个图像文件与 32 份 CSV 均逐文件相同。两份 `summary.xlsx` 共 19 张工作表，逐个核对 116,000 个非空单元格，只有两处 `Summary!B4` 是各自测试副本的不同路径。见 `frozen/pack1/legacy-proof.json`、`numeric-proof.json`、`legacy-child.json`。

另建对比组，同两模型的结构、预扫和公共数据均命中，重新启动两个 CAE 进程绘图，子任务总时间 60.511 秒。三个阶段分别为 0.312、0.039 和 60.157 秒。核对两份公共数据路径、原始绘图回执及 1,520 个图像摘要，见 `frozen/pack2/legacy-proof.json`、`legacy-child.json`、`verified.json`。这两次请求的缓存条件不同，不能互作版本提速对照。新旧渲染脚本的同口径比较见[全量绘图对照](#全量绘图对照)。

### 自动化范围

执行 `python -B -X utf8 -m pytest tests --ignore=tests/submitter/test_native_window_startup.py --durations=16 -q --tb=short`，使用项目虚拟环境，显式设置 G 盘隔离临时目录、应用配置、缓存、基目录及测试回执。耗时 616.56 秒，1,686 项及 13 个子测试通过。另行执行原生 Qt 启动，1 项通过。两个 JUnit 回执均为零失败、零错误、零跳过，见 `GPTWork/cold-1228-tests/suite.xml` 与 `GPTWork/cold-1228-qt/nativeqt.xml`。专项和文档测试与整套有重叠，不重复累计。

### 候选包续接点

上述进程和自有窗口均已退出。14 份试验脚本与 3 份窗口测试脚本已逐项核对摘要，分别归入 `GPTWork/Temp/cold-1228-probes` 和 `GPTWork/Temp/cold-1228-native`。清单见 `probe-tools.json`、`native-tools.json`。未修改原始工程或启动新求解。本轮只在开发机验收，未发布正式安装包。下一步先拆分无数值缓存时各项读取与整理耗时，优先核查 GJB-15_V40D 的完整数值提取。另按[阶段 7 清单](../../winui-migration.md#阶段-7整体验收与切换评审p0)继续补齐独立净机、真实网络和系统中断、长任务及切换评审。

## 首次绘图的帧查找与校验

2026-12-28。F020、F022、F030。按只读 ODB 的分析步保留帧序列句柄，按步和帧号共用场名。用原始脚本直接进入核心逻辑，移除运行时字符串替换。旧请求仍检查损伤区域积分点。新增缺场、步间同帧号、未使用分析步、负索引和两代计时回执的回归检查。[实现](../../03-features/POSTPROCESSING.md#首次绘图的帧查找) · [使用说明](../../repowiki/postprocessor.md#怎样看首次绘图的耗时)

使用 G 盘两份已核验副本 GJA-1-R_U100D 和 GJB-15_V40D，先后对应下文的 101 帧与 41 帧。项目虚拟环境启动两个并发 Abaqus 2025 CAE 进程。取既有数值、时间轴和组色标，图像为 480 × 360，白底，25 帧/秒。每轮使用新目录和请求编号，校验回执、源文件完整 SHA-256、实际色标和逐文件摘要。测试记录位于 `GPTWork/cold-1228`。

### 逐项计时

单张桩身位移静图与混凝土 Mises 动画的原版计时见 `base1/stats.json`。两个绘图循环用时 24.462 和 34.293 秒，定位帧和检查场占 20.698 和 29.801 秒。细分试验 `keys/stats.json` 中，仅重复查找帧就用了 17.542 和 25.918 秒。每步只取一次帧序列后，`seq1/stats.json` 记录的循环降至 9.360 和 13.708 秒。提前读遍场名的 `prefetch1` 没有显示一致收益，最终按需记录，避免仅选静图也扫描整条时间轴。

### 全量绘图对照

初轮完整输出见 `full1/stats.json`。再次使用 `d04baef` 两个原脚本和最终脚本先后绘制。除请求编号与输出目录外，两次传入的作业配置完全相同。两份副本并发，表中时间均为各模型独立的 CAE 绘图循环，不含启动、读取结构、数值提取或 GIF 编码。

| 模型 | 源帧数 × 变量数 | 原版（秒） | 新版（秒） | 用时下降 | 静图、帧图及 GIF 文件数 |
|---|---:|---:|---:|---:|---:|
| GJA-1-R_U100D | 101 × 11 | 240.971 | 41.718 | 82.69% | 1,133 |
| GJB-15_V40D | 41 × 9 | 281.738 | 38.084 | 86.48% | 387 |

两个版本的 1,480 张帧图、20 张静图和 20 个 GIF 逐文件字节相同，与 `GPTWork/select-1228/src/trial6/legacy.json` 所列已保存的对应文件 SHA-256 一致。静图和动画实际色标、源帧数和播放时长相同。见 `origfull/stats.json`、`full2/stats.json` 和 `full-comparison.json`。新版切帧分别占 16.461、15.982 秒，动画帧写出占 17.253、11.067 秒。后续可优先检查这两项。单台开发机上的顺序试验，期间也有自动化测试运行，不保证其他硬件、分辨率、模型或冷启动耗时。

### 自选输出与测试

分组接口使用 `GPTWork/scan-1228` 已有两份测试副本。已具备结构、预扫描和数值缓存。选择 U3、桩身位移大小极值与静图、混凝土 Mises 应力动画。先新绘 25 帧/秒，再重复，最后改为 37 帧/秒。三次子任务分别 18.132、0.966、1.507 秒，其中提取与渲染为 17.859、0.563、1.003 秒，进程峰值为 2、0、0。两份动画逐帧比对，时长由 4.04、1.64 秒变为 2.73、1.11 秒。首次沙箱核对无法读取受限的测试资产，以测试用户权限重新只读检查图像和数值清单通过。记录见 `src/source1/comparison.json`、`verified.json` 及各请求的 `*-child.json`。

项目虚拟环境运行 `pytest tests/postprocessor/test_damage_availability.py tests/postprocessor/test_group_render_limits.py tests/postprocessor/test_layout.py tests/postprocessor/test_render_integrity.py tests/postprocessor/test_render_reuse.py -q`，初轮 97 项通过。补充旧请求在同帧不同区域的回归后，98 项通过，见 `target2.xml`。原生 Qt 回滚入口 1 项通过，见 `GPTWork/cold-1228-qt/nativeqt.xml`。改动涉及的六个 Python 文件与原版比对未新增 Ruff 诊断，存量诊断仍在。上述绘图和专项检查均已退出。整套离屏回归记录在 `GPTWork/cold-1228-tests/suite.log`。后续核对整套结果、干净提交的自包含包和实际 WinUI 输出。

## 图像复用与改速实测

2026-12-28。F020、F022、F030。按模型拆分 CAE 循环、静图和帧图写出、PNG 处理、GIF 编码及解码核对时间。相同绘图输入可使用已经发布并通过校验的原图。调整帧率或单轮时长只改新批次的副本。新增绘图前的 GIF 时长范围检查和 WinUI 提示。[用户操作](../../repowiki/postprocessor.md#只改-gif-播放速度) · [复用条件](../../03-features/POSTPROCESSING.md#图像复用与-gif-改速) · [回执](../../api-contract.md#图像复用回执)

### 两个模型的图像对照

使用下文[双模型分组对照](#双模型分组对照)中的两个 G 盘既有测试副本。项目虚拟环境运行控制面，本机 Abaqus 2025 负责绘图，并发上限 2。选 U3、桩身位移大小逐帧极值和静图、混凝土 Mises 应力 GIF。首次分项测量见 `GPTWork/render-1228/src/measure`，两个模型的 CAE 绘图循环分别为 21.421、31.130 秒，GIF 编码分别为 1.030、0.694 秒。循环时间包含 PNG 写出，两者不可叠加。

随后通过分组接口按下表顺序提交。单位为秒，前五次已有结构与预扫描缓存，最后两次重扫包含重新读取结构和预扫描。提取与渲染耗时包括数值资产核对及图像处理。进程列只统计该阶段的 Abaqus 启动进程峰值。

| 请求 | 输出尺寸 | 提取与渲染 | 后台总计 | 进程 |
|---|---|---:|---:|---:|
| 首次绘图，25 帧/秒 | 480 × 360 | 36.884 | 37.098 | 2 |
| 相同设置 | 480 × 360 | 0.299 | 0.671 | 0 |
| 调整到 37 帧/秒 | 480 × 360 | 0.578 | 1.011 | 0 |
| 调整为每轮 2.37 秒 | 480 × 360 | 0.577 | 0.926 | 0 |
| 宽度改为 512 像素，25 帧/秒 | 512 × 360 | 37.222 | 37.570 | 2 |
| 强制重扫，37 帧/秒 | 480 × 360 | 37.477 | 104.113 | 2 |
| 强制重扫，每轮 2.37 秒 | 480 × 360 | 39.718 | 105.454 | 2 |

每个请求核对成员清单、图像清单、工作簿和 CSV 完整性。101 帧和 41 帧的动画按 37 帧/秒分别播放 2.73 秒与 1.11 秒，统一时长均播放 2.37 秒。改速与强制重绘的四个 GIF 和四张静图逐字节一致，逐帧像素与原 25 帧/秒版本相符，实际组色标相同。变更分辨率时重新出图并验证尺寸。试验无法推断首次出图、所有变量和其他模型的耗时。

结果记录见 `GPTWork/render-1228/src/real1/comparison.json`、`verified.json` 和 `*-child.json`。后台已正常退出，两个副本的完整 SHA-256 均未改变。没有新求解，所有测试文件及临时目录均位于 G 盘。

### 图像复用回归与续接点

项目虚拟环境运行 `pytest tests/postprocessor tests/control_plane/test_compatibility_api.py tests/control_plane/test_live_parallelism.py tests/control_plane/test_postprocess_scan_changes.py tests/control_plane/test_postprocessing_api.py tests/control_plane/test_postprocess_group_queue.py tests/control_plane/test_postprocess_group_queue_http.py tests/winui tests/control_plane/test_api.py -q`。测试临时目录均在 G 盘的 `GPTWork/render-1228`。新版覆盖原样复用、调色板变化、相同画面的连续段落、超长延时、尺寸和色标变化、取消、源文件和原图损坏、缺场及无效时长。

首次专项的三处损坏测试尝试用创建方式覆盖 Windows 隐藏回执，遇到 PermissionError，改为打开已有测试文件写入损坏内容后 104 项通过。首次综合回归有两项隔离模拟没有载入新增的 `print_png` 函数，另一项静态检查仍定位旧写法。补齐模拟和计时断言并核对静图及动画的着色、写入先后顺序。定向复测 59 项通过，综合复跑 645 项全部通过。详见 `runit1.log`、`runit2.xml`、`reg1.log`、`harness.xml`、`reg2.xml`。上述进程已结束。下一步用自包含包确认 WinUI 调速后的输出和后台进程数。

### 图像复用候选包与 WinUI 调速

2026-12-28。已推送[代码 af6911f](https://github.com/Tch02w/abatool/commit/af6911f60013997bb265d50cf3994f26ed3ac8ee)。干净工作树通过项目虚拟环境运行 `packaging/build_release.py --no-restore`，本机自包含候选包在 `GPTWork/release-win-x64-767dd9ac2bd0/AbaqusTools`。以下记录均相对 `GPTWork/render-1228`。核对 1,702 个清单文件的长度和 SHA-256、1,383 处文档链接及五份关键 worker 脚本。包内后台七项自检通过，见 `bundle.log`、`package-verified.json` 和 `probe.log`。

冻结后台从上轮源码强制重绘的 2.37 秒批次复用原图，双模型调至 37 帧/秒用 1.225 秒，保持 2.37 秒用 0.654 秒。程序未启动 Abaqus，两组图像文件与对应强制重绘结果逐字节一致，实际色标相同。设为 0.50 秒时，0.555 秒后在预扫描阶段按预期失败。报错列出 GJA-1-R_U100D、PILE_CON_S_MISES、101 帧和最短时长 1.01 秒。未发布任何结果目录。见 `frozen/pack1/comparison.json`、`verified.json` 和 `short-child.json`。

在独立桌面直接操作候选包成品窗口，选择 GJA-1-R_U100D 测试副本、U3、RF3 和桩身位移大小 GIF，设置 480 × 360 像素。首次 25 帧/秒的子任务耗时 35.442 秒，进程峰值 1。通过同一窗口的数字框调到 37 帧/秒，再次提交耗时 0.573 秒，未启动 Abaqus。首次 CAE 渲染循环 19.590 秒，GIF 编码 0.245 秒。改速日志显示复制与校验 14 毫秒，调整与解码校验 288 毫秒。对照两份文件，101 帧的像素和顺序完全相同，原文件仍为 4.04 秒，新文件为 2.73 秒。数据表各 101 行，图像和数值清单通过。见 `native-dfaaff3d/comparison.json`、`verified.json`、`base-ui-log.txt` 与 `retime-ui-log.txt`。

窗口和后台均已退出，控制面连接描述文件已移除，测试副本完整 SHA-256 未改变。测试脚本核对摘要后存放在 `GPTWork/Temp/render-1228-native`，清单见 `native-tools.json`。本轮未在其他计算机上复跑。新包未发布为正式安装程序。下阶段优先细分首次渲染时的场检查、切帧和视口操作耗时，同时继续核对[阶段 7 条件](../../winui-migration.md#阶段-7整体验收与切换评审p0)。不得把相同设置复用时的耗时当成首次绘制成绩。

## 自选变量预扫描复用

2026-12-28。F017、F020、F022、F030。自选输出调整前，预扫描按整份选择匹配，新增一个加载点分量也会重读所有场。现在先查相同配置，再从同一源文件的已验证预扫描中提取可用变量，按需补读。详见[复用条件](../../03-features/POSTPROCESSING.md#自选变量的预扫描复用)和[日志示例](../../repowiki/postprocessor.md#加选一个变量要重读整个模型吗)。原完整输出和 PySide 回滚路径保留。

### 双模型分组对照

G 盘 `GPTWork/scan-1228` 的 `desktop-56bf95cf/fixture/GJA-1-R_U100D.odb` 和 `recovery-input/GJB-15_V40D.odb` 为现有测试副本。通过项目虚拟环境的控制面、分组请求和 Abaqus 2025 实测，并行上限 2。使用上轮混合输出留下的预扫描，依次提交以下请求。耗时为后台子操作计时，单位秒，命中数只统计预扫描。

| 请求记录 | 选择和实际读取 | 命中 | 预扫描 | 后台总计 |
|---|---|---:|---:|---:|
| raw | U3 和桩身位移大小逐帧极值，均已缓存 | 2/2 | 0.106 | 0.894 |
| extend | 保留前两项，补 RF3 | 0/2 | 20.115 | 20.927 |
| extendhist | 位移极值，补 CFN3 历程 | 0/2 | 14.188 | 15.020 |
| soil | 位移极值和静图，补土体 XZ 截面 S33 静图所需范围 | 0/2 | 21.180 | 28.802 |
| parts | 合并上述四种数据和两种静图 | 2/2 | 0.052 | 6.804 |
| reference | 与 parts 相同，勾选本次强制重扫 | 0/2 | 34.857 | 72.293 |

两次最后请求中，结构读取分别为 0.250 和 30.177 秒，提取与渲染为 6.500 和 7.256 秒。强制重扫重新取得逐帧数据，仍命中两份公共数值资产。为独立验证，另取仅有其他配置的 JSON 缓存，排除精确匹配项，禁止调用 worker，重新组合后与强制扫描的原始记录逐项比较。两模型共 142 帧，时间轴、U3、RF3、两个场的极值、缺场记录、自动选帧结果和 1,341 条 CFN3 样本相符。分别从两套记录直接生成 CSV，10 份文件均与正式流程输出逐字节一致。四张静图文件摘要及实际色标一致。结果只适用于这两个副本和已有预扫描可用的条件，尚未测定首次提取和 GIF 重新编码的提速比例。

### 预扫描回归与续接点

使用项目虚拟环境执行 `pytest tests/postprocessor tests/control_plane/test_compatibility_api.py tests/control_plane/test_live_parallelism.py tests/control_plane/test_postprocess_scan_changes.py tests/control_plane/test_postprocessing_api.py tests/control_plane/test_postprocess_group_queue.py tests/control_plane/test_postprocess_group_queue_http.py tests/winui -q`，597 项通过。覆盖补读、切换加载集、强制重扫、摘要损坏、缺场、取消、源文件变化、时间轴和纵筋标签冲突。复现冲突可执行 `pytest tests/postprocessor/test_prescan_reuse.py -k "mismatched or conflicting"`，应报明确错误且不保存拼接结果。纵筋标签冲突为模拟测试。

测试目录 `GPTWork/reuse-1228` 内的 `reg2.xml`、`src/r1/comparison.json`、`src/r1/verified.json` 和各请求的 `*-child.json` 记录结果。原测试副本前后完整散列一致。分组后台及回归进程均已退出。未启动求解。后续包内检查见下节。

### 预扫描复用候选包与原生实测

2026-12-28。已推送[代码 767c92d](https://github.com/Tch02w/abatool/commit/767c92d678e826db8fb13c7937c09bcf5effddb9) 到 GitHub main。干净工作树通过项目虚拟环境运行 `packaging/build_release.py --no-restore`，得到 `GPTWork/release-win-x64-661282e4cdfa/AbaqusTools`。以下相对路径均在 `GPTWork/reuse-1228`。核对清单 1,702 项的长度与 SHA-256、1,363 处本地文档链接和三份 worker 脚本。包内后台自检七项通过。见 `package-verified.json`、`probe.log`。这是开发机自包含测试包，未作为正式安装程序发布。

冻结后台提交同一批两个实际副本，3 次均命中结构缓存，均重新生成所选数据。以下为子操作耗时，单位秒。

| 选择 | 预扫描 | 提取与渲染 | 后台总计 |
|---|---:|---:|---:|
| U3、RF3 已有记录 | 0.081 | 0.823 | 1.168 |
| U3、RF3、CFN3 已有记录，新增 U2 | 24.087 | 0.688 | 25.007 |
| RF3、CFN3、桩身位移静图、混凝土 Mises 应力 GIF，所需变量已有记录 | 0.054 | 39.218 | 39.481 |

见 `frozen/pack1/comparison.json` 和 `verified.json`。六份工作簿中的所选加载点和历程表与 CSV 逐单元格核对，加载点对照默认完整输出，CFN3 对照独立验过的原始历程。混合请求与上轮 `scan-1228/frozen/end1` 的两张静图和两个 GIF 逐字节一致，实际组色标相同。此次没有复用渲染帧。

WinUI 在两个独立桌面启动及重开，各访问八个页面，首次 10 项、重开 7 项检查通过，包括队列勾选、模型筛选和仅加载点预设。使用 G 盘占位文件测试发现和勾选，见 `package-59f5f83b/verified.json`。

另从未注入驱动的成品窗口读取 GJA-1-R_U100D 测试副本。通过 UI 自动化点击发现、读取结构、选择输出和运行后处理。第一次「仅 U3 + RF3」用时 12.603 秒。第二次保留原选择，勾选 U2、CFN3，用时 10.886 秒。两次窗口均显示已发布 1 个结果目录。第二次在窗口实际读取到带时间戳的「按变量复用 RF3、U3，仅补读 H_CFN3、U2」。两轮分别核对 101 帧加载点，第二轮另核对 505 条 CFN3 历程。两份工作簿对应数据表和 CSV 一致，未生成图像。见 `native-67efddf9/verified.json`、`comparison.json`、`extend-ui-log.txt`。

后台、窗口和测试进程均已结束。三个窗口均正常关闭，连接描述文件已移除，真实副本完整 SHA-256 未改变。六份过程脚本按散列归档至 `GPTWork/Temp/reuse-1228-ui` 和 `GPTWork/Temp/reuse-1228-native`，见 `package-tools.json` 与 `native-tools.json`。本轮未进行物理断网、系统关机、独立净机和真实 GPU/MPI 求解。下一项性能验证应分别记录 CAE 出帧与 GIF 编码耗时，检查可否安全复用同一视角、分辨率和色标下的帧。默认入口切换仍按[阶段 7](../../winui-migration.md#阶段-7整体验收与切换评审p0)。

## 结构读取提速与单次重扫

2026-12-28。F016、F017、F022。上轮强制重扫的主要耗时在结构阶段。此次用 `58d8238` 的扫描器作为对照，基准源码与 Git 中的 blob 一致。修改同一套 WinUI 和 PySide 共用的 Abaqus 扫描脚本，保留结构目录版本、文件身份校验、逐帧可用场和历程预览。详见[统计规则](../../03-features/POSTPROCESSING.md#结构读取与单次重扫)。打包时同时检查 `scan_odb.py` 与 `scan_odb_core.py`。

### 扫描对照

项目 `GPTWork/scan-1228`，控制面使用项目虚拟环境，扫描用 Abaqus 2025。输入为 `GPTWork/p23-1223/real-input` 两份既有测试副本，运行前后用历史验收输入清单核对完整 SHA-256。全部临时目录与结果位于 G 盘，未提交新求解。以下均为扫描耗时，不含后处理预扫描、绘图或导出。

| 只读单模型，进程内计时 | 旧版（秒） | 新版（秒） |
|---|---:|---:|
| GJA-1-R_U100D | 23.86 | 9.17 |
| GJB-15_V40D | 81.95 | 25.09 |

`before-*.json` 与 `post1-*.json` 中各模型报告全字段相等。GJB 的旧版失时主要在帧目录 36.83 秒、区域目录 14.64 秒、集合摘要 14.32 秒和历程及场名 12.19 秒。旧版多次读取同一帧的场输出仓库，新版只读一次。GJB 的逐帧目录耗时降至 11.58 秒，节点包围盒仍占 9.21 秒。该步骤保留逐节点坐标检查。

| 两个模型并行，应用扫描入口 | 第一轮（秒） | 第二轮（秒） | 平均（秒） |
|---|---:|---:|---:|
| 旧版强制重扫 | 86.61 | 84.31 | 85.46 |
| 新版强制重扫 | 27.49 | 28.41 | 27.95 |

`runner.scan_folder` 使用两个并行进程，第一轮先新后旧，第二轮先旧后新，四次均绕过结构缓存。耗时包含启动、文件身份核对和报告发布。两次均值下降 67.3%。这是这两份模型的实测，不代表其他模型、磁盘或端到端提取的加速比。新版读取旧缓存和新缓存均命中两项，分别为 0.244、0.252 秒。六份报告的 `odbs` 列表完全一致，逐项核对默认参数通过。见 `pairs/verified.json`。计时版与最终脚本的区别为清理兼容导入、去重集合写法和静态检查注释。最终脚本另经下述原生窗口复核。

### 单次重扫的原生验收

原来强制兼容性检查结束后仍可能保留勾选，恢复操作时也会把原参数写回下一次请求。现仅在后台确认匹配的检查或结构读取后消费该选项。同步本页设置到等待组时，需成功更新并且本次同步选用了强制重扫。原队列按已确认参数执行。

隔离原生检查使用源文件副本注入测试驱动，连接项目控制面和真实 Abaqus。测试驱动不进入产品。`desktop-56bf95cf/verified.json` 和 `native.json` 显示 GJA-1-R_U100D 强制检查返回 valid，随后三次扫描的 forceRescan 为 false、true、false，缓存命中为 0、0、1，操作结束后保留选中模型。每次与完整基准逐字段比较，排除独立夹具路径，文件散列不变。

首次兼容性接回试验 `desktop-d7b0cdec` 在其他回归并行期间等待窗口约 88 秒，后台 90 秒的测试同步断言先超时，兼容性回执记录 AssertionError。未确定当次启动较慢的原因。确认进程退出后，改为分别计时启动和接回。两轮均先在独立后台提交强制请求，让测试驱动在原窗口接回前暂缓进入实际 Abaqus 读取。新启动的 WinUI 自动接回该请求后继续。GJB-15_V40D 的兼容性检查和结构读取分别见 `desktop-961c3578`、`desktop-1b03a943` 的 `verified.json` 与 `native.json`。从窗口进入测试到接回分别约 1.33 秒、1.01 秒。原强制读取命中 0，接回后再普通读取命中 1，无额外提交。三个通过的窗口均以 0 退出，测试副本 SHA-256 与输入清单一致。

### 扫描回归和续接点

项目虚拟环境执行 `pytest tests/postprocessor tests/control_plane/test_compatibility_api.py tests/control_plane/test_live_parallelism.py tests/control_plane/test_postprocess_scan_changes.py tests/control_plane/test_postprocessing_api.py tests/control_plane/test_postprocess_group_queue.py tests/control_plane/test_postprocess_group_queue_http.py tests/winui -q`，568 项通过。运行时 TEMP、TMP、TMPDIR 和 pytest 临时目录均指向 `GPTWork/scan-1228` 内部，详见 `reg.xml`。变更 Python 文件通过 Ruff，WinUI x64 Debug 与后处理 C# Release 均零警告零错误，后处理 C# 运行检查通过。见 `build.log`、`cs.log`、`cs-run.log`。等待组的同步选项路径有代码检查，尚未独立手动验收。

上述进程已结束，十个过程脚本和扫描脚本快照已核对散列并归档至 `GPTWork/Temp/scan-1228`，对应 `process-tools.json`。复现时先使用新的隔离目录，不覆盖既有输入和报告。

### 结构提速候选包

GitHub `main` 已核对到[代码提交 f4d2ebf](https://github.com/Tch02w/abatool/commit/f4d2ebf188d988f9ca15a6216b480b2103cbfb41)。干净工作树运行 `.venv\Scripts\python.exe -B -X utf8 packaging/build_release.py --no-restore`。本轮自包含候选包为 `GPTWork/release-win-x64-9ddbf46372a2/AbaqusTools`。验收记录在 `GPTWork/scan-1228`。清单 1,702 项的字节数和 SHA-256、1,348 个本地文档链接目标、扫描入口与实现脚本和自选数值脚本均复核通过。包内后台 `--check-bundle` 通过七项检查，见 `package-verified.json`、`probe.log`。

包内后台使用上述两个隔离原生测试目录中的实际副本，调用 Abaqus 2025 运行双进程混合输出。强制重扫，三个阶段缓存命中均为 0。后台总计 94.026 秒，结构读取 28.607 秒、预扫描 31.694 秒、提取与渲染 33.722 秒。输出为 U3、桩身位移大小逐帧极值和静图、桩身混凝土 Mises 应力动画。相对上轮 `select-1228/frozen/pack1` 的同一选项，8 个 CSV 逐字节相同，2 张 PNG 和 2 个 GIF 的文件摘要一致，实际组色标一致。两份工作簿的六张数据表全部单元格相同，两张 Summary 各有一个指向本轮副本的路径不同。报告见 `frozen/end1/final-output.json`、`verified.json`。上轮命中过数值缓存，避免把不同缓存条件的总用时直接换算为提速比例。

正式候选包在两个隔离桌面先后启动，均访问八个页面，首轮 10 项、重开 7 项检查通过。第二次核实队列勾选、模型选择及输出设置仍在。使用 G 盘占位文件验证发现和筛选，真实 ODB 的核对另见上一段。两次均确认窗口返回 0，后台进程及连接描述文件已退出和移除，见 `package-84fde7b2/verified.json`。三个专用脚本归档至 `GPTWork/Temp/scan-1228-ui`，见 `package-tools.json`。

本轮包内任务均已退出，无需等待或重新提交。独立未安装开发环境的 Windows、物理多屏和断网、系统关机、真实 GPU/MPI 及发布切换评审仍按[迁移清单](../../winui-migration.md#阶段-7整体验收与切换评审p0)推进。另需在同一负载条件下复核首次窗口启动耗时，避免把一次测试等待视作稳定性能。

## 按变量自选输出（F030）

2026-12-28。优先交付[按变量选择](../../03-features/POSTPROCESSING.md#按变量输出f030)。WinUI 单个弹窗保存根目录偏好并随分组请求发送。旧工作区省略该字段，沿用完整输出。入口见[使用手册](../../repowiki/postprocessor.md#按变量选择数据静图和动画)。未改动 GJA 工程原件、求解任务、集成仓库或暂存盘策略。

### 自选输出的本机证据

隔离目录 `GPTWork/select-1228`。控制面用项目 .venv，worker 用本机 Abaqus 2025。临时目录、配置和产物均在 G 盘。复用 `GPTWork/p23-1223/real-input` 的两份已校验测试副本。基准 `GPTWork/p23-1223/src/probe2/cold.json`。每组内并行上限 2，480 × 360，静图选帧 0、1、2，动画使用 101 和 41 帧。GJA-1-R 有纵筋，GJB-15 无纵筋。回执保存在下列子目录的 JSON 和 `checked.json`。

| 目录和用例 | 墙钟时间 | 核对内容 |
|---|---:|---|
| src/trial4，load | 2.24 秒 | 复用缓存。两份 U3、RF3 共 142 行，按列和帧对照一致 |
| src/trial4，history | 1.26 秒 | 复用缓存。CFN3 分别 505 和 836 条，CSV 和工作簿一致 |
| src/trial4，gif | 31.78 秒 | 两份位移 GIF 与基准逐字节相同，无逐帧 PNG 交付 |
| src/trial5，still | 5.06 秒 | 复用预扫，两份位移静图逐字节相同，无动画和数值工作簿 |
| src/trial5，mixed | 27.77 秒 | 复用预扫和数值，U3 与基准一致，生成逐帧位移极值，两张位移静图、两份混凝土应力 GIF 逐字节相同 |
| src/trial5，axial | 153.66 秒 | 重新计算依赖，轴力 600 行、内力与弯矩 600 行、荷载分担 142 行，按列逐行与完整提取一致 |
| src/trial6，rebar | 92.25 秒 | GJA-1-R 单模型，纵筋分层内力共 504 行，静图 S11 与原结果逐字节一致 |
| src/trial6，legacy | 291.16 秒 | 缺省请求复用公共数据，20 张静图、1,480 张帧图、20 个 GIF 的路径和摘要均与完整输出基准一致，实际应用色标一致 |

用时从提交分组到轮询终态，不含测试前后的全文件散列核对。不同缓存和并行磁盘负载会影响时间，不据此计算通用加速倍数。数值核对容差为相对 1e-11 和绝对 1e-12。旧版汇总无法按 CFN3 原始通道直接对比，另用 Abaqus Python 只读打开测试副本，按步、区域、通道核对所有时间值对，1,341 条全部相同，见 `src/trial4/independent-history.json`。完整输出对照见 `src/trial6/legacy-check.json`。

首次纯数值试跑发现字典键集合操作不兼容，修复后通过。纯静图原先要求空工作簿，现按实有文件记录清单。trial4 的静图与完整渲染取景不同，另有一段 GIF 的一帧差一个像素。改为按首个有效帧定镜头，trial5 重新检查全部对应图像一致。trial4 的轴力请求同时向无纵筋模型索要纵筋表，曾运行 195 秒才报空表。现已在 HTTP 提交阶段拒绝该组合，并提示具体模型。两份模型共同请求适用工程表后通过。

原生检查使用测试副本注入交互，未将测试驱动带入产品。见 `desktop-16f00ae3/native.json` 和 `verified.json`。1242 × 657 有效区域，62 个勾选框，11 项断言覆盖默认值、标签未裁切、无横向滚动、拒绝空选择、仅加载点、取消、重新打开、混合选择及开关状态。控制面隔离，未借此声称物理多屏或完整手工验收。

### 自选输出回归与准确续接点

在 `GPTWork/select-1228` 中，项目 .venv 执行 pytest 时将 TEMP、TMP、TMPDIR 和 --basetemp 指向 G 盘隔离目录。reg1 覆盖提交、后处理、公共、控制面和前端静态检查，1,568 通过，3 失败。缺场测试单独载入 render 时缺少全局 selection，改为直接读 config。随包文档测试的 Git 子进程遇到 missing config value GIT_CONFIG_VALUE_0。reg2 单独复测缺场、API、自选输出、WinUI 宿主、结果及原生 Qt 启停，70 通过。reg3 在独立进程重新运行 common、postprocessor 和后处理 API，535 通过。doc1 的随包文档、导航和界面检查 112 通过。按 JUnit 用例名取最新结果，与 `collection.log` 的 1,605 项全部匹配，见 `verified-tests.json`。构建和 C# 检查见 `build-final.log`、`cstest.log` 和 `cstest-run.log`，产品 x64 Debug 和后处理检查 Release 均零警告零错误。

清理静态检查问题后，`reg4.xml` 中的 692 项复测通过。与之前的用例有重叠，总数仍为 1,605。项目虚拟环境执行 `ruff check --no-cache modules/control_plane tests/control_plane tests/winui` 通过。

### 自选输出候选包验收

2026-12-28。GitHub `main` 已核对到[源码提交 9e132f9](https://github.com/Tch02w/abatool/commit/9e132f9894e256c8c4d2a68a73627f25a8d4516b)。从干净工作树在项目根目录运行 `.venv\Scripts\python.exe -B -X utf8 packaging/build_release.py --no-restore`。验收包位于 `GPTWork/release-win-x64-09f2061e6a45/AbaqusTools`，启动程序为 `AbaqusTools.WinUI.exe`。下文的回执相对于 `GPTWork/select-1228`。

- `package-verified.json` 核对清单中 1,702 个文件的大小和 SHA-256，以及 1,335 个本地文档链接的目标路径。`control-plane\AbaqusTools.ControlPlane.exe --check-bundle` 识别 21 个 worker 脚本，默认值、脚本资源、GIF、绘图、Excel、SSH 加密依赖和无 Qt 依赖共七项检查通过，见 `probe-pack1.log`。
- 第一次自动化定位误选同进程的辅助窗口，按窗口类和标题重新定位后确认退出。正式复测见 `package-4916870e/verified.json`。两个隔离桌面分别启动和重开程序，各访问八个页面，首轮 10 项、重开 7 项检查通过。重开后保留队列勾选、模型选择和「仅 U3 + RF3」，筛选后核对可见数与勾选数。两个前台均返回 0，后台进程退出，连接描述文件移除。这一步用隔离占位文件测试选择，不读取其结构。
- 另用包内后台调用 Abaqus 2025，重复上述两份真实副本的加载点、历程和混合输出。每次强制重读结构与预扫描，两份已校验的数值资产均可复用。下表按后台记录的毫秒值取两位小数，不含启动、提交与轮询等待。见 `frozen/pack1` 中的 `*-child.json`、`verified.json` 和 `comparison.json`。

| 选择 | 结构读取（秒） | 预扫描（秒） | 提取与渲染（秒） | 合计（秒） |
|---|---:|---:|---:|---:|
| U3、RF3 | 85.24 | 18.22 | 0.58 | 104.04 |
| CFN3 | 89.21 | 12.49 | 0.37 | 102.06 |
| U3、位移极值与静图、混凝土应力 GIF | 85.69 | 31.58 | 37.71 | 154.99 |

三次运行逐模型核对数值资产路径和内容完整性，均与源码版相符。前两次未生成图像。混合输出每个模型仅有 `contours/PILE_U_MAG_LAST.png` 和 `animations/PILE_CON_S_MISES.gif`，渲染清单、文件摘要、实际色标与源码版一致。优先优化方向是减少未变化模型重复读取结构的成本，保留源变更校验和手动强制重扫。

本轮验收进程已结束。十个一次性脚本及辅助文件核对散列后归档到 `GPTWork/Temp/select-1228`，见 `process-tools.json`。复测时使用新目录并重新核实副本散列，避免覆盖回执。尚需在无 Python 和 .NET SDK 的独立 Windows 环境验证，并按[整体验收](../../winui-migration.md#阶段-7整体验收与切换评审p0)补物理多屏、断网和系统关机等场景。保留原回滚入口。

## 第三阶段性能与并发

2026-12-23，在第二阶段真实环境检查后继续。均在项目 G 盘 `GPTWork` 使用软件测试数据，未运行新求解。基线为 `1f75df9` 加已有未提交修改。

1. F004/F005。工作台对队列定时读取携带修订号，空闲时只确认版本，行和成员顺序按需返回，丢失基线后恢复全量。见 `p2-queue-1223/desktop-7bd020e3` 的 `verified.json`、`native.json`、`http.json`。原生 60 候选、60 正式，原始 GET 响应体 124,159 B，4 次空闲各 84 B，单行变化 1,568 B；增一删一 3,194 B，只传新行和次序。主动漏一版后自动恢复。24 项检查通过，选区和第 35 项勾选保留，纵向偏移 1,154 与 1,205 不变，扫描按钮未变化，单行更新未通知其他行。
2. F021。常用索引查询在 SQLite 完成，统计复用，动态公共数据只进入内存。对照 `p2-results-1223/paired-final.json` 记录 1,000、10,000、30,000 条含中文的 v1 合成索引，原版与新版交替运行，各请求预热一次后取三次中位数，响应逐字段一致。30,000 条每页 50 条，默认首、中、末页分别从 544.53、997.12、673.30 ms 降至 229.67、286.19、267.41 ms。子目录“模型1”加“位移1”按大小倒序从 1,212.97 降至 78.29 ms。每页构造记录从 30,000 条降至 50 条。仅计服务函数，未计传输、渲染或首次建库。
3. F016/F017/F020/F022。按操作和尝试编号修改运行上限，单独的修订号防止覆盖。结构、预扫、数值与渲染共用按需派发器，按输入顺序交付。界面在执行区独立显示实际并发、等待原因和生效范围。HTTP 测试覆盖 1→3→1，扩容无需第一项结束，缩容不终止已开始任务，错误、停止和陈旧请求分开处理。

### 第三阶段原生交互与打包

- 队列第二次原生复验见 `p2-queue-1223/desktop-9b30d8c4`，24 项通过。C# 57 项、专项 35 项，恢复旧版无修订号的调用方式后，客户端兼容 9 项通过。F021 的 `p2-results-1223/final04.xml` 共 136 项，包括共享文件 Unicode 同值稳定排序和各排序正逆翻页。
- 右侧「执行」使用独立的运行中输入，调整请求只针对正在显示的操作和尝试。1242×657 DIP 原生窗口首次检查发现日志展开会挤掉中间列表。页面可用高度小于 680 DIP 时初次收起日志，保留手动展开，限制日志高度，并将左列最小宽度从 560 调到 520 DIP。最小尺寸复验 10 项见 `p3-parallel-ui-1223/desktop-8fc8a345/verified.json`。原生按钮经 HTTP 调到 3 再调回 1，五次派发时并发为 1、2、3、1、1。另见 `desktop-bcefad0c/verified.json`，恢复双组后仅改第一组 2→3，第二组维持 2。只发一次调整。该交互验证使用受控工作进程。验收脚本摘要在 `p3-parallel-ui-1223/script-hashes.json`。
- 复现范围与输出建议见[提取提速和输出选择方案](../../03-features/POSTPROCESSING.md#按变量输出f030)。尚未改变默认输出、分组色标或暂存盘策略。
- 最终内部测试包 `release-win-x64-17bcf93916fe/AbaqusTools`，清单 SHA-256 为 `2a7b62c0850155e49dc90f04220bdb699ebd9b5d94be9043f62099cc801df0fb`。构建工作树带有未提交改动，未发布。核对 333 份构建来源、1,701 个清单项、115 个冻结模块、20 个 worker 和前端符号。包内七项及宿主启停、资源、队列 API 通过，见 `p2-package-1223/verified.json`。另在封装后台用正式 HTTP 对照合成索引 6 组查询，返回与源码逐字段一致，见 `p2-package-1223/frozen-results/verified.json`。包内文档为构建时版本，后续验收证据以仓库为准。

### 第三阶段实测

用项目 `GPTWork/p23-1223/real-input` 的两份软件基准副本和 Abaqus 2025 运行源码后台。两份输入共 2,467,004,496 字节。组名 P2check，480×360、25 帧/秒，每个变量 101 或 41 帧。与 P0 对照均按同源同设置核实。记录相对 `GPTWork/p23-1223`。

- 冷缓存。父队列端到端 763.13 秒，子操作 738.76 秒。结构读取 118.42 秒、预扫 108.94 秒、提取与渲染 510.65 秒。每阶段均完成 2/2，命中 0。在结构读取中上调 1→2，两个 Abaqus 启动进程确实重叠。进程树采样累计读取 123,370,098,998 字节，工作集峰值 3,384,754,176 字节。首次冷读后台先于分阶段内存与读取细项加入，只使用它已记录的总量与阶段时间，缺失项不补零。见 `src/probe2/cold.json`、`cold-history.json`、`adjust.json`、`cold-child.json`。
- 数值与图像。对照原始双模型软件基线，32 个 CSV 按字节一致，工作簿 19 张表逐单元核对，17 张完全相同，2 张 Summary 各只有 ODB 的测试副本路径不同。两份图例记录仅统一对照组名后核对静态、动画范围。与 P0 对应文件逐个比对 SHA-256，20 张静图、1,480 张动画帧及 20 个 GIF 全同。见 `src/probe2/cold-compare.json`、同目录各模型的 `*-all-sheets.json`、`p2-cold-media.json`。

- 候选包独立复核。冻结后台从 `GPTWork/p01-1222/src/in` 强制读取同一对软件副本，0.4 秒时看到一个启动进程，发出 1→2 请求，0.8 秒看到两个进程。106.15 秒两份完成。重开后台重新提交同一选择，0.41 秒全部命中，无 Abaqus 进程启动。两次结构详情完全相同，源 SHA-256 前后一致，后台按协议退出。见 `p2bundle/forced.json`、`warm.json` 和 `verified.json`。

- 暖缓存。关闭、重开源码后台后端到端 318.61 秒。结构 0.435 秒，预扫 0.033 秒，数值命中两份，未执行数值 worker，提取与渲染阶段仍需 315.20 秒。工作集采样峰值 1,772,040,192 字节，逻辑读取 61,356,029,096 字节。两份公共数据引用与冷读完全相同，重验 32 份 CSV、6 张关键表和全部图像及图例一致。两份输入散列未变。见 `src/probe2/warm.json`、`warm-child.json`、`warm-compare.json`、`verified.json`、`p2-warm-media.json`。
- 对照限制。相对于本轮冷读，暖读用时减少 58.2%。之前 P0 同样本的冷读 691.76 秒、暖读 299.06 秒，均从起始即固定 2 路。本轮首次读取从 1 动态调到 2，并有并行回归和机械盘负载。单次实测没有证明新版本完整提取更快，不能把冷热差当作版本提速。优先减少重复渲染，再在独占磁盘条件下交替复测。

### 第三阶段回归与复现

工作目录 `GPTWork/p23-1223`。项目 `.venv` 运行 pytest，TEMP、TMP、TMPDIR、测试配置和 `--basetemp` 均用 G 盘独立目录。`phaseA.xml` 覆盖 submitter、postprocessor、common（单独运行原生 Qt），`phaseB.xml` 覆盖 control_plane，`phaseC.xml` 覆盖 winui、winui_host 和 winui_results。原生 Qt 启停见 `p2-qt.xml`。按当前收集的节点 ID 和各轮 JUnit 同名用例的最新结果去重，见 `p2-items.json` 和 `p2-verified.json`。1,586 项均有通过记录，包含下列修复后的单独重测。

- 沙箱下的 `test_release_readme.py` 在生成版本清单时，Git 子进程报告 `missing config value GIT_CONFIG_VALUE_0`。同一项目和隔离路径使用宿主环境复测通过。初版采样测试使用不可哈希的对象，改用当前进程真实采样；读写繁忙时重试统计样例等待五秒仍在第三份，延长该用例等待终态的保护时间，派发顺序和计数断言保留。
- 前台首轮检查发现新增并行输入后字段数 10→11，宿主检查数 45→57，以及无修订号快照向旧调用方传入多余关键字。修正数量断言与兼容调用，锁竞争测试保留八秒时限。复测 `focused.xml` 共 100 项通过。最后 `p2-final.xml` 重新覆盖全部三组前台测试、并行、结构增量、分组、队列差量和索引分页，共 172 项通过。
- 原生 x64 Debug 构建与 C# 后处理 Release 检查通过，均零警告和错误，见 `build-final.log` 和 `post-final.log`。Python 变动文件的 Ruff F/E9 及 Git 差异空白检查通过。I 规则另报已有的 `modules/submitter/main.py` 和 `tests/postprocessor/test_legacy_payload_parity.py` 三处导入排序，未调整此前工作树里的这两个文件。

### 第三阶段准确续接点

源码与候选包的验收进程已正常结束，未留待恢复的求解。专用脚本 `real.py`、`p2run.py`、`bundle_check.py` 已核对散列后移入 `GPTWork/Temp/p23-1223`，为重现测试保留。避免在已有目录重跑。测试中的 `p23-1223/src/probe2` 和 `p23-1223/p2bundle` 分别保留源码双轮与包内双轮记录。独立净机安装尚未验证。后续按[输出变量](../../03-features/POSTPROCESSING.md#按变量输出f030)，在相同输入、相同并发和相同磁盘负载下交替比较仅数值、数据加关键帧及完整输出，检查所有选中项与跨组色标。

## 第二阶段真实环境验收

2026-12-23，所有样例和记录位于 G 盘项目的 `GPTWork`。P1 测试候选包 `release-win-x64-b6fa03a95e7c/AbaqusTools` 以基线 `1f75df9` 加在途修改生成，清单 SHA-256 为 `d03ffcbaf62a6db607f40893cb97eca6c6780dad2f0bf4ffc29ecab5922ac9ed`。逐项核对 1,701 个文件、17 项资源、112 个冻结模块、20 个 worker 与默认配置。7 项包内检查及 C# 启停通过，见 `p1-package-1222/verified.json`。此包为发现下述启动问题前的版本，不能作为最终发行包。

1. F010。用户在此包的隔离窗口中登录原计算节点。读取两次更新的实时状态，SSH 指纹与验收记录相同，逻辑处理器 64 个，计算目录与 Abaqus 命令有效。窗口正常关闭，后台描述文件已移除。证据为 `p23-1223/node-ui/checked.json`。没有在实际服务器提交作业、制造断线或写入测试文件。
2. F010。通过 `tests/control_plane/test_remote_ssh_loopback.py` 的本机真实 SSH 和 SFTP 连接，执行正式 PowerShell，使用只产生夹具输出的命令代替求解器。分别核对正常完成与启动回执落盘后失联。后者未冒填进程身份，关机守卫阻止提前退出，重连只取回原身份，启动回执逐字节不变，只有一次上传和一次启动，结束后允许关闭。2 项通过，见 `p1-ssh-1222/verified.xml`。未安装系统服务。
3. F016。冻结后台使用本机 Abaqus 2025 和上轮已核实的双模型软件测试副本。强制重扫，第一份结构完成、第二份运行中时请求取消，31.61 秒得到已取消终态，第一份保留。重开后台正常读取时 0.4 秒内两份均命中有效缓存，第二份命中的是之前验收保留的缓存。见 `p23-1223/acceptance/cold-scan.json` 与 `warm-scan.json`。单命中和单补读另见上轮源码验收。
4. F022。原生冷启动时，旧终态父记录查询成功、子操作返回 404，队列详情和按钮正常，日志框却持续空白。复现见 `p1-group-ui-1222/desktop-legacy-2f8421f4`。原先恢复父队列后立即请求子日志，恰逢检查另一活动扫描时，返回结果会被忙碌状态丢弃。现将终态日志请求延迟到确认没有其他扫描接管日志框之后，保留活动、暂停和中断队列的原有守卫。

5. F022。冻结后台以两份有缓存的模型生成一组结果，用时 332.96 秒。重启后父队列仍为 100%，返回 28 行摘要，旧子任务按预期返回 404。两份源散列未变。与 P0 的同输入基准比对，1,500 张 PNG（含动画帧）和 20 个 GIF 全部 SHA-256 相同。仅归一化验收组名后，两类图例的范围一致。见 `p23-1223/acceptance/checked.json` 和 `p23-1223/p1-media.json`。
6. F022。修复后原生窗口检查共 109 项通过。`p1-group-ui-1222` 下的 `desktop-legacy-4fc62e37`、`desktop-completed-29ca693d`、`desktop-pause-78b29427`、`desktop-interrupted-98cdd303` 复现旧记录、完成、暂停、中断四个场景。`desktop-real-e59e7eb7` 使用上述真实队列数据库的副本，重启及刷新均可查看两份输出及摘要，原数据库散列不变，未创建新子任务。

### 计算资源表头和刷新（F007/F008）

本机和服务器的读数更新会重新构建列表行，导致选中项瞬间变空，并在重新测量列宽后产生跳动。改为按资源身份匹配并通知单个变化字段，固定六列的布局和表头，共用横向滚动区域。说明见[资源列表](../../03-features/REMOTE_JOBS.md#在资源页找到服务器)。

原生窗口对照使用变化的隔离采样，见 `GPTWork/p1-resources-1222/comparison.json`，前后为 `desktop-a087bd2f/native.json` 和 `desktop-dbcffa4c/native.json`。9 次刷新两行，行实例替换 18→0，选择变更 18→0，瞬时空选 9→0。横向偏移 359、纵向 260 保持不变。581 DIP 窄视口、完整视口、横向滚动、筛选与侧栏共 47 项检查通过。真实服务器只读验证在调整布局之前完成。

## 第二阶段长任务与恢复

2026-12-22，在下述本机 P0 验收完成后继续开发。仍沿用 API v1，未改写用户队列或工程目录。三项实现对应[审查路线](../../02-architecture/SYSTEM_ARCHITECTURE.md#代码审查与开发路线)。工作树含既有未提交修改。

### F016 和 F022 逐模型结构读取

同名不同目录模型分别按路径记录。原先只有整批完成才出现结果，列表轮询将等待项也标为正在分析。现在后台在每个模型核对完成后立刻报告，前台按序号更新本行、各组的同一模型及详情卡。失败或取消后保留已完成项，重试只提交已选且未完成的路径。重新打开工作区可按原选区读结构，命中有效缓存。主动勾选强制重扫会跳过复用。

接口用例从最初 5 项失败扩展到 7 项通过，另修正完成回调执行期间其他进程已经失败却补发任务、复核错误遮盖首个故障的问题。检查见 `tests/control_plane/test_postprocess_scan_changes.py` 和 `tests/winui_postprocess/OdbScanProgressChecks.cs`。原侧栏模板测试把详情卡也当作树节点，现分别检查树模板的 Content 绑定和详情卡的直接绑定。第一次联合编译撞上并行修改，重新单独构建和主机回归通过。

- 本机实测见 G 盘 `GPTWork/p01-1222/src/p1` 内的 `partial.json` 与 `resumed.json`。使用 P0 的两份 ODB 测试副本，切换到空缓存根目录，单进程读取。35.35 秒时 GJA-1-R_U100D 返回结构，GJB-15_V40D 正在读取。此时通过本机 HTTP 请求取消，36.51 秒收到首项成功、次项已取消。正常退出并重新启动后台，两项按原路径重发，0.34 秒首项显示命中缓存，430.27 秒次项读完。终态两项成功且仅命中一份缓存。复核两份源文件的完整 SHA-256 均未改动，见 `p01-1222/p1-inputs.json`。测试时同时有磁盘读写，时间仅记录本次过程。实测还发现汇总阶段文案会把上一份缓存写成仍在读取，已改为单独标注最近返回的路径。界面根据运行中的路径显示文件名或并行数。
- 原生运行使用真实页面和本机 HTTP，替代 worker 控制故障次序。最初驱动按目录排序推断读取顺序，实际请求按勾选顺序发出。更正驱动并核对最终 139 个源文件后，42 项通过。三个不同目录的同名模型都属于两个组，列表分别显示正在分析、待配置和等待分析。切换左树到另一组的模型，6 个节点、详情卡、筛选词和原有 3 个勾选均保留。依次提交目录 1、0、2 的模型，第二项失败，点击「继续读取未完成项（1）」后仅提交目录 0 的路径。进程退出码 0。见 `GPTWork/p1-scan-ui-1222/desktop-1f7339d7` 的 `native.json`、`verified.json` 和 `source-checks.json`。
- 9 个扫描相关模块的 91 项通过，见 `GPTWork/p1-scan-1222/p1-1-final.xml`。并行联测曾出现十文件复核用例超过原 5 秒等待，将该测试等待提高至 30 秒，业务超时没有变化。另一次分组并发测试 5 秒内未到入口，单独复跑通过，见同目录的 `group-isolated.xml`。

### F010 远端命令回执

按提交意图是否已保存区分准备失败与可能已启动。工作目录异常不再卡住启动状态，启动丢回执按原身份等待核对，迟到进度不覆盖终态，异常完成通知不丢失原结论。初次 28 个用例复现 23 处失败，修复后增加终态回调异常，共 29 项通过。测试使用本机 HTTP、持久化与模拟服务器，未进行新的 SSH 登录或远端求解。[故障处理](../../03-features/REMOTE_JOBS.md#后台如何核对服务器回执)

远端与退出保护 14 个模块初步回归 152 项通过（`GPTWork/p1-remote-1222/broad.xml`）。复核发现只检查上传配置名非空时，错配回执仍会进入模拟启动。新增用例复现 1 次启动，见 `GPTWork/p01-1222/remote-profile-red2.xml`。改为与传输前已核实的当前配置名一致，连同新断言共 30 个异常回执用例通过。最终 115 项专项回归包含这 30 项、结构状态与进度文案、远端作业与恢复、前台契约，见 `p1-final-target.xml`。

### F022 分组父队列与子日志

原问题可通过重建后台再查询旧子操作复现。父队列持久保存摘要，子操作查不到、超时或迟到都不会使父轮询失败。父状态无法确认时仍阻止重复操作，旧轮询也不能越过后来的命令恢复按钮。覆盖成功、暂停、中断重启与子记录缺失。记录见 G 盘 `GPTWork/p1-3-1222/p1-final.xml`（89 项，含文档与控制面）、`cs.log`（5 类日志读取检查）与 `contract-2.xml`（58 项，有重叠）。[恢复说明](../../repowiki/postprocessor.md#后台重启后如何查看分组进度)

### 联合验证与续接

联合验证记录在 G 盘 `GPTWork/p01-1222`。对本项目目录校验解析路径，TEMP、TMP、TMPDIR、应用数据与测试缓存指向 G 盘隔离子目录。检查过程未修改生产模型、提交新求解或接管用户进程。

- `dotnet build winui/AbaqusTools.WinUI/AbaqusTools.WinUI.csproj --no-restore -c Debug -p:Platform=x64` 指定独立输出目录，0 警告、0 错误，见 `build-last.log`。后处理 C# 检查通过，含 10 项结构进度与 5 类选择、日志及迟到响应场景，见 `post-final.log`。
- 原生控件项目首次按项目文件名寻找 DLL 未找到入口，检查项目的 AssemblyName 后执行 `WorkbenchExplorer.ControlChecks.exe` 并传入独立回执路径。158 项检查通过，含浅深色、布局、队列和详情卡绑定，详见 `p1-explorer2.json`。保留的 PySide 原生启动另测 1 项通过，见 `p1-qt.xml`。
- 新增功能定位表开头的编号被检查器判为重复功能编号，已改为按操作标明现有编号。导航与发行文档 54 项复测通过，见 `p1-doc-pass2.xml`。分组父状态迟到保护另见 `GPTWork/p1-3-1222/epoch.xml`（57 项通过）。
- 本轮真实测试驱动已归档至 `GPTWork/Temp/p01-1222`，保留 `run.py`、`compare.py`、`recovery.py`、`repair.py`、`scan.py` 供复核。验收证据与输入仍保留在原测试目录。测试人员复现时应另建隔离目录，避免覆盖本轮结果。

- 通过项目虚拟环境执行 `python -B -X utf8 -m pytest tests --ignore=tests/submitter/test_native_window_startup.py --durations=16 -q --tb=short`，使用独立的缓存、basetemp 与 JUnit 路径。首次全量 819.92 秒，1,540 项及 13 个子测试通过。唯一失败是测试进程启动时载入的旧侧栏模板断言，见 `suite1.xml`。修复后执行上述 115 项补测，包含更新后的侧栏测试和新增服务器配置错配用例。最终以当前源码重新收集 1,543 项（包括单独运行的原生启动），按完整测试标识和 XML 类名、用例名匹配 `suite1.xml`、`p1-qt.xml`、`p1-final-target.xml`、`p1-doc-final.xml`。逐项取最新结果，全部通过，未重复累计补测及子测试。见 `p1-items.json` 和 `p1-verified.json`。修改范围的 Ruff 导入、未定义名和语法检查及 Git 差异空白检查通过。

**准确续接点**　该轮后台、原生测试进程和各回归命令均已结束。已完成本机第一阶段真实验收与第二阶段代码、测试和文档。本次未重打含 P1 的冻结包，未连接真实远端、未在无开发环境的独立 Windows 机器安装，也未人工逐像素核查。未提交或推送。后续发布验证应重新生成含 P1 的候选包，独立核对安装与真实 SSH。开发路线下一项是第三阶段的本机队列、结果分页与并发测量。

## 第一阶段真实环境验收

2026-12-22，使用 `1f75df9` 加第一阶段工作树，测试材料均位于本项目 G 盘 `GPTWork`。仅用已许可的工程验收副本，未提交求解，不接触用户的在运行任务。本节记录本机验收，独立无开发环境机器上的安装测试另列。

- P0-4 原生队列。用 `p0-native-1222` 核对 137 份 WinUI 源文件，隔离构建在入口附加屏幕外测试驱动。实际原生控件连接本机控制面，候选勾选及两个列表的选区经过两轮轮询保留。另一个进程把 Core 改为 7，原编辑框保存收到冲突。正式作业更名后重启读回一致。破坏隔离队列结构后，反选报错，原文件摘要不变。两次独立窗口进程退出码均为 0。10 项检查见 `p0-native-1222/desktop-2fabca1d` 的 `first.json`、`reopen.json`、`verified.json`，构建记录见 `p0-native-1222/build.log`。
- 测试目录包 `release-win-x64-c305fcfdf518/AbaqusTools`。构建清单 SHA-256 为 `371df4bc94adbfa589d05572a0eeaa710dc6b0a03b3be06677c6386b6bcc90b2`。核对 1,701 份负载、17 项 WinUI 资源、111 个冻结项目模块、20 个 worker 和默认配置，7 项随包检查及原生 C# 客户端的启动、资源、队列、空闲退出通过。详见 `p0-package-1222/verified.json`。此包含未提交的改动，只作 P0 验收。
- 用原样成品实际启动两轮，清除开发环境路径，分别核对前台和冻结后台的进程路径。八页导航均通过，队列勾选经过 3.2 秒及冷启动仍保留，队列文件摘要一致。后处理在两个占位路径上全选，筛选 AlphaCase 后清除可见项选择，清空筛选并重启重扫，均只保留 BetaCase。退出后进程及描述文件均已清理。见 `p0-native-1222/package-eb976724/verified.json`。这里用原生控件自动化核对选择状态，未做人工像素审阅。真实提取另走 HTTP 请求。
- P0-1 至 P0-3 以 `legacy-workspace-20261202/native-9895d2f2` 的已确认双模型请求和输出为基准。对两套副本先核对 SHA-256，使用 Abaqus 2025、选帧 0/1/2、位移图例 0 至 110、白底 480 × 360、25 帧/秒。源码版并行上限 2，冻结版上限 1，分别从独立空缓存开始。首次启动脚本错误地将虚拟环境启动器 PID 与解释器 PID 作比较，尚未派发作业。确认专用描述文件后连接原后台，后续启动使用启动标识核对。
- 源码版 `p01-1222/src/a/cold.json` 记录冷启动两成员成功，耗时 691.76 秒。GJA-1-R_U100D 与 GJB-15_V40D 各有 16 份数值 CSV 与基准逐字节一致。两份工作簿的 Timeline 分别为 101 和 41 行，Pile_Axial、Rebar_Cut_Diagnostics 各 300 行，表头和数据均逐单元格一致。实际静态和动画色标逐场相同，末帧 11 和 9 张与基准逐字节一致。含中间帧共 1,122 和 378 张 PNG，11 个 GIF 各 4.04 秒，9 个各 1.64 秒。见 `cold-compare.json`。第一次以沙箱身份读发布目录遇到权限错误，已改用运行后台的同一身份核对。后续强制重扫在两个扫描进程启动后主动取消，4.33 秒收到已取消终态，见 `cancel.json`。

- 取消后按原参数再执行，两个结构缓存及两份数值资产均复用，299.06 秒完成重绘。重启后台后原操作编号与结果目录一致。对本轮临时结果逐项注入 64 字节的 XLSX、PNG、GIF 和源文件修改时间变化，重放中断状态，四种情况均拒绝确认成功并且没有重提。每次原位还原并复核摘要，完整组恢复两个原路径。见 `p01-1222/src/a` 的 `warm-compare.json`、`restart.json`、`recovery-checks.json` 和 `checked.json`。
- 在配筋测试结果上注入不同版本标识及提取失败，核对原资产所有文件未变。再截断工作簿并从真实持久缓存重建，出现新版本目录，原组仍指向旧目录。首次验收脚本误用了 `postprocess_core.py` 的旧函数，力矩表 57 列与正式输出的 58 列不同，已隔离至 `p01-1222/src/a/probe-old-helper`。改为两个产品入口实际使用的 `modules/postprocessor/postprocess.py` 中的 `finalize_numeric_output` 后复验，16 个 CSV 逐字节相同、清单校验通过，最终恢复并逐文件核实原始版本。见 `p01-1222/src/a/repair.json`。这里只模拟版本变更和故障，未启动另一套 Abaqus。

- 冻结版从空缓存提取并核对耗时 1,084.18 秒，独立后台重启成功，详见 `p01-1222/frozen/b` 的 `cold.json`、`cold-compare.json`、`restart.json`、`checked.json`。两套 ODB 副本 SHA-256 与基准相同。三轮运行的 32 份 CSV、6 张关键工作表、实际图例、GIF 尺寸和计时均符合基准。另对每轮的 1,500 张 PNG（含 1,480 个动画源帧）、20 个 GIF 对照基准 SHA-256，逐文件一致，见 `p01-1222/media-compare.json`。两套后台及调用脚本均已退出。运行期间还有其他计算任务，计时不作为并发性能对比。此轮在已安装 Abaqus 的本机完成，未做独立净机安装。

## 第一阶段可靠性修复

2026-12-22，基于 `1f75df9` 与既有工作树开发。原问题与复现步骤保留在[审查记录](#代码审查复现记录)。用正式回归断言正确行为，原审查脚本依赖旧版私有函数，仅供回看基线。Python 测试使用项目虚拟环境，单独设置 G 盘 `GPTWork` 下的临时目录与配置。批量回归离屏执行，Qt 原生启动单测单独运行。

| 项目 | 实际修改 | 验证与证据（相对 GPTWork） |
|---|---|---|
| P0-1 公共数据 | 两条批量工作流共用同一发布函数。按版本及参数分开存放，锁内复查，私有暂存后改名。旧目录与损坏版本均不在重建前删去。 | `p0-release-1f75df9-a/red.xml` 记录 12 项修改前失败。验证跨版本成功、失败、取消、并发写、发布前工作进程异常退出，旧引用和字节保留。补测包含在 `rerunA.xml`。 |
| P0-2 源文件 | 检查文件身份、结构和预扫缓存摘要，隔离并发扫描目录，按项提交可信缓存，统一发布报告。队列从入队到执行及恢复复核同一来源。 | `p0-source-20261222-220622/baseline.xml` 修改前 12 项失败，`scope-2.xml` 相关 62 项通过。160 个模拟输入的冷扫、热扫分别写一次汇总，命中 0、160，耗时 20.20、0.64 秒，见 `volume-pgcx8yae/measurements.json`。这只代表模拟文件读写。 |
| P0-3 结果校验 | 必需 CSV 检查完整行和时间轴，复核工作簿结构、表头和帧序。输出按实际可用的场与选帧校验 PNG、GIF 及逐文件摘要，组记录绑定两份清单。 | `p0-render-220624/before.xml`、`before2.xml` 记录修复前误判，`render3.xml` 相关 70 项通过。另有工作簿截断、缺表、重复帧、截断行、同数量换图、旧版缺证据拒绝确认等回归。 |
| P0-4 队列持久化 | 文件事务、字段校验、旧格式保留、磁盘版本复核和 WinUI 单行编辑版本。候选和正式作业、重启依赖及旧工作台写入均纳入。 | `p0-queue-1f75df9/check-red.xml` 修复前 15 项失败，`check-green-2.xml` 含 C# 客户端共 159 项通过，`check-green-3.xml` 追加列表原位修改后 211 项通过。包括两个服务和独立进程写入。各轮测试有重叠，不相加。 |

### 第一阶段构建和测试回执

以下路径相对 `GPTWork/p0-release-1f75df9-a`。各轮均使用项目虚拟环境，设定 G 盘临时目录和独立的 pytest 基目录。测试结果用 JUnit XML 保存。

1. WinUI x64 执行 `dotnet build`，沿用已还原依赖并指定 `--no-restore`，0 警告、0 错误，见 `build.log`。OdbPostprocess、ResultBrowser、RuntimeLog、WindowLayout、OdbResultBatchRunner 五个 C# 检查项目均通过，分别见同名日志。
2. 首轮执行 `.\.venv\Scripts\python.exe -B -m pytest tests -q --tb=short --durations=15 --ignore=tests/submitter/test_native_window_startup.py`，附加隔离目录、缓存和回执参数。1,471 项及 13 个子测试通过，1 项失败，见 `all.xml`。单独运行 `tests/common/test_release_readme.py` 中的 `test_shipped_documentation_links_resolve_inside_relocated_package` 复现，见 `release-doc.xml`。架构文档的源码链接在独立发行包中找不到目标，已改用仓库相对路径文本。补测 `rerunA.xml` 132 项通过。
3. 联合回归 `integrated.xml` 290 项通过。通过分组入队、提取、生成工作簿和图像、破坏工作簿、从缓存修复至新目录的连续测试，核对初次结果、原组引用和修复后引用。进一步让取消测试先观测到第二个写入者确实在等锁，再请求取消，`final-p0.xml` 112 项通过。
4. 旧工作簿升级另补来源和文件清单缺失测试。`legacy-red.xml` 复现无逐文件摘要的旧版数据仍可被复制。去除豁免后，只有源文件身份和逐文件清单均可核实时才会用旧数值生成新工作簿。缺证据的旧目录仍保留。旧版与原生数据一致性、数值发布、缓存和分组恢复等共 92 项通过，见 `legacy-p0.xml`。
5. 重新收集当前无界面用例，按用例编号匹配首轮与修复后的补测，取各项最近一次执行结果。1,500 项均有通过记录，无缺项或未通过项。清单和逐项回执来源见 `collected.json` 和 `test-status.json`。此数为多轮去重结果。文档导航检查将本记录中的 pytest 用例编号识别为文件路径，已拆开书写路径和函数名。导航及发行包链接复测见 `docs-verified.xml`。
6. 单独运行 `tests/submitter/test_native_window_startup.py`，旧版 Qt 空窗口创建、显示、关闭和退出通过。第一次测试工具提示共享缓存目录已存在，改用独立配置和缓存再测，1 项通过、无警告，见 `qt-isolated.xml`。

### 验证边界与续接

本轮构建与回归均已结束，无待接管进程。测试用替代 worker 写入合成数据，运行真实工作簿、PNG 和 GIF 处理及本地队列恢复。未启动用户作业、真实 Abaqus 提取、SSH 或 WinUI 原生窗口交互。采样指纹保留原有成本边界，未逐字节读取大型 ODB。第三方程序绕过锁仍有可能在最终核对与原子替换之间写入。没有自动删除旧资产或异常退出遗留的暂存目录。下一步在获准的真实样例上核对候选包与基准的表格、时间轴、云图和重启恢复，再推进 P1 逐模型进度、远端回执和父队列日志容错。未重新打包、提交或推送。

## 代码审查复现记录

2026-12-22，`main` 基线 `1f75df9`。开始时有 24 个已修改文件和 6 个未跟踪文件，均保留在工作树。审查包含这些在途的筛选、分组、日志、工具栏及配套测试改动。修复顺序、源码定位和验收条件见[代码审查与开发路线](../../02-architecture/SYSTEM_ARCHITECTURE.md#代码审查与开发路线)。本轮只修改项目文档，故障复现脚本和原始记录留在本地 `GPTWork`。

### 审查范围与通过项

- 按 Git 跟踪和未忽略新增文件清点 `main.py`、`modules`、`winui`、`packaging` 及 `tests` 下的 Python、C#、XAML、PowerShell 和 spec。产品及发布相关 316 个文件、93,620 个物理行，测试 203 个文件、34,727 行。对 337 个 Python 文件做语法树检查，并对照功能索引、主要调用关系、工作树差异及故障路径深入阅读。文件数不代表每条分支都经运行验证。
- 控制面 44 个 Python 文件中未见直接 Qt 导入。WinUI 135 个文件、30,607 行，提交端 58 个文件、27,022 行，后处理端含 worker 共 53 个文件、16,616 行。旧界面与业务代码仍有共用依赖。现有调度、合并、归档恢复、结果图版本控制和远端启动身份可供复用。
- 本轮主回执目录为 `GPTWork/architecture-review-1f75df9-a`。清点见 `inventory.json`。项目 Python 3.14.4，临时目录和配置隔离在 G 盘，`QT_QPA_PLATFORM=offscreen`。执行 `.\.venv\Scripts\python.exe -B -m pytest tests -q --tb=short --durations=20 --ignore=tests/submitter/test_native_window_startup.py`，附加独立的基目录、缓存目录和 JUnit 输出。1,412 项与 13 个子测试通过，490.89 秒，见 `pytest.log` 和 `tests.xml`。更新文档后单独运行导航检查，52 项通过，见 `docs.xml`。
- WinUI 项目 `dotnet build` 使用已还原依赖、x64 和独立输出目录，0 警告、0 错误。另运行 OdbPostprocess、ResultBrowser、RuntimeLog、WindowLayout、OdbResultBatchRunner 五个 C# 检查项目，均退出 0。见 `build.log` 与各项目同名日志。未打开原生窗口，未执行真实 SSH、真实 Abaqus 求解或提取、独立净机安装，未读取工程模型。
- Ruff 独立配置仅选 F821、F811、F823、F841、F401、F601、F602、F632、F706、F707、F722，报告 16 个 F401、3 个 F811、3 个 F821。涉及夹具、Abaqus 注册导入及动态执行后才出现的名称，未批量删除导入或据此计为运行故障。使用环境默认配置另有排序等提示，本次不认定静态检查全通过。

### 现有回归未覆盖的故障

使用同一项目解释器在仓库根目录执行下式可重放当前基线的隔离检查。脚本检查项目、虚拟环境和实际临时路径，生成独立的 `GPTWork/audit-replay-*`。它调用内部方法和本仓库测试夹具，用替代执行器读取合成文件。复现脚本仅作为本地审查记录，输出当前观察值，退出 0 只说明检查运行完毕。修复时把预期的正确行为写成正式测试。

```powershell
.\.venv\Scripts\python.exe -B -X utf8 .\GPTWork\Temp\architecture-review-1f75df9\audit.py
```

下表为第二次独立复测，目录前缀 `GPTWork/audit-replay-cx1pvi69`。首次证据位于主回执目录下的 `shared-cr8ukbst`、`faults-gmlbku82`、`faults-b7jx2m1y`、`queue-ei91dw69`、`index-m6p7vog8` 各自的 `findings.json`。

| 编号 | 注入步骤与观察结果 | 第二次复测 |
|---|---|---|
| P0-1 | 对同一合成源和数值设置执行两次组处理。第一次版本标记为 2024，公共数据验证通过。第二次改为 2025，数值 worker 抛错。原组引用仍在，原工作簿和数据清单已不存在。只更换配置标记，未实际调用两个 Abaqus 版本。 | `shared-_m6kus8y/findings.json` |
| P0-2 | worker 将 1 字节合成输入换为 11 字节输入。返回的属性长度为 11，缓存标识仍对应原内容。还原原输入后命中缓存 1 次，读回替换件的标记。 | `faults-dviia5ix/findings.json`、`faults-ujft3x_c/findings.json` |
| P0-3 | 有效工作簿截断至 64 字节后 ZIP 检查失败，数值资产却有效。恢复工作簿，再将已发布的一张 PNG 清空，模拟从中断检查点继续，首组仍为成功。 | `faults-dviia5ix/findings.json` |
| P0-4 | 将正式队列字段从列表改为带一条记录的对象，反选候选成功后磁盘上的正式队列变成空列表。另一次先保存已选、外部原子写为未选、再请求选中，回执报告已更改 1 项且已选，重新读取仍为未选。 | `queue-3yy5d6hy/findings.json` |
| P1-1 | 单个工作线程，10 个输入，第 2 项抛普通执行异常。全部 10 项都进入替代 worker，汇总只记录 1 个完成项，未生成任何可复用的初始缓存。此案例与用户主动取消分开验证。 | `faults-ujft3x_c/findings.json` |
| P1-2 | 本机 HTTP 接口配合模拟远端，工作目录准备回传空对象。Future 以缺少 `work_directory` 异常结束，远端启动数为 0，后台状态仍为 `starting`，退出检查不允许关闭。 | `faults-ujft3x_c/findings.json` |
| P1-3 | 完成组 A，关闭后用同一 SQLite 重建管理器。父状态为 `succeeded`，仍保留旧的子任务 ID，查子任务得到 `ODB_POSTPROCESS_OPERATION_NOT_FOUND`。原生按钮和提示需另行点击验证。 | `faults-ujft3x_c/findings.json` |

### 性能基线

| 路径 | 条件 | 观察值及解释 |
|---|---|---|
| 结构报告 | 每个合成条目增加 4 KiB 的目录字段，对并行扫描内部汇总函数按相同的 JSON 编码方式统计序列化量。 | 20、80、160 个输入产生 21、81、161 次汇总。两次运行时 160 项累计量为最终快照的 83.4 至 83.6 倍。该指标只反映序列化规模，不能推算物理磁盘流量或加速倍数。 |
| 本机队列 | 每个规模读取快照并编码 JSON 各 6 次。 | 40、400、1,000 项在首次样例分别为 40,001、398,744、996,947 字节。1,000 项两次运行的中位时间为 82.53 和 38.08 ms，受路径长度及机器负载影响。未计 HTTP 传输及界面渲染。 |
| 索引首屏 | 合成 SQLite 索引，固定取前 50 条，每个规模调用 `list_result_records` 4 次。 | 1,000、10,000、30,000 条的两次运行中位时间分别为 22.57/24.65、105.17/122.99、381.77/448.46 ms。复测见 `index-280lyh70/findings.json`。只测后台读取，未计建库及用户目录 I/O。 |

### 审查时的续接点

审查阶段的构建、主回归及两次故障复现均已结束。审查建议先补跨版本重建失败、旧清单解析和并发发布回归，再修改资产目录键、发布顺序和恢复路径。本轮修复结果与下一步见[第一阶段可靠性修复](#第一阶段可靠性修复)。

## 后台启动和任务收尾的存盘开销

2026-12-02，在本机项目解释器和 G 盘隔离配置测了三条实际路径。此前双窗口同时启动时曾有一个后台在 25 秒内未发布连接信息，没有故障当时的阶段计时。以下启动测量不能确定该次超时的原因。

| 检查 | 条件和结果 |
| --- | --- |
| 启动时加载的组件 | 只替换导出模块的前后版本，其余源码一致，交替启动 8 对全新 Python 进程。后台模块导入时间中位数从 424.5 ms 降到 230.0 ms，修改后的 8 次均未加载 Matplotlib、NumPy、XlsxWriter。回执 `GPTWork/startup-import-20261202/pair-b5f68878/measured.json`。 |
| 首次可用 | 各 7 次从启动新进程计到收到已核对实例标识的本机健康响应，逐次用空闲关闭流程退出。中位数 1994.9 ms 和 932.7 ms，两个范围重叠，同机并行工作与磁盘速度均影响结果。原始样本在 `GPTWork/startup-import-20261202/before-13f3ff8e` 和 `after-9bcbc097` 的 `measured.json`。后台接口、绘图、PNG、GIF 和工作簿相关 43 项通过，见 `GPTWork/workspace-guide-20261202/startup-import-output.xml`。 |
| 本机队列 | G 盘单作业通过真实 HTTP、队列文件和 SQLite，使用替代执行器，每次队列同步前附加 120 ms 延迟。最后一次内存采样与终态从两次同步变为一次，全程从 8 次降到 7 次。两次采样的峰值、七个调度事件及顺序相同。回执为 `GPTWork/queue-save-profile-20261202-035903/before-traced/receipt.json` 与 `after-final/receipt.json`。最终写入出错后，原执行结果可补写，相同时间戳的内存样本不会重复计数。 |
| 三阶段合并 | 正式单步和批次管理器使用真实 SQLite，以小型合成输入和替代执行器完成三阶段。每批同步事务从 24 次降至 20 次，三次耗时中位数从 1.397 秒降至 1.347 秒。基线和后测位于 `GPTWork/merge-latency-20261202/98cb0ead-996c-4aef-a71b-d2b6fd548550` 与 `after-735b3f97-d3b3-4a26-b23b-eb114bdf1564`。57 项通过，含启动前落盘失败、重开后按子任务回执核对，以及最后时刻取消保留已验证结果。回执 `GPTWork/workspace-guide-20261202/merge-checkpoint-01.xml`。 |

本机内存、调度、终止和关闭的 50 项回归通过。另一次归档和运行相关 25 项通过，其中有重叠用例。另在同一行重新排队，第一次尝试失败时的峰值为 1200，第二次的观测为 2400，迟到的第一次回调上报 9900。第二次最终峰值仍为 2400，采样计数为 1。回执为 `GPTWork/queue-save-profile-20261202-035903/failed-requeued-attempt/receipt.json`。

这些测量使用新的 G 盘夹具，未启动求解。大型工程 ODB 的合并耗时、持续慢盘下的整套回归和独立无 SDK 机器仍需分别验证。

## 本机草稿、命令与失败依赖

旧版普通作业预览缺少实际 INP 参数。关闭 SSD 后，旧 WinUI 新建页面的只读路径提示和入队仍采用上次填写的目录。新草稿以所选 INP 计算启动参数，在已有前置文件和等待排队生成的前置文件两种情况下均可复核依赖。缺少显式选择的 Fortran 子程序会报告文件错误。

在 Windows 上用受控命令替代求解器，直接从子进程读回工作目录和每个参数。普通启动、数据检查各运行两次，分别使用 SSD 和原目录。四次都核对了绝对或暂存前置引用、带空格的子程序路径、原 INP 文件名、CPU、内存和主动返回失败时的状态。原始记录为 `GPTWork/job-parity-20261202/windows-arguments-0ce7692f/verified.json`。

两代窗口使用同一组 INP。A 取文件名生成作业名，使用 2 核和 70% 内存。B 改为 `Case+2_Restart`，使用 3 核、7 GB、子程序、显式前置 ODB 和 SSD。C 保留 B 的输入并关闭 SSD。A、B、C 的两套预览和 Qt 即将交给进程的命令逐字相同，各有 17 个入队字段一致。C 在独立队列中提交，核对了重新打开后的作业 ID。候选 WinUI 的迟到成功与迟到失败都未覆盖随后修改的输入。改动前为 `qt-before-cd25075/qt.json`、`native-c18b0ea9/receipt.json`，改动后为 `qt-after-177f234/verified.json` 和 `native-6178b4f3/verified.json`，均在 `GPTWork/job-parity-20261202`。PySide 测试在真正启动求解器前截获命令。

Qt 的本机工作台直接从可见字段收集草稿。选择 SSD 时，原先待启动状态会被误认为已有准备任务。现在根据实际任务判断。只有同名 STA、同名结果为链接或目录、用户选择期间出现 LCK，以及用户取消同名处理的分支均有定向回归。相对输入、子程序、前置与归档路径在入队时保存实际位置，重开后台时可从其他启动目录读回。

290 个独立队列输入含 24 层反序依赖。各运行一次，旧成品从失败根到末层事件间隔 19.275 秒，新源码为 0.893 秒。28 个未暂停后继均记录直接前置作业的失败原因，未启动。一个暂停分支保留。5 个受控进程对应 5 次执行，控制面重开后执行次数不变。见 `GPTWork/job-parity-20261202/scheduler/comparison.json`，以及 `red.xml`、`green.xml`、`regression.xml`。后两次共通过 52 项。未启动 Abaqus 求解。

新建页的并行上限会在入队成功后交给队列页，下次开始时使用。在原生窗口观察到 2 在一次启动失败和一次重复入队失败后保留。空闲时手动改为 5，轮询和重开均保留。另一实例实际按 2 启动了受控进程。运行中加入新作业时将下次的值设为 7，后台仍按 2 调度。完成后再开仍是 7。原始回执为 `native-c6ffe75f/verified-parallel.json`。测试中的一次早期入队 500 未留异常栈，后续有独立日志的重复操作通过，该次错误的具体原因仍未知。

上面的草稿和并行设置已在干净成品 `39f6273` 的独立后台重测。三组命令与目录、每组 17 项入队值、当前上限 2 与下次上限 7，以及重开后保留的值均通过。两组共打开、关闭了八次实窗。回执为 `GPTWork/job-parity-20261202/native-8cb15b5c/verified.json` 和 `native-bc8eba2d/verified-parallel.json`（同一验收目录）。

本轮完整回归通过 1376 项和 13 个子检查，用时 497 秒。回执为 `GPTWork/job-parity-20261202/regression-20261202-022326/results.xml`。原生 Qt 启动另行通过，回执为 `GPTWork/workspace-collision-20261202/qt-native.xml`。

## SSD 同名输入及前置文件

在 G 盘隔离目录预置内容不同的同名 INP、parent.odb 和 parent.res。改动前，备份、覆盖、取消三种结果策略均会让暂存覆盖这些文件。旧 Qt 准备路径还会沿现有 INP 硬链接写到计算子目录以外。原始字节及文件身份的差异记录在 `GPTWork/ssd-input-protection-20261202/baseline-bb30c3b0/before.json`。

两代本机准备入口共用同一套检查。简明处置步骤见[新建作业](../../repowiki/user-guide.md#新建作业)，文件复用、并发竞争及取消边界见[准备说明](../../03-features/LOCAL_WORKSPACE.md)。

正式队列的失败状态须先重新排队才能编辑。采样时重新添加相同输入，队列会拒绝重复行；输入尚未创建的 SSD 根目录也会被表单校验挡下。已将随包手册改为停止调度、在原条目上重新排队、编辑已存在的根目录、保存并开始的顺序。此前的 `3ce1350` 构建只在该处缺少正确顺序，数字框与八页窗口的验收在[工具栏记录](TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)。

成品 `3ce1350` 使用生产 C# 客户端和随包后台验证三类冲突、相同文件复用及重新排队。旧 INP 的外部硬链接、不同内容的旧 ODB 和来源缺失的 `PARENT.StT` 均保留。相同输入的文件身份、时间和字节一致。对第一个失败条目重新排队后，改用空计算根目录，再次开始取得新的执行编号，另外三项的执行编号均保留。共启动两个受控命令，两次均未运行 Abaqus。三条冲突的目标路径、发布前后文件及后台退出码在 `GPTWork/workspace-collision-20261202/frozen-ssd-43089310/verification.json`。

最后两端的原生窗口都加载了同一份准备代码（SHA-256 `d413b860723a35e77013d89a42c45a804e12b7f649bc582755f14badbfaed835`）。Qt 显示三次拒绝，在空根准备成功后于启动前拦截。WinUI 重开失败作业，在原行先重新排队、编辑、保存并开始，保留相同条目 ID，新的执行编号对应受控命令。实际入口及各次文件核对见 `GPTWork/ssd-collision-20261202/qt-e1ed883/qt.json`、`native-9b0af33` 与 `native-d60a220/verified.json`（同一验收目录）。成品 `11f5550` 随附修正顺序后的[用户手册](../../repowiki/user-guide.md#新建作业)。

## SSD 保护版本的完整回归

首次全量有 1395 项及 13 个子检查通过，6 项超过测试等待时限。它们分别涉及未知执行结果、合并批次的启动和缺帧警告、处理分组的排队命令，以及读者打开结果索引时的两项发布检查。原始堆栈位于 `GPTWork/workspace-collision-20261202/regression-20261202-023409-649688/results.xml`。该批次运行了 2958 秒；在同一期间，G 盘临时文件连续八次单字节同步写入分别耗时 230–528 毫秒（`GPTWork/workspace-guide-20261202/single-byte-sync.json`）。一次测量不能确定整个系统变慢的原因。

逐项按原测试和原时限重新运行，6 项全部通过，共 6.39 秒。具体用例和原回执对应关系见 `GPTWork/workspace-guide-20261202/full-recheck-032339.json`，单项结果见同目录的 `full-recheck-032339.xml`。

进一步检查发现，多步合并的测试用一个 30 秒截止时间等待整个批次。一个三阶段案例实际在 31.788 秒成功，缺帧警告也已保存。该验收辅助函数现检查子任务登记、阶段结果通过验证以及运行/取消状态变化，30 秒没有新的阶段进展时会失败，另有按初始计划阶段数确定的总时限。版本号递增不会延长期限。改动只涉及测试。用可控时钟验证了停滞、仅心跳、持续推进及总时限四种情形，整份合并批次测试 22 项全部通过，用时 31.34 秒。回执为 `GPTWork/workspace-guide-20261202/batch-progress-wait-all.xml`。

另一次独立整套运行启动时仍加载旧的等待函数。1398 项和 13 个子检查通过，3 项均在该函数的同一行以“Batch did not finish”退出。三个失败用例是后阶段失败时保留前一目标，以及重新打开后分别核对变更的来源和输出。第一项留下的合并记录显示，第一个子任务到第 42 秒发布 ODB 和校验报告，随后测试收尾取消了校验，尚未运行后两个子任务。完整堆栈见 `GPTWork/workspace-guide-20261202/regression-20261202-032354-557351/results.xml`。

使用新等待函数的整套复查现已结束。1390 项和 13 个子检查通过，15 项在其他等待条件处超时，用时 1066.62 秒。涉及 6 项调度检查和 9 项合并及恢复检查，堆栈指向本机 HTTP 读取、4 秒的调度轮询或线程事件、合并终态等等待点。新版多步等待的四个验证场景通过，先前卡在旧等待函数的三个业务用例也通过。完整日志与 JUnit 位于 `GPTWork/workspace-guide-20261202/regression-20261202-033536-154998`。

在原进程结束后，以相同的 15 个用例、原断言及时限单独复测，15 项全部通过，用时 10.47 秒。精确用例、原始失败和复测 XML 的对应记录为 `GPTWork/workspace-guide-20261202/full-recheck-035332.json` 及同名 XML。Windows x64 成品、安装及功能检查均有独立回执。慢速环境下整套测试一次连续通过和同时冷启动的稳定性仍待验证。后续优先记录慢速期间从调度分配、持久化到 HTTP 响应的分段时长。上述整套检查和专项复测进程均已结束。

修复后的原字节和硬链接身份记录在 `GPTWork/ssd-input-protection-20261202/fixed-4f844cf8/after.json`。专项 76 项和 4 个子检查通过，覆盖内容不同但大小及时间相等、含大小写差异的前置文件、仅外部引用前置文件、拒绝后重开及并发创建。回执为 `GPTWork/job-parity-20261202/ssd-input-final.xml`。PySide 窗口中的三种冲突均显示了实际路径，同一作业改用空计算根目录后能到达启动步骤。原生窗口回执为 `GPTWork/ssd-collision-20261202/qt-7249d6f/qt.json`。

## 在作业概览恢复中断的归档

在 `bba95d9` 正式窗口，用 G 盘合成的 768 MiB ODB 和 302 份文件建立中断检查点。已写入 8 MiB 的暂存件时结束了本次隔离归档进程。通过「作业概览」点击「恢复归档」，确认取消后检查源目录和执行编号，再次恢复并冷启动。计算始终显示已完成。最终发布的 302 份文件全部通过 SHA-256 核对，原 INP 字节一致，完整暂存的 INP 复用，未完成的 8 MiB 暂存件保留。独立计算目录按所选设置清理。重开后的归档终态和三条通知 ID 均与关闭前一致。

归档处理完文件检查后才接受取消，首次验收的 50 秒等待先行超时。复核原进程及其收尾后继续测试，另一次冷启动取得了正常退出码。完整回执为 `GPTWork/native-archive-overview-20261202/case-68b4a882/verified.json`。本次实测覆盖同卷中断恢复，未使用真实求解器或跨卷 ODB。

## 首次保存结果图时的 Windows 文件锁

全量回归 `GPTWork/job-parity-20261202/regression-20261202-020925/results.xml` 捕获到两个写入者首次创建结果图时，锁文件的标记在取得字节锁之前写入，竞争的写入者在 `flush()` 得到 `PermissionError`。现先锁定首个字节，再初始化旧版使用的标记。旧锁文件继续使用。确定性回归先在空锁文件上取得真实 Windows 锁，再启动竞争的写入者，检查其等待并在释放后成功写入。[微软对可锁范围的说明](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/locking?view=msvc-170)

同轮作业进度去重测试的 4 秒等待也曾超时。保留的调度数据库显示从提交到完成约 5.71 秒且仅一个执行编号，原断言未放宽。两项各自复测通过，结果为 `GPTWork/job-parity-20261202/concurrency.xml`。

## 含分号组名版本的成品验收

`bba95d9` 干净成品全新配置的八页导航记录为 `GPTWork/navigation-bba95d9-20261202/native-29f105e4/verified.json`。同版实窗两次队列工具栏图片与手册逐字节一致，加、减和居中手输的数值依次为 3、4、3、7、3，位于 `GPTWork/style-bba95d9-452b7ad6`。[实际样式](../../repowiki/images/queue-parallel-limit.png)

项目解释器的完整回归在 G 盘临时目录运行，1359 项及 9 个子检查通过，用时 412.26 秒。文件为 `GPTWork/literal-groups-20261202/regression-20261202-012215/results.xml`。另行启动的原生 PySide 回退测试通过。后处理领域测试、五个旧版实际组名的恢复与两套色标另有[工程数据回执](TASK-001-postprocessing.md#完整组名的恢复和提取)。原生控件宿主完成 157 项检查，回执在 `GPTWork/literal-groups-20261202/controls-bc3c751f/receipt.json`。直接发布测试宿主的目录缺失测试应用自身的 PRI，首次仅写入运行中记录。确认宿主退出后，使用含完整资源的构建输出完成复验。开发机安装通过八项生命周期检查和中文向导。[安装程序与环境范围](../../05-development/INSTALLATION.md)

## 旧后处理工程的窗口验收与回归

旧版实窗保存的两份实际工程设置已在新版 WinUI 通过调用开发机安装的 Abaqus 2025 完成提取。首次迁入、已有工作区优先、确认/取消、备份、过滤后的成员恢复见[旧工程导入验收](TASK-001-postprocessing.md#从-pyside-恢复旧工程)。现有 WinUI 参数编辑或草稿恢复入口继续使用相同的模型与工作区存储。

完整回归通过 1356 项和 9 个子检查，用时 389.14 秒。报告为 `GPTWork/legacy-workspace-20261202/regression-20261202-003010/results.xml`。文档导航单独通过 52 项，PySide 原生提交窗口的独立启动检查通过 1 项。C# 领域检查在 `domain-run.log`，第一轮发现测试中一个可空集合缺少标注，修正后所有领域检查通过。

成品 `741dc4e` 的全新配置八页导航在 `GPTWork/navigation-741dc4e-20261202/native-5b109265/verified.json`，两次工具栏图片和一次数字输入实测见[界面记录](TASK-004-ui-interaction.md)。开发机完成八项隔离标识安装检查和中文向导，旧版升级、用户设置保留以及卸载后无残留测试进程均已核对。[安装回执](../../05-development/INSTALLATION.md) · [独立 Windows 与实际硬件待验范围](../../06-testing/COMPLETION_AUDIT.md)

## 独立模型和对比组的前端对照

成品 `d427a9a` 从空配置依次进入八个业务页，窗口、后台和运行描述文件均已正常退出或移除，见 `GPTWork/navigation-d427a9a-20261201/native-39de42eb/verified.json`。完整 Python 回归 1349 项和 9 个子检查通过，用时 412.50 秒，报告为 `GPTWork/restart-page-20261128/regression-20261201-231739/results.xml`。开发机的隔离标识完成安装升级等八项检查。[安装记录](../../05-development/INSTALLATION.md) · [正式队列数字框](TASK-004-ui-interaction.md)

WinUI Release 构建通过。新目录实际进入两个独立组，旧工作区恢复原有位置；两代前端对同一对工程的初始与混合分组顺序一致。新工作区的执行主名和运行中组快照另外通过 40 项组间顺序、38 项范围及 34 项恢复检查。文档、README、安装清单、WinUI 页面约定及发现接口合计 136 项通过，旧 Qt 原生提交窗口独立启动检查通过。首轮全套测试发现一条检查固化了旧函数签名，补上两个实际调用的检查后已通过定向回归。证据见 `GPTWork/group-parity-20261201/domain-run.log`、`release-docs.xml` 和 `qt-final.xml`。[实际窗口与导出记录](TASK-001-postprocessing.md#新发现的模型及历史工作区顺序)

## 后处理页的大目录与两代前端核对

成品 `237da5d` 使用随包后台和空配置实际打开八页，页签、标题、主要业务控件与正常退出均已核对，见 `GPTWork/navigation-237da5d-20261201/native-12ad3c25/verified.json`。旧版提交窗口另外通过原生 Qt 启动检查，见 `GPTWork/post-parity-20261201/qt-startup.xml`。开发机独立测试标识从 `f4b46a1` 升级，八项安装生命周期和中文向导均通过。[成品位置](../../05-development/RELEASE.md) · [安装回执](../../05-development/INSTALLATION.md)

12 月 1 日的 WinUI Release 构建通过。原生窗口覆盖 2,400 个文件的全选、全不选、反选、重新发现和进行中关闭。PySide 与 WinUI 都在 G 盘工程副本上完成了同一个命名组的失败与重试。[实际响应间隔与保存时机](TASK-001-postprocessing.md#批量选择与关闭期间的保存) · [默认值、输出文件及剩余差异](TASK-001-postprocessing.md#pyside-与-winui-的工程参数和失败重试)

整套原有回归通过 1,348 项及 9 个子检查，结果为 `GPTWork/restart-page-20261128/regression-20261201-215428/results.xml`。新增的选择中关闭与草稿保存约束随文档导航、WinUI 页面检查另行通过，同批合计 107 项，见 `GPTWork/post-parity-20261201/docs-candidate.xml`。后处理 C# 检查覆盖 38 项运行范围、28 项组间顺序、34 项恢复状态及 7 项目录刷新等检查。数字框的正式模板经浅色、深色复验。[布局 2 与浅底键面](TASK-004-ui-interaction.md)

更新成品位置和操作说明后，文档导航、README、安装清单及 WinUI 页面回归共 131 项通过，见 `GPTWork/post-parity-20261201/final-docs.xml`。

## f4b46a1 成品与八页导航

Windows x64 成品 `f4b46a1` 在空配置下依次打开八个页面，选中页签、标题和主要业务控件吻合，前后台正常退出。回执为 `GPTWork/navigation-f4b46a1-20261201/native-09cf8ec7/verified.json`。完整回归通过 1348 项和 9 个子检查，用时 447.44 秒，独立的 PySide 原生窗口启动检查也已通过。分别见 `GPTWork/restart-page-20261128/regression-20261201-202252/results.xml` 和 `GPTWork/native-gif-timing-20261201/qt.xml`。

安装版在开发机完成从 `d182781` 升级等八项生命周期检查。补入正式截图后，文档导航、安装清单和随包说明的 76 项检查通过，见 `GPTWork/native-gif-timing-20261201/final-docs.xml`。无开发工具 Windows 和较新版本 ODB 的实物验收继续保留。[安装记录](../../05-development/INSTALLATION.md) · [正式后处理输入与动画](TASK-001-postprocessing.md#gif-时长输入与工程动画)

## d182781 成品、八页导航及回归

Windows x64 免安装程序和正式安装程序均来自干净应用提交 `d182781e63f72a4b15df957d84dbf53e77db0932`。在空配置下实际选中八个业务页，各页标题、选中页签和主要业务控件均吻合，前后台正常退出。八页导航回执为 `GPTWork/navigation-d182781-d8455f67/native-b87395b1/verified.json`。[安装、升级与卸载](../../05-development/INSTALLATION.md) · [正式队列样式](TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)

完整回归通过 1348 项测试和 9 个子检查，用时 414.72 秒。另行运行的 PySide 原生回滚窗口通过。回执为 `GPTWork/restart-page-20261128/regression-20261201-192426/results.xml` 和 `GPTWork/compatibility-recovery-20261201/qt-native.xml`。随包兼容性检查与独立后台中断的真实边界见[检查恢复](TASK-001-postprocessing.md#兼容性检查超时和中断恢复)。

文档、安装清单和随包 README 的最终专项通过 76 项，回执为 `GPTWork/compatibility-recovery-20261201/final-docs.xml`。最初指定了不存在的打包测试目录，没有执行用例。最终复核使用功能索引中的安装清单和 README 测试文件。所有本轮测试实例已退出。[完整迁移待验范围](../../06-testing/COMPLETION_AUDIT.md)

## 273d867 成品、八页导航及回归

正式 x64 成品在新建的空配置下启动，实际依次选中八个业务页，每页核对了页签选中、窗口标题与该页业务控件，最后前后台正常退出。原始证据为 `GPTWork/navigation-eight-273d867/native-cf81959e/verified.json`。本项检验导航及各页加载，具体业务功能分别见[八页实测](../../06-testing/NATIVE_ACCEPTANCE.md)。

同一版整套回归通过 1335 项及 9 个子检查，耗时 527.91 秒，另行启动的原生 PySide 窗口通过。回执为 `GPTWork/restart-page-20261128/regression-20261128-183430/results.xml` 和 `GPTWork/release-queue-portable-273d867-20261128-183431/qt-startup.xml`。开发机隔离标识的安装生命周期八项通过，详见[安装交付](../../05-development/INSTALLATION.md)。

## 从作业菜单或正式队列终止整队

### 73d4711 成品与回归

开发机的全套回归复测通过 1333 项及 9 个子检查，用时 568.62 秒。首次执行只有一项报错，后台命令检查已从 34 项增加至 45 项，调用测试仍在等待旧的输出数字。更新这项断言后全套通过。单独的 Windows Qt 原生回滚窗口启动也通过。原始回执分别在 `GPTWork/restart-page-20261128/regression-20261128-181232/tests.log`、`regression-20261128-182220/results.xml` 和 `GPTWork/release-queue-portable-73d4711-20261128-181555/qt-startup.xml`。队列发布说明、安装清单及界面约束另经 127 项检查，见 `GPTWork/installer-whole-queue-20261128/docs-final.xml`。

免安装版 `73d4711` 在正式队列窗口完成取消、清单过期后拒绝和重新确认。原确认取消 4 项待运行作业，向 1 个自有测试进程发出终止，保留 2 项。扫描加入的外部进程在确认后仍在运行。新增作业 After 后重发原确认、关闭后以原配置重启后台再发，都返回相同回执。After 仍待运行，自有作业的执行编号相同，六个进程标记的摘要不变。前台、前后两次后台及三个受控进程均以 0 退出。九份 INP 原样保留，未写入 ODB。回执见 `GPTWork/whole-queue-native-20261128/package-808362f6/verified.json`、`ui.json` 和 `restart-verified.json`。前一次重连的回执也一致，额外扫描超时后后台正常退出，记录为 `restart-first-shutdown.json`。

六组 300 至 1000 条的独立队列共 4600 个目标，各自恰好保存一条取消事件。在当前开发机上，从源码后台测得的 18 次 HTTP 请求中，预览最慢 0.050 秒、确认最慢 0.649 秒、相同确认号再读最慢 0.044 秒。1000 条同名作业位于不同目录的 WinUI 窗口，从操作到确认框标题出现 2.81 秒，取得可访问的完整正文 2.93 秒。实滚到 100% 后用「取消」关闭，用时 2.09 秒，全部 1000 条状态保持原样。已用 Windows 辅助功能接口对照正文全部路径；未做每行的像素截图。回执为 `GPTWork/whole-queue-perf-20261128/summary.json` 与 `GPTWork/whole-queue-dialog-1000-20261128/ui-5a79e1ed/receipt.json`。

成品 `73d4711` 在侧栏展开和收起时分别从窄窗口草稿启动，96 DPI 下实际限制外框宽 1258 和 1018 像素。新增整队按钮、队列摘要、同名结果菜单和并行上限依次排列，边界互不重叠。数字框区域与用户选定的 [正式截图](../../repowiki/images/queue-parallel-limit.png) 字节一致。回执在 `GPTWork/queue-layout-whole-20261128/case1/capture.json` 和 `case2/capture.json`。

最终源码再次通过实窗检查，原确认在新作业入队后重复提交，仍返回原来的 4 项取消、1 项请求终止、2 项保留；新作业继续待运行。外部作业由实际扫描新增，未收到控制命令。记录为 `GPTWork/whole-queue-native-20261128/source-23fa353d/verified.json`。后台专项 51 项通过，涵盖执行身份、自然终态、并发确认、持久回执、写入失败和归档，见 `GPTWork/whole-queue-termination-tests/run03.xml`。C# 命令检查 45 项及界面约束 53 项通过。启动器退出且缺少可核实的原求解进程记录时，后台记录一次等待核实的说明，并继续监控实际结果。

旧 PySide 的 `JobController.stop_queue` 可以同时撤销待运行和等待前置的作业，并向自有运行作业发终止命令。原 WinUI 只有停止后续调度和终止所选。新版保留这两个入口，另提供整队预览。即使调度当前已停，也可以查看并取消积压的本机作业。确认绑定作业及执行尝试，后台重新核实目标，再停止新派发。[操作及错误处理](../../03-features/LOCAL_SCHEDULING.md#终止整个本机队列)

生产源码的 WinUI 窗口在 G 盘隔离队列上从菜单点取消；第二次在页面确认前临时新增作业，旧清单被整体拒绝；第三次从菜单重新核对并确认。四项待运行作业被取消，包括暂停和等待前置两种情况。自有测试进程收到终止命令，单独启动并由扫描发现的同名程序类型继续运行。原已完成作业、候选及确认后才加入的待运行作业均保留。九份测试 INP 摘要相同，未产生 ODB。前后台均正常退出。记录为 `GPTWork/whole-queue-native-20261128/source-4f844cc2/verified.json`。确认框取消按钮可操作；当时桌面全局焦点在锁屏，未以此证明初始键盘焦点。

## 本机后台的监听范围与事件重放

成品 `73d4711` 重放同一测试，系统分配端口 64026，唯一监听地址仍在回环接口。四次正常命令获得八条顺序事件，断开后按查询参数及事件头补读的内容一致。回执为 `GPTWork/queue-migration-events-20261128/case-511f64ca/verified.json`。

`175e683` 成品使用默认端口启动。按实例描述文件定位实际后台进程，系统仅列出 `127.0.0.1:52845` 一个监听地址。四个带凭据和版本号的正常发现命令使用 G 盘空目录，后三个并发提交，八条开始/完成事件的序号依次为 1–8。读完第 2 条后断开，再建连接通过 `Last-Event-ID` 和 `after` 都取得相同的六条记录；从第 8 条再读为空。后台正常退出并移除描述文件。此重放范围是同一运行实例。五项源码契约另行核对凭据要求、版本错误和描述文件生命周期。回执分别为 `GPTWork/queue-migration-events-20261128/case-648a84ad/verified.json` 与同目录上一级的 `contracts.xml`。

## 安装器复查同名进程的位置

当前成品的四分支复测回执为 `GPTWork/installer-process-check-3e3ce29834/verification.json`。完整安装器另外进行了旧版本升级、运行时保护与卸载，详见[安装记录](../../05-development/INSTALLATION.md)。

成品 `175e683` 的一次升级曾在取不到进程位置时中止，当时的日志无法辨认具体进程。新代码按同一进程号和两个产品进程名重新查询，记录复查结果。Windows 测试用相同文件名启动三个自有进程，复查时能识别目标目录内与目录外两个仍在的进程，以及第三个已退出的进程。第四项给仍在的进程号传入空 WMI 属性，保留拒绝和带编号提示。该项模拟受限属性；未人为更改 Windows 权限。原始回执为 `GPTWork/installer-process-check-3d7f6ec6e2/verification.json`。首次探针使用 Inno 不支持的连续 COM 调用，在启动前失败；拆开调用后四项通过，三个进程正常退出。[安装操作](../../05-development/INSTALLATION.md#安装或卸载时提示进程位置不明)

## 175e683 成品与回归

开发机隔离安装从 `cf58e9e` 升级后检查了 67 份文档的 989 个链接。首次升级在写入前遇到同名进程的位置无法确认，旧版仍可用。同期另一个测试窗口正退出，但 Windows 查询没有记录返回空路径的进程编号，原因尚不能确定。相同安装器的八项复测通过，升级及卸载分别保留 1 份和 12 份测试数据。当前可从 `GPTWork/installer-overview-selector-20261128/verified.json` 续查。针对该间歇现象，下一项检查是对照「同名进程刚退出」与「进程仍在但位置未知」两种情况，分别记录进程编号和二次检查结果。[安装与复测](../../05-development/INSTALLATION.md)

整套回归在 388.25 秒内通过 1318 项测试与 9 个子检查。单独运行的 PySide 原生窗口启动测试亦通过。记录分别为 `GPTWork/restart-page-20261128/regression-20261128-174236/results.xml` 和 `GPTWork/release-queue-portable-175e683-20261128-174926/qt-startup.xml`。成品已核对 1700 个随包文件。[包与校验清单](../../05-development/RELEASE.md) · [概览与日志](TASK-004-ui-interaction.md#作业概览的下拉列表与轮询) · [后处理详情](TASK-001-postprocessing.md#发现列表中单个-odb-的修改时间)

## cf58e9e 成品与回归

免安装程序及正式安装程序的源码提交是 `cf58e9e`。开发机隔离身份的八项安装生命周期、从实际安装目录读回旧设置、成品服务器配置往返、四组菜单按键和三种索引恢复均通过。[安装回执](../../05-development/INSTALLATION.md) · [随包文件](../../05-development/RELEASE.md)

首轮整套测试有 1310 项及 9 个子检查通过，三路 ODB 扫描的测试在 40 毫秒内只观察到两个测试工作线程重叠。测试现等待三个线程都进入扫描阶段后再放行，最多等 10 秒，仍要求三个任务并发。其余业务实现未因该测试改动。最终整套跑完 1317 项及 9 个子检查，用时 470.40 秒，错误、失败及跳过均为 0。回执分别为 `GPTWork/restart-page-20261128/regression-20261128-171715/tests.log` 及 `GPTWork/restart-page-20261128/regression-20261128-172614/results.xml`。另行启动 Windows 原生 Qt 主窗口与三路扫描回归合计两项通过，回执为 `GPTWork/index-damaged-scope-20261128/test-native-rollback.xml`。

## 从三处作业入口定位 ODB

在概览页另做了 4.7 秒只读采样。展开包含两个同名作业的下拉框后没有发送选择、点击或按键，前 810 毫秒两项均可见，到 978 毫秒下拉框已自动收起，原作业仍选中。`JobOverviewPage.xaml.cs` 的轮询会重新设置 `JobSelector.ItemsSource`，这个问题已在 `175e683` 的正式窗口复验，包含打开菜单时增删作业的情况。[修复及 21 项实测](TASK-004-ui-interaction.md#作业概览的下拉列表与轮询) 回执为 `GPTWork/current-job-walk-20261128/job-overview-da3997c9/receipt.json` 的 `comboTrace`。

在成品 `2c06b77` 的新建页、正式队列和作业概览点击「后处理 → 当前作业送入后处理」。新建页按当前草稿的输入目录找到 ODB。正式队列选中第一份同名作业后，定位到其实际计算目录。概览在「最近完成」切换到第二份同名作业后，定位到其已发布归档。逐项核对了目标根目录、唯一选中的文件、同名干扰项和来源摘要，三次后端作业操作数均为 0。前后台均已退出，回执为 `GPTWork/current-job-walk-20261128/verified.json`。另一次驱动从正在刷新的概览下拉列表选择同名行时，旧控件变得不可访问；该次没有用作选区成功的证据。

## 迁移前后发现 ODB 的顺序

成品 `cf58e9e` 的发现接口与迁移前 `f5e9484` 的 PySide 发现函数和离屏选择窗口在同一 G 盘样例上返回完全一致的 10 个文件和顺序。保留空文件、中文及带空格的路径、大小写扩展名和相似但有效的模型名，排除 11 个结果、备份、升级临时或非 ODB 文件。关掉递归后返回其中根层的 6 个文件。两次响应共 16 行均与实际路径、字节数和 UTC 毫秒时间对照，21 个夹具文件的内容和修改时间一致。未运行兼容性 worker 或求解。回执为 `GPTWork/legacy-discovery-cf58e9e-20261128/case-e0c259f2/verified.json`。

## PySide 保存的本机设置与 WinUI 草稿

在历史提交 `f5e9484` 的 PySide 主窗口设置作业名、INP、命令、CPU、内存、SSD/归档和手工合并选项，使用窗口的保存方法写入 G 盘隔离的提交器配置。将配置原样交给正式版 `2c06b77` 时，新建页仍显示空作业名、1 核、内存 90 与 `abaqus.bat`。修复后在同一数据的独立副本上打开生产 WinUI 页面，实测读回 `Legacy_Draft`、3 核、17 GB、`abq2021.bat`、中文 INP 路径和两个目录。编辑作业名为 `Native_Edit` 后正常关闭并重开，原生页面恢复了新名。迁移前的 PySide 窗口从同一配置读回原始设置，源配置 SHA-256 在两次原生启动后未变。该测试没有提交作业或运行求解。

旧版复现、候选实窗及重开的回执在 `GPTWork/native-legacy-workbench-20261128/old-54d79425/old.json`、`fixed-fac085f3/fixed.json` 和同目录 `reopen.json`。另用已有空的新建页、尚未访问过合并页的原生会话，进入真实“手工两文件合并”页面，五个控件依次显示不包含历史、压缩、保留原件、采用原始 ODB 名称、执行前确认覆盖。回执为同一验收目录的 `merge-89b830c3/merge.json`。原生会话测试还核对有效数值 0、空的原生页面、仅缺少合并页、两个顶层目录和独立配置。用户主动清空页后原生草稿仍有该页，下次启动不会重新填入旧值；若手动移除整份 WinUI 会话文件，下次启动按新配置处理。[设置与回滚行为](../../03-features/UI_INTERACTION.md#从旧版工作台接续本机设置)

## 2c06b77 成品回归

Windows x64 免安装程序与安装程序均从提交 `2c06b77` 构建。在 G 盘隔离环境中，该提交的源码回归一次通过 1300 项及 9 个子检查，用时 453.10 秒。原始记录为 `GPTWork/restart-page-20261128/regression-20261128-164654/tests.log` 及同目录 `results.xml`，其中错误、失败和跳过均为 0。另行运行的 PySide 原生回滚窗口启动检查通过，见 `GPTWork/legacy-index-ownership-20261128/qt-native.xml`。

免安装包已逐项核对 1700 个文件。开发机隔离安装标识从 `328ad47` 升级，安装生命周期八项通过。队列页实窗复验了左减右加、数值居中和两端浅底按钮。独立无开发工具 Windows、混合 DPI、物理断网、真实 GPU 或多进程 MPI 及长期求解负载仍待实测。[成品及清单](../../05-development/RELEASE.md) · [安装记录](../../05-development/INSTALLATION.md) · [队列实图](TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮) · [剩余验收](../../06-testing/COMPLETION_AUDIT.md)

## 328ad47 成品与回归

`328ad47` 是上一版免安装成品和安装包的源码提交。正式队列页沿用第 2 款的左减右加布局和第 3 款的浅底圆角按键，中间数值独立居中。该版队列实窗在 96 DPI 下的 24,768 个工具栏像素与前版实图完全相同。[截图及尺寸](TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮) · [启动与清单](../../05-development/RELEASE.md)

该版使用自己的后台重开 GJB-16 合并记录时，自动恢复和手动读取均显示原任务及完整的 54 行日志。安装工具已将旧版后台和升级后的程序分别指向本次验收的配置目录。复测开发机上的首次安装、升级和卸载等八个步骤后，外层测试配置中的文件摘要保持一致。回执为 `GPTWork/native-merge-history-328ad47-20261128/native-3b1200ee/verified.json` 和 `GPTWork/installer-history-preview-20261128/profile-regression.json`。[安装验收范围](../../05-development/INSTALLATION.md)

第一次整套回归中，1277 项及 9 个子检查通过。草稿绑定测试遗漏了结果页用局部变量注册的同一会话。补全接收对象和 `nameof` 字段的检查后，八个页面的绑定回归通过，旧版 PySide 窗口独立启动通过。原始记录为 `GPTWork/restart-page-20261128/regression-20261128-152228/results.xml` 与 `GPTWork/result-preview-text-20261128/qt-native.xml`。

修正测试后的第二次整套回归用时 38 分 23 秒，1274 项及 9 个子检查通过，4 项等待超时。调度期间的依赖编辑保护、异步建立结果索引、关闭期间的新请求保护、取消向正在读取的索引发布这四项，在首轮均通过。第二轮期间 G 盘五次采样的平均写入等待约为 0.71 秒。整套进程退出后，在独立 G 盘目录沿用原时限逐项运行，四项分别在 1.365、1.291、0.916、0.861 秒通过。第二轮原始记录为 `GPTWork/restart-page-20261128/regression-20261128-153335/results.xml`，独立复测见 `GPTWork/result-preview-text-20261128/recheck-161218/results.json`，磁盘采样见同一工作目录的 `io-observation.json`。独立无开发工具的 Windows、混合 DPI、物理断网及工程 GPU/MPI 与长期求解负载仍待实测。

## cbe221e 成品工程与安装复核

本轮全量回归收集 1258 项，1255 项和 9 个子检查一次通过。另 3 项在读取本机 HTTP 响应时超时，分别涉及内存采样写入、异步合并回执和运行中传输的关机保护。原进程退出后，用原等待时限在 G 盘独立目录逐项重跑，三项分别在 1.53、2.04、3.38 秒通过。原始 XML 为 `GPTWork/restart-page-20261128/regression-20261128-140731/results.xml`，复测见 `GPTWork/remote-merge-handoff-20261128/recheck-143332/results.json`。

最终提交把原来一个“首次写入失败”的测试细分为版本、插入、提交三个故障点，因此最终集合为 1260 项。三种情形及全部十项历史文件回归均已在 `GPTWork/lazy-journal-20261128/contract-final.xml` 通过。此前五个调用模块单独运行时有七项等待超时，逐条对照后，这七项均在上述完整回归通过。PySide 原生回滚启动另测，第一次超过 30 秒；原进程已结束，同一配置按原条件复测在 2.64 秒通过，见 `GPTWork/remote-merge-handoff-20261128/qt.xml` 和 `qt-retry.xml`。

从干净提交 `cbe221ec4068bc16dd5ab06a37473022daceb6e8` 构建的成品重新打开了 GJB-16 原三阶段批次。使用同一请求编号再次查询，三个子任务和执行编号相同，12 份产物的全文摘要、文件标识与修改时间均一致。另用两份已经校验过的 G 盘工程备份提交一段带历史的合并。正式后台指出 `U40D / NodeSet Z000002 / CAREA` 通道有源文件未记录的样本，给出中文处理方法，发布目录为空。回执为 `GPTWork/engineering-merge-gjb16-20261128/frozen-cbe221e-recover/verified.json` 与同根目录的 `frozen-cbe221e-history/verified.json`。自有后台均已正常退出。

同一成品在新配置的真实 WinUI 窗口完成草稿保存失败和会话结束恢复，13.15 秒内取得窗口与后台响应。结果位于 `GPTWork/session-window-c876875-20261128/native-75654c74/verification.json`。免安装目录、独立标识的安装升级与卸载以及用户数据核对见[发布回执](../../05-development/RELEASE.md)和[安装回执](../../05-development/INSTALLATION.md)。

## GJB-16 两分支的工程合并与续算边界

使用 7 月的 `Bak/GJB-16_U40D.odb`、`Bak/GJB-16_U40D_Res.odb`、`GJB-16_U100D.odb` 和 `GJB-16_U40D_V20D.odb`。四份来源共 3,289,470,628 字节。原件只读，控制面、Abaqus工作目录、系统临时目录和输出均在 G 盘。正式包 `c876875` 对两个末端生成三阶段计划，第一阶段工具日志显示已合并 U40D，但旧验证器只认续算 ODB 的 8 帧，报帧数不符；没有发布任何文件。四个来源的 SHA-256、大小、修改时间及文件标识均恢复核对一致。原始现场在 `GPTWork/engineering-merge-gjb16-20261128/case-7cb9d754`。

在独立副本上使用 Abaqus 2025 的同一合并命令，再只读打开三份文件。原 U40D 四帧的增量号为 0、38、131、200；续算首帧是第 200 增量，最后为 299。合并得到原前三帧加全部八个续算帧。父、子第 200 增量虽然时间相同，场值摘要不同，实际结果与子帧一致。9 个有父历史的通道分别按各自第一条续算历史时间保留前缀。其他 60 个接触通道父数据为 `None`，子数据有 8 对，官方工具在合并文件开头另写了一条 `(0,0)`。该条没有来源。证据在同一测试根的 `boundary-diagnostic/probe.json`、`channels.json`、`diagnostic-validation.log`。

在源码候选的正式公共批量接口中明确关闭历史后，批次 `fd9abf18cd024f61849e68b8b97d50a9` 完成 3/3。共享阶段为 6 步 48 帧，U100D 末端为 12 步 114 帧，V20D 末端为 8 步 70 帧。3 份 ODB、6 份源备份及 3 份校验报告共 11,126,374,228 字节。后台正常退出后重开，同一请求返回原批次及原子任务，12 份输出摘要、文件标识与修改时间均保持。四个工程来源全文摘要不变。启动观测曾等待超时、最后一段进度 GET 曾超过 15 秒，两次均通过原进程身份恢复，批次仅提交一次。回执为同一测试根的 `case-53d8a815/verified-publish.json`、`terminal.json` 和 `sources-after.json`。 独立 Abaqus 只读会话重新打开全部来源和三份产物，核对每帧的增量号、时间和输出字段，以及 U 和 S 的首末位置、实例及数值。三份产物共核对 928 个场值对象，零条历史输出与明确选择相符。结果见同目录 `independent.json`。

新版验证器逐帧核对原前缀与续算段，逐通道核对真实和共轭历史时间、数值与来源。保留历史且出现额外样本时拒绝发布，指出步骤、区域、通道，并说明可分段查看源历史，或在用户明确选择后只合并场结果。独立 Abaqus 操作也证实同名写入会追加数据、部分复数写法在重开后不能完整读回，实际接触区属于内部集合。没有在用户工程中自动重写历史。[实测边界与操作方法](../../03-features/ODB_MERGE.md)；隔离写接口试验在 `GPTWork/odb-history-api-20261128/corrected/results.json`、`complex-2/new-results.json` 和 `peek/diagnostic.json`。

## 远端提交超时后的回执核对

在 G 盘隔离配置中启动旧 WinUI 成品，使用实际 HTTP 控制面和记录启动次数的远端替身。在后台已受理后截断第一次 HTTP 202 响应，再点一次提交。旧窗口生成了两个编号、两项成功的模拟作业，替身收到两次启动。旧成品回执为 `GPTWork/remote-ack-20261128/case-9ef34a95/result.json`。验收程序在旧窗口退出阶段返回 1，双提交数及作业名已直接从后台记录核对。整个专项未连接生产 SSH 或启动 Abaqus 求解。

F010 现先保存原编号、参数和已验证的服务器，再发起提交。收到明确拒绝后可以更正表单；回执丢失时保留原请求。再次操作先核对原服务器和参数，已受理时显示原作业，尚未受理时可重试或放弃。放弃先写入后台记录，迟到的请求也无法再开始。已受理的运行中作业继续运行，放弃未登记编号不会占用概览条目或发出结束提醒。普通关闭等待正在进行的核对；重开同一配置可以继续。每个配置只有一个工作台实例，新建页通过导航缓存共用这项记录。

修复过程的原生窗口回执 `GPTWork/remote-ack-20261128/case-51578b37/result.json` 显示，第一次回执丢失后改名并正常关窗重开，核对后打开原作业，原名为 Case，替身仅启动一次。最终核对请求会携带全部原始参数。正式 C# 客户端针对实际 HTTP 服务的回执为 `GPTWork/remote-ack-20261128/net-client.xml`，涵盖未登记查询、受理后放弃返回原作业，以及放弃后迟到重发被阻止。最终三项后台回归通过（28.85 秒），包括跨服务器、参数冲突、写盘失败、迟到请求与放弃竞态，以及重启后概览和结束提醒计数。报告为 `GPTWork/remote-ack-20261128/final-reconcile.xml`，代码与验证定位见[远端作业说明](../../03-features/REMOTE_JOBS.md)。

初次 84 项运行有 4 项失败，报告为 `GPTWork/remote-ack-20261128/first.xml`。其中换机返回 500 已修复为 409，其余三项在 5 秒 HTTP 等待期限内没有收到响应。并行回归时还出现过等待模拟作业完成超过 7 秒；新专项给模拟完成留出 40 秒，更换服务器前仍要求读回真实终态。

`cbe221e` 的正式 WinUI 窗口在三个独立测试配置中通过原生控件的无障碍操作验证。已受理但首次回执丢失时，改名后选择「后台继续」关闭，重新打开并核对，仍只有原作业 `Case` 和一次模拟启动。请求在受理前丢失时，点「按原参数重试」只启动一次，丢失与受理的请求编号相同。点「放弃未登记请求」后为零作业、零启动。回执分别为 `GPTWork/frozen-remote-window-cbe221e/case-37a4266b/result.json`、`case-0a614d80/result.json`、`case-e9c86679/result.json`。这三组使用受控的本机 HTTP 后台和模拟远端启动，真实 SSH 求解期间的网络中断仍待验。

## 窗口关不掉或系统结束会话时的草稿

用成品 `c876875`、G 盘新建的独立配置和专用桌面打开「新建作业」。将草稿文件保持只读共享，阻止替换，编辑作业名并尝试关窗。日常保存错误通知、状态栏「关闭已取消」、仍可操作的页面及上次成功保存文件的原摘要均已核对。解除占用后继续编辑，后台周期性保存成功。

测试程序随后只向该实例的原生窗口句柄投递系统会话消息。查询返回同意；取消后仍可编辑并保存。确认结束时，窗口将尚未进入定期保存的作业名称写入草稿，本次耗时 615 毫秒。再次编辑并重复发送确认，两秒定时器及重复消息均未覆写该草稿。关闭窗口后原后台仍能响应；重开同一配置恢复本次确认时的作业名称并接回同一后台。第二个窗口按正常关闭退出，空闲后台随即退出，连接文件清除。未注销、重启 Windows 或启动求解。回执为 `GPTWork/session-window-c876875-20261128/native-0a612b06/verification.json`。

第二组测试把文件占用保持到确认结束消息处理完毕。该消息在 239 毫秒内返回。重开后恢复的是最后成功写入的 `Session_AfterRetry`，尚未写入的 `Session_AtConfirmedEnd` 未覆盖它。接回的后台在正常退出时结束。测试只复制上一组已正常关闭的空队列数据库结构，单独创建草稿。回执为 `GPTWork/session-window-c876875-20261128/native-c0038a2a/verification.json`。

前两次验收工具分别遇到 PowerShell 子进程没有文件摘要命令、排队的第二条通知未立刻显示。改用 .NET 摘要并检查普通关闭的状态栏，原实例均已正常退出。两次额外的空配置尝试在测试窗口已打开后等待后台描述符超时，测试均未进入文件占用阶段。停留在建库的路径及日志保存在同目录的 `native-b618f5cf` 和 `native-97d685f4`。

## 成品 c876875 回归中的磁盘等待

最终完整测试集合含 1234 项，1229 项及 9 个子检查通过，5 项超时。两项在 5 秒内未等到合并执行器启动，另外三项在测试端等待远端连接、完成首个作业或读取消后状态时超时。报告为 `GPTWork/restart-page-20261128/regression-20261128-131509/results.xml`。同一时段，G 盘单文件连续十次 4 KiB 追加并同步写入用时 1.21–4.12 秒。批量合并 18 项单跑全部通过。 三个远端用例在首次单独复测中仍于创建作业的 HTTP 请求超时，回执 `GPTWork/r131509-remote/result.xml`。完整运行结束后在同一 G 盘逐项重跑五项，全部在原等待和持久化设置下通过，用时 23.97 秒。回执 `GPTWork/r131509-remote/quieter-five.xml`，写盘测量 `GPTWork/gif-stream-20261128/fsync-sample.json`。若现场遇到相同现象，应核对是否已登记操作编号、后台最终状态以及数据盘同步写入耗时。真实长时间并发调度仍待验。

## 多分支合并的前台关闭与后台恢复

在 Windows x64 正式包 `41c104c` 上，两套全新 G 盘配置分别使用同一张 7 节点的结果图。图中有两个根、三个末端，第一棵树的两个末端共用一个中间阶段，最终只需执行 5 次合并。各分支重复使用 GPTWork 内已有的 3 份已求解单实体 ODB。实测覆盖多个目标的调度和恢复，模型规模仍为单实体。本次未运行新求解。

| 操作 | 实际观察与证据 |
|---|---|
| 在 WinUI 关闭前台再重开 | 在专用 Windows 桌面启动正式包，点击「批量生成末端结果」和「执行合并」。首个阶段完成后关闭窗口，实际弹出「还有后台工作正在进行」。选择「后台继续」后，前台正常退出，原后台仍显示运行中。用同一配置重开正式窗口，合并页自动显示「目标 0/3 · 独立阶段 1/5 · 合并阶段 2/5 · leafA1」，最终为「目标 3/3 · 独立阶段 5/5」。原批次编号、后台进程和 5 个子任务编号均已核对。首个阶段的 4 份文件在重开前后的摘要和修改时间一致，空闲关窗后后台也正常退出。 |
| 后台在阶段发布后意外退出 | 在独立配置中，先核实前 2 个单步任务均已持久记录成功，批次仅记录第 1 个阶段完成，且第 3 个阶段尚未提交。在确认自有后台无业务子进程后中断该进程。新后台提示等待继续并显示 1/5，显式继续后使用第 2 个阶段原有的子任务编号和已有文件，成功完成余下 3 个阶段。第三次启动后，相同请求仍返回同一批次和 5 个子任务。最早发布的 8 份文件保留原标识、修改时间及 SHA-256，最终的 20 份文件在第三次启动时均保持一致。 |

两次验收的 2 份中间结果各有 2 步、10 帧，3 份末端各有 3 步、15 帧，5 份内容校验报告都核对了历史输出。3 份来源的全文件摘要与原验收记录一致。两次使用的工作台和后台均已退出。本轮未在大型工程负载中复现进程中断或跨机器接回。

开发机的成品回执为 `GPTWork/result-batch-partial-20261128/native-dcfad312/verification.json` 及 `case-702bee03/verification.json`（同一父目录）。其中 `dialog.json`、`window-returned.json` 对应真实提示及第二个前台的进度，`before-loss.json`、`restored.json` 对应后台中断前后的已提交阶段。初次后台探针少计了 4 份源备份，随后让该批次完成并正常关闭，记录在 `case-4e07c087/end.json`。首轮原生探针在读取文件摘要时缺少 PowerShell 命令，正常关闭后改用系统 SHA-256 重测，失败记录保存在 `native-7222db5a/ui-failure.json`。这两次初测未计入通过项。

## 混合队列的资源准入与失败依赖

从免安装成品 `41c104c` 启动冻结后台复跑同一队列，用时 24.644 秒，6 个有界测试进程各派发一次。失败子作业无执行编号，等待原因已清空，48 条调度事件中仅第 35 条记为该子作业的失败。回执为 `GPTWork/native-queue-mixed-20261128/case-dd625f98/verified.json` 与同目录的 `audit.json`。本轮整套后台及外壳回归记录在 `GPTWork/restart-page-20261128/regression-20261128-122736/results.xml`（1217 项和 9 个子检查），PySide 原生启动单独通过 `GPTWork/index-diagnostics-20261128/qt-standalone.xml`。

2026-11-28 在独立 G 盘配置中，用正式 HTTP 接口启动 7 行本机队列。队列有两条重启动依赖分支及两个独立作业。两个父作业各申请 16 核，占满本机 32 个逻辑核，此时仍有一个并发槽位，独立作业显示 `CPU_LIMIT`。成功父作业释放资源后，失败分支的父作业、成功分支的子作业和一个独立作业共同占用 18 核，达到 3 个并发上限，余下的独立作业显示 `SLOT_LIMIT`。两个等待状态均连续观察超过 2 秒。另一父进程按预设以 7 退出，其子作业在派发前记录失败，独立作业随即取得槽位。成功的父、子、孙三级按前置完成时间依次运行。

已发布后台 `827a45f` 完成该用例时，失败子行仍带 `pendingReason=DEPENDENCY`。四次相同的失败核对写入事件序号 35、36、41、49。依赖失败时现已立即清除原因。恢复旧队列时，当前行采用调度快照中的有效原因。调度核心按状态规范化等待原因后再对比。相关实现位于 `local_queue_runtime.py`、`scheduler_adapter.py`、`scheduling.py`。

修复后的源码后台复跑同一负载，用时 23.74 秒。6 个自有 Windows 进程派发各一次，5 个成功、1 个失败，各有独立执行编号和终态通知。失败的子作业从未启动，等待原因为空，46 条事件中只有序号 35 记录其失败。后台与子进程全部退出。用旧版回执的队列 JSON 和 SQLite 副本连续恢复两次，49 条历史事件逐条一致，4 条已有记录全部保留。调度、适配、恢复与正式 HTTP 定向回归通过 43 项。运行的子进程均为有时限的测试命令，前置 ODB 来自已有工程验收夹具。本次核查覆盖本机调度，不包含新求解或原生页面操作。

回执根目录为 `GPTWork/native-queue-mixed-20261128`。旧版与修复后运行分别在 `case-47784ad5`、`case-b68cd8b5`，各含 `verified.json`、`audit.json`、`scheduler-events.json` 和进程时间记录。历史恢复回执为 `legacy-20e63e0f/verified.json`，自动化报告为 `pytests-02.xml`。

## 选定服务器与下载目标

程序提交 `827a45f` 已推送到 GitHub。使用该提交的免安装包、正式冻结后台和两台真实回环 SFTP 服务完成 17 项核验。两端仅 TCP 端口不同，用户名、密钥与路径相同。原端口完成 78000 字节上传、目录浏览及下载，校验值相同。切到另一端口后原浏览、覆盖上传和覆盖下载均返回 HTTP 409，另一端记录到的列目录、读文件、写文件次数全为 0，已有目标内容保留。后台和两台测试服务都正常退出。两份数字框资源的实际摘要亦保存在 `GPTWork/frozen-sftp-binding-827a45f-20261128/case-0f81cdba/verification.json`。[正式包](../../05-development/RELEASE.md) · [安装及升级](../../05-development/INSTALLATION.md)

资源页从打开文件窗口起就记录目标服务器。每次进入目录、上传、下载和上传覆盖重试都带上这次选择。后台在受理时读取连接快照，传输排到队首后在同一 SSH 会话内再次核对身份。旧客户端沿用受理时的服务器，作业概览则沿用原作业登记的服务器。重复请求可取回同一操作，改变目标后复用同一请求号会报告冲突。[字段与兼容行为](../../api-contract.md) · [文件操作](../../03-features/REMOTE_TRANSFERS.md)

在干净版 `1b899eb` 的真实计算资源窗口打开 Windows 保存框，将 645321 字节的文件下载到 G 盘新位置。暂停第一次 SFTP 读取时，所选位置已有 0 字节的文件。在页面取消传输后，空文件仍在。对已有文件则实测在传输暂停及失败时摘要保持一致。旧版复现、系统窗口及后台操作记录在 `GPTWork/native-sftp-pickers-20261128/run-5754866e/verified.json`。

计算资源和作业概览改用只返回文件路径的 Windows App SDK 保存选择器。目标已存在时由工作台显示一次覆盖确认，默认选中取消。后台接收新文件时继续使用同目录临时文件，下载完成后才发布；未授权覆盖而路径被其他程序抢先使用时，保留该程序写入的文件。

在修复后的计算资源页执行 9 次真实 Windows 文件选择、6 项回环 SFTP 传输，20 项核验通过。上传文件经同一远端子目录下载后，645321 字节及 SHA-256 与来源一致。首次下载在读取暂停和主动取消后均未创建目标。对 1775 字节的已有文件，拒绝覆盖时后台任务数不变，允许覆盖后若读取失败，原文件摘要不变，正常读完才替换。发布前由另一写入者创建的 1873 字节文件得以保留，页面报告目标冲突。16 个时点的文件快照、操作状态、清理与退出记录见 `GPTWork/native-sftp-pickers-20261128/run-794a0e98/verified.json`。本次经过 Windows 文件选择器的页面为计算资源页，通信对象为本机回环服务器。概览页的历史作业身份使用真实 HTTP 客户端和受控远端验证。

后台定向回归 78 项通过，正式 C# 客户端与后台的远端观察及响应性检查 8 项通过。覆盖两台同路径服务器、排队后切换连接、重复提交和慢传输期间读取状态。回执分别为 `GPTWork/transfer-qa-20261128/backend.xml` 与 `GPTWork/transfer-qa-20261128/client.xml`。完整回归 1205 项和 9 个子检查通过，用时 415.60 秒；另运行旧版原生窗口启动检查 1 项通过。回执为 `GPTWork/restart-page-20261128/regression-20261128-055945/results.xml` 与 `GPTWork/transfer-qa-20261128/qt-native-02.xml`。

另用远端无扩展名的中文文件「说明」检查保存框的建议名称和最终文件名。在 G 盘目标目录只生成同名文件，28934 字节与来源摘要一致。回执为 `GPTWork/native-sftp-extensionless-20261128/run-83551206/verified.json`。

此次切页与输出尺寸修复期间再次运行完整回归，1206 项与 9 个子检查通过，耗时 432.47 秒。其后新增的两页共用路径选择器契约，连同文档、外壳及传输定向检查，另有 113 项通过。回执分别为 `GPTWork/restart-page-20261128/regression-20261128-115246/results.xml`、`GPTWork/transfer-qa-20261128/target-check-final-1.xml`。实窗图像单位、隐藏输入和重开草稿的检查见[后处理任务](TASK-001-postprocessing.md)。

## 资源筛选和私钥选择

`1b899eb` 应用源码已推送至 GitHub 的 `main`。对应免安装包、安装程序、全量回归和运行环境验证分别见[发布记录](../../05-development/RELEASE.md)、[安装说明](../../05-development/INSTALLATION.md)及[当前状态](../CURRENT_STATUS.md)。

旧版计算资源页可按连接状态筛选，旧版服务器配置支持从本机选择私钥。WinUI 在「计算资源」列表与左侧节点树恢复了这两个入口。三个筛选项共用一份连接快照。相同节点和内容复用当前行，更新采样时按节点身份保留选择。所选节点被过滤或移除后清空详情，刷新或编辑前需重新选择。已建立连接但尚无 CPU / 内存读数的远端仍显示在线。

添加和编辑服务器共用固定宽度的表单。私钥输入与选择按钮使用同一行，选择取消保留原路径。连接凭据、主机指纹和传输接口沿用既有实现。[使用步骤](../../03-features/REMOTE_JOBS.md#在资源页找到服务器)

在原生页面重放两台服务器的隔离快照，15 项检查通过。切换三个筛选、筛空后返回、从菜单找回已连接主机、尚无指标的在线节点和相应操作均已核对。八次相同快照没有触发行集合变更，保持同一选中对象。添加及编辑表单实测均宽 548 DIP，私钥按钮高 32 DIP，输入框和按钮底边均位于表单内 Y=405 DIP。切换到 SSH Agent 后私钥行隐藏。该检查的原生回执为 `GPTWork/native-resource-filter-20261128/forms-1/native.json`。连接状态使用受控快照，本轮未连接用户的服务器。

在同版原生页面进一步打开 Windows 自带文件选择器。新增服务器时点击系统的取消，原路径保留。编辑服务器时实际选中 G 盘无扩展名的中文示例文件，表单的私钥字段与其绝对路径相同。最终 17 项检查通过，前台已退出，未发起 SSH 认证。真实选择器回执为 `GPTWork/native-resource-filter-20261128/dialog-b1a653c3/native.json`，已核对的窗体归属在同目录的 `driver.json`。

最初两次测试等待系统选择器返回时超时。定位到本机系统控件后，在 `dialog-5c3d559b` 确认取消已生效，随后编辑步骤因测试快照被隔离后台的空配置刷新而中断。进入编辑步骤前重新发布同一受控快照，最终一次完整通过。传输流程中的上传、下载选择器另行验收。

## 2026-11-28 · ODB 合并发布时目标被占用

在 G 盘用真实的小型重启动 ODB 副本预置一个已有目标，保持只读句柄并禁止替换。使用 `de319eb` 的正式后台预览并执行覆盖，Abaqus restartjoin 和逐步校验先完成，发布时 Windows 返回拒绝访问。后台正确记录失败，旧目标的内容、文件编号和修改时间均保留。失败操作清除了暂存及本次新生的备份和校验回执。

关闭占用句柄后重新预览，再次显式执行，生成两个分析步 Load1、Load2，各 5 帧并保留历史输出。操作历史只有第一次失败和第二次成功两项，输入文件的备份与来源摘要相符。真实窗口已打开，本次两笔命令经同包后台接口发出。证据为 `GPTWork/native-merge-publish-lock-de319eb/published1/api-proved.json`。未启动求解。

Abaqus 独立只读复核了新目标两步末帧的 U3（0.01、0.02）和总 RF3（10、20），原对照文件保留 Load3 的 0.03 和 30。窗口的正常关闭未完成。确认没有活动任务并封闭新任务后，仅结束已核对身份的隔离测试进程。最终回执 `GPTWork/native-merge-publish-lock-de319eb/published1/verified.json` 已确认前后台退出、连接文件移除。

## 2026-11-28 · 随包运行库的实际来源

使用独立测试标识完成了 `de319eb` 至 `5a056db` 的 8 项安装与升级核对，普通中文向导实际安装后的 README 与当前提交一致，四个入口有效。测试登记、快捷方式和自有进程已经清理。详见[安装记录](../../05-development/INSTALLATION.md)和 `GPTWork/installer-current-5a056db-20261128/verified.json`。

程序提交 `5a056db4e4d42b1fcfe5e27344ff687f107af869` 已推送并核对 GitHub main。共 1183 项回归与 9 项子检查通过，原生 Qt 启动另验 1 项。证据为 `GPTWork/restart-page-20261128/regression-20261128-045803/results.xml`、`GPTWork/sta-release-qa-20261128/qt.xml`。新包包含 1698 项负载。在中文路径独立配置上运行当前版本，实测前台 174 个、后台 87 个原生模块来自程序目录或 Windows，资源与队列读取成功，前后台正常退出。回执为 `GPTWork/portable-modules-5a056db-20261128/run-4125f691/verification.json`。[免安装包及摘要](../../05-development/RELEASE.md)

发现免安装包原来的 README 会将用户引向上一个版本的开发机路径。打包时现在使用 `packaging/portable-readme.md.in` 生成用户入口，读取与发布清单相同的提交和改动状态；README 也纳入文件校验。在 `de319eb` 的独立中文路径副本上用正式文档生成流程检查 1698 项，67 份 Markdown 中的 720 个相对链接均可访问。另补齐了功能索引引用的一份离线说明。程序及其他非文档文件与原包逐项匹配。三个定向测试文件共 76 项通过，证据在 `GPTWork/portable-readme-20261128-7f8337f0/receipt.json` 和 `tests.xml`。该副本仅用于核对文档。

在 G 盘带中文和空格的路径复制 `de319eb` 免安装程序及清单，用独立工作目录启动未经修改的主程序。PATH 仅含 Windows 系统目录，找不到 Python、dotnet 或 Abaqus。主窗口自行启动随包后台并完成资源和队列查询。实测前台加载 174 个原生模块，其中 68 个来自应用包；后台加载 87 个，其中 44 个来自包内，包括 32 个 Python 扩展。其余模块均来自 Windows。检查到的 .NET、WinUI、Python 运行库与清单匹配。关闭应用后前后台退出，连接文件移除。

回执在 `GPTWork/portable-modules-de319eb-20261128/run-701c3af3/verification.json` 和同目录的 `loaded-modules.json`。本机安装有开发工具，独立无 SDK 的 Windows 仍待验收。

## 2026-11-28 · 空操作历史库的首次启动

另用同一份正式 C# 宿主依次启动 `c847e05`、`de319eb` 两个已发布的冻结后台。三对全新配置的认证就绪时间分别为 2119.58 与 1175.69、1326.97 与 1015.74、1331.61 与 1470.11 毫秒。中位数从 1331.61 减至 1175.69 毫秒，第三对新版慢了 138.50 毫秒。每次均完成认证和正常退出。计算从构造宿主到完成健康响应，未计 WinUI 首屏。回执为 `GPTWork/journal-mode-pilot-20261128/frozen/run-47db59eb/receipt.json`。另用最终代码单独核对 Qt 回滚入口，原生启动 1 项通过，见 `GPTWork/result-index-bulk-20261128/qt-de319eb.xml`。

测试安装身份由 `c847e05` 升级至 `de319eb`。8 项安装生命周期核对和普通中文向导一次通过，全部自有进程退出，测试登记和快捷方式已清除。未签名正式安装器及独立测试标识使用相同应用负载。检查覆盖 1697 个负载文件、发布清单及升级/卸载前应用数据。回执为 `GPTWork/installer-current-de319eb-20261128/verified.json`。[安装包和范围](../../05-development/INSTALLATION.md)

程序提交 `de319eb` 已推送 GitHub main。该版本另从头运行整套回归，1181 项与 9 个子检查均通过，用时 388.25 秒，原进程已退出。全部测试在 G 盘配置、缓存和临时目录中串行执行，发布构建在回归结束后开始。完整回执为 `GPTWork/restart-page-20261128/regression-20261128-042648/results.xml`。1697 项免安装文件已逐项校验。[发布清单](../../05-development/RELEASE.md)

合并、批量完整结果、远端作业、作业通知和分组提取各有一个操作历史库。只在首次建库的临时连接启用 `journal_mode=MEMORY`。表与版本仍通过同一个 `FULL` 事务提交，关闭临时连接后原子发布。正式库使用磁盘回滚日志，写入及重开均核对为 `DELETE/FULL`。[实现范围与 SQLite 依据](../../03-features/LOCAL_SCHEDULING.md#已有调度库首次建库和后台启动失败)

对照以 `c847e05` 为基线。磁盘空闲后，每种方式使用三个全新 G 盘配置，按“原实现、新实现”“新实现、原实现”“原实现、新实现”交错执行。单个空库建表并发布的中位耗时从 78.07 毫秒降至 13.74 毫秒。另一组通过正式 Python 模块启动完整后台，从启动进程到第一次通过认证的 `/healthz`，中位耗时从 1,326.74 毫秒降至 997.85 毫秒。首对原实现耗时 2,817.59 毫秒，后两对分别节省 321.60 和 328.89 毫秒。六个后台全部正常退出。两组原始计时分别在 `GPTWork/journal-mode-pilot-20261128/sample-1d27c189/receipt.json` 和 `startup-9c898024/receipt.json`（同一父目录）。上文的冻结包测量使用实际发布二进制。已有配置启动和 WinUI 首屏耗时仍须单独测量。

两种方式均覆盖了建表事务抛错、事务内退出进程、提交后发布前退出进程，以及发布时报错。八个现场的正式目标均未出现，另一份已有历史的哈希保持一致，随后进程能重新取得所有权锁、创建、写入并重开数据库。进程被中断时允许留下独立临时文件。本轮未做整机断电测试。回执为 `GPTWork/journal-mode-pilot-20261128/faults-0b0e2f7e/receipt.json`。另一次高磁盘等待期间的先导在 30 秒截止时未得到完整样本，记录于 `sample-5f8ec396/receipt.json`，未用于计算上述结果。

新增回归使用实际 SQLite 连接，在执行建表语句时核对临时文件、日志模式和同步级别，再检查正式库重复写入与重开后的最终值。旧实现按预期失败于日志模式断言，见 `GPTWork/journal-mode-pilot-20261128/red.xml`。改动后的操作历史、合并恢复、远端恢复及控制面 API 共 40 项通过，文档导航 52 项通过，回执为同一目录的 `production-tests.xml` 和 `doc-tests.xml`。针对所改 Python 文件的 Ruff 检查通过。

## 2026-11-28 · c847e05 安装与全量复核

程序提交 `c847e05` 已推送 GitHub main。核对首轮 JUnit 后，续跑只排除首轮已通过的 454 项，先复测 5 个超时用例，继而覆盖其余未运行用例。续跑 726 项和 9 个子检查通过，用时 195.02 秒。按测试类与用例名核对两份报告，合计覆盖 1180 个不同用例，所有失败项均有通过回执。额外的原生 Qt 回滚启动检查 1 项通过。续跑的范围与终态分别在 `GPTWork/result-index-bulk-20261128/continuation-041255/coverage.json`、同目录 `results.xml`，Qt 回执为 `GPTWork/result-index-bulk-20261128/native-qt.xml`。

在结束续跑后，使用实际运行中的成员与等待中的成员再次检查取消，连同索引、调度优先级、原子发布和控制面范围共 5 项通过，用时 5.54 秒，见 `GPTWork/result-index-bulk-20261128/quiet-index-final.xml`。

初次完整回归在当前用例结束后主动收尾。JUnit 记录 454 项通过、5 项 HTTP 等待超时，用时 2623.33 秒，原测试进程已退出。磁盘空闲后，使用同一包和全新配置，正式客户端在 1.837 秒内收到后台已认证的健康响应，2.213 秒完成退出。再用新的专用安装位置，从 `a20e35d` 升级至 `c847e05` 的 8 项安装生命周期检查和中文向导均通过。旧版安装、新版升级及普通向导三份日志均无异常、无被抑制弹窗。回执为 `GPTWork/installer-current-c847e05-20261128/cold-f38b95c6/verification.json` 及同一父目录的 `verified.json`。[安装程序和使用条件](../../05-development/INSTALLATION.md)

免安装包的正式客户端与包内后台已通过启动、索引、读回和安全关闭验证。[发布清单](../../05-development/RELEASE.md) · [索引专项](TASK-001-postprocessing.md#2026-11-28--结果根目录及对比组补建索引)

测试标识由 `a20e35d` 升至 `c847e05` 后，客户端两次在等待后台连接文件时超时。首次由新安装位置启动时，后台在创建结果批次历史库，原配置重试时已进入后处理分组历史库。两次的自有进程均已结束。测试卸载随后完成，已核对测试标识和快捷方式移除、用户保留文件可读。安装回执在 `GPTWork/installer-current-c847e05-20261128/source/GPTWork/installer-lifecycle-1294727b3979/verification.json`，同目录 `same-profile-retry.json` 记录重试和清理。

同期完整回归使用 `GPTWork/restart-page-20261128/regression-20261128-032305`。以往 1.71 至 2.81 秒的远端作业回执用例，这次约 7 分 52 秒后退出。实际线程栈先位于新 SQLite 库的创建，随后进入作业状态写入。期间采到 G 盘平均单次写入 6.03 秒。见该目录的 `slow-remote-receipt-observation.json` 和 `journal-stack-live.json`。独立索引用例也因等待目录建成、等待首项完成及客户端操作超时而失败，见 `GPTWork/result-index-bulk-20261128/final-index-tests.xml`。这些失败保留在本轮回执中。

为使取消测试确实覆盖正在执行的成员，正式 C# 客户端测试先确认一项运行、一项排队，再申请取消。调度优先级测试将独立写入者的索引提前准备，只在批次挂起后执行发布。提议的空历史库建库优化只做隔离试验。对照组在 30 秒内未完成全部步骤，没有取得用于比较收益的成对样本，生产持久化策略沿用原实现。

## 三级 GJB-16 工程与上游依赖校验

`41c104c` 免安装包的冻结后台分别读入两份隔离配置。正常配置显示四节点、三级、两个末端分支，两个只读计划各含两步，首步均指向 7 月的根作业。将中间作业指向 8 月同名路径后，两个末端均显示上游无效，两份计划均为零步。两次测试的输出目录为空，实例正常退出，35 份工程文件的大小和时间保持一致。回执为 `GPTWork/real-restart-depth-20261128/frozen-41c104c-a0c0d4ed/verification.json`。

在 `G:\Job\GJB_ODB\GJB-16` 确认三级真实工程依赖。7 月 2 日的 `Bak/GJB-16_U40D` 为根，7 月 4 日的 `Bak/GJB-16_U40D_Res` 从第 6 步第 131 增量重启动。7 月 6 日的 `GJB-16_U100D` 和 `GJB-16_U40D_V20D` 分别从中间作业的第 6 步末端继续。每条边均核对实际 `.com` 里的作业及 oldjob、子 INP 的重启动行、子 DAT 记录的父重启动文件生成时间，以及父 DAT、RES 文件头与 STA 增量。两份叶作业读取的最高增量均为 299。主目录同名 U40D 于 8 月 30 日重新计算。用 Abaqus 只读打开这五个 ODB 后，逐份核实创建时间与步号。旧根存在可用检查点，其 STA 未载明全程成功。独立证据在 `GPTWork/real-restart-depth-20261128/proof.json` 和 `odb-headers.json`，未复制 ODB、运行合并或求解。

将 4 条已核对作业导入隔离队列，WinUI 与正式冻结后台 `827a45f` 的 15 项检查通过。三条边的端点和路径正确，两个叶子的只读计划均追溯到 7 月根，各有两步。最远叶在 150% 缩放下可完整显示，并能按作业 ID 定位到队列。回执为 `GPTWork/real-restart-depth-20261128/valid-d552b665/verified.json`。

另一个隔离队列保留中间作业的父编号，仅将其 ODB 路径改为同名的 8 月根。发布版正确拒绝两个叶子的只读计划，但两个叶子均显示「依赖有效」且仍可点生成。旧回执为 `GPTWork/real-restart-depth-20261128/mismatch-98402d8c/verified.json`。修复后的控制面沿父关系迭代计算阶段与最近错误来源，并缓存共同祖先。直接错误及其他有效分支保留原义。WinUI 同步更新节点详情、有效计数与生成按钮。[诊断字段与使用方式](../../03-features/LOCAL_SCHEDULING.md)

修复后使用相同的 GJB-16 作业记录、生产 WinUI 页面和源码后台重放。正例 15 项、冲突负例 8 项通过。两个受影响叶子均说明中间节点及直接原因，禁止生成，汇总显示 0 个有效、2 个受上游影响。正例与负例的工程文件 35 份元数据均保持一致，后台、窗口均退出。回执见 `GPTWork/real-restart-depth-20261128/valid-fixed-7d812894/verified.json` 与同一父目录的 `mismatch-fixed-882b5a89/verified.json`。后端拓扑、计划和依赖编辑 23 项通过，包含倒序输入的 4000 层链、循环的后代、缺父、分叉和最近直接错误的选择。文档导航及 WinUI 外观约定 103 项通过。跨显示器实际 DPI 切换尚待核对。

## 2026-11-28 · 真实 GJB 和 ZC 工程的重启动图

从 25 个已有工程目录中核对 Abaqus 作业命令中的作业名和前置作业名，并与输入身份、重启动读取方式、同名结果文件及已完成状态对照。经确认的 35 条根作业与 57 条子作业进入 G 盘隔离队列，其中 22 条根作业各有两条分支。对照原生页面的 92 个节点、57 条线及其端点、父路径和阶段，均吻合。

在 150% 缩放下滚动至末端作业 `ZC01_U40D_V20D`，节点四边均在视口内。缩至 65%，再从图上定位到队列，选中同一编号的作业。6 组原生检查通过，368 份工程文件的元数据在检查前后一致。数据见 `GPTWork/native-engineering-chains-20261128/verified.json` 和同目录 `sources.json`。这批工程能确认的最大深度为两层。更多层级的记录仍需对应工程来源。此项检查未启动求解。

## 2026-11-28 · 队列自动刷新、后台启动及传输切页

最终程序提交 `a20e35d` 已推送 GitHub main。待全部源码和测试定稿后重新从头收集测试，1175 项与 9 个子检查全部通过，0 失败、0 跳过，547.78 秒。空闲关闭、工作目录占用及同名触发器兼容在这次整套运行中分别用时 1.091、1.383 和 0.522 秒。此轮及前一轮测试进程均已退出，临时文件位于 G 盘隔离目录。最终完整回执为 `GPTWork/restart-page-20261128/regression-20261128-025522/results.xml`。后续真实 GPU 或多 rank、独立无开发环境 Windows 等项目见[交付核对](../../06-testing/COMPLETION_AUDIT.md)。

开发期间的一次完整回归用时 653.64 秒，1174 项和 9 个子检查通过。上轮的两个超时用例在此次套件内分别用时 0.888 秒和 1.270 秒，测量没有重现历史的秒级延迟。此轮开始收集后增加的一项混合大小写和同名触发器测试，在独立回归中通过。完整结果和两项计时分别在 `GPTWork/restart-page-20261128/regression-20261128-024351/results.xml` 和同目录的 `idle-exit-times`。另用独立测试标识将 `850f753` 升级到 `a20e35d`，八项安装生命周期检查和中文普通向导通过。[构建版本和安装条件](../../05-development/INSTALLATION.md)

给已有锁文件的隔离作业提交到队列，在后台写入失败状态时观察同一运行接口。原客户端等了 5004.55 ms 超时。新版自动读取在 0.99 ms 内收到稍后重试的响应，锁释放后能读到同一次执行的真实失败状态，输入文件摘要一致。手动命令、退出检查继续读取完整状态。两份回执为 `GPTWork/queue-lock-observation-20261128/baseline/receipt.json` 和 `fixed/receipt.json`（同一父目录）。这些是一次受控比较，两次运行均未启动求解。

若启动过程中后台无法发布连接信息，已经启动的服务及已取得的写锁将按取得顺序逆序释放。隔离配置中的原有提醒在同一进程中重试启动后仍可读。正常空闲关闭另用 5 个实例逐一检查，计时见 `GPTWork/idle-exit-20261128/after-dc513d/receipt.json`。这两种路径分别验证。

首次创建操作历史时，先在同目录建好表和版本号、提交并关闭，再原子发布。故意拒绝 SQLite 写版本后，可以在同一目录重新启动并保存操作历史。打开兼容调度库时读取已有版本，写入占用与未知版本单独报错。五个操作库交替测试五轮，首次全部建库的中位时间从 2435.72 ms 降至 1667.96 ms，重开约 1.2 ms。数据在 `GPTWork/migration-storage-20261128/timing-23d6d56/result.json`，故障复现和修复后的回归分别在同一父目录的 `journal-before.xml` 和 `regression.xml`。

使用发布版后台及相同计算资源页面进行 18 MiB SFTP 下载，4% 时切页，返回时同一编号已到 17%。第二次在离开页面后断开测试服务，失败时原目标完整，重连后明确点击重试才生成第三个编号，成功下载的 SHA256 与源文件相同。原生页面 10 项通过。服务在本机回环运行，路径由夹具提供。测试程序退出后单独向这次启动的后台发出空闲关闭请求，确认退出码 0 和描述文件移除。回执为 `GPTWork/native-sftp-navigation-20261128/run-fa431b/verified.json`。[传输说明](../../03-features/REMOTE_TRANSFERS.md)

SQLite 允许触发器和表同名，表和列的标识符也允许大小写混用。改前这两个构造分别导致已有调度库被误判、较新版本绕过检查。修复后保留旧库中的作业及事件，拒绝的新版数据库摘要保持原值。四个关联测试文件 34 项通过，回执为 `GPTWork/idle-exit-20261128/schema-full.xml`。旧版 Qt 原生主窗口另行启动并正常关闭，1 项通过，见 `GPTWork/migration-storage-20261128/native-qt.xml`。

## 2026-11-28 · 850f753 最终回归与命令参数回执

首次完整离屏运行耗时 1474.25 秒，1161 项和 9 个子检查通过，4 项失败。队列损坏后修复、批量合并进程重开、远端取消恢复三项分别在等待结束或 HTTP 响应时超时。第四项在 Qt 分离启动时刚发现文件就读取，读到尚未写完的空 JSON。保持相同断言和超时、单独重跑四项均通过（14.64 秒）。原始失败和复测并列保存于 `GPTWork/restart-page-20261128/regression-20261128-013527/results.xml` 与同目录 `isolated-recheck/results.xml`。

已将命令参数测试的记录器改为先写入临时文件，再原子替换最终回执。这样后台命令仍可异步启动，读者只有在全部参数落盘后才会看到结果。改动仅涉及测试夹具。

修正后重新完整运行，1163 项与 9 个子检查通过，2 项超时，耗时 1296.27 秒。前一轮的四个失败用例在这次完整运行中全部通过。本次超时分别发生在空闲关闭后等待移除后台描述文件和工作目录遇锁后等待状态接口响应。进程结束后，实际描述文件已移除，遇锁作业已记录失败。保持原断言和时限单独重跑这两项，4.28 秒通过。原生 Qt 回滚主窗口另测 1 项通过，3.44 秒。两次完整运行和两轮复测的进程均已结束。回执见 `GPTWork/restart-page-20261128/regression-20261128-020120/results.xml`、同目录 `isolated-recheck/results.xml` 及 `GPTWork/restart-page-20261128/native-qt-850f753/result.xml`。

完整运行尚未稳定全绿。在一轮独立计时中，五个操作记录库的初始化耗时约 18 秒，数据库执行时间占大头。该次计时不能单独解释所有超时。续接时应分别测量关闭期间的持久化、状态读取的等待及磁盘延迟，再判断能否缩短前台等待并保持故障恢复语义。现有测试时限保留。

## 2026-11-28 · 查找既有 GPU 与多进程 MPI 工程

只读抽查 G 盘工程目录下 2271 个 DAT、MSG、LOG、STA 文件，每份限读开头 64 KiB 和末尾 24 KiB。在能识别求解器并行布局的 406 组作业中，记录均为单机、单个 MPI rank、1–32 个线程，其中 371 组还找到成功终态。取样内容未发现使用 GPU 或多 rank 的证据。尚需相应已完成作业的启动参数、实际资源和终态记录。未打开 ODB 或启动求解。统计口径和筛查结果在 `GPTWork/historical-parallel-audit-20261128/report.json`。

## 2026-11-28 · SSH 断线与主机换钥

程序提交 `850f753` 已推送至 GitHub main。该提交的正式免安装包也已执行 17 项回环 SSH 检查。实际包内后台在连接中断后清除采样，核对新指纹并重新认证后才更新信任，错误认证或密钥再次变化均保留原记录。测试服务与后台正常退出。[发布记录](../../05-development/RELEASE.md)。回执为 `GPTWork/real-ssh-key-rotation-20261128/frozen-67cd48/verified.json` 和 `frozen.json`。

先在仅监听本机回环的实际 SSH 服务中复现两项问题：网络中断后后台仍返回上次的资源，工作台继续显示在线；已保存的服务器换钥后无法在原配置独立核对。现在断线时清空失效资源，排队操作仍绑定原服务器身份。用户可对照旧、新公钥指纹，在界面中输入从管理员独立取得的指纹，再由后台对原配置重新握手和认证。配置原子写入，取消、错误认证、换端点或服务再次更换密钥时保留原指纹。

使用临时口令和仅供隔离服务使用的密钥，在 3 个自有服务进程间实际终止连接和更换密钥。改前复现与改后 17 项检查分别位于 `GPTWork/real-ssh-key-rotation-20261128/run-34b6fd/verified.json`、`run-dc4b6f/verified.json`。同源离屏 WinUI 另经实际密码输入表单、核验窗口、取消、重连和断网，6 项通过，回执为 `native/run-21672f/verified.json`。44 项关联回归通过，见 `GPTWork/restart-page-20261128/ssh-functional.xml`。此次未连接用户的局域网节点，资源数值由临时服务固定返回。[使用说明](../../03-features/REMOTE_JOBS.md)

## 2026-11-28 · 程序包与本轮全量回归

程序提交 `3ff3fa2` 已推送至 GitHub main。免安装包内 1697 个文件逐一核对，通过 7 项冻结依赖、正式 C# 客户端启动和安全退出，以及 12,000 文件的 47 次跨页核对。安装器使用相同负载，测试标识的向导及从上一修正版升级、卸载后数据核对通过，三份安装日志均无异常。详见[发布构建](../../05-development/RELEASE.md)与[安装验证](../../05-development/INSTALLATION.md)。

本轮全量离屏回归通过 1164 项测试和 9 项子检查，806.06 秒。JUnit 1173 项均无失败、错误或跳过，见 `GPTWork/restart-page-20261128/regression-20261128-010537/results.xml`；同目录记录项目虚拟环境、G 盘实际临时目录和原进程退出状态。原生 Qt 回滚入口独立运行通过 1 项，见 `GPTWork/restart-page-20261128/qt.xml`。全量收集开始后加入的安装日志拒绝规则另有专项检查；后续 SSH 修改也单列验收。

README 中的代码检查还指出队列目录测试文件的一处导入顺序和 14 个字典构造写法。已改成等价的字典字面量，原有 11 项目录测试通过，README 中的控制面与 WinUI Python 检查通过。

## 2026-11-28 · 旧队列双向读写与 PySide 回滚

用迁移前提交 `f5e9484` 的 PySide 队列持久层，在 G 盘隔离配置写入两个候选、一个已完成和一个失败的正式作业，以及 SQLite 调度快照与事件。通过 `850f753` 免安装包的正式 HTTP 接口读取并编辑第一个候选，将优先级从 2 改为 7，指定 1 个 GPU 和完整场输出精度。包内后台正常退出后，再用旧版读取原目录。四条记录各自的 48 个旧字段已逐一核对。编辑项的优先级已保存，有效工作目录由 INP 所在目录补出。其余三条记录的全部旧字段、两个完整调度快照及两条事件均保持原值。

将新版保存的队列分别交给两版 PySide 持久层，各自在独立副本中只更改第二个候选的勾选。项目当前的回滚入口保留第一个候选的全部字段。迁移前版本重新保存时，会从这个未编辑的候选中删除 GPU 数量和场输出精度字段。14 项检查与初始、编辑后及读回的数据可在 `GPTWork/qt-queue-roundtrip-20261128/run-9b25f799/roundtrip.json` 同目录复核。首次检查误把自动补出的工作目录列为异常，核对原始字段与输入路径后修正了检查条件。另一个独立后台在 40 秒内未启动，只保留超时记录。本项覆盖持久层和正式后台接口，未操作桌面、启动调度或求解。存量设置、索引、活动作业及异常退出仍需另验。[回滚入口](../../repowiki/development.md#pyside-队列回滚)

## 2026-11-28 · 修复安装向导逐文件弹错

浮动通知版的首次静默升级虽然复制文件和数据摘要均正确，但中文安装向导运行时在每个文件上弹出找不到路径。原验收未检查静默模式自动确认的错误。构建器 `648f5b4` 采用 Inno 文件条目校验嵌入数据，生命周期检查也读取日志中的异常与被抑制的提示。专用测试标识在隔离 G 盘目录中完成普通向导的返回、安装、完成和卸载；另实测历史负载升级。修复版向导和升级日志均无此类错误，清单中的文件与升级、卸载前用户数据已分别核对。负载为 `c4bbe73`。具体安装程序、撤回的旧产物和回执见[安装验收](../../05-development/INSTALLATION.md)。下一项为最终应用负载和独立 Windows 环境。

## 2026-11-28 · 重启动链图谱与依赖编辑

F011 改用滚动视图的原生缩放。在原实现中，仅画布内容变大，横向滚动仍按原尺寸停止。编辑依赖也曾在请求后台校验前关闭。现在按「保存并重新校验」时，先向后台提交用户填写的路径，成功后关闭并刷新，失败时在字段下方保留错误和输入。刷新时若所选节点已被移除，清空详情并禁用关联操作。生成完整结果计划时切换节点或离开页面，会丢弃迟到的导航请求。

在 G 盘创建由 8 个暂停调度作业组成的链，仅制作 INP 和队列记录，使用预期 ODB 路径，不启动求解。离屏 WinUI 使用生产页面和实际控制面通过 10 项检查。视口宽 689 DIP，画布从 100% 的 2648 DIP 放大到 150% 的 3972 DIP，末端节点右边缘滚入视口，再缩回 65%。Chain7 以自身为前置时，后台保留 Chain6，窗口保留错误字段，改为 Chain5 后保存成功。再次编辑并取消后仍为 Chain5。移除测试叶节点，刷新后余下 7 个节点，所选详情及三个按钮同步清空。

第一轮实测发现，文本框重新获得焦点后延迟到达的文字事件会隐藏刚显示的错误。现在只有路径与被拒绝的值不同时才清除此错误。前后对照为 `GPTWork/restart-page-20261128/before-fix-field.json` 与同目录 `after-invalid.json`。最终 10 项为 `native.json`，页面与源文件的比对见 `source-hashes.json`。下一项需不同 DPI 显示器及真实旧作业配置；本轮窗口使用隔离测试配置。

未插入探针的 WinUI Release 编译和发布成功。依赖编辑、页面接线、提示及文档导航共 115 项通过，见同目录 `regression.xml`。上述 10 项未覆盖生成计划期间主动切换节点的时序。

## 2026-11-27 · 损伤场修复的 Windows 包

`9d862b5` 的正式目录包、普通安装候选与专用测试安装器取自同一干净提交。清单中的 1694 份文件全部核对，含随使用手册发布的浅色和深色队列示例。19 份 worker 与源码逐文件匹配，采用真实工程验收的 worker 及控制面代码共 9 份。正式客户端启动冻结后台、读取资源和队列历史、正常关闭通过。回执为 `GPTWork/release-damage-9d862b5-20261127/verification.json`。专用标识从前一个包升级和卸载 8 项通过，16 个应用数据文件在卸载前后摘要一致。无开发环境独立目标机及正式标识安装仍待实测。[可执行文件及校验](../../05-development/RELEASE.md) · [安装验收](../../05-development/INSTALLATION.md)

## 2026-11-27 · 组间执行顺序、远端文件修复的发布与升级验收

Windows x64 目录包、正式标识安装候选和专用测试安装器均来自干净提交 `98d1bc734884adb630bcc24b998de590dec96b08`。1692 个负载文件已逐项校验，15 个编译界面文件与原生验收资源一致。客户端从冻结包读取资源、队列与部分完成及取消的历史，并正常关闭后台。构建回执为 `GPTWork/release-group-order-98d1bc7-20261127/verification.json`。可执行入口、两个安装器的身份和 SHA256 见[发布说明](../../05-development/RELEASE.md)及[安装说明](../../05-development/INSTALLATION.md)。

11 月 25 日的全量 Python 测试执行 `pytest tests`，单独排除原生 Qt 窗口启动用例。1131 个常规用例与 9 个子测试通过，用时 666.34 秒。原生 Qt 的主窗口构造另行通过 1 项，两份 JUnit 均无失败、错误或跳过。命令、日志和回执为 `GPTWork/scoped-postprocess-20261124/regression-20261125-003422/{identity.json,tests.log,results.xml}` 与 `GPTWork/job-output-origin-20261125/native-qt.xml`。

本机在独立测试标识下从 `1fc22fd` 实际升级至 `98d1bc7`，8 项生命周期检查通过。升级后 1 个、正常卸载后 16 个应用数据文件逐项 SHA256 一致，用户文件保留，测试登记、快捷方式、安装版本均已移除。强制清理列表及剩余自有进程列表均为空。验收回执为 `GPTWork/installer-lifecycle-329183fe8a13/verification.json`。首轮夹具额外指定了工作台配置目录，调度数据库进入另一个 G 盘隔离目录，标准脚本在核对卸载前数据时停止。经确认专用标识及安装路径后正常卸载，13 个标准位置数据文件与 3 个额外目录文件摘要一致。首次过程及收尾回执为 `GPTWork/installer-lifecycle-0e30d8a96ed6/verification.json` 与 `GPTWork/lifecycle-group-order-98d1bc7-20261127/close-first.json`。之后由客户端自行设置隔离数据库目录，在新目录中完整执行标准脚本。

下一步仍需在独立无开发环境 Windows 机验收正式标识、可见的安装向导及原生业务窗口。当前安装候选未签名。此次安装验收使用 G 盘测试数据，未访问工程 ODB 或启动求解。

## 2026-11-25 · 历史远端作业的目录与文件归属

原生文件浏览弹窗曾给子面板指定 720 DIP 宽，实际内容区仅有 498 DIP，列表和重试按钮右侧被裁切。改为填满可用宽度后，同一窗口中面板与内容区均为 407 DIP，重试按钮右缘位于可见区。使用正式概览页、弹窗和回环 HTTP，共通过 31 项离屏交互与尺寸检查。9 次目录请求核对了首次错误、重试、进入与返回、单文件与目录选择。工作目录模式只需关闭，已禁用文件确认。原始及最终测量见 `GPTWork/native-remote-browser-20261125/v3/ui-proof.json`、`v4/ui-proof.json` 和 `v4/verification.json`。

发现概览页打开历史作业目录、下载 STA/MSG/DAT 只传路径，切换到同路径的另一台服务器时存在误读。现从页面传作业编号，后台恢复作业对应的连接身份。目录读取与异步传输都在实际通信前核对，另一台机器时提示连接原主机与端口。作业下载的源路径须与已登记输出相符。首次列目录失败仍展示错误弹窗，提供重试。查看作业工作目录时用浏览模式关闭窗口。

生产后台与 WinUI 客户端通过真实回环 HTTP，在两台替身服务器同目录、同名配置下验证。先完成 A 作业，重开后台并连 B，作业目录请求拒绝，下载终态失败，B 的目录及下载接口均未被调用，本地目标保留原字节。连回 A 后返回 A 的文件字节。另验证同一请求重放、错误编号和操作、异步请求受理后切换连接等。控制面及传输专项 55 项、C# 主机集成回归 19 项通过。回执为 `GPTWork/job-output-origin-20261125/api-final.xml` 和 `host-full.xml`。本轮未连接物理 SSH 服务器，真实远端断网/指纹变化仍待相应环境。

## 2026-11-25 · 最终候选与安装验证

目录包、正式标识安装候选、专用测试标识安装器均使用已核对 GitHub 主分支的应用提交 `1fc22fd`。1692 个文件逐项校验，明暗主题队列表格的截图见 [TASK-004](TASK-004-ui-interaction.md)。旧版 `ee1f79f` 升级至该版本的 8 项测试全部通过，卸载后 16 项应用数据的内容摘要一致。测试登记与快捷方式已移除，自有进程全部退出。准确入口、包摘要及回执见[发布说明](../../05-development/RELEASE.md)和[安装实测](../../05-development/INSTALLATION.md)。新增后处理弹窗的可见窗口交互待解锁后继续。正式标识安装、独立目标机和异常远端工况仍待对应环境。

## 2026-11-25 · 手工合并停止与全量回归

手工合并在操作编号返回前禁用「停止」，收到后台受理回执时立即启用。发送取消后禁用重复点击，明确拒绝后允许针对同一操作重试；来自旧请求的晚到进度或错误不能改变当前操作。批量模式维持已有的提前登记停止意图。15 项离屏页面检查在可控应答时序下通过，包括 350 ms 的受理空档、恢复正在运行或取消中的操作，以及最终回执和迟到消息。13 项 C# 检查和页面接线用例另有通过回执。详见 `GPTWork/native-merge-ack-20261125/v1/page-proof.json`；以下是独立使用真实 Abaqus worker 的部分。

N06 使用隔离 G 盘目录里的三级有效重启动夹具，通过实际手工合并页面检查计划并运行。在专属 Abaqus restartJoin.exe 运行、页面显示 60% 时点「停止」，随后不能重复取消。后台记录 `87bb1a576024458583db9295bac49386` 确认为已取消且结果为空，界面显示「ODB 合并已停止」，打开及定位结果按钮均禁用。目标目录没有输出、备份或暂存目录，5 份源文件与测试副本前后 SHA256 相同，自有 worker 已退出。该项执行的是合并而非求解；原生页面在离屏窗口触发，7 项检查见 `GPTWork/native-manual-merge-stop-20261125/v1/verified.json`。

项目全量离屏回归在 11 月 24 日 23:55 启动，11 月 25 日 00:07 完成。1122 个测试与 9 个子检查通过，JUnit 的 1131 项均无失败、错误或跳过，用时 699.17 秒。唯一单独执行的是原生 Qt 启动测试，另行验证通过。解释器为本项目 .venv，临时目录、应用状态及绘图库缓存均解析到 G 盘。原会话 75154 正常退出，测试日志、命令、实际 PID 与 JUnit 记录为 `GPTWork/scoped-postprocess-20261124/regression-20261124-235553`。全量运行后针对 N06 的最后修复另计定向回归。

## 2026-11-25 · 运行范围、分组图例和代码检查

提交 `39564cd1ef444964714d7bb7425970b849f3753a` 已推送项目 GitHub。对应干净包为 `GPTWork/release-win-x64-b92a31121560/AbaqusTools`，未签名安装候选为 `GPTWork/installer-win-x64-c7434d4a8c32`。1692 个文件的大小和全摘要经过复核，15 项 XBF 与最终原生测试版本一致，包内后台通过 7 项依赖检查和正式客户端的查询与安全关闭。回执为 `GPTWork/release-scoped-39564cd-20261124/verification.json`。指定组的工程出图、实际视口取值、原生页面和结果导出见 [TASK-001](TASK-001-postprocessing.md)。

随后处理 README 开发检查命令报告的 9 项风格问题及图例模块的一个空行。修改限于导入块和 5 个由纯关键字构成的字典字面量，归一这些表达法后，5 份文件的语法树均与原版一致。两组 Ruff 检查及 39 项实际 HTTP、正式客户端、分组执行与图例测试通过。证据为 `GPTWork/scope-style-20261125`。旧 PySide 回滚入口在本机 Windows Qt 后端启动并正常关闭，单项用时 4.37 秒，回执为 `GPTWork/scoped-postprocess-20261124/native-qt-start/result.xml`。

## 2026-11-24 · 多模型参数对照与持久空组的发布候选

干净提交 `4d55265eedd17cf155f049ea565b49ac29594aa7` 由项目 `.venv` 调用 `packaging/build_release.py --no-restore` 构建。完整目录为 `GPTWork/release-win-x64-397d70dbcf93/AbaqusTools`。独立复核 1692 个文件的大小和 SHA256，15 项 XBF 与通过 148 项原生控件检查的开发版本逐字节一致，PRI 在内共 16 项界面资源齐全。包内冻结后台验证了 7 项依赖及 19 个 worker 脚本。正式 C# 客户端验证进程来源、资源和队列读取，回读 B 组发布记录、部分完成及取消状态后，确认活动列表为空并安全关闭。

Inno Setup 使用同一干净提交编译正式应用标识安装候选，路径为 `GPTWork/installer-win-x64-66c59ff3a8e2/AbaqusTools-0.1.0-win-x64-setup.exe`，构建回执及完整摘要见 [发布构建](../../05-development/RELEASE.md) 和 [安装说明](../../05-development/INSTALLATION.md)。独立核验记录为 `GPTWork/release-parameter-comparison-4d55265-20261124/verification.json`。该候选未签名，正式标识安装、无开发环境 Windows 及真实远端异常待验收。

GJA/GJB 的只读扫描、参数对照、离屏业务页 10 项保存/重试检查，以及解锁后的可见窗口待验项，见 [TASK-001](TASK-001-postprocessing.md)。以下版本的窗口身份、已验分支和待办对应记录时点。

## 2026-11-24 · 联合修复目录包、同负载安装验证与续接

应用、测试及 Wiki 已随提交 `ee1f79f5fa1fb6d3cd66cf783d042a734845c4ba` 推送，并以 `git ls-remote --heads origin main` 核对。完整目录 `15bec5c3e691` 和正式标识安装候选 `7f9e23f7bf10` 均由干净提交构建。1691 个清单文件逐项校验通过；6 份队列、重启动、合并、后处理与结果页 XBF 与原生开发验收版本一致。冻结服务及客户端检查、125 项跨模块测试和 78 项重启动相关测试通过。不同测试集合存在交集。更改后的 52 项文档导航通过。

包内实际启动 `AbaqusTools.WinUI.exe`，使用独立的 `GPTWork/native-queue-final-ee1f79f/profile` 打开作业队列。原生截图显示两表各 40 条样例，网格边界在序号、名称、路径和后续单元格连续对齐；正式作业暂停调度，状态栏为运行 0。复核时窗口 20189678，前台进程 70408，保留供查看。此前重启动及后处理的 app-v4 隔离开发窗口已正常关闭。安装检查使用专用测试标识，从 51cc69f 升级到 ee1f79f，8 项通过且保留用户数据。详细路径与摘要见[发布构建](../../05-development/RELEASE.md)及[安装说明](../../05-development/INSTALLATION.md)。

后续迁移优先处理旧版能在运行中追加对比组、取消当前组后继续下一组、清空等待组的功能。旧版在组开始执行时才读取最终参数；定位 `modules/postprocessor/batch_window.py`、`tests/postprocessor/test_groups.py`。新工作台的整批操作已有统一色标与结果发布，分组队列还需对接后台持久化、组级取消及失败续行。无 SDK 目标机及远端异常/GPU/MPI 仍需对应环境。完整逐页边界见[原生验收](../../06-testing/NATIVE_ACCEPTANCE.md)。

## 2026-11-24 · N05 重启动依赖的拒绝与纠正

原生窗口重现了旧版 `cube_r2` 选择自己的 ODB 后写入循环并把作业标成「运行失败」，随后修正请求被状态限制拒绝。现在正式队列命令在同一次加锁事务里验证拟保存的链，写入前识别自引用、间接环、前置歧义和路径错误。重启动页只提交前置路径，旧版未派发的依赖校验失败可单独改正。候选确认和草稿入队也使用前置链校验。旧 PySide 队列编辑先在副本上验证，再接受新的设置。详细条件见[本机队列与重启动编辑](../../03-features/LOCAL_SCHEDULING.md)。

原生复验在 G 盘既有隔离记录上完成。从旧版的坏记录把前置改回 `cube_r1.odb` 后，作业恢复「待运行」，循环数为 0。再次提交自引用，页面显示「重启动依赖未保存」，原有 r1 依赖和有效状态保留。定位到正式队列显示 3 个待运行、0 个运行。回归首轮发现重启会把未派发的旧坏记录投影为 `scheduler_state=FAILED`，已按旧校验提示、实际错误依赖和运行痕迹联合判断，并复测了旧记录修复与真实失败保护。54 项 HTTP、调度和界面接线回归通过，37.18 秒，证据 `GPTWork/n05-restart-edit-20261124/fixed.xml`。未为此项运行求解。

最终复核包含上述 54 项，并加入两项旧前置标识缺失及目录不符的修复用例、一项 PySide 离屏窗口拒绝自引用和纠正旧记录的用例。57 项通过，53.06 秒，证据 `GPTWork/n05-restart-edit-20261124/reviewed.xml`。批量确认按本次实际加入的条目一次构造依赖图，普通草稿入队和仅修改资源参数跳过此步骤。

随后发现旧坏记录可以借「重新排队」恢复到待运行，再被调度器把自己的现有 ODB 当成外部前置。现已在重新排队和本机派发入口接入同一依赖校验。隔离测试用替代执行器验证自环进入「等待前置」且执行器调用次数为 0。包含完整本机调度回归的最终结果为 78 项通过，64.34 秒，回执 `GPTWork/n05-restart-edit-20261124/final.xml`，会话 14748 退出 0。

## 2026-11-24 · 队列表格进入完整目录与安装候选

从已推送的干净 `51cc69f` 执行 `packaging/build_release.py --no-restore` 和 `packaging/build_installer.py`（版本 `0.1.0`），使用项目 `.venv` 和 G 盘临时目录。构建会话 4416 退出 0，完整目录为 `GPTWork/release-win-x64-7857f4955208/AbaqusTools`，正式标识安装器在 `GPTWork/installer-win-x64-898e84573199`。清单包含 1691 个文件，核对 16 项 WinUI 资源及全部文件摘要通过。包内队列表格、页面 XBF 和 PRI 与已实际操作的开发输出一致，重新编译后的应用 DLL 摘要有差异。

包内 `--check-bundle` 的 7 项依赖检查通过。由本提交构建的 C# 主机使用 `--launch-bundle` 和 `--execution-options`，验证后台身份、资源和队列读取、参数预览/入队、编辑保留、复位和空闲退出。两个检查进程均退出 0，独立服务描述符已移除。回执 `GPTWork/release-table-audit-20261124/verification.json` 保存命令结果、资源清单、程序与安装器摘要。GitHub `main` 经 `git ls-remote` 实查指向完整提交 `51cc69fff9d2a593b40228c22be1f584afab30f3`，此提交树含根目录 README 和 `docs/repowiki` 的 7 份 Markdown 文档，其中包含使用手册与开发交接入口。

同负载的安装生命周期已在本机通过。用干净 `06d6a51` 的 `packaging/build_installer.py --version 0.1.0 --test-id fa0dbad4b19e` 从 `7857f4955208` 编译测试安装器 `GPTWork/installer-win-x64-53afacff5456`，126196054 字节，SHA256 `fc81de417cc4c3b677e7e81ef2976b2ec194c132ac648008bc8783d2d56b49d5`。测试安装器和正式候选均包含 `51cc69fff9d2-5a3d1605e39d` 负载，文件数、来源提交和清单摘要一致。运行前确认该测试标识无登记、无快捷方式。`packaging/verify_installer.py` 使用 `c5a8e5525348` 作为旧安装器、`53afacff5456` 作为新安装器及 `release-table-audit-20261124/host/ControlPlaneHost.Tests.exe`。`--legacy-old` 仅按旧版库存核验 `6b4ade1`，新版需通过全部 16 项界面资源检查。

会话 43904 退出 0，`GPTWork/installer-lifecycle-f59eb537070a/verification.json` 记录 8 项通过。覆盖拒绝陌生目录及目录链接、中文空格目录安装、活动后台阻止升级和卸载、空闲退出后升级和快捷方式切换、安装后客户端读取资源与队列并退出、卸载清除登记和快捷方式。升级前 1 个、卸载前 14 个隔离数据文件在对应操作后 SHA256 一致，测试安装目录最终仅留用户自建样本。强制收尾和遗留自有进程均为空。本次未启动求解，测试目录中无 ODB。

正式标识安装器签名状态为 `NotSigned`。正式标识实际安装、无 SDK 目标机仍待验。后续原生检验请标明使用的完整包或开发输出，并按各页面任务回执追踪。安装文件、摘要及使用步骤见[安装说明](../../05-development/INSTALLATION.md)。

## 2026-11-24 · 桌面通道恢复，完成部分原生验收并修复队列表格

CUA在成功截图后可正常点击和输入。原先连续输入失败属于历史阻塞，当前目标继续进行。F021目录草稿/索引隔离、侧栏刷新、实际CSV导出、显式切换、非法目录防旧操作、真实Excel预览及完整剪贴板、空闲退出已补验，准确范围见[TASK-001](TASK-001-postprocessing.md)顶部。用户新反馈的队列表头偏移和浅色行列线已实现，110项生产控件通过，实际候选页点击、等待/刷新及窄窗口滚动通过，见[TASK-004](TASK-004-ui-interaction.md)顶部。

最新开发窗口142444/9575816保留，监视52656等待退出；原0aba前台139280通过原生关闭退出0、监视11331已结束。完整包0aba与安装9a仍是旧应用负载1d3，不包含本次新增表格，不能混称最新界面候选。没有重算已通过三级链、没有触碰G:\Job原件、没有在C盘放ODB。

完整迁移尚未完成：正式业务队列/日志/服务器表单/复杂草稿/后处理弹窗、导出取消等剩余原生分支、真实远端异常/GPU/MPI、无SDK目标机及负责人功能对等确认继续保留。README/RepoWiki持续维护，不能把本次局部通过写成全部交付。

## 2026-11-20 · 恢复后的验收阻塞复核

用户此前恢复验收后，N08未提交目录保持123、显式读取新目录显示999已有真实截图/确认，这是有效局部进展。随后桌面输入障碍仍在恢复后的连续三轮出现：输入准备轮点击失败、首次续接重新绑定当前cua_repl后截图超时及点击失败、本次续接点击已选CSV仍失败。最近两次续接没有新增功能或通过项，不能把重复状态检查或等待聊天称为活跃计算进展。精确回执为GPTWork/native-result-context-desktop-20261119/resumed-blocked-audit-20261120.json，最新人工问题见[TASK-001](TASK-001-postprocessing.md)顶部。

完整目标保留：八页/四组菜单/日志选区/取消关闭等原生业务尚未验完；当前远端未连接，剩余SSH异常及GPU/MPI需要对应资源；用户暂无无Python/.NET SDK目标机，最终对等确认亦未完成。README、仓库RepoWiki和应用实现已上传GitHub，已有全量回归及包内检查不能替代这些门槛。没有可通过重复构建、模拟或重跑已验算例补齐的原生证据，不擅自切默认入口或移除PySide6。

准确续接：窗口7078082/前台234192及后台219004/227524实查仍在；保持该独立G盘测试实例，不重启，不干扰用户操作。下一步依赖已有人工问题的反馈或桌面输入恢复；其后按[原生验收步骤](../../06-testing/NATIVE_ACCEPTANCE.md)继续，环境缺口按原要求保留。没有生产源码改动、求解或ODB搬移。本次为验收受阻，未宣称目标完成。

本轮文档导航52项通过（1.09秒，GPTWork/resumed-blocked-docs-20261120.xml），git diff --check通过。未重复全量自动回归、发布构建、SSH传输或三级模型计算；功能定位和实现契约未改。

## 2026-11-19 · 完整验收阻塞核对及回滚入口补验

上一目标轮属于实际进展：当前源码全量1085项及9项子检查完成，交接记录已随58d59bb推送并核对远端。本轮按完整目标重新核对八页/菜单/状态栏、性能与界面、旧数据、发布目标机及README/RepoWiki，不以已通过的自动检查缩小完成范围。

桌面再次实查仅返回旧隔离窗口9249544（前台9528，queue-dialog-native-20261119）；计算资源页可读，正式队列0、远端未连接、控制面已连接。使用已读文档的桌面API点击当前观察中的“作业队列”仍报`coordinate input geometry is unavailable`；刷新后仍停在计算资源页。重新列举并绑定同一窗口，激活再报`failed to activate captured window`。没有使用其他系统输入方式绕过，也没有重开窗口。此为此前表单/队列、结果浏览两轮已记录的同一桌面输入障碍，连续至少三轮仍无法完成鼠标/选区/视觉验收；不是正在运行而尚未完成的测试任务。

对最新前台212240消失补做只读检查：application.log仍为0字节，Windows Application日志在本日14:15之后的1000/1026查询返回NoMatchingEventsFound。没有证据识别退出原因，也不能将无错误事件当作正常关闭证明。后台219004（创建1795069000.5883832）和227524仍在，旧9528创建1795060504.5837119；本轮均未终止。原始模型未改、未求解、未创建或移动ODB。

独立补验保留的Qt回滚入口：项目`.venv/Scripts/python.exe -X utf8 -m pytest tests/submitter/test_native_window_startup.py -q --basetemp=GPTWork/native-rollback-current-20261119/pytest-temp --junitxml=GPTWork/native-rollback-current-20261119/results.xml`，1项通过，9.25秒，原会话85097退出0。TEMP/TMP及两个应用数据目录显式设在该G盘工作区，实际temp路径已核对；测试构造真实Qt主窗口后正常退出，不代表WinUI八页业务通过。本轮没有应用源码改动或再次打包。

当前真正的续接条件是桌面输入恢复或人工协助完成已列明的原生验收；现有远端未连接，剩余真实远端检查需要用户在应用登录及对应测试资源；用户此前明确暂无无Python/.NET SDK的Windows目标环境。README、仓库RepoWiki和开发交接已上传GitHub，但发布负责人功能对等确认和目标机门槛仍未满足。现有证据下可独立完成的自动回归及回滚启动均已完成，不能用重复构建、模拟检查或再次运行同一算例替代剩余要求。

准确续接：整体状态为验收受阻，完整目标保持不变。恢复后先核对实际窗口/版本及后台身份，再按[原生验收步骤](../../06-testing/NATIVE_ACCEPTANCE.md)继续CSV目录提示、队列15秒多选/扫描按钮、服务器表单和其余页面；不要直接复用已消失的2164996，也不要重复发送尚未答复的人工问题。当前仍未切换默认入口或删除PySide6。文档导航52项通过（0.41秒），git diff --check通过；回执集中在GPTWork/native-rollback-current-20261119，实际Git核对写入verification.json。

## 2026-11-19 · 当前源码全量自动回归完成

针对上次4cb0503全量检查后42个应用文件的改动，在干净2343765（应用负载1d3c981）执行一次全量自动回归：`python -X utf8 -m pytest tests -q --ignore=tests/submitter/test_native_window_startup.py --tb=short --basetemp=GPTWork/result-full-regression-20261119/pytest-temp --junitxml=GPTWork/result-full-regression-20261119/results.xml`。解释器为项目`.venv/Scripts/python.exe`，TEMP/TMP、两个应用数据目录及绘图库缓存均显式设为G盘隔离目录，Qt使用offscreen。

原会话98987退出0：1085项测试及9项子检查通过，840.76秒；JUnit记录1094项、0失败/错误/跳过。日志和XML位于GPTWork/result-full-regression-20261119；核实166852/155748均已结束，没有因等待而重复启动。单独的原生Qt启动用例本轮未执行；既有旧版启动通过不转写为当前版本通过。自动回归不替代WinUI业务页鼠标、选区和视觉验收。

同时再次核对用户要求的队列局部刷新：生产列表按ItemId保留对象，仅通知变化字段；页头/按钮仅写变化值，后台自动扫描不切换手动扫描按钮状态；名称规则重新对照Abaqus 2025原厂文档，两个GJA-8+2名称不应判非法。本轮无需重复改写已实现逻辑、重新求解或重建同一应用负载。既有100次更新的控件证据和业务待验范围见TASK-004。

更新交接文档后，文档导航52项通过（0.97秒，GPTWork/result-full-regression-20261119/docs.xml），git diff --check通过；本轮仅追加核对记录，无应用源码变更。

准确续接：结束后实查旧前台9528仍为queue-dialog-native-20261119；新前台212240已不存在，原因/关闭过程未观察，不能记录为正常关闭通过。其后台219004和子进程227524仍在，创建时间与原回执一致，未终止或重开。旧CSV人工问题尚无答复，不再假定2164996窗口仍可操作。继续前先核对当前窗口与后台身份；保留全部测试产物、已有配置及用户进程。

## 2026-11-19 · 新版原生目录加载与验收接续

同一0aba完整包新窗口2164996已在用户桌面实际加载结果浏览4范围节点；前台212240/后台219004和独立G盘profile已核对。鼠标/激活仍失败，已请用户核对CSV与未提交根目录提示，窗口保留；两个合法加号候选和导出目录已备好，未求解。准确身份、回执与唯一待反馈问题见[TASK-001](TASK-001-postprocessing.md)顶部。新增[八页原生验收步骤](../../06-testing/NATIVE_ACCEPTANCE.md)，不把准备或无障碍文字观察记作完整交互通过。

## 2026-11-19 · 继续结果浏览优化

F021的XLSX内存和目录草稿隔离修复已随1d3c981推送，干净完整0aba6269fe34/安装9a463a0e6dc8已生成，全摘要/包内依赖与11项冻结HTTP通过。新原生窗口无法定位，自有隔离前台按身份收尾、后台idle退出0；不计原生正常关闭或布局通过。当前回执与完整过程见[TASK-001](TASK-001-postprocessing.md)顶部；本轮未重做旧安装生命周期，原生及总体迁移仍未完成。

## 2026-11-19 · 最新队列负载完整打包与安装生命周期

上一轮6b4ade1a3ae0fffb2b45c7bc051e56a4e2971456已实际推送，属于进展；本轮将其页头/按钮定向更新与此前传输观察修复纳入干净完整目录GPTWork/release-win-x64-e658a77e8d53/AbaqusTools。1689清单文件（连清单1690）、19worker、15应用资源，清单SHA256为46524e417dbaf4986a51e37ef53f0dd4fec08905d5f74b46fa68fbd9931b4fb2；全摘要与包内探针queue-targeted-bundle-probe-20261119/bundle-probe-9_1333gl通过。完整构建40120退出0。

正式标识安装候选GPTWork/installer-win-x64-1fff69dedb9b/AbaqusTools-0.1.0-win-x64-setup.exe，126161101字节，SHA256为c6c996022ac657380dec3037501faf5e8fa831dfe4deae2bb5146b4bfb3e01ac，实际签名状态NotSigned；源码/构建器均为干净6b4ade1，未将正式标识安装到用户目录。新测试包c5a8e5525348与正式候选负载标识同为6b4ade1a3ae0-46524e417dba；旧测试包520eabb37f44为e422负载，两者使用独立AppId尾缀fa0dbad4b19e。三次编译39935/86597/49575均退出0，不修改既有候选。

扩充packaging/verify_installer.py：user_data_hashes记录隔离控制面实际生成的数据库及其他数据文件，升级/卸载前后核对完整清单和摘要；verify先运行正式C#检查器的纯状态检查，避免权限不符的临时构建目录导致安装中途才失败。本轮只修改验收工具和文档，未改变生产安装模板或应用负载，不为文档重复打包。

第一次验收97321在GPTWork/installer-lifecycle-196971a98c8c完成陌生目录/目录链接拒绝、初装全摘要和活动后台拒绝升级/卸载，随后从pytest私有目录启动C#检查器遭WinError 5。失败回执保留，不能计完整通过；finally按捕获身份终止自有后台156864/11252，remainingOwnedPids为空。将检查器重新构建到普通目录GPTWork/installer-lifecycle-host-20261119（0警告/错误），34项预检查实际通过。核实测试标识/绝对目录/安装清单/无活动进程后，仅完成该失败测试原定卸载，67536退出0，failed-uninstall-verification.json证实用户文件、3个数据库/旁文件保留、测试登记移除、无强制收尾/残留；失败现场、日志及目录链接保留。

第二次94959退出0，GPTWork/installer-lifecycle-aa87c2237002/verification.json为verified，8步通过：陌生目录与目录链接拒绝、初装全摘要、活动后台阻止升级/卸载且不终止后台、正常idle退出后升级保留旧负载/用户文件并更新快捷方式、安装后正式主机资源/队列API与正常退出、卸载去除已登记程序/入口、实际数据摘要保留。升级前1个数据库不变，卸载前14个数据文件（含队列/通知/合并/批量/远端库和旁文件）均保留；forcedCleanupPids、remainingOwnedPids为空，registrationRemaining=null。仅正常卸载登记的测试程序文件，未递归清理历史资料；卸载日志目录非空145对应有意保留用户文件，最终退出0。

缺检查器的负向预检也通过，GPTWork/queue-release-lifecycle-20261119/preflight-verification.json确认未新建生命周期目录/登记/快捷方式。最终文档导航与安装清单71项通过（1.98秒，GPTWork/queue-release-final-20261119.xml），ruff及git diff --check通过；汇总工具再次核对完整清单/正式安装器摘要和卸载后的14个数据文件。没有启动求解、移动ODB或打开新业务窗口；原9528及已登录227820仍在原路径，不能称其已运行新e658。整体汇总及实际提交/远端核对保存在同目录verification-summary.json。

准确续接：上述构建/安装/验收会话均已终态，测试后台无残留，原表单/候选确认仍待用户反馈。新完整e658和正式候选1fff可供后续原生验收；安装生命周期已补齐本机新负载范围，不再重复这一轮。继续8页真实交互、SSH异常/远端任务、更多工程/GPU/MPI及无SDK目标机；保留PySide回滚和当前SSH窗口，总体迁移未完成。

## 2026-11-19 · 远端传输状态观察修复

本轮源码已提交推送5e4ebbb4c5bb7c22d71f8c88cabb14363473d2f4。干净完整e42230b93c6d含1689清单文件/19worker/15应用资源，完整摘要与包内探针通过；安装候选6126fe1ff978为126156314字节、NotSigned，未安装。清单SHA256为13f03ce0386f72123c654305a88d9a75d4b05282998edd9657f44f8755fca692，安装器SHA256为f6e42ea6c32ba43610f0a0ca0d6e873dbddce1c58cf0f107dc79dfffbc32caeb。汇总GPTWork/remote-observation-delivery-20261119/verification-summary.json；构建71574和安装编译86084均退出0，不重做原始求解/SSH传输。两项Python测试文件ruff最终通过（首轮仅新增导入需换行排序）。

上一轮e81fcb5f99cedb7ead531a906ee6a529c3aef0bd已推送并核对远端，属于实际进展。本轮处理资源页曾出现的“后台传输状态读取失败：The operation was canceled.”：源码中三个状态GET将10秒响应限时也用于等待连接，而后台冷启动另允许25秒。新增生产C#客户端检查，持有连接门10.4秒即复现旧行为，remote-observation-before-20261119会话61751退出1，错误State-read deadline expired while only waiting for backend readiness；没有启动后台或求解。

ControlPlaneHost.ReadRemoteStateAsync为服务器快照、活动传输列表及按ID查询分离30秒连接准备/10秒响应预算，内部超时返回REMOTE_STATE_TIMEOUT，外部取消仍为取消。ComputeResourcesPage保留原传输ID，切页只取消观察，重进先按ID查询终态；临时读取失败显示待确认并由原10秒定时器/主动刷新重查，不自动重新提交。明确拒绝创建、实际传输失败和后台旧记录不存在分别显示；无法确认时不虚构成功/失败。没有变更远端登录、密码、后台传输算法或HTTP协议。

生产客户端6项检查已通过，remote-observation-fixed-20261119会话79699退出0；三个读取等待准备、HTTP超时分类、调用者取消及后续读取恢复。真实HTTP/替身传输集成首轮3通过/1失败（remote-observation-api-20261119.xml，会话44130退出1）：新增Python用例漏导入json_response，修正导入后单例通过，transfer-observer-cancel-fixed-20261119.xml为1通过/4.51秒。该例验证生产C#取消进度观察后原后台仍仅有一个running传输，释放替身后succeeded；不等于真实SSH断网或原生切页验收。此前37项shell检查通过；本轮新增页面接线约束随最终回归复核。

开发发布remote-observation-native-20261119首次构建通过（会话88677退出0），随后补充明确创建拒绝的错误分支；最终生产构建会话7661退出0、0警告/0错误（23.13秒）。最终文档/shell/传输API/慢资源快照99项通过（9.99秒，会话85029，remote-observation-final-20261119.xml）。原表单/队列确认问题尚未收到答复，窗口9528和已登录227820保留；不重复登录或关闭其后台。准确续接点：本轮构建和检查均终态，继续最新安装负载生命周期及原生业务；新e422已含修复，旧555b/9f不含，不能提前认定原生切页通过。文档收尾提交与远端核对另记本地Git回执。

## 2026-11-19 · 真实合并进程存活时的后台崩溃恢复

批量场景也已补验：同一工具新增--later参数，使用既有cube_base/cube_r1/cube_r2真实三级小模型，正式结果图和批量API提交两个阶段。第一阶段82%时暂停自有校验128728，强制结束后台229512；恢复后台187772显示批次suspended、原单步ODB_MERGE_INTERRUPTED。显式继续后批次failed/ODB_BATCH_FAILED，完成0/2，第二阶段childOperationId为空，无结果发布；原校验此时确实仍存活，同请求未重放。恢复校验后退出120，第三次11120仍恢复同一失败批次和单步记录；两个恢复后台均idle退出0，无记录进程残留，来源全摘要不变。会话28532退出0，回执GPTWork/real-batch-backend-crash-453005f06383/verification.json。未重新求解。

保留未命中故障时序的一轮：real-batch-backend-crash-7217cd20dc0d中小模型校验187600在调用suspend前已自然结束，脚本NoSuchProcess，不能计崩溃通过。随后读取原任务确认为succeeded/2阶段完成，后台177972经idle关闭，221944等后代结束、来源不变，missed-interruption-cleanup.json确认终态后才再次测试。将暂停动作前移到已核实后代/可执行文件/工作目录后立即执行，防止遍历父进程耗尽短校验时段，才得到上述4530成功回执。

上一轮修复/测试/文档提交属于实际进展，44e05c06487e937906508ad719792670bd793d95已推送且本地/远端一致，回执queue-dialog-delivery-20261119/git-verification.json。本轮补验此前尚缺的F013真实后台崩溃，并未更改生产算法、恢复规则或重建完整包。

新增packaging/verify_real_merge_backend_crash.py，以555b完整包和既有GPTWork内GJB-15_U40D/U100D副本为输入、cube_base副本作为旧目标。核对来源/输出/TEMP/TMP均在G盘。执行命令：项目.venv Python运行该脚本，参数--bundle GPTWork/release-win-x64-555b572ccbfe/AbaqusTools、--original GPTWork/merge-real-fv8_supj/inputs/GJB-15_U40D.odb、--restart GPTWork/merge-real-fv8_supj/inputs/GJB-15_U100D.odb、--existing-result GPTWork/three-restart-9ae3bd6cf4e9/cube_base.odb。普通读取旧副本被ACL拒绝，提升只读访问后核实存在；未改权限或将文件移动到C盘。

会话40726退出0，回执GPTWork/real-merge-backend-crash-9597d1bc621d/verification.json为verified。实际先执行restartjoin，到82%核对阶段识别自有SMAPython161188（进程身份与独立暂存脚本均保存），短暂停住以固定时序，再强制结束自有后台179304。进程161188确实存活，新后台193144替换过期描述符、恢复同一failed/ODB_MERGE_INTERRUPTED记录，retryable=false、result=null；重复同请求未重放，只有一个工作区、旧目标不变。恢复161188后其退出码120；不称校验成功，不从残留ODB推定成功。全部已记录后代结束后193144经idle协议退出0。第三次225532仍恢复同一中断记录，经idle退出0、描述符移除；remainingOwnedPids为空。三份来源和旧目标SHA256不变，未发布结果；3.7GB左右中断工作区保留，未清理历史文件。

本轮已分别证明真实单步和真实小模型批量在校验阶段的后台中断保护；任意求解进程恢复、其他中断时机与原生页面交互不据此扩展。旧表单/队列窗口9528及已登录SSH窗口227820仍保留，未重复询问登录。准确续接点：本次测试没有待轮询进程；继续其他未验业务，接收已发出的表单/候选等待确认。单步恢复/文档66项通过（24.54秒，会话77602，real-backend-crash-regression-20261119.xml），批量/最终文档69项通过（32.66秒，会话37258，real-batch-crash-regression-20261119.xml），两组均含同一51项文档检查，不相加声称135项独立测试。新工具与文档随本轮提交推送，准确Git结果另记本地回执；不因验收工具/文档追加重建9a09972完整包。功能索引、安全合并说明、ADR0006及旧批量草稿过期说明已同步。

新增工具的ruff检查最终通过。首轮仅报导入排序I001和未用返回变量RUF059，整理导入并将未用值记为下划线后通过；未改变已验收的执行行为。git diff --check无空白错误，ADR文件的LF/CRLF提示不影响内容。

## 2026-11-19 · 表单与队列修复完整候选

9a099728b97da27a5669bf550fa6edfc4a6662f2已提交推送并核对远端。干净完整555b572ccbfe及安装候选9f4880b493e0包含本轮服务器表单、队列定向刷新/选区、官方名称与Windows字面传参修复；54项控件、211项回归、全文件摘要/15应用资源/19worker、包内依赖和冻结候选API通过。安装器未签名、未安装；原生窗口确认尚待反馈，不扩大为八页完成。准确摘要、产物和保留窗口见GPTWork/queue-dialog-delivery-20261119/verification-summary.json及[TASK-004](TASK-004-ui-interaction.md)顶部。冻结API后台219864已经idle关闭，无新求解；开发验收9528与旧已登录227820窗口保留。以下版本及窗口描述均为历史阶段，当前以本节和CURRENT_STATUS为准。

## 2026-11-19 · SSH真实传输完成，续修服务器表单及队列

SSH修复已提交并推送e78fa5e53288dea95e21e5e36eb200554257eae9。干净完整包GPTWork/release-win-x64-2c18c11259b2/AbaqusTools含1688清单文件、19worker和15应用资源，全摘要与包内依赖通过。包内诊断见ssh-fixed-bundle-probe-20261119/bundle-probe-n2kvvrb3/verification.json。正式安装候选installer-win-x64-967f065cfdd7为126137963字节、未签名、尚未安装；该负载没有重做安装生命周期。汇总ssh-fixed-delivery-20261119/verification-summary.json。

用户再次登录新包并确认已连接，CUA核对5379070在线。生产冻结后台的10个真实传输操作通过：中文空格路径上传/下载摘要一致、禁止覆盖两向拒绝、允许覆盖两向成功、同请求不重复、32MiB上传取消无最终/临时残留、范围外路径拒绝、32MiB下载在3%取消且保留旧目标并清理临时文件。回执ssh-transfer-fixed-8bd4b86f8d98/verification.json及download-cancel-verification.json。服务器两个合成测试文件保留，未下载ODB、未启动远端求解，不触碰服务器已有计算。

旧前台203708已结束但退出原因未证实，旧后台194292/190748经空闲协议关闭；native-ssh-20261119内回执确认描述符移除、日常两份JSON未变。不能将此称为正常UI退出验收。新已认证前台227820、后台135288及197572保留，profile为native-ssh-fixed-20261119/compute-resources；不要重复要求登录或强关此会话。资源页启动时曾出现传输状态读取取消提示，登录后消失，该瞬时超时尚未单独修复。

本轮新增表单右侧截断/等高、队列自动刷新丢选/按钮闪烁及加号名称误拒问题，改动和验证见TASK-004顶部。当前旧完整2c18仅含SSH修复，不能称为含新UI修复；原生业务核验与新交付正在继续。以下各节为历史现场，进程与版本以本节及CURRENT_STATUS为准。

## 2026-11-19 · 真实合并异常通过；SSH下载缺陷修复中

用户已在旧完整包隔离窗口完成登录，并明确回复“已连接”。CUA确认7096140显示计算节点01在线、64线程/159.9GB、Abaqus可用，主机指纹匹配。前台203708、后台194292/190748仍保留，profile在native-ssh-20261119/compute-resources；不是等待登录状态。真实API读取D:\Abaqus_Cal成功（20条目录项），上传63,488字节中文空格文件成功，但下载在100%后失败：`下载文件失败：[Errno 9] Bad file descriptor`。现场GPTWork/ssh-transfer-b1a0b0448869/operations.json，服务器仅新增`D:\Abaqus_Cal\codex-transfer-a5b395484d95 传输验收.txt`测试文件，保留不删除。未下载任何ODB或启动远端求解。

根因是download_file对只读临时文件句柄fsync，Windows报EBADF。改为r+b并在同步后再次检查取消；同时修复上传先remove旧目标导致覆盖失败丢失旧文件、禁止覆盖时POSIX rename/本地replace绕过同名保护，以及管理器在实际发布后误标取消。Windows SFTP不支持POSIX扩展时调用同一认证会话的File.Replace/Move，不收集密码。新增11项定向测试通过（4.94秒，ssh-publish-fixed-20261119.xml），包括真实PowerShell覆盖、特殊路径与锁定失败；初次File.Replace传$null被Windows PowerShell转为空字符串，改为[NullString]::Value后通过，保留初次失败回执。初轮46377已退出1（20通过/1项上述空参数失败），修复后的78项文档/连接/文件发布检查通过（80.69秒，59750退出0；ssh-final-regression-20261119.xml）。需要构建新完整包，重新在应用登录后验下载/覆盖/取消，不能将源码通过写成包内已修复。

真实合并异常验收工具packaging/verify_real_merge_interruption.py使用G盘既有GJB副本，没启动求解。最终GPTWork/real-merge-interruption-74bb9bec2c53/verification.json通过：校验阶段观察到真实SMAPython进程后，分别走正式取消API及终止精确拥有的校验进程；状态分别cancelled/failed、result为空，旧目标及源摘要不变，无残留临时发布物。两次后台启动后恢复原两个终态任务，不重放；自有后台均正常退出。测试会话58635已退出0。

首轮GPTWork/real-merge-interruption-543c5f0bb5c9不算通过：工具错误匹配源脚本名validate_odb_merge.py，实际暂存名为validate_joined_odb.py且参数是相对路径，未及时介入，合并正常成功。98498退出1后核验原任务终态，按空闲协议关闭59192，源摘要未变；failure-followup.json记录。修正定位后才开独立第二轮，旧结果保留。

准确续接：相关检查均终态；提交源码后构建新完整包；不修改已打开旧包或偷取凭据。新窗口准备好后请用户在应用重新登录，继续实际传输和远端功能。整体迁移保持未完成。

## 2026-11-19 · 用户授权的三级重启动通过，真实SSH等待应用登录

用户回复：“ssh是192.168.1.202，暂时没有连续三级重启动，你可以创建一个简单的进行计算并测试此功能，三也暂无”。此授权仅用于G盘新建隔离模型，不修改或求解G:\Job原模型；无开发环境Windows目标机暂不具备。既有服务器配置“计算节点01”已保存用户名、端口和主机指纹，采用用户名/密码登录；不在报告或聊天中收集密码。

新算例GPTWork/three-restart-9ae3bd6cf4e9：1个C3D8实体单元，线弹性立方体E=1000、泊松比0.3、边长1、NLGEOM=NO，三个连续作业cube_base→cube_r1→cube_r2；轴向位移依次0.01/0.02/0.03，1 CPU，每步4增量。侧面约束只消除刚体运动并允许泊松收缩。生成/求解脚本GPTWork/verify_three_restart_20261119.py。89086已退出0，三个STA均明确成功。solve-receipts.json记录命令、父作业及进程身份；不只依据退出码判断。

正式客户端测试CheckBatchApi新增可选topology=sequential，原兄弟分支方式保留。构建零警告零错误，输出GPTWork/three-restart-client-20261119。GPTWork/verify_sequential_batch_20261119.py调用当前冻结完整包c6999a8e1c8e，先base+r1再使用实际中间结果+r2；2步/10帧和3步/15帧全场/历史回执通过。两次启动203016和221036均空闲协议正常退出0、描述符移除；同批次和两个子任务身份、输出与回执摘要在恢复前后完全一致，三个来源SHA256不变。证据GPTWork/sequential-result-batch-0983d4f23773/verification.json及processes.json。

独立只读检查四个ODB（3来源+最终结果）通过：Load1/2/3各5帧，步时间0/.25/.5/.75/1，累计起点0/1/2，末位移0.01/.02/.03，总反力和S33依次10/20/30，历史各5点。回执source-content-verified.json。检查脚本前两次失败分别是TOP在实例层（不是装配层）、numpy.float32不能直接序列化，已修正；一次命令行检查猜错结果文件名且中文经bat编码损坏，改为从实际合并回执生成UTF-8清单content-inputs.json，未移动ODB或重复求解。source-content.json是不完整失败文件，不能作为通过证据。

SSH握手通过，指纹匹配，未认证：GPTWork/ssh-readonly-probe-20261119.json。当前窗口7096140来自完整包计算资源页，profile为GPTWork/native-ssh-20261119/compute-resources/profile；前台203708（created=1795057059.272467），后台194292（1795057059.5873792）、子190748（1795057059.5910633）。进程身份在processes.json，窗口保留等待用户登录。CUA读取配置/资源页通过；点击行先遇到动态元素缓存失效，再按新树定位报coordinate input geometry is unavailable。已请用户选计算节点01→连接，在应用内输入密码并报告状态；不能从握手通过推定登录成功。

本节覆盖下方历史“尚未收到资源”“禁止新算例”的当时状态。准确续接：三级求解/串联合并/正常后台重开已通过，所有求解与合并句柄终态，不重跑相同模型。等待上述隔离窗口登录后，从同一后台读取连接、目录并验传输；不从日常配置取密码。无开发环境目标机暂无，原生完整业务、真实worker中断和GPU/MPI仍待；不将简单模型通过描述为全迁移通过。

定向回归96项通过（34.08秒、31469退出0），包括文档导航、独立结果图、重启动结果计划和持久批量任务，回执GPTWork/three-restart-regression-20261119.xml。最终只读后源/输出/回执摘要仍不变，求解154288/24816/229148及合并后台203016/221036均按创建时间核对结束，见sequential-result-batch-0983d4f23773/final-readonly-check.json。本轮仅扩展验收入口和证据文档，未改变合并生产算法或重新打包；Git核验记录存于同目录git-delivery.json，生成前不推定已推送。最新服务器快照仍disconnected，无错误，登录请求继续等待用户。

## 2026-11-19 · 侧栏修复进入完整目录与安装候选

收尾文档导航49项通过（docs-final.log，0.09秒），git diff --check通过。最终文档提交/远端核验回执位于GPTWork/sidebar-release-verification-20261119/git-delivery.json。已请求后续真实验收可用的SSH配置名称、非C盘连续三级ODB目录和无开发环境Windows机器；尚未收到资源信息，不假定外部环境已具备。

从干净且已推送的dd5fe12290d6b579ae1145dd03e6db3e8de2123d构建完整目录GPTWork/release-win-x64-c6999a8e1c8e/AbaqusTools，构建句柄29868退出0。包含8ac63ac的标题按钮/树缩进/中文目录说明；1687清单文件、19个worker、15项应用XBF/PRI，含清单357546657字节，全摘要与文件集合检查通过，无ODB/INP/PySide6/虚拟环境混入。清单SHA256为3b35fc80186e9ddce3df8386264b0b3825906c53e2c4c8b1cf28c7b798e815fc，WinUI DLL为ade04cc4679588c533c4aa4402bb4a5b4858473941ccab6f19765f62a273c9e6。inventory.json及汇总位于GPTWork/sidebar-release-verification-20261119。

包内--check-bundle退出0，bundle-probe-_de384qw验证defaults、worker-assets、GIF、Agg图表、xlsx-preview、SSH加密依赖、Qt-free。仅依赖诊断，未连接SSH或调用求解。

正式标识安装候选GPTWork/installer-win-x64-d7c766a02a78/AbaqusTools-0.1.0-win-x64-setup.exe，126128448字节，SHA256 bd76f0afec0953ce58e6a55dc65f3ac93a8b3f6d976e3febcbc5ce66f4263a91，NotSigned，正式身份未安装。同负载测试身份e8cf272edafb（SHA256 c86c930303e7a00ccc3f0536b196c6ae40c1c973a5cb7299b8f49f12a8bb7c78）与上一完整d597341f22be执行升级/卸载，句柄65724退出0，GPTWork/installer-lifecycle-9dce03ed6016/verification.json verified：陌生目录/链接祖先拒绝、中文空格目录初装与全摘要、运行中自有后台阻止覆盖/卸载、旧版本和用户文件保留、开始菜单更新、安装后正式C#主机API/退出、卸载保留用户文件均通过；forcedCleanupPids/remainingOwnedPids为空，无测试登记残留。普通受限账户预检无法读取用户Shell Folders；在用户上下文运行正式隔离验证通过，未修改系统目录来绕过检查。

实际从c6999a8e1c8e完整目录启动WinUI，使用GPTWork/native-sidebar-release-20261119/result-browser独立G盘profile；原生227292、后台212816、子226444，窗口1639072。CUA核对4个结果范围、中文目录说明和包内后台连接；Ctrl+7到后处理、Ctrl+8回结果浏览、Ctrl+B收起/恢复并保留根目录输入均经后续新鲜AX确认。不能把键盘发送后立即返回的旧状态当作失败；Ctrl+1不是现有快捷键，未切页不记缺陷。Shift+Tab未取得可靠焦点变化证据；鼠标点击仍coordinate input geometry is unavailable，截图仍window capture timed out。没有将此有限观察写成完整八页业务或像素验收。

通过Alt+F4正常退出，finish核对上述三个身份已结束、描述符移除、两份日常JSON摘要不变。此前开发窗口205860/201772/221920也已通过同样正常收尾。两个verification.json及新包native-observations.json、总verification-summary.json保留。无求解、无创建或移动ODB，TEMP/TMP与所有测试输出均G盘。

准确续接：新候选清单、依赖、安装及有限原生验收已完成，本轮全部句柄/自有进程终态。仓库文档记录最终验收，包内文档是dd5fe122构建时快照；不要仅因验收文档更新重复打相同包。下一步继续完整八页业务、真实SSH/GPU/MPI、连续三级工程ODB及目标机验收；截图/鼠标工具仍是原生交互限制，整体目标未完成。文档收尾检查与Git核验另记，不删除旧候选或历史证据。

## 2026-11-19 · 侧栏按钮比例、树缩进与目录含义

提交核验：修复与说明已提交`8ac63ac7305bcad878980d2afc98456739ff9b93`并推送origin/main，远端ls-remote与本地HEAD一致；其后的本条为验收记录补充。完整目录及安装候选尚未重建，不把旧安装包称作本轮版本。

收尾核验：最终窗口1442068已实际加载4个范围并连接后台，AX确认“结果根目录/对比组目录/提取批次目录/模型结果目录”。原生205860、后台201772、子221920，身份回执`GPTWork/native-sidebar-final-20261119/result-browser/processes.json`，窗口保留供查看。最终23项控件与86项shell/文档检查通过（sidebar-final-regression-fixed-20261119.log）；初次最终文档检查85通过/1失败是CURRENT_STATUS漏写持续维护约定的原句，已补回，失败日志保留。没有将最终14号刷新图标宣称为用户视觉确认。

用户确认按钮已对齐、树缩进正常；反馈刷新图标视觉偏大，随后澄清“模型甲”也是文件夹，先前把它误认为数据库文件。最终保留文件夹/文件的图标区分，不将模型结果目录改成数据库图标。刷新图标由默认SymbolIcon改为14号FontIcon，折线16号，共用16×16内容区域与30×30按钮；展开入口同样为16号折线。

生产WorkbenchExplorerHost保留同一标题Grid，避免覆盖按钮错位。新增CompactTreeItem，仅对既有WinUI模板的MultiSelectGrid缩进绑定按10/16缩放，展开箭头左右留白14改8，图标列18改16、列间距7改5；原生选择、展开、焦点与主题模板保留。文件夹/文件显式使用系统图标字体；工作目录、后处理和合并源的实际ODB文件改为文件图标。ResultScopeNode.KindDisplay将root/group/batch/odb等内部类型显示为中文目录说明，“模型甲”下方显示“模型结果目录”，不改变路径、类型或读取算法。

最终生产控件检查23项通过，PID229496退出0，回执GPTWork/sidebar-final-checks-20261119/verification.json及process.json：4项提示留白、4种标题边界、深浅主题各3项六级缩进/图标绑定/折叠后选择、9项选择刷新。六级文字X为53/63/73/83/93/103 DIP。开发发布构建GPTWork/winui-sidebar-final-publish-20261119.log通过。前一版23项/86项shell与文档回归也通过；最后文档与源码回归另见当前状态。

失败记录保留：sidebar-polish-checks-20261119第一次228060的前10项通过，折叠再展开后尚未布局，ContainerFromNode为空；在展开后完成UpdateLayout后228136通过23项。短暂的独立矢量图标方案在用户澄清后撤回，sidebar-vector-checks只构建未运行，不作为交付证据。

197448及后台227264/223484已正常结束；227408前端退出后后台226912/193812仍在，已核对身份与空闲状态，经正式关闭协议idle提交结束，未强杀或停止任务。两处verification.json分别验证描述符移除和两份日常JSON不变；第二处另有idle-api-close.json，不把API收尾称为原生关闭验收。更早205808/187916实例也已核验结束。

准确续接：当前开发输出GPTWork/winui-sidebar-final-20261119，独立配置GPTWork/native-sidebar-final-20261119/result-browser，原生205860；用native_sidebar_final_20261119.py capture/finish核验身份，窗口关闭前不能运行finish并声称通过。旧完整5497f45cfec3/安装b4ca03cbe0c8不含本轮修复，完整包仍待重建。截图工具仍超时，用户确认范围与自动检查分别记录；禁止向C盘放ODB、未启动求解。以下为当时历史记录，当前状态以本节和CURRENT_STATUS为准。

## 2026-11-19 · 密度验收确认与侧栏按钮对齐修正

用户确认5497f45cfec3窗口“空白已消失，密度合适，收起展开正常”，这三项实际验收已补记，不能继续写成待确认。但用户随后截图指出刷新/收起按钮上下不齐，作为独立缺陷修复。根因是刷新按钮位于WorkbenchExplorerHost标题行，而收起按钮位于MainWindow覆盖层，分别按行中心与8 DIP上边距定位。

将展开状态的ExplorerCollapseButton放进生产WorkbenchExplorerHost的同一标题Grid，与ExplorerRefreshButton共用ExplorerHeaderButtonStyle：30×30 DIP，显式最小尺寸30，垂直/内容居中，列间隔6。删除为覆盖按钮保留的右侧48 padding，恢复12。CollapseRequested事件仍由主窗口统一切换；关闭/新建锁定同步禁用两处入口。主窗口只在收起时显示40 DIP窄栏的展开按钮，不再覆盖展开状态的标题区。保留Ctrl+B、偏好、页面/输入/选择和后台任务。

生产原生控件新增四种标题几何组合（有/无副标题、有/无较高的选择目录按钮），两按钮实际顶部均为11/11或13/13 DIP，尺寸均30×30。全部17项通过、39652退出0，`GPTWork/header-alignment-checks-20261119/verification-final.json`及process-final.json。初次220640退出1保留verification.json：四个几何检查通过，新增控件测试切换后旧选择检查尚未完成初始布局，未发选择事件；在该选择测试初始Attach后显式Measure/Arrange/UpdateLayout，保持原断言后全部通过。37项shell回归通过0.05秒，日志`GPTWork/header-alignment-regression-20261119.log`；发布构建`GPTWork/winui-header-alignment-publish-20261119.log`成功。新开发输出`GPTWork/winui-header-alignment-20261119`。

已通过CUA正常Alt+F4关闭两旧测试窗口：205808/213728/166276及187916/185836/210388全部按身份核验结束，描述符移除，两份日常JSON未改。原native-density与native-density-release的verification.json和用户验收说明已更新。现在只有新修复测试窗口197448，后台227264、子223484，CUA窗口2294212；`GPTWork/native-header-alignment-20261119/result-browser/processes.json`。CUA见并排刷新/收起控件、结果4范围与后台连接；截图仍超时。新实例的收起/展开与退出续验中，不能将17项几何检查说成全业务截图验收。没有求解或ODB复制。


## 2026-11-18 · 当前完整包已实际打开，桌面输入仍受阻

旧205808/213728/166276按PID与创建时间核对仍活跃，未终止。上一续接点将关闭旧窗口当成前提过于保守：新的独立WorkbenchProfile可以共存。因此先确认新profile从未启动，再启动当前完整5497f45cfec3。新原生187916（创建1795014771.4443192）、后台185836、子210388，窗口18423702。进程/隔离环境回执`GPTWork/native-density-release-20261118/result-browser/processes.json`核对后台确实来自本完整包，TEMP/TMP/submitter/postprocessor均为该G盘独立目录；application.log当前0字节。

CUA库存及真实AX确认结果根恢复、4个范围读取、控制面已连接；标题菜单区已没有旧侧栏按钮，新按钮在导航内容内的浏览器摘要之后。只能证明实际启动/控件存在，不能据AX证明24 DIP视觉、折线按钮位置像素或点击行为。Ctrl+B失败，重新观察后执行窗口确实暴露的Raise也失败，均为`failed to activate captured window`；没有猜测点击坐标、系统注入或强杀。`native-observations.json`及完整包汇总已更新。

已请求用户在新窗口确认顶部空白、密度与侧栏收起/展开。旧“先关闭才能打开新版”的问题不再是前提；新旧两个测试实例仍需正常收尾。收到操作结果后记录实际证据，若用户已关闭则先核对身份，再分别用`native_density_release_20261118.py finish result-browser`与`native_density_20261118.py finish result-browser`验退出/描述符/日常配置。不要再次launch已有profile。没有待轮询构建、安装或测试句柄；余下原生交互、工程SSH/三级链/目标机要求仍未完成，当前阻碍是桌面输入不可用及用户实际确认尚未到达。

收尾文档检查初次48通过/1失败：CURRENT_STATUS精简后缺少约定原句“每完成一个功能”；已恢复该交付要求，最终复测见`GPTWork/density-release-docs-final-20261118.log`。安装生命周期74818已退出0，无待轮询长任务；唯一当前等待为旧密度窗口的关闭及新包视觉确认。

## 2026-11-18 · 密度修复干净完整候选与隔离安装通过

源码758f1cc06fb7c917116ef9253861dcc54a5bf29f已提交并推送main，实际ls-remote一致。完整目录`GPTWork/release-win-x64-5497f45cfec3/AbaqusTools`，干净同源，1687清单文件、19worker、15应用资源、总计357517233字节（含清单），全部摘要核对通过，无ODB/INP/PySide6/虚拟环境。清单SHA256 `07e983cf67d7f9240b37f97343156653aec8a98586f4f20f925193f432b4d4ad`，主DLL `3167a93f4fd9907d5d63dd3833d172b627b404ad4e97a2e6f023e17883f5df9c`。包内依赖检查通过defaults/19worker/GIF/Agg/XLSX/SSH加密/Qt-free，`GPTWork/density-release-verification-20261118/bundle-probe.log`。

正式标识安装候选`GPTWork/installer-win-x64-b4ca03cbe0c8/AbaqusTools-0.1.0-win-x64-setup.exe`，126116098字节，SHA256 `78563eedeac1d108042faa2c91eafa6f47cfde15b4ac150bc127cf515ff067e7`，NotSigned，正式身份未安装。相同负载的独立测试身份d597341f22be，从旧完整e98602890947升级，生命周期`GPTWork/installer-lifecycle-7818c66a5988/verification.json`通过：拒绝外来目录及junction、中文空格路径初装、活动自有后台阻止升级/卸载、空闲正常关闭后升级、保留旧版本及用户文件、开始菜单、安装后正式主机API和正常退出、卸载保留用户文件；无强制清理/残留自有进程/注册项。原始安装器和历史候选未删除。

汇总`GPTWork/density-release-verification-20261118/verification-summary.json`；两份日常JSON摘要不变，没有求解或ODB新增/移动。当前包仍未打开原生窗口，不能把控件/安装流程通过称为新布局业务验收。旧密度窗口205808/213728/166276仍待用户关闭，已询问但尚未收到回复；不得重复启动旧测试或强杀。关闭后先运行`GPTWork/native_density_20261118.py finish result-browser`核对身份/配置，再用已准备的`GPTWork/native_density_release_20261118.py launch result-browser`启动本完整包，并以CUA观察及正常退出收尾。构建90778已退出0；安装生命周期最终句柄74818已确认退出0，报告已verified。完整迁移其余缺口继续保留。

## 2026-11-18 · 顶部24 DIP留白、八页密度与侧栏按钮位置

用户在实际窗口反馈导航上方空白过大、整体稍松，要求适度紧凑，并授权选择侧栏按钮及收起后的内容方案。最终将按钮从标题菜单移到浏览器右上角，30 DIP按钮使用折线图标；收起保留40 DIP入口，原有页面上下文与草稿规则保持。八页边距统一20/16/20/20，卡片12，主要分组10，字体及输入按钮高度不缩小。窗口下限按此重算为展开1242、收起1002、默认高664 DIP。

第一次仅设置IsTitleBarAutoPaddingEnabled=False，用户指出空白仍在；继续定位到MainWindow三条关闭InfoBar各8 DIP外边距，实际共24 DIP。新增InfoBarLayout.Track把关闭提示和结果页提示容器真正Collapsed。原生自身窗口复现24 DIP、修复后0、重新打开仍可见、最后关闭再次0，连同既有选择刷新9项共13项通过，177532退出0；回执`GPTWork/density-control-checks-20261118/verification.json`及process.json。此为原生控件几何证明，不替代整页截图与鼠标验收。

最终发布构建成功：`GPTWork/winui-density-sidebar-20261118`，日志`GPTWork/winui-density-sidebar-publish-20261118.log`。16项尺寸通过`GPTWork/density-layout-final-20261118.log`；39项shell/结果API通过3.26秒，`GPTWork/density-regression-final-20261118.log`。失败记录保留：初次尺寸命令误写Layout.Tests.csproj，正确名称WindowLayout.Tests.csproj；随后--no-restore缺assets，缓存还原后发现一处测试旧706期望漏改，改为680后通过。生产计算未靠放宽断言规避问题。

先前干净6d45342目录cb9a79ed69bd/正式安装器46444abe6d77/测试安装器2a9ce6ea95e4已生成，清单1687、worker19、应用资源15。原生44576/后台221940/子219336启动结果页4范围并正常结束，日常JSON未改；这些包尚不含随后用户要求的密度调整，未完成新安装生命周期，保留追溯、不作为本轮最终候选。`GPTWork/explorer-release-verification-20261118/inventory.json`与`GPTWork/native-explorer-release-20261118/result-browser/verification.json`。

准确续接点：旧密度试窗205808/后台213728/子166276，窗口1573058，已记录身份于`GPTWork/native-density-20261118/result-browser/processes.json`。CUA截图超时；两次重新观察后Alt+F4激活失败，未强杀，已请用户关闭再打开修正版。发布输出winui-density-sidebar已编译但未打开；待关闭确认后检查旧进程、启动独立新配置、检查实际侧栏及提示，再打干净完整候选和安装生命周期。没有新增求解或ODB复制。

## 2026-11-18 · 用户操作确认CSV预览、完整导出与正常退出

用户确认修复窗口选择“模型甲 → load_point_raw.csv”可显示表格且窗口正常。CUA随后独立读到模型甲已索引、1个结果/正式索引、预览前50行3列Time/RF3/U3，最后预览行4.9、661.5、−12.25。此前等待预览的198808窗口记录已更新为本段通过范围。

准备独立G:导出目录后，用户执行“更多 → 导出所选 → 导出到此目录”并确认完成；CUA独立观察页面和状态栏均为“导出完成 · 1个文件”。实际文件 `GPTWork/native-explorer-fixed-20261118/export-acceptance/data/load_point_raw.csv` 与源完全一致：80数据行、3列、1408字节，SHA256 `63e922178c77476032ba7f10d4c9feba5259efda32a261cfb81f3ebfba93c717`，源未改，目标仅1文件且无临时半成品。注意预览上限50不等于导出只有50行。回执 `GPTWork/native-explorer-fixed-20261118/export-verification.json`。

正常Alt+F4后，CUA库存确认窗口消失；原生198808/后台51160/子221524按PID及创建时间均结束，描述符移除，两份日常配置摘要不变。进程回执 `GPTWork/native-explorer-fixed-20261118/result-browser/verification.json`，用户确认/CUA/文件/退出汇总 `GPTWork/native-explorer-fixed-20261118/verification-summary.json`。没有创建/移动ODB、没有启动求解。

准确续接点：无待处理用户问题、无仍活跃本轮测试窗口。单CSV的修复后实际业务路径已验证，可以更新完整目录/安装候选；原生取消、部分失败、大文件、回收站、完整八页与目标机仍待，不据这一个文件扩大完成范围。保留全部旧失败和测试现场。

## 2026-11-18 · 当前源码完整回归、Qt回滚入口与交接入口校正

上一目标轮属于实际进展：4cb0503补齐侧栏并修复结果选择栈溢出，源码与回执f57570f已经推送。此次从干净f57570f接续；没有改变生产源码，重点补齐该版本全量自动回归并清理交接入口的过期状态。

项目.venv执行 `python -X utf8 -m pytest tests -q --ignore=tests/submitter/test_native_window_startup.py --tb=short --basetemp=GPTWork/pytest-explorer-full-20261118 --junitxml=GPTWork/explorer-full-20261118.xml`。TEMP/TMP和两类应用数据目录指向 `GPTWork/explorer-full-temp-20261118`，Qt为offscreen。句柄63520退出0，**1008 passed、9 subtests passed，441.34秒**，日志 `GPTWork/explorer-full-20261118.log`。JUnit记录1017含9子检查，不能另算1017普通测试或叠加旧979结果。运行时工作区只修改README/docs，源码身份仍为4cb0503。

排除的 `tests/submitter/test_native_window_startup.py` 在已获原生授权下单独执行：独立TEMP/TMP与应用配置 `GPTWork/qt-native-rollback-temp-20261118`，basetemp `GPTWork/pytest-qt-native-rollback-20261118`，日志/XML `GPTWork/qt-native-rollback-20261118.log` / `.xml`。该测试用真实Qt后端构造MainWindow、show并自行关闭；**1 passed in 3.38s，退出0**。只证明PySide6回滚入口原生启动，不等于旧版全业务或WinUI鼠标验收；没有加载日常队列或启动求解。

XML/日志和退出码交叉核对，当前可读取环境的Python/.NET/测试进程中无这两组独立TEMP归属的残留；两份已知日常JSON摘要不变。汇总 `GPTWork/explorer-full-verification-20261118.json`。结果业务窗口198808/后台51160/子221524按原创建时间和路径仍存活，未自动关闭，用户CSV预览确认尚未到达。

交接修正：CURRENT_STATUS改成唯一当前版本/入口/活动进程/续接表，旧产物和失败保留在本任务历史。COMPLETION_AUDIT当前行更新为4cb0503和d4fc4c7已知缺陷；VALIDATION原有阶段记录明确标历史，不再让旧“最新”和70244存活描述冒充当前。F002主索引补原生控件项目入口。README明确安装候选未含结果选择修复；RepoWiki测试示例使用G: GPTWork和独立应用配置，移除旧648/195计数。WORKFLOW统一x64构建与启动目录，`dotnet msbuild ... -getProperty:TargetPath -p:Configuration=Debug -p:Platform=x64` 实际返回bin/x64/Debug，已据此校正路径；没有为核对路径另启动工作台。

准确续接点：无新的代码缺陷由本轮自动检查复现。不要重跑1008项或重复打相同安装包来代替外部验收；优先等待当前业务窗口“模型甲 → load_point_raw.csv”表格确认，再检查导出/取消/关闭。截图/鼠标、八页完整交互、真实SSH/GPU/MPI、连续三级工程ODB、无开发环境目标机仍未取得完整证据。整体目标active，不改称完成。

整理后的文档路径检查49 passed in 0.12s；项目.venv命令 `pytest tests/common/test_documentation_navigation.py -q --basetemp=GPTWork/pytest-full-regression-docs-20261118`，日志/XML为 `GPTWork/full-regression-docs-20261118.log` / `.xml`。本轮仅README/docs变更，代码、测试源码和用户模型未改动。

## 2026-11-18 · 实际结果选择崩溃与侧栏刷新修复

侧栏收尾时CUA库存不再包含保留的结果窗口5178004；原生70244已结束，后台33100/子165996仍存活，不能称正常退出。`GPTWork/native-result-records-20261118/result-browser/application.log` 首行为 `Stack overflow.`，反复出现 RestoreSelection → OnTreeSelectionChanged → SelectExplorerItem → OnScopeSelectionChanged → RefreshSelectedScopeAsync/ClearResults → UpdateExplorer → ApplySnapshot。问题在旧d4fc4c7同源业务实现中，不是仅工具点击失败。完整安装候选ddd54a85dcf8/3fcfb102d9d4尚未包含修复，保留追溯但不得称结果选择可用。

先说明改进思路，再修改F002/F021：快照统一入界面队列并合并为最新一份，不在原生选择事件内同步改树；同步树/恢复选区时屏蔽业务选择命令，重复稳定编号不再通知。选中节点将被移除时先清选再移除；更新详情与业务回调拆开，保留上下文选区记忆。结果页也不重复设置同一节点/重复读取同一范围对象。主动读取、筛选和刷新仍有效，不修改后端提取和索引算法。

新增 `tests/winui_explorer` 直接编译生产侧栏，在测试自身离屏窗口检查真实TreeView事件（不操纵业务窗口）。最终9项通过、进程211564退出0：初次附加不发选择、选择后同步发布/重排不递归、详情跟随、连续100快照保留选区、节点移除/回来、换上下文/返回、下一次选择只发一次。回执 `GPTWork/explorer-control-checks-20261118/verification.json`。过程失败保留：初次移除节点检查失败；一次83892退出0xC0000005且没有新通过回执；改为移除前清选后前8项通过，最后一次选择仍失败。事件诊断显示测试须完成重新附加后的布局，Measure/Arrange/UpdateLayout后9项及退出通过。不将旧失败回执算通过，也不将最后这个测试布局问题直接认定业务缺陷。

原生检查构建首次18616因默认NuGet源不可达/缺缓存退出1，改用现有G: `GPTWork/nuget-release-packages` 的RestorePackagesPath/RestoreSources后通过；最终日志 `GPTWork/explorer-control-checks-build-layout-20261118.log`。工作台最后发布输出 `GPTWork/winui-explorer-fixed-20261118`，退出0，日志 `GPTWork/winui-explorer-fixed-verified-20261118.log`，冻结后台未改。项目.venv执行 `pytest tests/winui/test_shell_contract.py tests/control_plane/test_results_api.py -q --basetemp=GPTWork/pytest-explorer-fixed-20261118`，39 passed in 3.02s，日志/XML `GPTWork/explorer-fixed-tests-20261118.log` / `.xml`。结果项目首次no-restore因新artifacts目录无assets失败，本地源恢复后6项回收路径、10项异步生命周期及表格预览通过，日志 `GPTWork/explorer-result-lifecycle-final-20261118.log`。另直接运行已构建正式主机 `--session-checks GPTWork/sidebar-session-checks-20261118`，会话存储9项/系统结束和异步草稿15项通过，日志 `GPTWork/sidebar-session-checks-20261118.log`；这组与下方54项pytest分别执行，不混计。

崩溃遗留后台按PID/创建时间/路径确认归属后，通过正式C#关闭API的idle模式正常退出；无强杀、无停止求解请求，两个自有进程确认结束、描述符移除，回执 `GPTWork/native-result-records-20261118/result-browser/crash-recovery.json`。两份已知日常配置摘要不变，原CSV与失败日志保留。

修复后真实窗口4718784已打开，原生198808（创建1795011120.529678）、后台51160（创建1795011121.0676794）及子221524；路径 `GPTWork/native-explorer-fixed-20261118/result-browser`。4范围已读取，无启动错误；工具Tab后仍读到搜索框焦点，不能证明已选记录。已请用户在新窗口点“模型甲”再选load_point_raw.csv确认表格与稳定性。当前等回复，不自动关闭或重复启动；`GPTWork/native_explorer_fixed_20261118.py` 的capture/finish可核对原句柄，launch已执行不能重复。

准确续接点：原生控件9项及回归不代表业务CSV预览/导出通过，先观察保留窗口的用户操作。鼠标/截图、八页完整业务、真实SSH/GPU/MPI、三级工程链与目标机仍待。原生验证未创建/移动ODB或启动求解；回归占位模型仅在G:隔离目录。侧栏与崩溃修复均在开发输出，完整安装候选应在业务复核后更新。整体目标保持active。

收尾文档检查：项目.venv执行 `pytest tests/common/test_documentation_navigation.py -q --basetemp=GPTWork/pytest-explorer-docs-20261118`，49 passed in 0.12s，日志/XML为 `GPTWork/explorer-docs-20261118.log` / `.xml`。Git差异空白检查通过；全套历史回归未重复执行。最终Git身份以实际提交/远端核对为准，不预写推送成功。

实际Git收尾：31文件提交 `4cb0503b98a3d7d4fa73d8a0a6d29035424ca95b`，`git push origin main` 成功，句柄79466后续退出0；`git ls-remote origin refs/heads/main`与本地完整哈希一致，当时工作区干净。本段为推送后补充，不把源码同步等同于完整迁移/原生CSV验收完成。

## 2026-11-18 · 补齐合同中的侧栏收起与恢复

从已推送的 1c19ef7 接续。合同阶段6要求侧栏收起/恢复，原实现固定占280 DIP且没有入口。先向用户说明方案：顶部按钮与Ctrl+B切换，保留页面/输入/选择/后台工作，记住状态并动态计算最小宽度。随后新增MainWindow.ExplorerVisibility.cs及标题栏ToggleButton，隐藏现有浏览器并将列宽置0；不重建页面或后台。关闭/新建锁定期间禁止切换，隐藏时将焦点移出浏览器。ExplorerVisible使用现有草稿保存流程，旧配置缺失字段默认true，新建作业克隆状态时保留。窗口客户区下限从固定1250改为显示1250/收起970 DIP，导航宽度944保持，高度/DPI/工作区cap保持。

实际检查：`dotnet run --project tests/winui_layout/WindowLayout.Tests.csproj --artifacts-path GPTWork/build-window-layout-tests --no-restore`，退出0，16项通过，日志 `GPTWork/sidebar-layout-tests-20261118.log`。项目.venv执行 `pytest tests/winui/test_shell_contract.py tests/winui/test_session_bindings.py tests/winui_host/test_shutdown_api.py -q`，首次1失败/53通过：快捷键精确集合仍只期待Number7/Number8，补入B后重跑54 passed in 18.26s，句柄2415退出0；最终basetemp为 `GPTWork/pytest-sidebar-final-20261118`，日志/XML `GPTWork/sidebar-tests-final-20261118.log` / `.xml`。其中包含新建重置16项生产类子检查；会话存储9项另外执行，命令和结果见本文件最新节。旧配置兼容及新建保留隐藏偏好均已覆盖。

`dotnet publish winui/AbaqusTools.WinUI/AbaqusTools.WinUI.csproj -c Release -r win-x64 --self-contained true -p:Platform=x64 --no-restore -o GPTWork/winui-sidebar-20261118` 已生成实际可运行输出，日志同名.log。原发布64594/首次pytest9675句柄续接时已不可用，未盲目重启；不补造其退出回执。复制ddd54a85dcf8完整包中未修改的冻结后台以做原生验证；这是开发发布输出，不称干净完整包。首次检查误查resources.pri，实际应用资源索引为AbaqusTools.WinUI.pri，已核对；不是缺资源。

真实新建页使用 `GPTWork/native-sidebar-20261118/profile`，初始隐藏侧栏/CPU4/原草稿名。首窗口221296（创建1795009904.4774575），后台182828/子15420；CUA看到“显示浏览侧栏”且无Explorer节点。Ctrl+B后出现浏览器及“收起浏览侧栏”，CPU4/名称保留；真实NumberBox改6，Ctrl+B隐藏后仍为6。一次setValue遇到“user input was detected”而未执行，重新观察CPU4后再输入，成功读到6。正常Alt+F4保存隐藏与CPU6，原生和后台全部结束；同一配置重开210924（创建1795010058.513379），后台188420/子199696，真实看到侧栏隐藏、原名、CPU6。再正常关闭，库存确认无本轮窗口，两组PID/创建时间与子进程均结束，描述符移除，两份已知日常JSON摘要不变。准确回执 `GPTWork/native-sidebar-20261118/first/verification.json` 与 `restored/verification.json`，启动/capture/finish辅助入口 `GPTWork/native_sidebar_20261118.py`。

准确续接点：侧栏源码、键盘及同一配置重开已验证；鼠标按钮、视觉对齐、实际拖动最小尺寸、跨屏/主题和有任务切换仍待。54项相关检查和16项尺寸不代表八页完整验收。当前完整包ddd54a85dcf8/安装器3fcfb102d9d4仍为d4fc4c7，尚不含本项；无需为相同证据反复打包。此前结果CSV用户协助窗口70244保留，不与本轮已关闭测试混淆，未自动关闭或重新启动。原生检查没有创建/移动ODB、没有启动求解，相关回归占位文件仅在G:隔离目录。整体目标仍active，文档检查与最终Git回执在收尾记录。

## 2026-11-18 · 首次加载修复已进入干净完整包，结果预览等待交互确认

上一轮d4fc4c7源码与文档已实际推送main；本轮从该干净提交接续。项目.venv执行 `packaging/build_release.py --no-restore`，22686退出0，目录 `GPTWork/release-win-x64-ddd54a85dcf8/AbaqusTools`。完整清单1687文件、19 worker、15应用资源，含清单357464197字节，manifest SHA256 `933eb6aacd5e7a94427227fad22028d68d5c24ded4865c88a0c3456222c493fc`，WinUI DLL SHA256 `0d1370991d0e81bc5a5de5c1415c345f2cdadddc448d803e21108bcccc0530cd`。摘要/文件集合、无ODB/INP/Qt/虚拟环境混入、干净来源均核对通过；`GPTWork/firstload-release-verification-20261118/inventory.json`。包内 `--check-bundle` 探针 `bundle-probe-eh407xfr/verification.json` 同父目录，默认配置/19worker/GIF/Agg/xlsx/SSH加密/Qt-free通过，未连接SSH或启动Abaqus。

正式标识安装候选 `GPTWork/installer-win-x64-3fcfb102d9d4/AbaqusTools-0.1.0-win-x64-setup.exe`，负载与构建均为干净d4fc4c7，1688负载项，126097541字节，SHA256 `184ee6cf62a3a91c7108c18e63109053fa07db5563edff2a7c222f59426499b3`，NotSigned；未安装正式身份到用户默认目录。同负载测试身份e98602890947，沿用独立标识202611180002，从完整旧负载d6c7f4cdaca8执行 `packaging/verify_installer.py <old build-report.json> <new build-report.json> GPTWork/profile-release-host-20261118/ControlPlaneHost.Tests.exe`，12782退出0。`GPTWork/installer-lifecycle-c80065c565a3/verification.json` verified，legacyOldInventoryOnly=false；陌生/链接目录拒绝、初装全摘要、运行后台拒绝升级卸载、空闲关闭后升级保留旧版本和用户文件、快捷方式/安装后主机API/卸载均通过，无强制清理、残留进程或登记。

实际新完整包原生：资源页203252/后台198064/子210504，观察本机在线且无启动错误；合并页167132/后台219756/子85564，观察版本0“结果合并图已读取”，输出目录和添加根节点可用。两窗口均正常Alt+F4，CUA库存确认结束，再核对PID+创建时间、描述符移除和两份日常JSON摘要不变。回执 `GPTWork/firstload-release-native-20261118/<route>/verification.json`。新旧发布输出的15项XAML/PRI资源相同，但EXE/DLL摘要不同，未用旧窗口观察冒充新完整包启动；比较记录ui-payload-comparison.json只保留文件比较范围。

F021实测准备：在 `GPTWork/native-result-records-20261118/fixture/验收组/20261118_212500/模型甲/data` 生成两个CSV（无任何ODB），load_point_raw.csv为80行3列，另有pile_displacement_curve.csv。初始夹具误以为两项均属“常用”，断言失败；检查分类后确认后者不推荐，修正为全部2项/常用1项，并建立真实索引，4范围节点核对通过。真实结果窗口显示4范围，但仍在上级根节点，未选中CSV。click(模型甲)再次报coordinate input geometry is unavailable，Tab及Raise/Tab后未观察到焦点变化；没有据此认定应用键盘缺陷。已异步请用户点击“模型甲”及load_point_raw.csv确认表格，尚未收到回复或观察到预览。不得把目录/接口检查写成原生记录预览或导出成功。

收尾文档导航49 passed in 0.13s，项目.venv运行 `pytest tests/common/test_documentation_navigation.py -q --basetemp=GPTWork/pytest-firstload-release-docs-20261118`；`GPTWork/firstload-release-verification-20261118/docs-final.log` / `.xml`，差异检查通过。本轮未改业务源码，不重复记为新的81项源码回归。

准确续接点：结果测试窗口**仍保留给用户**，不是已退出。原生70244、创建时间1795008578.1117785、窗口5178004；后台33100及子165996。应用路径winui-firstload-fixed-20261118，独立配置 `GPTWork/native-result-records-20261118/result-browser/profile`，进程回执同父目录processes.json；最后已确认原生/后台身份仍存活，返回并Raise该窗口。下一步先读取用户回复和新鲜窗口状态，不重复启动，不自动关掉交给用户的窗口；确认预览后继续原生导出/文件内容核对。其他本轮构建、探针、安装和新完整包窗口均结束。汇总 `GPTWork/firstload-release-verification-20261118/verification-summary.json`。新完整包/安装器已含两项修复，不因后续文档回执再打相同包；八页完整交互、视觉、真实SSH/GPU/MPI、三级工程链、目标机和签名仍待，目标active。未创建/移动ODB或启动求解。

## 2026-11-18 · 其余五页首次加载及两处实际启动修复

从干净文档 HEAD ffd8d28 接续，使用4787f0f完整包07ccd1e06113和每页独立G:配置，真实窗口检查其余五页。队列0候选/0正式，数字并行上限1→2且关闭后JSON为2；概览无作业/操作禁用/日志占位；重启动链0链0节点正常。计算资源虽读到本机数据，却有ExplorerErrorInfoBar“主窗口尚未创建。”；合并图持续“尚未读取”，输出目录和添加根节点禁用。后两项记录为缺陷，不能把五页都标为通过。

F001/F007：MainWindow构造中SelectRoute→AttachExplorerForCurrentPage→ResourceExplorerAdapter.RefreshAsync→ComputeResourcesPage.RefreshSelectedAsync同步访问App.MainWindow，此时赋值尚未完成。把页面恢复和会话保存启动移到内部RestoreWorkspace，由App.OnLaunched在主窗口赋值、关闭订阅完成后、Activate前调用；不吞掉真正的刷新异常。

F012：父页面恢复后台任务时锁定编辑器，子控件Loaded的首次读取被_executionBusy跳过；恢复完成后没有重试入口。OdbResultGraphEditor新增LoadInitialGraphAsync和_initialLoadDeferred，仅在首次读取因执行锁延期、仍在页面且不关闭时续读；已有快照/未保存编辑/正在请求均不覆盖，失败不循环重试，仍允许显式重新读取。

实际测试：项目.venv执行 `pytest tests/winui/test_shell_contract.py tests/winui/test_session_bindings.py tests/control_plane/test_odb_result_graphs_api.py tests/common/test_installer_manifest.py -q --basetemp=GPTWork/pytest-native-firstload-fixes-20261118`，81 passed in 4.86s；日志/XML为 `GPTWork/native-firstload-fixes-tests-20261118.log` / `.xml`。`dotnet publish winui/AbaqusTools.WinUI/AbaqusTools.WinUI.csproj -c Release -r win-x64 --self-contained true -p:Platform=x64 --no-restore -o GPTWork/winui-firstload-fixed-20261118`，32856退出0，日志同名.log，15项应用资源齐全。这个发布输出复制了07ccd1e06113未变的冻结后台用于原生复核，不冒称干净完整发布包或新版安装器。

修复后原生：计算资源页无错误栏、本机在线；合并页自动显示“结果合并图已读取”、版本0，输出目录和添加根节点可用。通过真实输入框填写G:测试目录后正常Alt+F4，正式图JSON保存revision=1、nodes=[]、目录正确，未执行任何合并。另一窗口恢复名称/CPU=4，Ctrl+7后处理空目录无误报、Ctrl+8结果根恢复并读取1个范围/0条记录，不能据此认定记录预览/导出通过。

所有窗口均经Alt+F4关闭，CUA库存确认消失，再按PID+创建时间核对自有进程结束、描述符移除、两份已知日常JSON摘要不变。修复前原生/后台：189500/190716、207796/39668、201036/153356、207180/181260、207644/35560；修复后216852/216880、214820/177484、40132/165312；各自子进程亦已结束。回执分别在 `GPTWork/native-remaining-pages-20261118/<route>/verification.json` 和 `GPTWork/native-firstload-fixed-20261118/<route>/verification.json`，汇总 `GPTWork/native-firstload-fixed-20261118/verification-summary.json`。未创建/移动ODB、未启动求解。

收尾文档路径检查49 passed in 0.12s，命令为项目.venv执行 `pytest tests/common/test_documentation_navigation.py -q --basetemp=GPTWork/pytest-native-firstload-docs-20261118`；日志/XML为 `GPTWork/native-firstload-docs-20261118.log` / `.xml`，差异检查通过。81项相关回归与49项文档检查分别记录，不替代原生业务验证。

准确续接点：八个页面已有跨本轮候选版本的有限首次加载观察，两处发现的问题已修复并实测；不是八页完整业务验收。当前修复开发入口为winui-firstload-fixed-20261118，07ccd1e06113完整包及10f24dcc8dc8安装器不含这两项修复；后续打包应基于提交后的源码，保留旧现场。截图/鼠标工具限制、日志拖选、帮助悬停、视觉/跨屏和原生记录导出仍待。全部本轮应用、后台和构建均已结束；宽泛GPTWork搜索75983已停止，未重复启动长任务。提交/推送身份以实际Git核对为准，整体目标保持active。

## 2026-11-18 · 补齐资源的干净完整候选及真实启动

发布资源修复连同代码、20项安装门槛测试和文档提交为 `4787f0f0651177f3db3bbec686d05d91076c7cff`，已实际推送GitHub main并用ls-remote核对一致。上一段发布缺资源排查属于实际进展；本节是修复后最终产物，不再使用缺资源旧包作为可运行入口。

从干净4787f0f运行 `packaging/build_release.py --no-restore`，98299退出0，完整目录 `GPTWork/release-win-x64-07ccd1e06113/AbaqusTools`。1687清单文件、19worker、15项应用XBF/PRI齐全；含清单357451413字节，manifest SHA256 `379a8b1d7649e971b02bd75a4afdd85c38dd9f57c6825b48087b1ba0fb41d8be`。摘要/实际文件集合、无ODB/INP/Qt/虚拟环境混入及来源核对通过；`GPTWork/resource-release-verification-20261118/inventory.json`。包内依赖探针 `bundle-probe-muojfwn9/verification.json` 同父目录，默认配置、worker、GIF、Agg、xlsx、SSH加密、Qt-free均通过；不连接真实SSH，不调用Abaqus。

实际启动该完整目录的原生221068/窗口8527618/冻结后台183436和子进程199432。源Python环境已移除，核对后台EXE正是此目录 `control-plane/AbaqusTools.ControlPlane.exe`，数据和TEMP/TMP都在G:独立配置。CUA观察名称/CPU=4恢复、Ctrl+7后处理空目录无误报、Ctrl+8结果目录恢复并读取1个范围；工具曾报窗口身份变化，刷新库存确认仍为同一窗口后重新绑定，没有重复启动。Alt+F4正常关闭后窗口、自有进程和描述符均消失，CPU=4仍保存，日常两份JSON摘要未变。`native-verification.json` 为 verified-limited-native；只证明三个页面有限状态和空闲退出，未证明全部交互、记录预览/导出或截图/鼠标。

正式标识安装候选 `GPTWork/installer-win-x64-10f24dcc8dc8/AbaqusTools-0.1.0-win-x64-setup.exe`，负载/安装器来源均为干净4787f0f、1688负载项、126096005字节，SHA256 `29c258e13b23b768cc890d4d63407acc0a8b8b1204b8da639dd8aea6e6c5cbfd`。摘要/来源/PE架构核对通过（引导器0x14c，应用/后台0x8664），签名NotSigned；`installer-artifact.json`、`installer-signature.json`。正式身份未实际安装到用户默认位置。

同负载测试安装器d6c7f4cdaca8，以历史f4a53d0a13f4为旧版执行 `packaging/verify_installer.py ... --legacy-old`，59950退出0，`GPTWork/installer-lifecycle-0d5a9b4b803e/verification.json` verified。旧负载仅按历史清单核对，新负载严格要求15项应用资源；报告legacyOldInventoryOnly=true。陌生/链接目录拒绝、中文空格目录初装、活动自有后台拒绝升级/卸载、空闲退出后升级保留旧版本和用户文件、开始菜单更新、安装后正式客户端API及卸载保留用户数据均通过；forcedCleanupPids/remainingOwnedPids为空、registrationRemaining=null。

准确续接点：所有本轮构建/安装/诊断/原生句柄已终态，新旧产物和失败现场均保留；不为文档回执重复生成相同包。包内文档是4787f0f构建时快照，最终产物/原生记录以仓库本节为准。收尾文档导航49 passed、0.13秒，`GPTWork/resource-release-verification-20261118/docs-final.log` / `.xml`，差异检查通过。回执随文档提交/推送，准确文档HEAD以实际Git核对为准。下一步核对其余五个业务页的首次加载，再补完整八页鼠标、日志选区、说明、窗口布局与导出/关闭。截图/鼠标工具限制、真实SSH/GPU/MPI、连续三级工程ODB、无SDK目标机及签名仍缺。未创建/移动ODB或启动求解，完整目标保持active。

## 2026-11-18 · 实际发布启动暴露 XAML 资源漏打包

上一轮源码修复/文档 a52c480 已推送且工作区干净，属于实际进展。本轮从该干净提交构建目录 `GPTWork/release-win-x64-73c34ceec193/AbaqusTools`，88337 退出0；1672文件/19worker摘要通过，manifest SHA256 `e6505ebf85f274f363b82136c77ea8813b5c857061bfa18db1e725bfbe7529b3`。包内依赖与正式C#后台启动/API/退出通过，`GPTWork/profile-release-verification-20261118`。正式标识安装器4f1e14d5fb6f与测试标识65d84fb9d6b7编译通过；旧f4a53d0a13f4→新65d84fb9d6b7隔离生命周期 `GPTWork/installer-lifecycle-8381c0a1ae9c/verification.json` 通过、52410退出0、无残留登记/进程。**这些检查没有覆盖原生窗口，随后发现该负载仍不可运行，不能作为交付候选。**

从已授权可见桌面实际启动完整包，原生116860退出且无窗口/后台描述符。先确认已结束再分别获取退出码与异常详情，诊断实例179340/193752/209796均退出 `0xc000027b`；启动钩子只记录G:异常，不改产品/系统设置、不创建ODB。`native/first-chance-details.log` 定位 `MainWindow.InitializeComponent`：XamlParseException，HRESULT802B000A，RestrictedDescription为 `Cannot locate resource from 'ms-appx:///MainWindow.xaml'`。完整包无任何应用XBF/PRI，而开发构建和Release构建bin有15个对应资源。此前摘要检查只能证明“清单所列文件完整”，不能发现清单本身遗漏应用资源。

向用户说明改为“SDK本次生成资源明确参与publish + 目录包/安装器双门槛”后实现：csproj `PublishWorkbenchXamlResources` 使用 `GeneratedXamlDest` 和应用PRI、保持相对路径；不扫描旧bin复制任意历史文件。`build_installer.py` 新增 required_winui_resources/verify_winui_resources，`build_release.py` 在清单前调用；缺失和空文件都失败，即使清单本身自洽。测试20项通过0.27秒，`GPTWork/publish-resources-tests-final-20261118.log`；初版19项日志保留。升级验证仅显式 `--legacy-old` 可读旧测试负载历史清单，新负载仍严格，安装器生成不暴露此例外。

修复后的 `dotnet publish ... -c Release -r win-x64 --self-contained true -p:Platform=x64 --no-restore -o GPTWork/winui-publish-resources-fixed-20261118` 成功、55014退出0，15个应用资源齐全；日志同名`.log`。复制未改的冻结后台到此独立新输出用于定位，不修改73c34ceec193失败包。新原生219984/窗口25363264/包内后台220692，移除源码Python相关环境后，实际新建页名称/CPU=4恢复，Ctrl+7后处理空目录无误报，Ctrl+8结果页恢复根目录并读到1个范围；Alt+F4后窗口、后台及子进程158352均退出，描述符移除，日常两份JSON摘要未变。`GPTWork/profile-release-verification-20261118/native/fixed-publish-verification.json` 标记 limited-native；它是修复发布输出加原冻结后台，不冒称干净最终完整包。

准确续接点：本轮构建、安装验证和所有已记录自有原生/后台均终态；Ruff和差异检查通过。收尾文档导航49项与安装门槛20项共69 passed，0.62秒，`GPTWork/release-resources-docs-tests-20261118.log` / `.xml`。提交代码/测试/说明后，由干净源码生成最终完整目录及安装候选，按新门槛核对并实际启动。缺资源旧目录/安装器保留但撤出可运行候选，旧后台/导出/安装检查只保留原范围证据。不得向C:放ODB；没有移动模型或启动求解。八页鼠标/截图、真实工程/SSH/三级链/无SDK目标机/签名仍未验，目标active。

## 2026-11-18 · 恢复原生验收、隔离配置与启动提示修复

用户已恢复整体目标，明确答复“允许恢复桌面验收”，并确认窗口正常显示。此前额度暂停和 Esc 暂停是历史状态，本轮不再据此停止。由干净 58bdfca 继续；原生验收仅使用 `GPTWork/native-acceptance-20261118-a`，没有创建/移动 ODB 或启动求解。

### 实际修改

- F001/F022/F023：新增 `WorkbenchProfile`，以进程环境 `ABAQUS_TOOLS_PROFILE_DIR` 统一隔离原生单实例、控制面描述符/锁、Python 两套数据目录、页面/结果图/后处理草稿。默认路径和原单实例标识保留；显式相对路径或日常目录拒绝启动，不复制/搬迁用户配置。原方案只设置 Python 数据目录仍会共享原生草稿，故先向用户说明完整隔离方案再实现。路径、兼容与 TEMP 边界见 [ADR0022](../../submitter/adr/0022-isolated-workbench-profiles.md)。
- F003/F025：实际编辑名称和 CPU=4、正常关闭重开后发现 CPU 变为 1。原因是 XAML 初始最大值和 `_localCpuLimit` 都为 1，真实 CPU 查询前已裁剪恢复值。改为未知时保留输入，真实上限返回后再应用；资源读取失败不把填写重置为 1，后台预览/提交仍校验。移除新建页常驻“功能接入状态”开发说明，保留实际操作提示。
- F014/F021：实际 Ctrl+8/Ctrl+7 首次进入空目录页面会因侧栏刷新报错。自动刷新现在在空目录时不发现/读取，结果页“内部”开关同样处理；显式按钮和 Enter 的校验保留。最终可见窗口后处理页显示“选择目录以发现 ODB 文件”，没有错误栏。

### 自动检查与构建

1. 生产 `WorkbenchProfileChecks` 14 项通过，覆盖默认兼容、规范化实例标识、不同配置、无效路径及 Python 环境，日志 `GPTWork/native-ui-profile-checks-20261118.log`；新增 pytest 包装。先期 shell/session/host 53 项通过，`native-profile-regression-20261118.log`，64770 退出 0。
2. CPU 与结果页修复后：项目 `.venv` 执行 `tests/winui/test_shell_contract.py`、`tests/winui/test_session_bindings.py`、`tests/winui_host/test_shutdown_api.py`、`tests/control_plane/test_cpu_policy.py`、`tests/control_plane/test_job_drafts_api.py`、`tests/control_plane/test_results_api.py`，`--basetemp=GPTWork/pytest-native-recovery-fixed-20261118`；72 项通过，22.59 秒，21559 退出 0，日志/XML `GPTWork/native-recovery-fixed-regression-20261118.*`。后处理空目录最后一行修正的追加检查见本节收尾，不冒称这 72 项包含后改内容。
3. 最终 WinUI 构建命令 `dotnet build winui/AbaqusTools.WinUI/AbaqusTools.WinUI.csproj -c Debug --no-restore -p:OutputPath=G:/PythonProject/abaqusTool/GPTWork/winui-native-startup-final-20261118/ -p:OutDir=G:/PythonProject/abaqusTool/GPTWork/winui-native-startup-final-20261118/`：0 警告/错误，11.88 秒，78229 退出 0；日志 `GPTWork/winui-native-startup-final-build-20261118.log`。前三次构建 50254/50155/33869 均已结束，旧构建及失败回执保留。所有命令 TEMP/TMP 使用 G: GPTWork。

### 原生证据和限制

- 使用真实 WinUI 窗口与 CUA 无障碍树/键盘编辑和观察，不是独立控件探针。首实例 199180、后台 199840：名称与 CPU=4 实际定期落盘；同配置重复启动 220864 退出 0，原窗口/后台身份保持；Alt+F4 正常关闭，后台退出、描述符移除。记录的两份日常 JSON 摘要不变，`profile-verification.json`。
- 第二实例 212296 暴露 CPU 恢复丢失，已正常关闭；第三实例 154516（`winui-native-recovery-fixed-20261118`）观察到 CPU=4 恢复、常驻说明移除、结果空目录无错误。系统文件夹选择器选中 G: 测试 results，页面报告“结果目录已读取 · 1 个范围”；Ctrl+7/8 切页可用，GIF 帧率输入从 25 改为 30 可见。未选择 ODB/工作区，未声称帧率跨重启保存；该普通 CSV 根目录无时间/ODB 范围，未验证记录预览/导出。正常关闭后名称、CPU=4、结果根目录仍落盘。
- 最终构建第一次普通工具启动 PID 173700/后台 202548，进程存在但 CUA 窗口/应用列表无窗口。没有重复启动；先核对 PID、创建时间、路径、独立配置和空闲关闭状态，只结束该原生测试实例，再向原后台提交 idle 关闭并确认退出/描述符移除；`startup-final-unlisted-cleanup.json`。这是测试清理，不计为正常关窗通过。
- 同一二进制改从已授权的可见桌面启动：168436/窗口 5053578/后台 219640。结果目录自动恢复并读取，后处理空目录初态无错误；Alt+F4 后窗口消失，原生及子进程 47668/19700/219640 全部退出，描述符移除。最终 `verification-final.json` 状态为 `partial-native-acceptance`，日常两份 JSON 摘要未变，CPU=4 仍保存。没有启动求解或移动模型。
- 截图仍报 `window capture timed out: timed out waiting on channel`；坐标点击报 `coordinate input geometry is unavailable`，Windows 文本选择接口不可用。用户确认真实窗口正常显示，但这不是布局验收截图。八页鼠标、日志拖选、悬停、主题/跨屏/缩放、导出取消及有任务时关闭仍待，不能用可读写输入或构建替代。

### 准确续接点

收尾追加 `tests/winui/test_shell_contract.py`、`tests/control_plane/test_postprocessing_api.py`、`tests/control_plane/test_discovery.py` 共 50 项功能检查通过；同次 49 项文档检查有 1 项失败，原因是功能索引误写 `cpu_policy.py` 所在目录，已改为实际 `modules/submitter/cpu_policy.py`，未修改产品源码或测试断言。首轮 98 passed / 1 failed、8.83 秒，`GPTWork/native-startup-final-regression-20261118.log` / `.xml` 保留。修正后完整文档检查 49 passed，0.12 秒，`--basetemp=GPTWork/pytest-native-docs-final-20261118`，`GPTWork/native-docs-final-20261118.log` / `.xml`。Ruff 检查改动 Python 测试及差异空白检查均通过。

本轮自有原生窗口、后台和全部构建/回归句柄均已结束，最新最终核对 `GPTWork/native-acceptance-20261118-a/verification-final.json`。当前开发入口是 `GPTWork/winui-native-startup-final-20261118/AbaqusTools.WinUI.exe`，依赖项目控制面；129b257 完整目录/安装候选不包含本轮改动。最终文档导航、最后空目录修复相关回归、Ruff、差异检查通过。代码、测试和文档已提交 `cf0928348f3a90a20aedde600b9edb1eacdba2af` 并推送 GitHub main；实际 `git ls-remote` 与本地 HEAD 一致，推送后工作区干净。本段是随后补记的核对回执；最终文档提交以实际 Git HEAD 为准，不为补记重复构建相同开发版。

继续原生验收时使用已授权可见桌面与同一独立配置，先检查进程，不能再把普通工具启动后“没有窗口”直接记成产品故障或重复运行。真实鼠标/截图工具限制仍需解决；优先补日志选区、提示、尺寸和结果记录/导出，再逐项八页。真实 SSH/GPU/MPI、连续三级工程 ODB、无开发环境目标机及签名缺口继续保留。完整目标保持 active。

## 2026-11-18 · 可取消导出进入完整候选及包内验证

以下为恢复前的历史阶段；暂停状态已由本页顶部的新授权覆盖。

本轮验收文档已提交并推送208a244c7135a8a32895470b4e1951e0431b3829，实际ls-remote核对main与本地一致、工作区干净。随后查询周额度剩余15%，达到用户此前明确设定的暂停线；保存本续接点后将目标设为paused，不再开始新开发或验证。恢复时从下述准确续接点继续，原生操作暂停仍需用户另行解除。完整迁移仍未完成。

从干净129b2573077906eee3472502daba7839f4ac32a4继续，上一轮已提交/推送并实际核对GitHub main与本地一致，属于实际进展。使用项目解释器、G: TEMP/TMP运行build_release.py --no-restore，62251退出0；新目录 `GPTWork/release-win-x64-bbb1a83a8997/AbaqusTools`，sourceDirty=false，1671清单文件/19 worker，含清单355060382字节。manifest SHA256为 `2c3d884126e77525c9bb865b31b947c5ee32eba4bee7938ceba277897dc0d2ec`。相对22e47f6候选新增ADR0021，无移除路径、18项文件变化；完整摘要、来源祖先和禁止ODB/INP/Qt/虚拟环境混入均通过，回执 `GPTWork/result-export-release-verification-20261118/inventory.json`。

包内依赖探针 `bundle-probe-56fhtv1x/verification.json`（位于上述验证目录）通过默认配置、19 worker、GIF、Agg、xlsx、SSH加密和Qt-free。正式C#主机 `GPTWork/result-export-release-host-20261118/ControlPlaneHost.Tests.exe` 构建0警告/错误0.60秒，包内后台启动/资源与队列API/正常退出通过，frozen-host.log和host-build.log保留，descriptor确认移除。未传--odb，不调用求解、用户SSH或业务窗口。

进一步直接引用完整包中的AbaqusTools.WinUI.dll运行既有24项导出文件检查，未重新编译ResultFileExport实现。测试加载的DLL与完整包SHA256相同（`01209a261bd31af760b4581fd0706a00b84a9d6cf29b1680f4d8978404d47190`），文件中途取消、源不变、重名不覆盖、部分失败/已完成保留等全部通过；compiled-export/verification.json及assembly-verification.json、compiled-export-03.log保留。入口 `GPTWork/result-export-bundle-checks-20261118/ResultExportBundle.Checks.csproj` 与Program.cs，仅引用生产DLL和既有检查文件；数据仅G:合成CSV/JSON/TXT，不是原生页面验收。

额外探针的失败如实保留：首次窗口目标框架隐含还原访问NuGet被拒，9624退出1，compiled-export.log；改为无新增依赖的net10.0后，WinUI模块初始化找不到测试目录里的Microsoft.WindowsAppRuntime.dll，compiled-export-02.log，尚未执行24项检查。核对自有PID220188及创建时间/路径和子进程16336后结束失败探针，72394终态15，确认两者消失、没有业务窗口；未操作未知进程。最终探针在调用前配置完整包本地DLL目录，并用独立方法和异常边界执行；24项通过退出0，compiled-export-03.log。无需修改产品源码/运行库。CIM只读过程查询曾拒绝访问，后用Get-Process和项目psutil核对；Windows通配路径检索失败不计为产品故障。

正式标识安装候选 `GPTWork/installer-win-x64-b1639b2aeb30/AbaqusTools-0.1.0-win-x64-setup.exe`，58592退出0，负载与安装器来源均为干净129b257；1672安装项，125608366字节，SHA256 `168b1eece5c340fea44a43f9214a00e97455bdadd090769d3887f29cfa890e61`，payloadId为129b25730779-2c3d884126e7。摘要、来源、PE架构核对通过（引导器0x14c，应用/后台0x8664）；签名NotSigned。installer-artifact.json和installer-signature.json位于本轮验证目录。

相同负载测试身份候选f4a53d0a13f4，与保留的22e47f6测试候选d43eaffd9617执行verify_installer.py；78046退出0，`GPTWork/installer-lifecycle-e2b22336049c/verification.json` verified。陌生/链接目录拒绝、中文空格目录初装/全摘要、活动自有后台拒绝升级/卸载、正常退出后升级保留旧版本和用户样本、开始菜单指向更新、安装后正式主机API及卸载保留用户文件均通过；forcedCleanupPids/remainingOwnedPids为空，registrationRemaining=null。正式身份未实际安装到默认目录，原生安装向导/目标机未验收。新旧包与失败记录保留。

收尾文档导航49项与安装清单11项共60项通过0.16秒，`GPTWork/result-export-release-verification-20261118/docs-installer.log` / `.xml`；差异空白检查通过。本轮未重跑无关完整回归，包内文档保持构建时快照，最终回执在仓库。

准确续接点：本轮只新增完整候选和验收文档，产品源码仍为129b257；所有打包/探针/主机/安装生命周期句柄均已终态。文档检查后提交并推送，准确提交号以实际Git核对为准，不为文档再生成相同包。下一步按交付核对清单继续检查八页与PySide业务映射；结果页NavigationCacheMode.Required已只读核对，换页/返回时导出进度和取消、关闭30秒提示仍需原生验收，不能用包内服务检查代替。原生操作恢复确认未到，不启动桌面；真实SSH/GPU/MPI、连续三级工程链、无开发环境目标机和签名缺口仍在。整体目标未完成；禁止C:ODB、未移动用户模型。

## 2026-11-18 · F001/F021 可取消结果导出与关闭等待

从干净24dd38fb9bac932b458fd48b576ab63afe564bc6继续，上一轮完整候选/安装生命周期及GitHub同步是实际进展。先核对PySide _export_selected与WinUI OnExportClicked、PendingResultFileOperation，向用户说明进度/取消/部分结果/关闭等待方案，再实现独立ResultFileExport服务与ResultBrowserPage.Export。1MiB缓冲、后台异步复制、约100毫秒进度节流，只读共享源并核对长度/修改时间；本次`.part`完成后不覆盖发布，重名自动编号。取消/失败保留已完成项并报告剩余，清理失败保留临时路径；目录和索引排除临时导出。导出和回收从选择/确认框前登记关闭等待、互斥保护；30秒未结束则关闭失败并提示，不中止原操作。

首次专项命令dotnet run --project tests/winui_results/ResultBrowser.Tests.csproj --no-restore -- --export-checks 指向G:目录时，因缺project.assets.json报NETSDK1004，未执行检查。dotnet restore --ignore-failed-sources完成（40毫秒，无新增依赖）；随后21项初版生产文件检查通过，日志 `GPTWork/result-export-checks-20261118.log`，初次失败输出在工具回执中，重跑覆盖了同名日志，不把它计为测试通过。加入源文件占用/并发重名/临时目录排除后，最终24项生产文件检查由pytest包装验证。

49875退出0，相关回归46项通过11.29秒（`GPTWork/result-export-regression-20261118.log` / `.xml`），包含24项文件检查包装、壳层/页面登记、结果API/索引/部分输出以及正式C#客户端分页/宽表检查。16MiB合成文件中途取消、已有文件不覆盖、并发重名、原始内容不变均验证；所有数据仅G: GPTWork，不涉及工程ODB。既有结果页10项异步状态/表格与6项回收路径检查通过（`GPTWork/result-export-existing-checks-20261118.log`），未调用实际回收站。首次WinUI构建39462退出0、0警告/错误17.28秒；最终构建退出0、0警告/错误9.00秒（`GPTWork/result-export-winui-build-final-20261118.log`），输出 `GPTWork/winui-result-export-20261118`。所有构建/测试句柄均已终态。

收尾49项文档导航通过0.09秒（`GPTWork/result-export-docs-20261118.log`）；Ruff初查发现两处既有导入格式，整理后全部通过，未改算法。功能索引、说明、ADR0021、Wiki、验证及交接已同步。实际周额度剩余16%，未到用户15%暂停线。

准确续接点：代码/测试/必要文档一起提交并同步GitHub；22e47f6完整候选不含本轮导出修复，之后从干净源码更新候选。原生选择器/进度/取消/关闭与页面高度布局仍待验，测试不能替代真实业务操作。未建立跨重启导出历史，异常进程结束可能遗留不可见`.part`，不自动清理其他操作产物；真实SSH/三级链/目标机/签名等缺口仍在，目标保持active。

## 2026-11-18 · 当前作业路由进入完整候选与安装验证

从干净22e47f61bd17f1077de69c920c1bace67516ef26继续，上一轮实际完成代码/测试/文档及GitHub main同步。本轮使用项目解释器、G: TEMP/TMP运行build_release.py --no-restore，50985退出0，生成 `GPTWork/release-win-x64-e3274f974142/AbaqusTools`。来源22e47f6、sourceDirty=false；1670清单文件、19 worker，含清单355028418字节，manifest SHA256 `32ea575cffc356e7354e2da65557585e2aa3adeb7c764afdf92aec12eb37a75d`。对比d5f9e76完整目录，无新增/移除路径，17项文件变化；完整摘要/禁止模型与Qt/虚拟环境混入均通过，回执 `GPTWork/job-route-release-verification-20261118/inventory.json`。源码祖先核对d5f9e76。

包内依赖探针退出0，`bundle-probe-blysp6b0/verification.json`（位于上述验证目录）验证默认配置、19 worker、GIF、Agg、xlsx预览、SSH加密和Qt-free；正式C#主机 `GPTWork/job-route-release-host-20261118/ControlPlaneHost.Tests.exe` 构建0警告/错误0.57秒，针对新包启动/资源与队列API/正常退出通过（frozen-host.log），descriptor确认移除。没有传--odb，没有运行Abaqus或用户SSH，没有打开应用窗口。

正式标识候选 `GPTWork/installer-win-x64-fa6e79921794/AbaqusTools-0.1.0-win-x64-setup.exe`，负载/安装器均为干净22e47f6；1671安装项，125595242字节，SHA256 `6981145356bf544d08c7c359e52d9c7c730041688d59e00f8c1bb0c82d138514`，payloadId为22e47f61bd17-32ea575cffc3。安装器摘要、来源、PE架构核对通过，引导器0x14c、应用/后台0x8664；签名NotSigned。回执installer-artifact.json/installer-signature.json在上述验证目录。

使用同一新负载构建独立测试身份候选d43eaffd9617，与保留的旧7c874d3测试包b7f81001e859运行正式verify_installer.py，22060退出0。`GPTWork/installer-lifecycle-c027e16d589d/verification.json` verified：陌生目录及链接祖先拒绝、中文空格目录初装/全摘要、活动自有后台拒绝升级与卸载、正常退出后升级保留旧版本与用户文件、开始菜单目标更新、安装后正式主机API/退出、卸载清除登记/快捷方式并保留用户文件，全部通过。forcedCleanupPids/remainingOwnedPids为空，registrationRemaining=null。新旧安装包和历史产物保留；正式标识没有安装到用户默认目录，不代表原生向导/无开发环境目标机验收。测试身份和正式候选的payloadId/清单摘要已核对一致。

收尾文档导航49项与安装清单11项共60项通过0.31秒，`GPTWork/job-route-release-verification-20261118/docs-installer.log` / `.xml`；差异空白检查通过。仅更新发布回执文档，产品负载仍来自干净22e47f6，不为文档再生成相同安装包。

准确续接点：本轮所有构建、探针、主机和生命周期句柄均已终态；文档提交并推送后核对远端实际HEAD，不重跑相同候选。下一独立缺口已只读定位：ResultBrowserPage.xaml.cs的OnExportClicked既没有导出忙碌保护，也没有把异步复制登记到PendingResultFileOperation，而关闭协议仅等待后者；重复点击/关闭时可能与未完成导出冲突，部分失败也只报通用错误。下一轮先说明进度、取消、部分结果与关闭等待方案，再接入共享文件操作边界。原生暂停、真实SSH/三级链/目标机/签名仍待；整体目标active，禁止C:ODB且未移动用户文件。

## 2026-11-18 · F001/F005/F014 当前作业结果路由

从干净6676e074cec25c974b016f1e8f78a8ad232272ac继续；上一轮检查、目录/安装候选验证及推送是实际进展，最终文档推送已完成且远端main与本地一致。先核对modules/routes.py和workspace.py旧版语义、WinUI两个菜单同一只切页入口及现有LoadOdbPathAsync，再向用户说明方案后实现。新增JobPostprocessTarget/JobPostprocessRoute与MainWindow.Postprocessing，从当前队列/概览/本地草稿解析；重新读运行快照、核对运行批次；已发布归档缺失不回退旧副本，活动/未确认/锁定/缺失/多选/远端分别提示。远端不自动下载，不启动求解。

LoadOdbPathAsync改为等待已有初始化/恢复、返回真实定位结果；DiscoverCoreAsync接受目标目录和页面有效性回调，先保留旧工作区，再请求发现，不在忙碌/待恢复草稿时改RootTextBox。扫描失败保留列表，结果缺失不报告成功，目标工作区草稿待选择时不自动选中行。菜单等待期间核对页面与源选择，侧栏ODB入口也带有效性保护。

首轮专项5项通过7.96秒（`GPTWork/job-route-tests-20261118.log` / `.xml`），包括28项生产路径检查，以及4种归档状态各2项正式C#客户端/真实本机HTTP路由与发现检查；不同输入名/运行名、中文空格目录，前后文件字节完全一致。仅G:字节夹具，不是有效Abaqus ODB，不声称模型提取通过。WinUI初次构建22875退出0，0警告/错误21.86秒，`GPTWork/job-route-winui-build-20261118.log`，输出 `GPTWork/winui-job-route-20261118`。后续侧栏保护、提示清理、壳层接线测试和文档更新后，需完成最终相关回归与构建。

相关回归72655退出0，111项通过18.14秒（`GPTWork/job-route-regression-20261118.log` / `.xml`），包含正式主机关闭/草稿/菜单/路由、36项壳层、登记字段、发现、旧路径规则及49文档检查。既有后处理174项检查通过（`GPTWork/job-route-postprocess-checks-20261118.log`）。中间最终构建25288退出0，0警告/错误14.45秒；复查补充规范化等价绝对输入路径，避免含“.”时跳过已有运行记录，并验证后台不可用时不回退旧结果。专项10424退出0，5项通过9.39秒（`GPTWork/job-route-delivery-20261118.log` / `.xml`），其中路径检查从28增至30，四种归档HTTP场景不变，与111项重叠不累计。交付构建31872退出0，0警告/错误13.88秒（`GPTWork/job-route-winui-build-delivery-20261118.log`）；Ruff与差异检查通过。所有测试/构建句柄已终态。

收尾文档导航49项通过0.09秒（`GPTWork/job-route-docs-20261118.log`）；功能索引、功能说明、Wiki、版本日志、验证与交接已同步，路径检查只核对记录来源，不检查ODB内容。当前实际周额度剩余19%，未到用户15%暂停线。

准确续接点：代码/测试/必要文档一起提交并按已授权范围同步GitHub，提交号以实际核对为准。下一步从干净提交更新完整目录与安装候选，并核对包内依赖/主机和来源；d5f9e76完整候选尚不含本轮变更，不冒称已进入安装包。原生操作仍因用户Esc暂停，真实SSH/三级工程链/目标机/签名缺口未解除。验证所有临时和ODB输出仅G:项目GPTWork，没有移动用户ODB。整体目标继续active，不能因路径和构建通过改称完整迁移完成。

## 2026-11-18 · d5f9e76完整候选及用户授权推送

本轮菜单/目标保护源码已提交d5f9e76615f4e312d4297e7514dea1e75d879a4f。从干净提交运行build_release.py --no-restore，34265退出0，生成 `GPTWork/release-win-x64-2c491d8001f9/AbaqusTools`。完整核对1670清单文件/19worker，含清单355000481字节，manifest SHA256 `42c108007dccc0b6b647159e390d46c5adab368f256a55b569921812e4c18031`；相对c245b91545d7新增ADR0020、无移除路径、20项变化，无ODB/INP/Qt/虚拟环境混入。`GPTWork/command-release-verification-20261118/inventory.json` verified，核对0492fbc为祖先。

包内依赖探针退出0（bundle-probe.log，bundle-probe-832kzh6y/verification.json），默认配置、worker、GIF、Agg图表、xlsx预览、SSH加密导入、Qt-free通过。正式C#主机 `GPTWork/command-release-host-20261118/ControlPlaneHost.Tests.exe` 对新包启动/资源/队列/正常退出通过（frozen-host.log），descriptor已消失；未传--odb、未调用用户Abaqus或SSH，没有原生窗口。

正式标识安装候选 `GPTWork/installer-win-x64-cc6a49dda23f/AbaqusTools-0.1.0-win-x64-setup.exe`，75847退出0；负载与安装器均为干净d5f9e76，1671安装项，125588867字节，SHA256 `6a8f73777220244c9a3e46dc66a8e42d1d20383eb39b9ee4bdbcf19b73ebed7e`。验证目录installer-artifact.json核对来源/摘要/PE（引导器0x14c，应用/后台0x8664），installer-signature.json为NotSigned。本轮未安装该候选，未重跑新负载生命周期；旧7c874d3生命周期记录仍保留且不冒充本轮实测。

用户在本轮明确要求“完成这一轮修改检查后提交远端git push”，此前推送确认阻碍解除，原生暂停未解除。核对origin为 https://github.com/Tch02w/abatool.git、分支main，fetch成功，远端无新增分叉，本地领先49个提交；git push origin main的28299退出0，1ad194e..d5f9e76 main→main，随后HEAD与origin/main均为d5f9e76615f4e312d4297e7514dea1e75d879a4f。以下历史“未收到确认/未推送”只描述当时情况。

发布回执文档导航49项通过0.14秒（`GPTWork/command-release-verification-20261118/docs-final.log`），随后统一使用手册和功能说明中的候选版本，不改产品源码。文档收尾提交与推送的准确提交号以实际Git核对为准，避免在提交内容中预填自身提交号。

准确续接点：发布回执/当前状态等文档检查后提交并同步main，再核对远端HEAD。所有构建、包内检查及首次推送句柄已经结束，无自有长任务待收。下轮独立缺口：MainWindow.xaml两个后处理菜单共用只切页的OnPostprocessingMenuClicked，现有OdbPostprocessingPage.LoadOdbPathAsync未接到“当前作业送入后处理”。先核对选择/归档/结果源及PySide基线，给用户说明方案，再实现，不猜测或复制模型。原生/工程环境/三级链/签名/新负载生命周期仍待，整体目标active。

## 2026-11-18 · F001/F004/F005/F008 菜单状态与目标一致性

从干净0492fbc继续，上一轮为实际代码/测试/文档提交进展。先说明共用状态与等待页面后复核，再实现App.Commands/WorkbenchCommandState、MainWindow.Commands、菜单命名/终止入口；页面执行方法也使用同一条件。队列选择只终止活动ID交集并列名确认；菜单等待后选择变化不执行。主窗口每个既有状态周期只读观察，队列页活跃时复用自身轮询；忙碌/版本保护使旧读数不能覆盖操作。资源首次加载后选择原连接，无匹配行不回退本机。

首次24项生产状态检查通过（`GPTWork/command-state-checks-20261118.log`）。首次WinUI构建27854退出0，4条CS0252引用比较警告（同两处重复），23.94秒；改用ReferenceEquals后44181退出0、0警告/错误18.44秒（command-state-winui-build-final-20261118.log）。首轮相关回归78106退出1，55通过/1失败28.80秒（command-state-regression-20261118.log/xml）：旧约束要求后台SSH刷新保持工具栏可交互。保留该检查，拆出RemoteRefreshBusy，只阻止重复远端刷新/断开，本机刷新及配置编辑仍可用；增加2项政策检查，旧后台响应在连接变更后丢弃。

进一步消除请求发送前后换连的间隙：刷新/断开带非敏感profile，控制面在通信锁内用既有server_identity核对，不匹配409 REMOTE_CONNECTION_CHANGED，旧客户端未附profile保持兼容。新增同名主机/指纹/计算目录变化的6项真实HTTP拒绝/匹配通过测试，以及生产C#客户端只读观察和目标核对。所有远端为替身，本机HTTP是真实接口；不调用用户SSH、求解或原生窗口。

最终生产状态检查26项通过，包含于正式客户端包装；11596退出0，20项服务器/正式客户端定向回归通过64.40秒（`GPTWork/command-target-regression-20261118.log` / `.xml`），其中只读观察4项和目标核对5项使用真实本机HTTP与替身服务器。30353退出0，其余92项相关回归通过12.58秒（`GPTWork/command-state-regression-final-20261118.log` / `.xml`），含49文档、35壳层、页面登记、队列API、运行中远端断开保护；没有放宽原后台刷新工具栏约束。最终WinUI构建60463退出0，0警告/错误15.24秒（`GPTWork/command-state-winui-build-delivery-20261118.log`），输出 `GPTWork/winui-command-state-20261118`，非完整发布包。所有本轮构建/测试句柄已结束。

最终文档导航49项通过0.10秒（`GPTWork/command-state-docs-final-20261118.log`），Ruff和差异空白检查通过；与92项重叠，不累计。准确续接点：代码、测试和ADR0020/功能/Wiki/交接文档一起本地提交后，从干净提交更新完整目录与安装候选。旧7c874d3完整包保留，尚不含0492fbc或本轮菜单变化。测试TEMP/TMP、数据与输出统一G:项目GPTWork，禁止C:ODB，不移动用户ODB。原生恢复和具体GitHub远端确认仍未收到，不启动桌面、不推送；目标保持active。实际查询周额度剩余21%，未到此前用户15%暂停线。

## 2026-11-18 · F001/F003 显式新建与草稿保护

从干净25b9d18继续，上一轮分类为实际进展（发布验证、文档与本地提交）。先核对PySide6的open_submission_wizard/reset_for_new_job并说明方案，再实现独立菜单动作；不将普通导航变成清空。新增NewJobDraftReset确认/独立快照/先保存后发布；WorkbenchSession协调日常/系统结束写入，避免旧控件值排到重置写入后。MainWindow取消不切页，提交/预览忙碌和重复点击拒绝，普通关闭等待用户完成确认或保存；保存失败保持原草稿，空页/未访问页面也支持。清任务名称/INP/oldjob/Fortran，保留资源设置和独立ODB合并草稿，成功清旧预览并定位输入框。新建页登记顺序改为执行方式先于文件路径，修复远端恢复时路径被清除。

16项生产状态/真实JSON检查通过：`GPTWork/new-job-reset-checks-20261118.log`，证据目录同名无.log；取消、忙碌、确认期间结束会话、保存延迟/重复、保存失败/损坏原件、重试、空页/仅名称、资源原文/其他页/窗口和不可变快照。测试仅字符串ODB路径，未创建ODB。既有7项持久化+15项系统会话检查通过（new-job-reset-session-checks-20261118.log），未执行OS关闭。主机编译0警告/错误3.15秒；WinUI构建40168退出0，0警告/错误27.65秒，日志new-job-reset-winui-build-20261118.log，输出 `GPTWork/winui-new-job-reset-20261118`（开发构建，非完整发布包）。

相关Python回归99项通过29.10秒，97989退出0，回执 `GPTWork/new-job-reset-regression-20261118.log` / `.xml`：实际HTTP关闭/图恢复、16项新建专项包装、页面登记顺序、壳层、作业草稿API/领域及49文档。补充导航入口忙碌保护，防快捷键或回调在确认/保存期间切页。最终WinUI构建20552退出0，0警告/错误15.24秒，日志 `GPTWork/new-job-reset-winui-build-final-20261118.log`；全部构建与相关回归句柄结束。所有测试TEMP/TMP、数据和输出在G:项目GPTWork，未创建C:ODB或移动用户ODB。

收尾85项通过0.24秒（49文档、35壳层、1页面登记，与99项重叠不累计），`GPTWork/new-job-reset-docs-final-20261118.log`；Ruff和差异空白检查通过。代码/测试/功能说明/Wiki/候选日志/索引一起本地提交，提交号以实际Git为准；没有未收回的测试或构建句柄。

准确续接点：下一步继续合同第3节菜单与页面共用可用状态：现有菜单开始/停止/刷新/断开无状态绑定，页面自身分别在JobQueuePage.ApplyRuntime和ComputeResourcesPage.UpdateButtons设置可用性，DisconnectAsync直接调用远端命令。需共享同一状态源并核对未连接、忙碌和页面未加载时的行为；已向用户说明方案。原生操作暂停、具体GitHub远端确认仍未收到，不打开桌面、不推送；7c874d3完整包不包含本轮菜单改动。整体目标继续active，不以本项补齐代表八页验收完成。

## 2026-11-18 · 草稿恢复后的完整候选与安装验证

收尾：完整回归979项/9子检查通过；最终文档导航49项通过0.19秒，回执 `GPTWork/draft-release-verification-20261118/docs-delivery.log` / `.xml`。首次文档检查48通过/1失败（docs-final.log/xml）是把pytest节点标识写成源码路径，已拆分准确文件与函数名，没有放宽检查。README及Wiki补齐安装版/源码版启动区别，开发验证使用G:隔离目录，发布说明去掉过期“无卸载程序”描述并禁止沿用历史C:ODB目标。Ruff与差异空白检查通过；本轮仅测试和文档变更，不重建相同产品负载，不重跑已通过整套测试。最终本地提交号以实际Git为准，未推送。

本轮起点为干净7c874d33c405ad7ff07fadfce03ef74020ebb41e；上一轮为实际代码/测试/文档提交进展。使用项目解释器、G:测试TEMP/TMP运行 `packaging/build_release.py --no-restore`，95809退出0，生成 `GPTWork/release-win-x64-c245b91545d7/AbaqusTools`。清单列1669文件（清单本身另计）、19 worker，含清单总字节354939886；来源7c874d3、sourceDirty=false。相比旧6d5279845a23新增5份文档、无删除路径，30文件变化。完整核对回执 `GPTWork/draft-release-verification-20261118/inventory.json`，核对4f135a7/3d9ab94均为来源祖先，无模型/Qt/虚拟环境混入。

包内 `--check-bundle` 退出0，回执 `bundle-probe-nnsq4uhj/verification.json`（位于上述验证目录），验证默认配置、全部worker、GIF、Agg图表、工作簿预览、SSH加密导入和Qt-free。正式C#客户端 `--launch-bundle` 指向新包及独立G:运行目录，启动、资源/队列API、正常退出通过（`frozen-host.log`），descriptor已移除；未使用`--odb`，未调用Abaqus或SSH。

正式标识安装候选 `GPTWork/installer-win-x64-c513706de2c4/AbaqusTools-0.1.0-win-x64-setup.exe`，14206退出0，125568327字节，SHA256 `eda00152065f40dfce3ff7d0688e8d3535d69cd011276ec6ae15ebac905baf38`。负载与安装器源码均为干净7c874d3；1670项安装文件校验包含release-manifest。`installer-artifact.json`核对摘要、来源、安装引导器0x14c/应用和后台0x8664；`installer-signature.json`为NotSigned。两份回执在验证目录。编译器签名复核Valid。正式标识未实际安装、未发布GitHub。

新负载另编译独立测试身份 `AbaqusTools.Workbench.WinUI3.Test.202611180002`，候选b7f81001e859，96170退出0；与既有旧测试包8a79e216e0c5（负载b2cfd57）验证升级。首个普通上下文命令在读取 `HKCU/Software/Microsoft/Windows/CurrentVersion/Explorer/Shell Folders` 时WinError 2退出1，发生在创建验证目录/安装之前，非产品失败。随后经审批在正常用户上下文运行同一隔离验证，26689退出0：`GPTWork/installer-lifecycle-4d8a268bb72f/verification.json` verified。

生命周期覆盖陌生目录拒绝、链接祖先拒绝、中文空格首次安装与全摘要、活动自有后台拒绝升级/卸载而不被终止、正常退出后升级且保留旧版本/用户文件、开始菜单旧/新目标、安装后正式主机启动/API/退出、卸载清除测试登记/菜单且保留用户文件。forcedCleanupPids和remainingOwnedPids均为空，registrationRemaining=null；没有剩余自有进程或测试登记，没有原生业务窗口/求解。只移除本次安装器登记的测试程序；历史包、日志和用户ODB未移动或清理。

首轮完整无桌面回归：70460已退出1，978通过、1失败、9子检查通过，640.28秒，回执 `GPTWork/draft-release-verification-20261118/full-suite.log` / `.xml`。命令 `python -X utf8 -m pytest tests -q --ignore=tests/submitter/test_native_window_startup.py --tb=short --basetemp=GPTWork/pytest-draft-release-full-20261118 --junitxml=GPTWork/draft-release-verification-20261118/full-suite.xml`。TEMP/TMP及两类数据目录位于 `GPTWork/draft-release-full-temp-20261118`，QT_QPA_PLATFORM=offscreen；已核查测试中C: ODB字符串只用于命令/界面数据断言，不作为写入目标。必须开窗口的测试明确排除。

失败为 `tests/control_plane/test_remote_jobs_api.py` 中 `test_active_remote_job_prevents_accidental_session_disconnect` 的固定3秒等待。只读检查其 `runtime/remote-jobs.sqlite3`：createdAt为08:31:29.845Z、updatedAt为08:31:34.836Z，最终running/tracking、launchState=started、error=null；并非已证实断开保护失效。原用例独立复测1项通过2.19秒（remote-repro.log/xml）。随后只改测试，用启动/监测Event而非持续HTTP轮询等待；显式暂停模拟启动，分别在starting与running阶段核对409/REMOTE_SESSION_BUSY及连接保留，finally释放测试门闩。该模块4项通过7.54秒（remote-gated.log/xml），Ruff通过，产品源码和发布物未改。

最终完整回归99701已退出0：**979项及9子检查通过，579.98秒**。新TEMP/TMP为 `GPTWork/draft-release-full2-temp-20261118`、basetemp为 `GPTWork/pytest-draft-release-full2-20261118`，回执 `GPTWork/draft-release-verification-20261118/full-suite-final.log` / `.xml`。排除原生窗口启动测试，不计为通过；没有启动求解。普通WMI进程探针因隔离账户权限拒绝；随后只读psutil探针48697已正常退出，原pytest进程终态由70460确认，未因探针失败重启原任务。全部本轮构建、安装和完整回归句柄已结束。

合同核对发现下一独立实现项：`MainWindow.xaml.cs:339`的`OnNewJobMenuClicked`仅SelectRoute。PySide6基线 `modules/submitter/main.py` / `open_submission_wizard` 会先确认当前INP/oldjob/Fortran草稿；`workbench_ui.py` / `reset_for_new_job`清空任务文件/名称、回本地执行并保留通用资源值。WinUI缺这个动作，不能将整体剩余事项只归为环境。已向用户说明将区分普通切页和明确新建，下一步补确认/重置/忙碌及恢复保护，再独立测试与文档；本轮不在完整回归过程中修改业务源码。

准确续接点：本轮最终完整回归已经收回，不重跑。文档收尾后一起本地提交；下一独立实现为上述F001/F003新建动作，需等待页面草稿恢复后重置，确认取消不清除，提交/预览忙碌时拒绝，持久化失败明确保留草稿，并保留通用资源配置。现有新包来源7c874d3，本轮仅测试及文档变更，包内文档是构建时快照；后续菜单改动不冒充已经在该包中，旧包保留。原生操作与具体GitHub main远端确认未收到，未启动桌面、未推送；整体目标active，仍缺真实环境/三级工程链/目标机/签名及原生验收。16:49实际查询周额度剩余24%，未达用户此前15%暂停线。

## 2026-11-18 · F001/F022 后处理工作区及未确认弹窗草稿

从3d9ab94继续本轮草稿实现，保留既有改动。新增 `OdbPostprocessDraftRecovery`、`OdbPostprocessingPage.Drafts.cs`、`OdbPostprocessingPage.DialogDrafts.cs`；正式工作区保存复用捕获函数，结果图与后处理共用 `RecoveryDraftFile<T>` 串行磁盘写入。原始输出字符串及四类弹窗（提取参数、图例、分组管理、组内顺序）接入日常和会话结束检查点。未确认填写不转为业务提交；根目录、正式配置及最近发现的源身份不符时只能查看/保留副本。恢复准备新行且清除结构有效性；输入恢复异常尝试回滚，保留原件及副本；弹窗保留/恢复期间阻止关闭竞态。切换目录前等待旧草稿写盘。

用户追加按钮问题已核实：ResultBrowser的「读取目录」已有空闲Collapsed、颜色绑定和内容居中；本轮将相同规则应用到后处理「发现 ODB」，消除闲置圆环占位。没有启动原生窗口或用旧候选冒充本轮渲染验收。

实际失败与修复：初次构建 `GPTWork/postprocess-draft-build-20261118.log`（35919退出1）发现StackPanel没有IsEnabled，改为待恢复时收起正文、禁用确认；第二次构建 `postprocess-draft-build-20261118-02.log` 及首次专项编译发现只读显示属性被赋值，改为从基础元数据计算。最终构建 `postprocess-draft-build-20261118-03.log`，92660退出0，18.33秒、0警告/错误，输出 `GPTWork/winui-postprocess-draft-20261118`；不是完整发布包。

专项 `GPTWork/postprocess-draft-checks-20261118-02.log`：38项通过，实际JSON证据目录同名无.log；验证原文、不可变捕获、正式配置不变、目录/配置/文件大小/mtime/列表冲突、结构失效、损坏/超限/占用保护、逐字节副本、串行清除和重试。该专项只使用ODB路径元数据，没有创建ODB。`postprocess-draft-existing-checks-20261118.log`：174项既有后处理检查通过；`postprocess-shared-graph-checks-20261118.log`：16项既有结果图草稿检查通过。

初次相关Python回归 `GPTWork/postprocess-draft-regression-20261118.log`：41通过、1失败，31505退出1。失败为壳层静态检查仍查找直接ShowAsync，已同步到恢复包装入口；业务验证条件不放宽。最终相关回归含文档 `GPTWork/postprocess-draft-regression-final-20261118.log` / `.xml`：91项通过24.24秒，9657退出0；包含正式客户端真实HTTP关闭及结果图检查。所有测试TEMP/TMP、basetemp、输出均位于G:项目GPTWork，无用户ODB移动、无Abaqus求解、无原生或实际关机操作。

最终审阅补充数值回填原文/有限数值核对、发现目录首个await前锁定按钮和缺失组内顺序拒绝，避免控件归一化丢失半填文字及等待磁盘时重入。最终构建回执 `GPTWork/postprocess-draft-build-delivery-20261118.log`，81301退出0，0警告/错误；旧构建/失败记录保留。Ruff和差异空白检查通过；当前全部构建和相关回归句柄已结束。

收尾检查 `GPTWork/postprocess-draft-docs-final-20261118.log`：85项通过0.22秒（49项文档、35项壳层及1项页面登记，与前述91项重叠，不累计）。最终构建耗时12.93秒；全部句柄已结束，无待收回进程。

准确续接点：本轮代码、测试和文档一起本地提交，提交号以实际Git为准；之后从干净提交更新完整目录和安装候选。旧6d5279845a23目录包和cfa638b65fa8安装器不含4f135a7/3d9ab94及本轮源码；保留旧包。原生恢复/主题/显示比例及四类弹窗交互待验，完整迁移不标完成。原生恢复和具体GitHub远端确认仍未收到，不操作/推送。

## 2026-11-18 · F001/F012 结果图独立草稿恢复

开始于干净4f135a7。上一轮是实际源码/测试/文档提交进展，继续从复杂草稿缺口推进，未重复已通过按钮/GIF或安装验收。先说明独立草稿、匹配基线后恢复编辑、正式保存继续版本检查的方案。新增`OdbResultGraphDraftStore`/`OdbResultGraphDraft`、`OdbResultGraphEditor.Recovery.cs`和三种恢复入口；`WorkbenchSession.RegisterCheckpoint`让基本草稿与独立草稿分别尝试写入。捕获在UI线程同步完成，后续仅磁盘任务，不调用后台提交。

保存正式基线、原始输入、当前节点与目标；256节点/4MiB边界、运行descriptor路径及规范化内容/修订核对。冲突不能直接恢复，可查看复制或保留JSON副本并忽略。损坏原件不自动覆盖；保留副本成功并flush后才清活动检查点。确认重新读取期间锁住编辑并暂停定期捕获，避免归档后等待网络时旧草稿被重新写回。正式保存失败或修订冲突不清草稿，已保存但清检查点失败另行提示。

首轮`--graph-draft-checks`16项通过（`GPTWork/graph-draft-checks-20261118-01.log`），覆盖原文/不可变捕获、版本/同版本内容/环境冲突、节点序列规范化、循环拒绝、256节点、占用导致副本失败、正常/损坏文件逐字节保留、重试及不重复写盘。首次WinUI构建0警告/错误，75611退出0。补充重新读取并发保护和实际HTTP检查后，最终WinUI构建0警告/错误、17.40秒，96728退出0（`GPTWork/winui-graph-draft-build-final-20261118.log`）；Debug目录`GPTWork/winui-graph-draft-20261118`，不是完整发布包。

相关Python回归65项通过13.41秒，53749退出0（`GPTWork/graph-draft-regression-20261118.log`及`.xml`）：后台图23、正式客户端关闭/图恢复6、页面登记1、壳层35。其中新增真实HTTP用生产C#客户端完成4项检查：本地检查点不发布图、其他编辑后不能匹配、旧修订保存被拒绝且新图保留、原草稿仍在。无原生窗口/实际关机/求解；本轮JSON、测试占位ODB和测试TEMP/TMP均在G:项目GPTWork。

用户本轮追加完整目标约束：验证禁止向C:盘放置任何ODB（含测试/占位/复制件），可直接只读使用其他盘已授权目录，未经明确同意不得移动用户ODB。已写入AGENTS、维护工作流、当前状态与交付清单。没有移动用户ODB；历史C:跨卷回执只作既有证据，不授权重跑原目标。当前回归在新的G:basetemp与`graph-draft-temp-20261118`执行。

最终16项源码复核通过（`GPTWork/graph-draft-checks-20261118-02.log`，证据目录同名无.log），文档49项通过0.11秒（`GPTWork/graph-draft-docs-20261118.log`）；Ruff和差异空白检查通过。所有本轮测试/构建句柄均已结束，包括53749/96728。没有启动原生业务窗口，没有向C:写ODB，没有移动用户ODB。

准确续接点：代码和文档随后一起本地提交，提交号以实际Git日志为准；结果图恢复原生按钮/键盘/重开未验收，完整目录/安装器尚不含4f135a7及本轮源码。下一独立项为后处理详细工作区与未确认弹窗：`OdbPostprocessingPage.xaml.cs`的SaveWorkspace/CaptureOutputOptions/ShowJobConfigurationDialogAsync及分组图例/顺序弹窗。需按根目录与ODB身份保存独立原始输入，扫描或正式配置变化后再决定恢复，不能在OS回调同步执行业务保存或把未确认编辑自动提交。原生恢复及具体远端确认未收到，不操作/推送；整体目标继续active。

## 2026-11-18 · F001 日常草稿与系统会话结束

开始于干净92bd8fd；确认读取目录按钮和GIF双模式已在已有源码/候选中，未重复修改。按上一轮准确续接点补专用会话结束入口，先说明定期保存、限时非交互收尾方案。`WorkbenchSession.SaveDraftAsync`仅捕获已恢复页面的登记字段；`WorkbenchSessionStore.SaveAsync`先序列化快照再串行后台写入，成功内容不变时跳过，文件丢失时重建，失败不阻止下次重试。临时文件flush后替换，损坏原文件不覆盖。

`MainWindow.Session.cs`每两秒触发，无重叠采样；失败通过独立InfoBar提示。`SystemSessionEndHook`在UI线程注册/注销HWND子类回调；`SystemSessionEndState`对查询立即返回true，取消无副作用，确认结束最多等待磁盘任务两秒并对重复消息幂等。确认OS结束后不走普通关闭的对话框/网络/任务取消；普通关闭仍等待原页面保存回调。仅登记字段进入本机制，后处理详细工作区、结果图和未确认弹窗的完整崩溃草稿恢复尚待实现/核对，不能称全部草稿已覆盖。

初次独立检查7项既有持久化+14项新增检查通过（`GPTWork/session-end-checks-20261118-01.log`，15902退出0）。发现已成功文件被移走后相同内容会跳过保存，补存在性检查与真实移走/重建用例；最终7+15项通过（`GPTWork/session-end-checks-20261118-02.log`，退出0），覆盖查询/取消/重复、同步及异步错误、超时、不可变快照、64次写入顺序、无变化不写、缺失重建、失败后重试，证据文件保留在同名无.log目录。无原生窗口或系统关机。首次WinUI构建0警告0错误（63708退出0）；最终构建亦0警告0错误，18.44秒，24257退出0，日志`GPTWork/winui-session-end-build-final-20261118.log`，候选`GPTWork/winui-session-end-20261118`仅Debug构建。

相关回归98项通过22.58秒，37799退出0，回执`GPTWork/session-end-regression-20261118.log`及`.xml`：页面登记1、壳层35、正式关闭客户端HTTP5、后台关闭协议8、文档49。普通关闭保留后台/取消/停止/空闲仍通过，测试期间没有原生业务窗口或求解。差异空白检查通过；未重跑不相关整套966项，未将新Debug构建称为完整安装包。

文档同步ADR0017、界面说明、Wiki、版本日志、功能索引及当前/任务/验收状态。首次文档补丁有一处完整行匹配失败，确认无文件写入后修正重试；源码检查时误用Windows通配符路径和两个不存在的猜测文件名，均改为实际目录/索引路径，无产品失败。准确续接点：测试/构建句柄均已结束；下一项是复杂草稿独立检查点：`OdbPostprocessingPage.xaml.cs`的SaveWorkspace及CaptureOutputOptions、`OdbResultGraphEditor.xaml.cs`的Snapshot/HasUnsavedChanges/SaveForCloseAsync；不得在OS回调同步调用这些网络/业务保存，不自动把未确认模态编辑提交成业务配置。先明确本地草稿与用户确认保存的区分再实现，核对修订冲突、损坏原件、忙碌状态及恢复范围。既有完整目录6d5279845a23与安装器cfa638b65fa8不含本次源码，不覆盖或冒充新候选。原生暂停/具体远端确认未答复，未操作/推送；整体目标继续开发。

## 2026-11-18 · F026 安装、升级与卸载

开始于干净45aa392，产品负载仍使用已验证b2cfd57/6d5279845a23，不修改业务代码。先给出按用户安装、独立版本目录、保留数据、活动任务拒绝的实现方案，再新增build_installer.py、installer.iss.in、verify_installer.py及11项清单测试。正式标识构建要求干净源码；负载和安装器源码分别记账。新增安装说明、ADR0016及Wiki/README/功能索引。测试标识产物不得交付用户。

官方 Inno 7.1.1 x64 来自官方链接，Authenticode有效、发布者Pyrsys B.V.，下载SHA256为8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0。便携编译器位于GPTWork/inno-setup-7.1.1/compiler；初次普通运行因SHGetFolderPath 0x80070005拒绝读取autodesktop而退出1，未部署应用；正常账户便携释放退出0，不创建编译器快捷方式/卸载项。日志extract.log/extract-allowed.log均保留。

测试包40d09cc651bf（0.0.9，负载03b4adf）和8a79e216e0c5（0.1.0，负载b2cfd57）编译通过，均使用独立身份AbaqusTools.Workbench.WinUI3.Test.202611180002。编译源码dirty为测试期如实记录；不是正式标识发布物。早期14a896056f83也保留。

实际静默生命周期 `GPTWork/installer-lifecycle-b2544857f35d/verification.json` verified（73495退出0）：陌生目录拒绝、中文空格目录首次安装、全摘要、活动自有后台拒绝升级/卸载且未被终止、正常退出后升级保留旧版本和用户样本、正式C#主机启动/API/退出、卸载清除登记程序/注册并保留用户文件。首轮NOICONS未验证菜单，后续 `GPTWork/installer-lifecycle-599f6e10a6fd/verification.json` verified（51187退出0），追加真实开始菜单首次指向/升级指向/卸载清除；old-shortcut.log/new-shortcut.log保留。均无强制收尾、无剩余自有PID/测试注册，不启动业务窗口/Abaqus。

最后追加目录链接祖先拒绝检查：`GPTWork/installer-lifecycle-a1a720d99f20/verification.json` verified，51405退出0，日志GPTWork/installer-boundaries-20261118.log。链接目标无写入，其余完整生命周期/开始菜单回归均通过；无强制收尾、无剩余PID/测试注册。11项清单及49项文档共60项通过0.21秒（GPTWork/installer-delivery-tests-20261118.log），Ruff及差异空白检查通过。正式标识候选随后完成，见下方最终回执。当前原生恢复及具体GitHub main确认仍未收到，未操作/推送。

最终候选：本地提交e69192befdffee14b412eaab9de8ed05bbae78ed，干净构建 `GPTWork/installer-win-x64-cfa638b65fa8`（65990退出0），正式AppId、非testOnly，负载仍为b2cfd57/6d5279845a23。安装器125523315字节，SHA256 b3b789e230c37b6998c1ffc01612c7d52112dfc067f98e9bf9e25020cb9ff1d1；artifact-verification.json核对文件/来源及架构，安装引导器0x14c、应用与后台0x8664；signature.json为NotSigned。正式标识没有实际安装到用户默认目录，没有发布GitHub。

准确续接点：所有本轮构建/测试/验证句柄已结束，无待回收进程/测试注册。最终文档49项通过0.11秒（installer-final-docs-20261118.log），本地提交后继续F001系统会话结束及日常草稿保存。最终审计发现MainWindow仅普通AppWindow.Closing接线，WorkbenchSession只在SaveForCloseAsync保存；当前没有WM_QUERYENDSESSION/WM_ENDSESSION专用处理。Windows官方说明系统会话结束有独立消息和有限处理时间，不能沿用可等待网络/对话框的普通关闭流程作为证明。先给出新的非交互保存/恢复方案，再实现/模拟检查；不实际注销/关机。原生恢复、真实环境和资料、目标机及具体远端确认仍未补齐，但尚有独立实现项，goal继续active，不标blocked/complete。正式标识真实安装、签名/SmartScreen、原生向导与无开发环境目标机仍待验，不移除其他整体迁移缺口。本轮只在新建GPTWork内安装/卸载自有测试程序，不递归清理历史证据。


## 2026-11-18 · 完整合同核对、队列来源与整套回归

本轮从干净bd22cd8开始，逐项核对迁移合同；新增[交付核对清单](../../06-testing/COMPLETION_AUDIT.md)，整理CURRENT_STATUS/TASK_INDEX中过时的连续“下一步”。Wiki和功能索引接入。发现正式安装/升级/卸载入口仍是开发缺口，不能把所有剩余事项归为外部阻塞。原生恢复、具体GitHub main确认均未收到，不操作/推送。

**初轮失败**：`GPTWork/migration-audit-20261118-135640/tests.log`、`results.xml`，961项中944通过/17失败/9子检查通过，580.13秒，22758退出1。显式排除会清除offscreen并打开窗口的 `tests/submitter/test_native_window_startup.py`，其他Qt检查offscreen；TEMP/TMP及basetemp均在本轮GPTWork。17项均被旧Qt测试写入共享文件的running/waiting记录干扰，退出保护正确识别“状态未知”，没有放宽产品关闭规则。HTTP夹具现默认每个tmp_path独立队列/服务器配置/结果图，重复同目录仍保留恢复语义。

**另行复现的产品问题**：`tests/control_plane/test_runtime_queue_scope.py` 四项将默认队列设为另一份文件，旧实现资源统计错、链为空、计划和批量返回404。有效失败回执 `scope-before-final.log`（60582退出1，4失败11.50秒）；更早 `scope-before.log` 的第四项是测试输出目录缺失，已修正夹具，不能当作产品失败。产品现把运行实例的JobQueueService.path传给资源、链、预览和批量重新核对，默认入口/HTTP字段/检查点/取消规则不变。代码为server.py、resources.py、restart_chains.py、restart_result_plans.py、odb_result_batches.py；测试相应更新显式路径，不通过修改全局常量伪装路由正确。

**定向通过**：`scope-after.log`，12项通过51.99秒，18711退出0，含四项来源隔离、原资源、重启动链和计划；全量Ruff范围及git diff --check通过。完整重跑 `GPTWork/migration-audit-20261118-135640/final.log` 与 `final.xml`：**966项及9子检查全部通过，746.54秒，66842退出0**。48项文档导航通过0.15秒（docs-final.log）。早期文档整理漏保留“每完成一个功能”原句导致1项导航失败（docs-first.log），已恢复该规则，不削弱测试。全部本轮测试句柄结束，没有Abaqus求解或原生窗口操作。

**新候选通过**：本地源码提交 `b2cfd57529c3dc34682e3c296ebaf9a5aa5471d4`，未推送；干净构建 `GPTWork/release-win-x64-6d5279845a23/AbaqusTools`（43843退出0）。本轮目录下 inventory.json 核对1664文件/19worker、354515136字节全摘要；bundle-probe-i2omouc1/verification.json验证包内GIF/图表/工作簿/SSH加密依赖和Qt-free；frozen-host.log确认正式C#主机启动、资源/队列读取和正常退出，三个命令均退出0。包内文档是构建时快照，最终回执在仓库；旧包保留。没有启动WinUI业务窗口或Abaqus求解。

**准确续接点**：所有本轮测试/构建/正式主机句柄已结束，无需重启检查。最终文档回执48项通过0.17秒（docs-receipt.log），本地提交后下一项给出正式安装入口实现方案并开发；原生/真实SSH/GPU/MPI/三级工程链/目标机及推送门槛仍未完成。当前goal active，周额度最后读数剩余34%，未达到用户此前15%暂停线。


## 2026-11-18 · 独立文件路径与跨卷槽位竞争验收收尾

最终文档导航 `GPTWork/archive-independent-final-docs-20261118.log` 47项通过（0.14秒），Ruff及差异空白检查通过；本轮工具/文档已可本地提交，没有待收回的测试句柄。

**产品不变**：仍使用干净03b4adf的完整包75efcbf6b9f7；只扩展验证器、主机测试客户端和文档，没有重建应用或修改用户配置。多作业验证器新增 `--distinct-held`，261行使用261个不同源路径。冻结回执 `GPTWork/scheduler-load-live-3a1be04c8ea6/verification.json` verified（64943退出0）：260次GET中位38.808ms、P95 279.41ms、最大446.392ms；5次执行、CPU/内存等待、停止/终止/失败释放额度、输入不变、5条提醒两次启动不重放通过。实际5个helper和两个后台、包装均已结束。这是独立本地路径元信息开销，不是261个工程模型或MPI满载。

**归档回归与忙碌保护**：原默认小样例首次源码回归 `GPTWork/archive-recovery-live-3b67843bedc9/verification.json` 失败（88222退出1）：第一归档已发布但线程尚在收尾，第二客户端被正确409 `LOCAL_ARCHIVE_BUSY`拒绝，全部自有进程结束。`ArchivePresentationChecks.RunApi`现只对该未受理错误在45秒总期限内核对同attempt/可恢复状态后等待重试，不重试其他错误或超时，不改变产品槽位保护。新主机 `GPTWork/archive-volume-host-build/Debug/net10.0/ControlPlaneHost.Tests.exe` 构建零警告/错误3.14秒，原主机检查通过。默认源码回归 `GPTWork/archive-recovery-live-983424f3695b/verification.json` verified，全部自有进程结束。

**真实竞争分支**：跨卷命令追加 `--parallel-recovery`，两客户端同时竞争一个槽位；回执 `GPTWork/archive-recovery-live-4db89f22762e/verification.json` verified（77477退出0），实际6次忙碌拒绝后两项依次完成，两个128MiB内容全摘要、8MiB半成品保留、完整副本复用、源清理续接、同attempt和4条提醒两次重启去重通过。目标位于C:测试根的同名子目录；源/目标设备号与上一跨卷记录一致。两个生产者按计划中断、两个后台及两个客户端正常退出，均为已捕获自有进程。首次状态读取2.1/16.8ms只是本夹具，不是性能上限。

**准确续接点**：本轮所有命令、后台、生产者和客户端均已结束。验证器Ruff、主机检查通过，最终文档检查后本地提交。下一项按完整迁移合同逐项审计剩余门槛，区分可继续实现项与必须恢复原生操作、提供真实环境/数据或确认发布目标的门槛；不反复跑同一夹具替代业务验收。原生恢复与具体GitHub main确认仍未收到回复，不重复询问或绕过。工程多GiB/断电、真实SSH/MPI、连续三层工程ODB、无开发环境目标机和原生八页仍未验收，整体目标不标完成。

## 2026-11-18 · 跨卷128MiB归档与中断恢复

在既有75efcbf6b9f7完整包（产品03b4adf）上补充跨卷证据，**没有修改产品或重建包**。扩展 `packaging/verify_archive_recovery.py`，保留原小夹具调用，新增不同卷目标及16–512MiB载荷选项；真实 `_copy_verified` 写入8MiB后在进度边界等待，由父进程仅结束已捕获的自有生产者。第二场景仍在发布后首次源文件删除后中断。正式C#客户端恢复同attempt，未启动求解。

准确命令：项目Python运行 `packaging/verify_archive_recovery.py GPTWork/release-win-x64-75efcbf6b9f7/AbaqusTools GPTWork/scheduler-load-host-build/Debug/net10.0/ControlPlaneHost.Tests.exe --destination-root C:/Users/Chiw/.codex/visualizations/2026/10/28/01a182a2-461c-76b2-b649-05a4ff044834/GPTWork --payload-mib 128`。源卷设备号15996367331267573161，目标卷3051326448021075386；写入前确认目录及空闲空间，目标只创建唯一子目录。

回执 `GPTWork/archive-recovery-live-d91a5ee5c815/verification.json` **verified**（5659退出0）。两个128MiB合成文件完整摘要、原始输入不变、8MiB不完整副本原样保留、完整INP副本inode复用、跨卷发布、部分清理续接、4条提醒两次重启保持唯一通过。目标完整副本及`.recovery-*`现场位于上述C:根的 `archive-recovery-live-d91a5ee5c815` 子目录；不清理历史。首次状态读取26.4/1.0ms只代表本夹具。实际生产者208884/181252按计划中断，后台211544/188136正常退出，包装也结束，无遗留进程。测试源码/文档/Ruff及路径检查收尾后本地提交；下一项独立模型路径的队列读取开销。真实工程多GiB、原生/SSH/MPI/三层链/目标机和发布仍待验。

## 2026-11-18 · 多作业资源准入与队列响应

最终回执补记后文档导航 `GPTWork/scheduler-load-docs-final-20261118.log` 47项通过（0.15秒），差异空白检查通过；没有原生操作、GitHub推送或新求解。

**最终完整包回执**：本地功能提交 `03b4adf014da75a714eb243190f90a1b7e3e9f23`，干净来源 `GPTWork/release-win-x64-75efcbf6b9f7/AbaqusTools`（32567退出0）。用户账户1663文件/19worker全摘要、依赖 `GPTWork/bundle-probe-asbma2v2/verification.json`、正式主机 `GPTWork/scheduler-load-frozen-host-20261118.log` 均通过。冻结完整流程 `GPTWork/scheduler-load-live-b52bd66c9cfb/verification.json` verified（77633退出0），5个helper和两个后台实际/包装进程均结束；无Abaqus求解，输入不变。233次GET中位39.94ms、P95 284.58ms、最大1137.44ms；本轮比源码多核对case3持续运行时，case2失败释放额度，内存请求编辑后memory_gate立即入场。5条不同执行的成功/终止/失败提醒及重启不重放通过。源码和冻结夹具都不代表独立工程模型/网络盘/真实MPI压力。

**实际发现与修改**：261行夹具（5个可调度作业、256条暂停记录共用第6个INP）运行后状态GET超过5秒。`scheduler-load-live-171fc499f113` 与带线程栈的 `scheduler-load-live-8c23ea54fc7a` 保留失败回执；栈显示调度锁内重复解析路径/查询文件，读取线程等待runtime锁。`local_memory.py`改为空历史不做无意义的历史文件查询，同轮相同路径共用解析/stat，下轮重新检查以保持源变化失效；不跨轮缓存，不改既有历史键。`local_scheduling.py`无活动归档时省略目录解析比较。并发实际流程还发现Datacheck失败漏提醒，补齐`LOCAL_TERMINAL`，同时覆盖回调/重启补查和已读去重。使用说明、Wiki、README和功能索引同步；发布文档只指向当前状态，旧“最新”段落归入历史区。

**源码实际进程回执**：`GPTWork/scheduler-load-live-afc4a08d44b5/verification.json` verified（41601退出0）。正式C#客户端开始/停止/终止，32逻辑线程预算下每作业声明16CPU、并行上限3，实际先启动2个，后续等待；停止派发保留活动进程，终止释放额度，非零退出保留失败，超总物理内存的声明请求保持等待、修改为64MB后放行。5个helper各仅8MiB缓冲，不执行求解/CPU压力；256暂停条目从未启动，5个attempt与5条提醒唯一，后台重启不重放，6个输入摘要不变。260次状态GET中位39.50ms、P95 266.12ms、最大1050.74ms；这是共享路径的小型夹具，不是261个不同工程模型/网络目录/MPI满载。7个实际自有进程与两个包装均已结束。

**已执行检查**：内存/调度首轮 `scheduler-load-first-20261118.xml/log` 30项通过26.31秒（77486退出0）；扩展 `scheduler-load-final-20261118.xml/log` 75项通过59.46秒（44978退出0），覆盖运行API/关闭/归档恢复/外部扫描/共享调度存储。最终 `scheduler-load-delivery-20261118.xml/log` 65项通过26.11秒（82674退出0），包含18项通知和47项文档。集合重叠不累计。正式C#主机检查、Ruff通过。Datacheck提醒修复前2项明确失败；已读断言先误把未读列表当作全部历史、再误用SQLite列名，已修正为读取实际持久记录并通过。首次错误测试文件名没有执行测试，不计通过；文档路径最初把pytest节点当文件路径，已分开路径并通过。47177等旧句柄均已结束。

**其他保留的夹具失败**：`scheduler-load-live-a2cba1d96f01`错误期待CPU已占满时显示内存限制；`8fe1d8937a6a`错误期待终止结果为“已取消”而非真实合同“已终止”；`331f9cb0e3dd`发现真实Datacheck失败提醒遗漏，修复后afc4a08d44b5全程通过。这些失败的自有进程均已核对结束，不作为新求解或测试通过证据。

**准确续接点**：源码/通知/文档回归、构建及冻结完整流程均已结束，产品已本地提交；本轮所有自有进程结束，没有长任务待收回。下一项检查归档跨卷发布/清理边界及不同模型路径下的文件查询开销，先明确受控验收条件，不能重复共享路径夹具冒充独立工程负载。原生操作恢复及具体GitHub main确认仍待回复，不重复询问或绕过；真实工程/MPI负载、跨卷、SSH、三层ODB与目标机仍未验收。

## 2026-11-18 · 外部扫描期间状态读取与条件合并

**最终完整包回执**：本地功能提交 `a01382f2617c5b41b91426b9699a17295796a5ee`，干净来源 `GPTWork/release-win-x64-5f29d9d738de/AbaqusTools`（44599退出0）。用户账户1663文件/19worker摘要、依赖 `GPTWork/bundle-probe-iqcgci8t/verification.json`、正式主机 `GPTWork/external-scan-frozen-host-20261118.log` 均通过。冻结扫描回执 `GPTWork/external-scan-live-2b0fdadc1f67/verification.json` verified（69802退出0）：正式C#客户端扫描期间62次读取73.38–489.22ms，识别实际自有进程，后台自动扫描确认完成，输入不变；实际195056/173812及包装均正常结束。归档恢复回归 `GPTWork/archive-recovery-live-7ddb793bdfea/verification.json` verified，四个实际进程及包装均结束（两生产者按计划中断、两后台正常退出），无Abaqus求解。

冻结首轮 `GPTWork/external-scan-live-3a51d24fbfd0/verification.json` 失败（72601退出1）：脚本第二次手动扫描恰好碰到后台周期扫描，被预期409保护拒绝；全部自有进程结束。仅修正验证器为等待并读取现有自动扫描结果，未改产品、未放宽重复扫描规则或状态GET超时，因此保留同一完整包验证。首次源码脚本验证的第二轮是手动扫描；最终冻结回执补上实际自动监测完成证据。产品来源仍为a01382f，后续回执/验证器修正提交不冒充产品重建。

最终回执文档检查 `GPTWork/external-scan-docs-final-20261118.log` 47项通过（0.17秒），验证器Ruff与差异空白检查通过。本轮没有原生操作或GitHub推送。

**实现**：F004/F005手动及后台扫描改为独立扫描锁，短队列事务取副本，锁外目录/进程/日志诊断，最终只合并基线仍匹配的记录。防删除复活、重执行/编辑覆盖和并发新增同目录同名重复。保留当前候选与排序，跳过本机活动/归档记录，失败及关闭不发布迟到结果。生产多目录共用一次进程枚举，兼容原双参数扩展扫描器。API/C#增加externalScanActive，WinUI按钮显示扫描中并防重复。使用说明、API、Wiki、README、功能索引及ADR0015已同步。

**已执行**：`external-scan-delivery-20261118.xml/log` 96项通过（308.37秒），覆盖并发、队列命令、调度、内存、归档恢复、关闭保护和壳层；追加冲突/失败重试后 `external-scan-edges-20261118.xml/log` 13项通过（3.14秒）。集合重叠不累计。Ruff通过；C#主机检查通过，WinUI Release `external-scan-winui-20261118.log` 零警告/错误20.64秒（52854退出0）。源码正式客户端真实进程回执 `GPTWork/external-scan-live-8801618bf931/verification.json` verified：扫描期间71次状态读取79.37–431.06ms，识别自有非求解进程及退出完成；输入摘要不变，包装213656/214848正常退出，实际209248/197620均结束（8855退出0）。时间仅代表此机器此小型夹具。没有新Abaqus求解。

**失败证据**：修复前 `external-scan-before-fixed-20261118.xml/log` 两项复现手动/自动扫描锁住读取；更早before文件中的自动案例未设置工作目录，属于夹具错误。首次真实验证 `GPTWork/external-scan-live-402ccde15b89/verification.json` 因脚本误读API不存在的pids失败（63212退出1），自有进程全部结束；后改为读取真实持久队列的进程身份，并使用生产C#客户端检查第二轮完成扫描，不调整状态GET超时掩盖响应问题。

**准确续接点**：96项原命令输出句柄因上下文截断未保留，最终XML/日志通过，已知进程202440/209696已核对不存在；其余本轮自有进程与构建均已结束。文档导航 `external-scan-docs-20261118.log` 47项通过（0.16秒）。产品已本地提交并完成新包验证，下一项按合同设计多作业资源准入/高负载及跨卷边界验收。原生业务显示、工程大队列/网络目录未验；具体GitHub main确认与原生操作恢复仍待用户答复，不重复询问或绕过。此局部不能代表完整迁移结束。

## 2026-11-18 · 归档独立提醒的崩溃补发

**最终完整包回执**：本地源码提交 `e31a3583159a3e8f1822b72977d582cb6f5ce53b`，干净来源包 `GPTWork/release-win-x64-10aba0ad350a/AbaqusTools`（构建59888退出0）；用户账户1662文件/19worker摘要、依赖 `GPTWork/bundle-probe-v7sw1_nd/verification.json`、正式主机 `GPTWork/archive-notice-frozen-host-20261118.log` 均通过。冻结提醒补发 `GPTWork/archive-notice-live-2af35a395468/verification.json` 和归档恢复回归 `GPTWork/archive-recovery-live-7e74fa0a82cd/verification.json` verified：实际中断自有生产者、队列清除、正式客户端补发与已读、第二次重启保持已读；原归档恢复、完整摘要与原输入不变继续通过。所有自有实际/包装进程均已核对结束，没有Abaqus求解。文档导航47项通过，旧候选及失败回执保留。

准确下一项：定向复现并修正外部扫描占用队列锁导致读取等待，扫描放到快照/写入锁之外时须拒绝合并过期执行结果。原生交互和具体GitHub远端确认仍未收到，不重问、不绕过；未执行push。下方“进行中/待验证”是过程记录，已由上述最终回执补齐；本轮不宣称原生业务操作或整体迁移完成。

最终相关回归 `GPTWork/archive-notice-delivery-20261118.xml/log` **86项通过（202.82秒）**，覆盖5项新补发/缓存/保护、恢复API/核心、原求解执行、通知、关闭与WinUI壳层；22623已返回0。没有Abaqus求解。当前接续改为文档检查、本地功能提交和新完整包验证，不再等待该测试。

上一轮有实质进展：归档恢复/目录观察修正与8791f815c891完整包完成验证，749d17d为交接提交。当前工作区开工时干净。本轮按用户更新后的完整迁移目标继续；目标仍包含全部功能验证、性能/界面、Wiki/README及GitHub上传，不收缩为归档局部。

实施前说明：独立归档先保存操作身份，终态在队列收尾/提醒回调之前保存小回执；回调和重启补查使用同一身份去重，队列清理不删除回执。已接入 `ArchiveNoticeStore`、原生锁核对、未变化终态内容读取缓存、取消/关闭提醒/损坏记录保护；界面标题区分本机归档，跳转核对原attempt。仅归档操作改变，原求解与远端通知原有路径保留。

源码真实进程 `GPTWork/archive-notice-live-5dbd1b38a22d/verification.json` verified：保存归档结果后、通知回调前终止自有生产者，清除夹具队列，新后台补发，正式C#客户端标已读，第二次重启仍已读；原INP不变、最终归档完整摘要通过，全部自有进程结束，无Abaqus求解。`archive-notice-corrected-20261118.xml/log` 4项通过（33.48秒）；随后补充终态与元数据失败一致性检查，最终相关测试正在执行，不能沿用4项数宣称最终全通过。C#14项通知检查及原有主机检查通过；WinUI Release零警告/错误、26.35秒。

失败记录：`archive-notice-before-20261118.log` 是4秒夹具等待超时，状态在done检查点，不能称为漏通知断言复现。首轮扩展 `archive-notice-final-20261118.xml/log` 46通过/3失败：两个补发调用字段大小写不匹配已修正，另一个损坏归档记录测试被真实外部进程扫描阻塞；该格式验证测试明确关闭周期扫描，未声称整个扫描性能问题解决。首个掉回调测试误替换已捕获的方法而非实际完成回调，已改为切断runtime._completion_sink。首个真实进程回执 `archive-notice-live-2ae157df9789` 因补发字段错误失败，原文件和终态保留，自有进程已结束。

准确续接点：最终相关检查句柄22623仍在执行，先收回原句柄/日志，禁止重复启动；WinUI95936已返回0。源码真实进程与C#检查已结束。继续完成文档/最终检查、本地功能提交与新完整包的提醒恢复验证。原生操作恢复、具体GitHub main确认仍未收到答复，不重新询问或绕过。最新用户编辑的目标已替换原目标文本。

## 2026-11-18 · 归档中断恢复与独立重试

**最终回执**：定向修正已本地提交 `6cb343d6e7ead730a0f00ff36169f98a448b1d4c`。干净来源新完整目录 `GPTWork/release-win-x64-8791f815c891/AbaqusTools` 构建结束（52123退出0），用户账户1662文件/19worker全摘要通过；依赖 `GPTWork/bundle-probe-ugqe389y/verification.json`、正式主机 `GPTWork/archive-observation-frozen-host-20261118.log` 均通过。冻结真实中断/恢复回执 `GPTWork/archive-recovery-live-49c8ff630a0e/verification.json` verified：两次后台启动，首次状态读取2.5/2.9ms、正式客户端恢复同attempt、完整副本inode复用、部分清理续接、全摘要、源输入不变、4条提醒恢复且不重放。实际生产者217712/207092按计划中断，后台29008/35008正常退出，包装进程也均结束。没有Abaqus求解、原生界面操作、跨卷工程负载或GitHub推送。

本功能代码/测试/使用说明及交接已同步；最终文档导航 `GPTWork/archive-recovery-docs-final-20261118.log` 47项通过（0.18秒），回执单独本地提交，不重建产品。准确下一项为F027独立归档提醒写入前崩溃的补发保护，以及可独立验证的并发/大文件边界；原生操作和具体GitHub main确认问题仍待用户答复，不重复询问或绕过。周额度复查41%，整体目标保持active。以下为本轮过程及保留的失败证据，早先“待重建”由本最终回执覆盖。

功能已本地提交 `fc7f8b82e451df2df821178648a58b8fbd3cc37a`，从干净来源构建的首包 `GPTWork/release-win-x64-89d3b6ab518e/AbaqusTools`（句柄69915退出0）通过1662文件/19worker用户账户摘要、依赖 `GPTWork/bundle-probe-05hor33e/verification.json`、正式主机启动/API/退出；但冻结恢复 `GPTWork/archive-recovery-live-e14df1f5caa0/verification.json` 首次状态请求5秒超时，句柄54957退出1，全部自有包装/实际进程已结束。不得把首包写为恢复通过。

定向回归 `archive-observation-before-20261118.log` 1项失败（62170退出1），已确认归档的旧目录仍进入恢复进程扫描。修正为恢复目录与用户显式监测目录分开，仅将活动/未知作业的恢复目录纳入扫描；保留显式外部监测。`archive-observation-final-20261118.xml/log` **79项通过（38.39秒，55080退出0）**，包含7项恢复API、调度、队列及47项文档；源码真实进程 `GPTWork/archive-recovery-live-df2804ad50e8/verification.json` verified、全部自有进程结束。与185项集合重叠不累计。接续：提交此定向修正，重新构建新目录，重复冻结归档恢复并记录首次状态读取耗时；不能仅靠增大超时或重跑首包宣布修复。

最终相关回归 `GPTWork/archive-recovery-delivery-20261118.xml/log` **185 项通过（96.09 秒）**，包含 47 项文档导航；句柄7903已返回0。只读进程核对句柄77610也已返回0，未发现此轮测试进程。下方各专项集合重叠不累计；下一步本地功能提交与新完整包验证。

实施前已说明方案：保留原求解执行身份，持久记录归档阶段，重启展示待恢复；显式恢复时核对并复用完整副本，继续复制/清理，不通过重新求解重试归档。相比只持久保存最终状态，增加了复制途中与部分清理后恢复能力。详见 [归档说明](../../03-features/LOCAL_ARCHIVE.md) 和 [ADR 0014](../../submitter/adr/0014-verified-local-archive-publication.md)。

- 新增 `ArchiveStateStore`、`resume_archive`、`LocalArchiveRecoveryMixin`、`run_archive_only`；按原 itemId/attemptId 保存阶段与文件计划，原生文件锁防重复接管。损坏/错执行记录不把未知求解改成完成。未完成副本保留在独立现场；缺失的已清理文件可续接，新内容/链接/LCK/摘要变化拒绝清理。
- 作业概览「恢复归档」连接正式 C# 客户端；取消、关闭、重复请求和队列编辑沿用运行保护，暂停/恢复不发送给已完成求解器。重叠计算目录不分配新作业。相同已完成状态重启不重复落盘。独立提醒已写入后可持久恢复；写提醒前崩溃的补发缺口如实保留。
- `archive-recovery-final-20261118.xml/log`：40 项通过，34.85 秒；`archive-recovery-regression-20261118.xml/log`：117 项通过，68.60 秒（集合重叠）。C# 11 项归档/兼容及原有主机检查通过；WinUI Release 22.42 秒、零警告/错误。源码真实进程 `GPTWork/archive-recovery-live-323ba9721d6f/verification.json` verified，所有自有进程结束；未启动求解。
- 验证脚本 `packaging/verify_archive_recovery.py --source GPTWork/archive-recovery-host-build/Debug/net10.0/ControlPlaneHost.Tests.exe` 实际终止复制中、部分清理后的夹具进程，再经新后台和正式客户端恢复。两次后台启动、原 attempt、全 SHA256、完整副本 inode 复用、空目录、原始输入不变、4 条求解/归档提醒去重通过。其后换完整包目录替代 `--source` 可验证冻结版本。
- 检查期间修正损坏 files/directories 类型导致启动异常、恢复发布前复核遗漏、重叠目录准入遗漏。验证脚本初次语法错误未启动进程；后续 `archive-recovery-live-4877895a2c41` 因 Windows 虚拟环境启动器 PID 与实际子进程不同而失败，保留回执。改为验证自有父子链和实际 PID/createTime；该失败的 205536/201676 均确认结束，后续成功回执记录全部包装/实际进程终态。非产品故障。
- 本轮复核 F021 读取目录按钮：空闲圆环 Collapsed、忙时绑定按钮前景色、内容水平/垂直居中仍在源码和旧完整包；GIF 两模式实际导出证据继续有效，不重复改动已修复入口。用户曾按 Esc 停止原生操作，未擅自恢复桌面控制。

准确续接点：40 项检查句柄 79942 已返回 0；前轮回归117项日志终态明确，恢复 API 句柄15803已收回，Release91335此前结束。源码进程检查正常退出，新完整包尚未构建；先完成文档及最终相关回归，再本地提交、构建完整目录并运行冻结恢复/清单/依赖/正式主机检查。GitHub push 此前自动审批拒绝，具体远端 main 确认尚未收到，不重试。周额度本轮读取剩余42%，整体目标保持 active。

## 范围与前置条件

后处理交付后继续，不以现有八个页面存在证明迁移完成。范围来自本线程用户要求和 [迁移合同](../../winui-migration.md)。功能入口均可由 [功能索引](../../03-features/FUNCTION_INDEX.md) 定位。

## 接续顺序

### 2026-11-18 F005 归档发布与独立结果（源码/完整包通过；专门恢复/重试未完成）

上一轮工作目录保护及完整包为实质进展，提交 `4f40281`/`67809ed`、e3e69bc08715 候选已复核。本轮读取实际代码发现：不清理选项仍逐文件 move；归档根目录 mkdir 在异常保护外；旧失败目的地可能优先用于 Restart。修改前已向用户说明目标盘暂存、完整复制校验、一次发布、发布后可选清理及独立状态的方案，并告知额外空间和校验时间。

新增 Qt-free `local_archive.py`：4 MiB 分块复制与完整 SHA256 校验、源身份和文件集复核、清单、同目标盘目录发布、唯一目的地；发布前失败/取消不删源，发布后逐文件复核/清理，不递归删除未知内容。目录链接、LCK、原始输入清理冲突、空归档拒绝。已有结果不覆盖，未知临时现场不清理。检测到已发布内容异常与普通清理失败分为「归档需核对」和「已归档，清理未完成」。

求解成功状态独立保存，归档阶段合作取消不再调用已完成求解器的 terminate。队列、概览、日志和提醒增加归档结果；默认目录和 Restart 仅采用有效发布状态，旧部分移动记录等待核对。新执行清空旧归档字段，终态不会沿用旧目标。新的 ADR 0014、功能说明和候选版本日志已同步；PySide6 对照保留。

实际验证：

- 旧版 **2 项失败，0.14 秒**：关闭清理仍移走输入/结果；无效归档根抛出异常，`GPTWork/archive-before-20261118.xml/log`。首轮修复 **6 项通过，0.43 秒**，`GPTWork/archive-first-20261118.log`。
- 归档核心及已有执行 **29 项通过，2.86 秒**，`GPTWork/archive-edges-20261118.xml/log`。真实 HTTP/重启 **2 项通过，5.85 秒**，`GPTWork/archive-api-20261118.xml/log`。
- 扩展队列/调度/通知/关闭/准备/壳层 **105 项通过，67.07 秒**，`GPTWork/archive-regression-20261118.xml/log`，64234 已退出 0。
- 最终归档/执行/API **34 项通过，6.79 秒**，`GPTWork/archive-final-20261118.xml/log`。含真实 NTFS junction、复制/校验/发布失败、源变化、取消、清理占用和归档内容损坏；两个真实自有 Windows 子进程分别在发布前和发布后清理前终止，原文件保持、最终目录有无与边界一致。测试子进程均结束，未运行 Abaqus，未碰原始模型。
- C# 新增 6 项归档展示/旧协议兼容及既有主机测试通过，`GPTWork/archive-host-20261118.log`，输出 `GPTWork/archive-host-build`。WinUI Release **0 警告/0 错误，20.74 秒**，39371 已退出 0，`GPTWork/archive-winui-20261118.log`。未操作被用户停止验收的原生窗口。
- Ruff 初稿报告导入、异常边界、公开常量及 subprocess.check；修正为显式公开常量、记录归档异常和显式 check=False，最终通过。文档导航 **47 项通过，0.09 秒**，`GPTWork/archive-docs-20261118.log`；diff 空白检查通过。完整包待补记。

已本地提交 **`1f295df20d1aa962b7e6f0aaf621d8de7931ba6d`**，从干净来源构建完整目录 **`GPTWork/release-win-x64-2c2808add94d/AbaqusTools`**，90143 已退出 0，`GPTWork/archive-package-20261118.log`。用户账户核对 **1662 文件/19 worker**，全部大小/SHA256 一致、sourceDirty=false，回执为该发布父目录 `inventory-verification.json`。旧包保留。

完整包证据：

- 依赖/默认配置/worker/GIF/Agg/工作簿/SSH 加密/Qt-free 通过，`GPTWork/bundle-probe-p4tay3kv/verification.json`，`GPTWork/archive-bundle-probe-20261118.log`。
- 本轮正式 C# 客户端 `GPTWork/archive-host-build/Debug/net10.0/ControlPlaneHost.Tests.exe --launch-bundle GPTWork/release-win-x64-2c2808add94d/AbaqusTools GPTWork/archive-host-2c2808add94d` 启动、资源/队列 API、安全退出通过，`GPTWork/archive-frozen-host-20261118.log` 退出 0，描述文件清除。
- `.\.venv\Scripts\python.exe GPTWork/verify_archive_bundle_20261118.py GPTWork/release-win-x64-2c2808add94d/AbaqusTools` 退出 0，59586 结束，`GPTWork/frozen-archive-5538576f393c/verification.json` verified。使用非工程微小夹具和项目 Python 回显命令，正式冻结本机执行器完成两项作业：完整归档/清理成功、坏归档根失败且计算结果保留。最终清单逐文件摘要相符，两个原始 INP 摘要不变；两次后台启动恢复同一执行身份和归档状态，提醒保留问题及正确目录，开始请求 409，无自动重算。只有两次夹具命令，没有 Abaqus 求解；PID 180684/183268（后台）和 151404/192388（夹具）均确认结束，鉴权描述文件清除。此次不是归档过程中后台崩溃后自动接续的证明。

最终回执同步后，文档导航 **47 项通过，0.17 秒**，`GPTWork/archive-package-docs-20261118.log`，diff 空白检查通过。

准确续接点：本节全部检查、构建和自有进程已结束，新候选为 2c2808add94d，包内文档为构建时快照，最终回执在仓库补记。下一项处理专门的中断归档恢复与独立重试入口；不能以重算替代归档重试。目前后台在归档/清理中崩溃仍走原有状态未知/待确认流程，发布清单保留但未自动接续。真实跨卷、大文件负载及原生外观未验证。没有替换旧窗口或生成 ZIP/安装程序/GitHub Release，具体 GitHub main 推送及原生恢复确认仍未收到，不重试。周额度最新剩余 **45%**，未触及 15% 暂停线。

### 2026-11-18 F003/F005 工作目录准备保护（源码与完整包通过，归档/原生待验）

从已完成 F008 候选继续审查准备/归档边界。实际发现 `_prepare_workspace` 在当前作业 LCK 和取消策略判定前已复制输入及 Restart 文件；原 Restart 复制先删除旧目标，复制失败可使旧文件丢失。修改前已向用户说明先只读验证、再逐文件发布的方案及归档另行处理的边界。

新增 `modules/submitter/local_workspace.py`，输入/名称/父作业/路径/子程序/执行参数/已有结果策略验证先于写入，目录链接及目标链接拒绝；单文件使用独有临时路径，复核源元信息、取消和锁后替换。临时文件仅本次拥有才可清理，同文件输入直接复用；不承诺全目录回滚和完整 SHA256。保留 `RESTART_DEPENDENCY_EXTENSIONS` 兼容别名供远端模块使用。`LocalJobProcessController.start` 将已接受取消与进程创建串行；相对子程序在改 cwd 前解析。数据检查 INP 的空白和部分 shell 特殊字符加引号，普通名字保持原输出。

实际测试及失败：

- 原代码 LCK 复现 **1 失败/10 deselected，0.09 秒**，目标 INP/parent.odb/parent.res 已被改写，`GPTWork/workspace-before-20261118.xml/log`。初步修复 15 项通过；后续 NTFS junction/硬链接/源变化等 23 项通过，日志分别为 `workspace-first-20261118` 和 `workspace-edge-20261118`。
- 首轮扩展命令误写不存在的 test_command.py，未执行测试，`GPTWork/workspace-regression-20261118.log`；改用 test_job_draft.py 后 **110 项通过，137.87 秒**，`GPTWork/workspace-regression-final-20261118.xml/log`，76952 已退出 0。范围为准备、执行、草稿、CPU、GPU/精度、本机运行/调度/内存、关闭与提醒。
- 实际 Windows 回显程序复现含空格 INP 被拆成参数：**1 失败/20 deselected，0.75 秒**，`GPTWork/workspace-command-before-20261118.xml/log`。命令修正后 32 项通过（0.95 秒），`GPTWork/workspace-command-final-20261118.xml/log`。后加含 `&` 文件名、相对子程序和临时名碰撞；没有启动 Abaqus。
- HTTP 重启测试初稿错误期望仅有失败条目时返回 202，实际产品正确返回 **409 / NO_PENDING_LOCAL_JOBS**，首轮 **34 通过/1 失败，2.94 秒**，`GPTWork/workspace-delivery-20261118.xml/log`。修正断言保留防自动重试行为；最终 **35 项通过，11.45 秒**，`GPTWork/workspace-delivery-final-20261118.xml/log`，74162 已退出 0。覆盖 26 项准备边界、4 项执行、4 项草稿及 1 项真实 HTTP/持久恢复。真实 NTFS junction 和全部夹具位于 GPTWork，原工程未写入。
- Ruff 初稿导入/未使用变量和 dict 构造提示已修正，最终所改源码/测试通过；diff 空白检查通过。同步文档后，文档导航/壳层契约/真实 HTTP 最终 **81 项通过，2.59 秒**，`GPTWork/workspace-docs-20261118.xml/log`，检查已结束。完整包随后补记，当前尚未运行。

用户再次关注按钮及 GIF，复核 F021 生产代码：读取目录左侧为加载圆环，空闲 Collapsed、忙时随按钮前景，内容双向居中；F020 双模式和 1500×1000 四份实际 GIF 回执已有记录，本轮未重复改写。原生窗口仍未恢复操作，不把源码/既有包等同实际外观验收。

代码、测试和文档已本地提交 **`4f4028110a4f0cb016dab647da157c13f321b53f`**。从该干净来源运行 `.\.venv\Scripts\python.exe packaging/build_release.py --no-restore`，完整目录 **`GPTWork/release-win-x64-e3e69bc08715/AbaqusTools`** 构建成功，96980 退出 0，日志 `GPTWork/workspace-package-20261118.log`。用户账户逐文件核对 **1659 文件/19 worker**，全部大小/SHA256 一致，sourceDirty=false，回执为该发布父目录的 `inventory-verification.json`。旧包保留。

完整包实际验证：

- 包内依赖通过：`GPTWork/bundle-probe-vun0fu70/verification.json`，含默认配置、worker、GIF、Agg、工作簿、SSH 加密及 Qt-free；日志 `GPTWork/workspace-bundle-probe-20261118.log`。
- 正式 C# 客户端 `GPTWork/remote-responsive-host/ControlPlaneHost.Tests.exe --launch-bundle GPTWork/release-win-x64-e3e69bc08715/AbaqusTools GPTWork/workspace-host-e3e69bc08715` 启动、资源/队列 API 与安全退出通过，6254 退出 0，`GPTWork/workspace-frozen-host-20261118.log`；隔离描述文件清除。
- `.\.venv\Scripts\python.exe GPTWork/verify_workspace_bundle_20261118.py GPTWork/release-win-x64-e3e69bc08715/AbaqusTools` 退出 0，97328 结束，`GPTWork/frozen-workspace-1ac420a2e39b/verification.json` 为 verified。正式冻结执行器遇到已有 LCK 时拒绝，源/目标全部夹具字节不变，回显命令未启动；两次后台启动恢复同一失败 attemptId，开始请求 409、没有自动重放，正常关闭。PID 165052/214776 均退出 0。
- `.\.venv\Scripts\python.exe packaging/verify_local_memory.py --bundle GPTWork/release-win-x64-e3e69bc08715/AbaqusTools` 退出 0，44351 结束，`GPTWork/local-memory-live-c608394af626/verification.json` 为 verified。两个不同执行、实际 Windows helper 内存采样、取消/正常退出、历史恢复、无自动重放和源文件不变通过；本轮未重复提醒专项。后台 PID 130976/217912、helper 210960/216900 均确认不存在。没有启动 Abaqus 求解。

最终回执同步后，文档导航 **45 项通过，0.10 秒**，`GPTWork/workspace-package-docs-20261118.log`；diff 空白检查通过。Wiki 中“旧候选尚未包含关闭选择”的过期说明同步更正为当前包已包含、原生窗口流程仍待验收。

准确续接点：本节所有测试、构建、自有后台和 helper 已结束，最近已验证包为 e3e69bc08715，包内文档是构建时快照，最终回执在仓库补记。下一项处理归档：`_archive_result` 的 root.mkdir 在异常保护外、逐文件移动可能部分完成、空目录可能被记成功；归档失败字段与求解成功的界面提示尚需分开，`_dependency_odb_path` 也需避免优先使用部分归档。Qt `archive_finished_job_files` 对照保留。必须先说明新归档实现方案再变更。没有替换用户窗口，未生成安装程序/ZIP/GitHub Release；具体 GitHub main 推送与恢复原生交互确认仍未收到。最近周额度剩余 **47%**，未触及 15% 暂停线。

### 2026-11-18 F008 慢远端通信期间读取状态（源码与完整包通过，原生/真实 SSH 待验）

上一轮为有效进展：冻结后台/存活子进程中断验证和文档已提交 `b95c39b`。本轮继续完整迁移合同，审查历史远端 GET 超时与连接锁后，找到独立可复现问题：远端连接/刷新/目录/传输/脚本执行持有连接锁，读取服务器状态也等待该锁。没有证据将其等同于历史 `remote-jobs` GET 偶发超时的唯一根因。

修改前已向用户说明方案：公开最近一次完整连接视图、标明更新中和旧资源采样，同时保持身份/指纹核对与实际命令串行。`RemoteServerService` 现以独立短锁发布/复制连接视图，所有通信入口在开始和 finally 发布状态；连接切换清空旧机器资源。返回值深拷贝，HTTP 叠加受管作业数不反写服务内部资源。事件游标与对应快照一起发布，不跳过尚未公开的状态。命令校验、超时、持久恢复和停止语义保持原有边界。

WinUI 资源页和状态栏使用 `RemoteServerConnection.DisplayText/StatusBarText`；旧后台缺少 busy/activity 时正常兼容。已知忙时定时器只 GET 当前视图，连接中的状态也继续观察，避免永久停在连接中或持续排入刷新命令。页面说明“资源值为上次读取”，不把缓存数值当新采样。原生点击/布局仍未恢复验收。

实际执行与证据：

- 旧代码的阻塞场景真实 HTTP 复现失败：`GPTWork/remote-responsive-before-20261118.xml/log`，读取 Future 超过 2 秒仍未返回，1 失败/3 取消选择，3.54 秒；失败路径释放自有测试通信，未遗留线程。测试初稿随后的 JSON 取值已改为项目公共解析助手，不改变该等待失败证据。
- 初步专项 5 项通过，2.66 秒，`GPTWork/remote-responsive-after-20261118.xml/log`；随后增加目录/上传期间可读两例。
- 完整相关 **127 项通过，187.46 秒**，`GPTWork/remote-responsive-regression-20261118.xml/log`，54121 已退出 0。包含新增 7 项、远端连接/提交/监控/恢复/传输、关闭保护、通知、SSH 连接单元与壳层契约；包括真实本机 PowerShell 进程恢复，不是真实 SSH/Abaqus 求解。
- C# 新增 4 项连接视图/旧协议兼容检查及既有客户端/生命周期检查通过，`GPTWork/remote-responsive-host-20261118.log`；客户端输出 `GPTWork/remote-responsive-host`。
- WinUI Release **0 警告/0 错误，22.02 秒**，1732 已退出 0，`GPTWork/remote-responsive-winui-20261118.log`，输出 `GPTWork/remote-responsive-winui`。没有启动或替换旧原生窗口。
- 继续复查发现，页面失败提示可能与旧的已连接状态并存；新增 `ShowRemoteActionErrorAsync` 在失败后读取后台视图，无法读取时仅将界面标为连接异常并保留原错误，不改变任务/服务器。修改前已向用户说明。最终 Release 再次 **0 警告/0 错误，13.07 秒**，64607 退出 0，`GPTWork/remote-responsive-winui-final-20261118.log`。
- Python Ruff 首轮仅新测试导入顺序不符，已修正；源码与新测试复查通过。事件游标随发布值保留的最终调整后，7 项专项与文档合计 **51 项通过，11.21 秒**，`GPTWork/remote-responsive-docs-20261118.xml/log`，50448 已退出 0。完整包及回执随后补记。

代码、测试和同步文档已本地提交 **`6890ffaaec6a0e792502fd045b192461e75969cf`**。最终交接前壳层/文档 **79 项通过，0.14 秒**，`GPTWork/remote-responsive-handoff-20261118.xml/log`。从该干净来源生成完整目录 **`GPTWork/release-win-x64-f4d22485d254/AbaqusTools`**，12357 已退出 0，`GPTWork/remote-responsive-package-20261118.log`。用户账户核对 **1658 文件/19 worker** 的大小与 SHA256 全部一致，sourceDirty=false；回执为发布父目录 `inventory-verification.json`。

包内依赖通过 `GPTWork/bundle-probe-p6825n94/verification.json`（默认配置、worker、GIF、Agg、工作簿、SSH 加密依赖和 Qt-free）。正式 C# 客户端从 `GPTWork/remote-responsive-host` 启动该包、验证资源/队列 API 并安全退出，`GPTWork/remote-responsive-frozen-host-20261118.log` 退出 0，隔离数据 `GPTWork/remote-responsive-host-f4d22485d254` 的描述文件已清除。

额外冻结接口/重启检查：`.\.venv\Scripts\python.exe GPTWork/verify_remote_snapshot_bundle_20261118.py GPTWork/release-win-x64-f4d22485d254/AbaqusTools` 退出 0，`GPTWork/frozen-remote-snapshot-7f0a7826cef3/verification.json` 为 verified。两次启动均返回 busy/activity 新字段与空闲状态，保存的隔离服务器配置重启恢复一致，无旧资源、未连接 SSH、未启动求解；后台 PID 161360/180528 已确认不存在，鉴权描述文件已清除。该冻结检查不包含慢的真实 SSH；慢 I/O 响应和错误路径由源码真实 HTTP 隔离测试覆盖。

发布回执更新后文档导航 **44 项通过，0.13 秒**，`GPTWork/remote-responsive-package-docs-20261118.log`；diff 空白检查通过。

准确续接点：本节所有测试、构建与自有后台均已结束，最近候选改为 f4d22485d254，旧包保持不动。未生成本轮 ZIP/安装程序/GitHub 二进制 Release，未替换用户旧窗口；包内文档为构建时快照，最后验收回执在仓库补记。下一项继续对照迁移合同核对工作目录准备、归档和中断处理，先读已有证据，不重复上述已通过长任务。真实 SSH、原生页面、连续三层工程链、目标机和具体 GitHub main 推送确认仍待完成；周额度最新剩余 **48%**，未触及 15% 暂停线。

### 2026-11-18 读取目录按钮复核与冻结批量进程中断（已验证隔离场景）

用户补充按钮文字偏右。重新核对 F021 生产 XAML 与状态更新：左侧为 `ScopeProgressRing`，不是常驻图标；空闲 `Collapsed`，读取时显示并绑定按钮前景色，按钮内容水平/垂直居中。该修正已经包含在当前 `release-win-x64-d1ad1556cf70`，本轮没有重复修改产品代码，也没有覆盖旧窗口或恢复被用户停止的桌面交互。实际业务窗口外观仍待验收。

连续链审查先复用已有证据：原只读扫描确认 65 组父子 ODB、最长仅两节点，GJB-15 的两个目标是兄弟分支。本轮没有再次扫描整个模型目录，也没有伪造连续三层工程链。改为补查尚缺的冻结后台突然退出、外部子进程仍活着时的恢复路径。

新增可复用工具 `packaging/verify_batch_interruption.py`，使用当前完整包、项目 `.venv` 和独立微小非 ODB 夹具。它在捕获自有进程身份后中断测试后台，保留测试子进程；重启后核对暂停批次、单步中断、继续失败、禁止重复执行与后续阶段未提交；第三次启动再次核对同一失败记录。测试清理仅操作已捕获的自有进程，释放等待程序、等待退出；保留日志/数据库/夹具，清除自有临时描述文件中的鉴权信息。

实际执行：`.\.venv\Scripts\python.exe packaging/verify_batch_interruption.py GPTWork/release-win-x64-d1ad1556cf70/AbaqusTools`，退出 0，回执 `GPTWork/frozen-batch-interruption-691d9fb533f3/verification.json`，日志 `GPTWork/batch-interruption-20261118.log`。三次启动、两阶段计划、仅一条子操作和一次测试命令；恢复状态 `suspended`，子任务错误 `ODB_MERGE_INTERRUPTED`，继续后 `failed`；没有结果发布、没有求解。三个输入全文件摘要不变。后台 PID 138308/149300/182040、后代 72384/137884/191592/216896 均确认已结束。

脚本首轮 Ruff 仅报告导入排序，已修正并复查通过；产品无变更，无需重复构建完整包。按钮相关既有壳层契约和文档导航 **79 项通过，0.22 秒**，`GPTWork/button-docs-20261118.xml/log`；同步说明与索引后文档导航 **44 项通过，0.18 秒**，`GPTWork/batch-interruption-docs-20261118.xml/log`，diff 空白检查通过。这不等于实际按钮外观通过。新增工具验证不证明真实 Abaqus 崩溃或三层链数值正确。

准确续接点：本节测试及原扫描句柄均不再运行，现有候选不变；继续推进尚未验证业务，不重复已经通过的冻结中断/兄弟双目标样本。原生交互恢复及具体 GitHub main 远端确认仍未收到，不重试桌面操作或推送。周额度本轮读取剩余 50%，未达到用户要求的 15% 暂停线。

### 2026-11-18 F028 GPU 与精度（源码与完整包通过，原生/真实求解待验）

上一轮为实质进展：F027 与 F023 已本地提交并完成完整包/真实 helper 验证。本轮对照合同补齐 GPU/精度输入；修改前向用户说明共用编辑区、默认不覆盖环境、共享预览/执行校验及持久恢复方案。依据 Abaqus 2025 执行文档，区分 GPU、Explicit 计算精度和 ODB 场输出精度，不将其合并成模糊“高精度”开关。

已写入共享模型/命令、控制面草稿/队列、远端启动/恢复/幂等签名、独立内存历史条件和 WinUI 共用编辑区；新建作业草稿保留原始输入，坏草稿必须明确恢复默认。队列设置可撤销覆盖，旧客户端省略字段不清除新值。显式双精度+单个目标文件在副本/备份前拒绝。范围与未实现 GPU 独占分配见 [F028](../../03-features/EXECUTION_OPTIONS.md)。

实际验证（集合重叠，不累计）：

- 初轮既有相关测试 **35 项通过，112.14 秒**，`GPTWork/execution-options-first-20261118.xml/log`（4280 已退出 0）。
- 首次 WinUI 构建因新编辑区 Grid.SetColumn 参数用 UIElement 而非 FrameworkElement 失败，`GPTWork/execution-options-winui-first-20261118.log`，51904 已退出 1；改正后 Release **0 警告/0 错误，15.38 秒**，`GPTWork/execution-options-winui-final-20261118.log`（2119 退出 0）。随后添加了坏草稿保留与明确重置，需再构建。
- 新专项 **17 项通过，14.35 秒**，`GPTWork/execution-options-new-20261118.xml/log`（52292 退出 0），含实际 Windows cmd/生产 PowerShell 参数传递；使用退出夹具，没有启动求解。
- C# 新增 **11 项**契约/草稿及已有主机检查通过，`GPTWork/execution-options-host-tests-20261118.log`；客户端输出 `GPTWork/execution-options-host-client`。
- 最后扩展 **138 项通过，178.86 秒**，`GPTWork/execution-options-final-20261118.xml/log`（80626 已退出 0），临时目录 `GPTWork/pytest-execution-options-final`。覆盖本轮 19 项、正式 C# HTTP 预览/入队/保留/撤销、内存键、调度、远端完成/恢复、队列、执行器和界面绑定。实际 Windows 本机/远端命令仅执行参数回显并退出，已核对自有进程退出；未调用求解或真实 SSH。

最后补充版本能力 `job.execution-options-v1`：新客户端只向支持的同一后台发送该组预览/提交/编辑参数；旧后台保留运行，新请求返回明确升级提示，不尝试自动替换或关闭。旧后台无 POST 副作用及正式客户端正向检查、文档导航 **46 项通过，4.01 秒**，`GPTWork/execution-options-capability-20261118.xml/log`（含文档 44 项）。此前末次原始字段草稿/API/文档集合 45 项通过，`GPTWork/execution-options-delivery-20261118.xml/log`。坏草稿补丁 Release 零警告/错误，14.60 秒，`GPTWork/execution-options-winui-delivery-20261118.log`；能力检查后的构建原句柄 63945。所有修改 Python 文件 Ruff 和 diff 空白检查通过。

最后能力检查后的 Release **0 警告/0 错误，13.03 秒**，`GPTWork/execution-options-winui-capability-20261118.log`（63945 退出 0）。当前正式主机测试客户端输出 `GPTWork/execution-options-host-final`，构建及全部契约/生命周期检查通过，日志 `GPTWork/execution-options-host-final-20261118.log`；包验证分支新增 `--execution-options`。最终文档导航 **44 项通过，0.15 秒**，`GPTWork/execution-options-docs-final-20261118.log`。全部自有测试和构建结束，最新周额度 **51%**。下一步是本地提交和完整包，不重复已通过测试。

准确续接点：上述全部测试句柄已结束。本轮尚未提交和构建完整包；先检查最后能力门禁的 Release、文档导航及代码审阅，再本地提交、干净来源打包，核对文件/依赖和正式客户端的包内提交参数。不要重复已通过的长测试。原生操作恢复未获答复，仍不操作旧窗口；真实 GPU/精度求解及 GPU 资源调度不能由这些测试证明。GitHub push 原自动审批拒绝未解除。周额度本轮开始 52%，未达暂停条件。

#### F028 最终完整包与准确续接点

代码、测试与 Wiki 已本地提交 **`35b2372a4b57041f5fac95919e9d959c575d603f`**；干净来源生成完整目录 **`GPTWork/release-win-x64-d1ad1556cf70/AbaqusTools`**。构建 8777 退出 0，日志 `GPTWork/execution-options-package-20261118.log`；旧包保留，原生窗口未替换。包内文档为构建快照，本回执补在仓库。

用户账户核对 **1658 文件/19 worker**，大小和完整 SHA256 一致，`sourceDirty=false`，回执 `GPTWork/release-win-x64-d1ad1556cf70/inventory-verification.json`。包内依赖探针 `bundle-probe-7617b9u5/verification.json` 通过，日志 `GPTWork/execution-options-bundle-probe-20261118.log`；不证明 SSH 连通或 GPU 实际可用。

正式客户端冻结命令：`dotnet GPTWork/execution-options-host-final/ControlPlaneHost.Tests.dll --launch-bundle GPTWork/release-win-x64-d1ad1556cf70/AbaqusTools GPTWork/execution-options-host-d1ad1556cf70 --execution-options`。退出 0，日志 `GPTWork/execution-options-frozen-host-20261118.log`。实际包内后台通过能力核对、预览、入队、旧式编辑保留与显式撤销；待运行条目没有 attempt ID，不曾启动求解。主机等待后台正常退出，描述文件移除；独立 INP 夹具内容未变。结构化回执 **`GPTWork/execution-options-host-d1ad1556cf70/verification.json`**。没有原始 G:\Job 写入、Abaqus/GPU 求解、SSH 连接或原生窗口交互。

准确续接点：本轮全部构建/测试/包内验证均已结束，无自有长任务等待。GPU/精度参数迁移和包验证已经完成，下一步继续原生/真实环境及连续三级 ODB 链验收；对照迁移合同审阅其余参数/错误路径。先只读检查现有 ODB 依赖关系，复用已有真实双目标证据；不启动新求解或重跑已通过样例代替剩余验收。GPU 独占分配/显存记账仍未实现，不将参数传递称为 GPU 调度。原生恢复问题与具体 GitHub 远端确认未获答复，不重试桌面操作或推送。周额度最后 **50%**，目标继续，未触及 15% 暂停条件。

### 2026-11-18 F027 作业结束提醒与 F023 成功响应修正（源码与完整包通过，原生待验收）

对照迁移合同发现 F003 的“结束提醒”保存到 QueueItem，但原生界面/控制面没有消费；旧 Qt 的 `notify_job_finished` 为每个作业打开消息框。改动前已说明新方案：后台确认终态后持久保存、按执行身份去重、跨页集中查看，使用非阻塞提醒，点击定位对应执行。用户此前 Esc 停止 UI 操作，本轮已询问是否可以恢复原生验收，尚未得到答复；先继续代码/后台验证。

已实现 F027：本机/远端完成回调、SQLite 提醒记录、恢复补查、已读持久确认及待保存关闭保护；远端 notify 选项保留默认兼容。全局非模态横幅可收起并从菜单重开，弹层阅读时冻结列表，本页已读只针对当前显示记录。再次运行产生新身份，查看提醒不能误定位同名新执行。详见 [提醒说明](../../03-features/JOB_NOTIFICATIONS.md) 和 [ADR 0013](../../submitter/adr/0013-durable-job-notifications.md)。

当前实际验证（集合重叠，不累计）：

- 首轮 7 项通过，`GPTWork/job-notices-first-20261118.xml`；后续通知与文档 53 项通过，`GPTWork/job-notices-final-20261118.xml`。
- 扩展控制面回归 **289 通过 / 2 失败，580.13 秒**，`GPTWork/job-notices-broad-20261118.xml`。一项为提取取消成功响应 Windows 10053；一项为真实远端恢复夹具在完成后读取超时（5 秒），不能记为全通过。
- F023 已定位并修正第一项：取消等不解析正文的命令接受 schemaVersion 正文，但发送成功响应前未读完，Windows 可能重置连接。成功 JSON 响应现在同错误响应一样限时排空已声明的小正文。真实 TCP 延迟正文回归用旧实现必然提前返回（`DID NOT RAISE TimeoutError`），证据 `GPTWork/optional-body-before-fix2-20261118.xml/log`；恢复实际修正后 **1 项通过，4.10 秒**，`GPTWork/optional-body-after-fix-20261118.xml/log`。旧实现仅在测试进程内替换，未回退工作区源码。
- 首次旧实现证明夹具导入顺序不当，默认调度路径指向 AppData，遇到 SQLite/权限错误，未进入目标断言。`GPTWork/optional-body-before-fix-20261118.xml/log` 保留为无效证明；改成显式 GPTWork 测试路径后才取得上面的因果证据。未清理或修改用户数据库。
- 修正后的 API、全部通用提取、真实远端恢复进程、通知和关闭协议 **48 项通过，123.57 秒**，`GPTWork/job-notices-delivery-20261118.xml/log`。包含 11 项提醒检查和两项扩展失败场景。远端超时在专项通过，没有证明其负载下超时根因已修复。
- C# 新增 **10 项**提醒契约/显示检查及既有主机测试通过，`GPTWork/job-notices-host-tests-20261118.log`；正式测试客户端输出 `GPTWork/job-notices-host-client`。最终 WinUI Release **0 警告 / 0 错误，14.26 秒**，`GPTWork/job-notices-winui-delivery-20261118.log`。修改 Python 文件 Ruff 与 diff 空白检查通过。
- 源码真实 Windows helper：`packaging/verify_local_memory.py --notifications --host-client GPTWork/job-notices-host-client/ControlPlaneHost.Tests.dll`，回执 **`GPTWork/local-memory-live-88f62b2d8635/verification.json`**。两次后台启动和 96 MiB 自有 helper，实际取消产生两条独立提醒；正式 C# 客户端读取、确认已读、重新读取为零；第二次明确运行产生新提醒。持久数据库两条记录、历史恢复、不自动重放、源夹具不变全部通过。后台 PID 187180/138308、helper 83880/136444 已检查不存在，连接文件已清理。未调用 Abaqus 或真实 SSH。

已核对用户截图：读取目录左侧为加载圆环，源码已在空闲时 Collapsed、忙时跟随按钮前景色；按钮文字水平/垂直居中，保留此前修正。GIF 两种控制模式已包含在源码及上一完整包。未操作旧原生窗口，不将构建通过写成按钮视觉验收。

另识别迁移合同中的 GPU/精度参数未出现在共享提交模型，使用手册已纠正为待迁移，不缩减原合同。原生八页、真实 SSH/MPI/负载、三层连续 ODB 链和目标机器仍待验收。

最终文档导航 **43 项通过，0.16 秒**，`GPTWork/job-notices-docs-20261118.xml/log`；包含功能索引、Wiki/README、接口、架构/ADR、任务与当前状态。读取已知 PID 均不存在；系统全进程 CIM 枚举被权限拒绝，未据此推断其他用户进程归属或结束状态。

准确续接点：上述测试与构建均已结束，无需重复启动。接着完成本轮文档导航检查、本地提交、从干净来源构建完整包，核对清单/依赖/正式主机，再用冻结后台跑提醒双启动流程。既有最新包仍为 `release-win-x64-a7e34c128937`，未包含 F027；新包通过后替换入口。周额度最新剩余 **53%**，未触及 15%。GitHub push 仍等待先前自动审批所要求的具体远端确认；本轮没有重试推送。

#### F027 最终完整包及准确续接点

功能、测试和文档已本地提交 **`2ff6740a7560c8f49a438652d152ba1978b78e4d`**。基于该干净来源生成完整目录 **`GPTWork/release-win-x64-2df945d26036/AbaqusTools`**，构建句柄 24218 退出 0，日志 `GPTWork/job-notices-package-20261118.log`。下面回执补记在仓库；包内文档是构建时快照。

- 用户账户核对 **1657 文件 / 19 worker**，大小和完整 SHA256 一致，`sourceDirty=false`；回执 `GPTWork/release-win-x64-2df945d26036/inventory-verification.json`。
- 包内依赖探针通过，回执 `GPTWork/release-win-x64-2df945d26036/bundle-probe-gflgahr1/verification.json`，包含 GIF、绘图、XLSX、SSH 加密库离线依赖及 Qt-free；不是 SSH 连通性验证。
- 本轮 C# 正式主机客户端 `GPTWork/job-notices-host-client/ControlPlaneHost.Tests.dll --launch-bundle` 启动/API/正常退出通过，日志 `GPTWork/job-notices-host-live-20261118.log`；隔离数据 `GPTWork/job-notices-host-2df945d26036`，描述文件已移除。
- 冻结提醒验证：`.venv/Scripts/python.exe packaging/verify_local_memory.py --bundle GPTWork/release-win-x64-2df945d26036/AbaqusTools --notifications --host-client GPTWork/job-notices-host-client/ControlPlaneHost.Tests.dll`；75321 退出 0。回执 **`GPTWork/local-memory-live-966282df5338/verification.json`**：两次独立执行 `cedc234a7ee34b9caf44ada74710e871` / `7554998a047448658aa5fb8282e184f7`，均确认取消；两条持久提醒、一条已读一条未读；C# 正式接口确认和重读通过。历史恢复、无自动重放、源夹具不变、后台正常退出均通过。
- 冻结 helper PID 165288/211824、后台 201948/210572 已直接检查均不存在，连接文件移除；没有 Abaqus 求解、SSH 连接或原生窗口操作。源码和冻结检查不替代原生验收。
- 最后文档检查 **43 项通过，0.15 秒**，`GPTWork/job-notices-docs-final-20261118.log`。最终回执补记后需再执行标准导航检查。

准确续接点：本轮源码、完整包、清单/依赖/正式主机、冻结通知全部结束，无未确认的自有长任务。下一步继续迁移合同中的 GPU/精度参数设计与实现，改动前向用户说明方案；原生恢复问题仍未得到答复，暂不操作旧窗口。其余缺口为真实 SSH/MPI/并发负载、三层连续 ODB 链和无开发环境目标机。不要重复已通过的通知 helper 或真实 ODB 样例。周额度最后剩余 **52%**，目标继续，不到 15% 暂停阈值。GitHub push 仍受此前自动审批拒绝约束，未重试；没有正式安装包或 GitHub 二进制 Release。

### 2026-11-18 F008/F010 持久恢复与重连（源码与完整包通过，真实 SSH/原生待验收）

改动前已说明方案：本地保存任务阶段，服务器保存提交回执；断线或后台重启只核对原任务，不重发启动。固定服务器地址、账户、指纹及工作目录范围，记录中不保存认证秘密。已实现 `remote_job_journal.py`、`remote_job_recovery.py`，接入远端服务/HTTP 和 WinUI 状态；离线取消持久保存，写入失败不启动新任务，损坏记录不伪装空历史。功能说明、索引、使用手册、README、接口说明、架构与 ADR 0012 已同步。

当前验证：`GPTWork/remote-recovery-first-20261118.xml` 为 1 失败/31 通过，真实 PowerShell 发现 `File.Replace` 的 `$null` 备份参数绑定为空路径；已改 `[NullString]::Value`，失败目录保留，夹具 PID 217996 已检查结束。第二轮 `remote-recovery-second-20261118.xml` 32 项通过，52.78 秒。Release `remote-recovery-winui-20261118.log` 零警告/错误。扩展 `remote-recovery-broad-20261118.xml` 291 通过/1 失败，295.27 秒：`test_manager_commits_successful_worker_only_if_not_cancelled[True]` HTTP 连接被 Windows 中止；57716 已退出 1，未重复启动。下一步专项复核此失败、补未核对状态的控制禁用、真实本机 PowerShell 恢复夹具、同步文档并构建。未连接 SSH 或操作用户求解。

本轮复核“读取目录”按钮：左侧是加载圆环；已有源码空闲 Collapsed、文本居中、加载圆环跟随按钮前景色，既有修正保留。GIF 两模式已实现，真实原生页面视觉和操作继续待验收。周额度本轮读取剩余 56%，未触发用户 15% 暂停条件。

后续验证已经完成：

- `.venv/Scripts/python.exe -m pytest tests/control_plane/test_remote_job_recovery.py tests/control_plane/test_remote_job_monitoring.py tests/control_plane/test_region_extraction_api.py -q --basetemp=GPTWork/pytest-remote-recovery-final --junitxml=GPTWork/remote-recovery-final-20261118.xml`：54 项通过，57.97 秒，91551 退出 0，包含扩展中失败的提取取消路径。未复现该 Windows 连接中止，不声称为它修改过产品代码。
- `tests/control_plane/test_remote_recovery_process.py` 独立运行：1 项通过，15.83 秒，52078 退出 0。实际 PowerShell 启动独立 cmd/等待 helper，丢失启动响应后令测试后台直接退出；新后台通过原回执接回原进程，启动计数 1，最终稳定成功。证据 `GPTWork/pytest-remote-recovery-process/test_real_launcher_survives_ba0/verification.json`，两个后台 211336/209488、launcher 209732、helper 197880 已检查均不存在；未操作用户进程。属于本机传输替身下的实际脚本/进程验证，无 SSH/Abaqus。
- 最后补充未核对状态控制禁用、损坏字段保护及路径规范化后，恢复/服务器/传输/关闭/文档专项 `remote-recovery-delivery-20261118.xml` **81 项通过，127.54 秒**（53536 退出 0，含 42 项文档）。Ruff 修改文件全部通过。新 C# 恢复显示 6 项及既有主机检查通过，日志 `remote-recovery-host-tests-20261118.log`。最终 Release `remote-recovery-winui-final-20261118.log` 0 警告/错误，13.56 秒，43049 退出 0。正式主机测试客户端输出 `GPTWork/remote-recovery-host-client`，已成功生成。

代码、测试与文档已本地提交 **`7e09e1ab9da7f24df018051d23575733cfad0b25`**，基于该干净提交构建完整目录 **`GPTWork/release-win-x64-a7e34c128937/AbaqusTools`**，构建 4997 退出 0，日志 `remote-recovery-package-20261118.log`。用户账户核对 **1655 文件/19 worker**，大小及 SHA256 全一致，`sourceDirty=false`；清单回执为发布父目录 `inventory-verification.json`。包内依赖回执 `bundle-probe-13o2g9iw/verification.json`，正式当前 C# 主机日志 `GPTWork/remote-recovery-host-20261118.log`，均通过启动/接口/安全退出。独立数据 `GPTWork/remote-recovery-host-a7e34c128937`，连接文件已由后台清除。包内文档为构建快照，本回执在仓库补记。

准确续接点：本轮测试、构建、清单、包内诊断和正式主机均已结束；实际 SSH、MPI、原生页面及其他迁移缺口仍待验收。旧窗口未替换，未启动求解。下轮优先核对原生业务/剩余迁移合同；本轮恢复测试已通过，无需重复。GitHub push 仍等待先前自动审批所要求的具体远端确认，没有重试推送。周额度最后剩余 **55%**，未达到 15% 暂停条件，目标仍在进行。

### 2026-11-18 F010 完成证据与日志增量（源码与完整包通过，远端恢复待完善）

上一轮完成内存观测和冻结包，属于有效进展。本轮先只读观察既有 GJA-13_V40D：主进程 86340（创建时间 1794888177.9505272）及子进程 196820 被识别，三次快照均与独立 psutil 读取的进程树/创建时间一致，观测 RSS 与同一快照求和完全一致；最后 20514975744 字节。回执 `GPTWork/live-solver-memory-045301de9317/verification.json`，脚本 `GPTWork/audit_live_memory_20261118.py`，执行句柄 25063 已结束。扫描首轮 13.43 秒，后两轮 0.258/0.298 秒。未控制或终止用户作业，没有启动求解；这证明单个真实 Standard/SMP 子进程覆盖，不覆盖 MPI、并发资源准入或原生显示。

发现 F010 两处明确误判：数据检查仅凭无进程三轮就成功；完成文字先于错误、活跃进程/锁判断直接终结。改动前已向用户说明新方案：以完成证据和稳定确认共同判断，错误优先、缺证据不成功，并去除重复远端日志。实现详见 [远端作业说明](../../03-features/REMOTE_JOBS.md)。

已实现：launcher 创建时间核对；真实 PowerShell 读取四类日志及文件签名；不可读和活动状态不授权终结；三次稳定确认，五次稳定无成功证据返回未确认失败；错误/终止证据保留；取消继续活动到稳定退出；按来源尾部重叠只追加新增行。公共 DTO 兼容，未改 UI 布局。

验证：`.\.venv\Scripts\python.exe -m pytest tests/control_plane/test_remote_job_monitoring.py tests/control_plane/test_remote_jobs_api.py tests/control_plane/test_remote_servers_api.py tests/control_plane/test_remote_transfers_api.py tests/control_plane/test_shutdown_guard.py tests/control_plane/test_shutdown_protocol.py -q --basetemp=GPTWork/pytest-remote-confirm-final2 --junitxml=GPTWork/remote-confirm-final2-20261118.xml`，**47 项通过，25.88 秒**，日志同名 `.log`。覆盖生产 PowerShell 本机真实文件/PID/创建时间不匹配、缺目录、快速 cmd 启动及稳定成功；只启动隔离 cmd 夹具，无 Abaqus/SSH 求解。Ruff 全部修改 Python 文件通过。

失败保留：`GPTWork/remote-confirm-first-20261118.xml` 为 1 失败/20 通过，测试请求漏必填 cpus/memory，补齐后通过。`GPTWork/remote-confirm-final-20261118.log` 为命令误写不存在 test_workbench_close.py，未运行测试；改用实际 test_shutdown_protocol.py 后通过。所有测试句柄已结束，没有重复启动长任务。

最后审阅发现共享错误词表包含可能出现在警告中的诊断词。新增 DAT/MSG 判断须区分警告与明确失败：数值奇异/零主元/畸变本身不覆盖成功，明确 `***ERROR` 或失败摘要仍优先；泛化 iteration terminated 也不当作业终止。补充三种警告与错误配对回归后，相同六个测试文件 **50 项通过，23.81 秒**，`GPTWork/remote-confirm-final3-20261118.xml`（`--basetemp=GPTWork/pytest-remote-confirm-final3`），句柄 39347 退出 0。Ruff 通过，文档导航 42 项通过。

本轮功能、测试、README/Wiki 已本地提交 **`11ee6fff32ba38db847596493ce2d571a8101051`**。基于该干净提交生成完整目录 **`GPTWork/release-win-x64-b2bb97c3929a/AbaqusTools`**；构建句柄 40263 退出 0，日志 `GPTWork/remote-confirm-package-20261118.log`。用户账户逐项核对 **1654 文件/19 worker**，大小和 SHA256 一致，`sourceDirty=false`，回执为该发布目录的 `inventory-verification.json`。包内依赖探针 `bundle-probe-zdf35c6n/verification.json` 与正式主机 `GPTWork/remote-confirm-host-20261118.log` 均通过：后台启动、资源/队列接口、安全退出。主机使用上轮构建的 `memory-host-client-c246927`，本轮 C# 代码未变化；隔离数据为 `GPTWork/remote-confirm-host-b2bb97c3929a`。所有本轮构建/测试句柄已结束，没有打开原生业务窗口或启动求解；包内文档为构建快照，本回执补记在仓库。

只读检查现有服务器配置：有 1 份非回环服务器配置及已存指纹，认证为用户名/密码，没有配置私钥文件；未读取或保存密码，未连接服务器。真实 SSH 验收仍需安全的交互登录，不在聊天索取密码。周额度最后剩余 **57%**，继续推进目标，未触发暂停。

准确续接点：下一迁移缺口是远端连接丢失后持续跟踪、重连及后台重启持久恢复；当前远端操作仍在内存、SSH 异常使操作失败，不能据此断言求解已停止。真实 SSH、原生八页、三层 ODB 链、MPI/并发高负载及目标机器仍未完成。已有 GitHub 推送自动审批拒绝未解除，不重试推送。不要重跑本轮已通过的单作业只读内存或本机 PowerShell 夹具，除非相关代码变化；不因冷扫描较慢重复启动观察任务。

### 2026-11-18 F005/F007 自有进程内存与历史估计（源码和最终冻结包通过，原生/真实负载待验）

修改前已向用户说明方案：接入按执行身份约束的实际进程采样，以峰值和安全余量辅助资源分配，按输入与执行参数区分历史；多作业共用扫描，未知读数不当零。已实现共享快照、PID/创建时间/子进程核对、首次与最终立即保存和中间 5 秒批量保存、短时峰值保留；外部刷新保留不变数值的时间戳。内存学习复用纯 Python 服务，SQLite 兼容元信息保留历史，队列和概览提示区分当前/峰值/估计来源。资源预算使用当前可用内存的 85%，抵扣活动作业尚未由新鲜 RSS 覆盖的预留。功能、错误和限制见 [内存说明](../../03-features/MEMORY_MONITORING.md)、[ADR 0011](../../submitter/adr/0011-native-memory-observation.md)。

实际验证（重叠集合不累计）：

- 首轮 32 项通过：`GPTWork/memory-first-20261118.xml`。扩展控制面、执行器、调度、队列及 WinUI 契约 **314 项通过**，`GPTWork/memory-regression-20261118.xml`（169.62 秒）；在末次外部时间戳/首次立即保存/85% 预算修改之前。
- 最后专项 **45 项通过，107.98 秒**，`GPTWork/memory-external-final2-20261118.xml`（日志同名 `.log`，临时目录 `GPTWork/pytest-memory-external-final2`）。
- 上一遍同集合 `GPTWork/memory-external-final-20261118.xml` 为 1 失败/44 通过：`test_observations_reach_api_queue_and_persisted_profile_without_new_scanner` 发现初始空队列保存周期会推迟首个样本 5 秒。每次执行第一次回调立即触发保存后通过，失败证据保留。
- C# 主机回归通过，新加 **6 项内存显示检查**，包括旧响应缺字段兼容；日志 `GPTWork/memory-host-20261118.log`。WinUI Release **0 警告/0 错误**，23.10 秒，`GPTWork/memory-winui-20261118.log`。Ruff 检查全部修改 Python 文件通过。
- README、Wiki、API、功能索引、架构/ADR、状态及任务同步更新后，标准文档导航检查 **41 项通过**（`tests/common/test_documentation_navigation.py`，`--basetemp=GPTWork/pytest-docs`）。
- 源码实际 Windows 进程：`.\.venv\Scripts\python.exe packaging/verify_local_memory.py`，回执 `GPTWork/local-memory-live-2bbf2fa42a36/verification.json`。两次独立后台启动，隔离 helper 各实际分配 96 MiB；观测 125173760/125001728 字节，历史估计 137691136 字节，PID/创建时间匹配，父后台未计入。重启保留估计、不自动再运行，明确重新排队产生新执行身份；关闭等待安全终态后退出 0、连接描述文件移除、源夹具不变。helper 181896/21032、包装进程 212460/211788 均已检查不存在，没有调用 Abaqus 求解。该回执在末次外部时间戳/首次立即保存/85% 预算修改之前；最终冻结验证将覆盖这些修改。

当前测试句柄均已结束（最终 60975 日志确认 45 项通过），没有遗留已知自有 helper。读取目录按钮修正仍保留；未操纵旧原生窗口，不能把内存显示逻辑通过当作悬停/布局验收。真实 Abaqus/MPI 高负载、完整原生业务、真实 SSH、三层连续 ODB 链和无开发环境目标机器仍待验。周额度本次最近剩余 59%，未触及暂停阈值。

源码阶段的续接点已执行，最终回执如下。记录失败句柄及原进程后才考虑重跑，不为验收启动求解。GitHub 推送仍等待此前具体远端确认；`b0e12f955ac4` 包属于前一阶段，不包含此内存改动。

### F005/F007 最终完整包及准确续接点

功能和文档本地提交 **`c2469272375a35713650b72376f62801f8065608`**，接口文档字段名校准提交 **`a4e8212c59035397d206c36b956f29241b60234f`**。首目录 `GPTWork/release-win-x64-e4e47d9696ae` 构建成功，但文档将公开字段误写为 rssBytes；实际接口一直是 runtimeMemoryBytes，没有功能代码变化。校准文档、41 项导航检查通过后重新生成最终目录，首目录保留但不作为本轮交付候选。

最终完整目录 **`GPTWork/release-win-x64-5a09eb59688b/AbaqusTools`**，干净来源 `a4e8212`，构建句柄 79927 退出 0，日志 `GPTWork/memory-package-final-20261118.log`。从实际用户账户逐项核对 **1653 文件/19 worker** 的大小和 SHA256，`sourceDirty=false`，回执 `GPTWork/release-win-x64-5a09eb59688b/inventory-verification.json`。

- 包内依赖探针通过：`GPTWork/release-win-x64-5a09eb59688b/bundle-probe-wqytpei7/verification.json`，包含 GIF、绘图、XLSX、SSH 加密库离线检查及 Qt-free。它不证明真实 SSH 连通。
- 使用本次构建的 `GPTWork/memory-host-client-c246927/ControlPlaneHost.Tests.exe --launch-bundle`，正式主机启动、资源/队列接口及安全退出通过，日志 `GPTWork/memory-host-live-20261118.log`；隔离数据目录 `GPTWork/memory-host-live-5a09eb59688b`。未显示或操作原生窗口。
- 冻结内存验证命令：`.\.venv\Scripts\python.exe packaging/verify_local_memory.py --bundle GPTWork/release-win-x64-5a09eb59688b/AbaqusTools`，句柄 31033 退出 0。回执 **`GPTWork/local-memory-live-aafe45770a9f/verification.json`**：两次执行身份不同，实际观测 125120512 / 125132800 字节；估计 137632563 / 137646080 字节。第二次冷启动已读到历史，明确重新排队前无操作或重复调用；总调用恰好 2 次，原夹具 SHA256 不变。结束状态、后台正常退出及描述文件移除均通过。
- helper PID 213956/203064，后台包装 PID 215904/198152 已逐项检查不存在。所有本轮构建/测试均结束，没有启动 Abaqus 求解或遗留已知自有测试后台。

准确续接点：F005/F007 内存开发与包验证已完成，下一步核对实际 Abaqus/MPI 进程覆盖及并发高负载、原生队列/概览内存悬停与读取目录居中效果；继续真实 SSH、三层连续 ODB 链和无开发环境目标机器验收。原始模型只读，不启动新求解替代验收；可操作桌面恢复前不重复激活旧候选或强制关闭窗口。全项目目标继续进行，周额度最后剩余 **58%**。GitHub 推送仍受此前自动审批拒绝约束，未推送；无新 ZIP/安装程序/GitHub Release。包内文档是构建时快照，本节最终回执补在仓库。

### 全范围顺序

1. TASK-001 后处理和结果浏览验收，保留现有 PySide6 基准。
2. 目录整理：保留有效源码/文档/测试/证据；梳理 GPTWork 大型样本、历史构建和临时输出引用，先形成可恢复移动清单，不凭文件名删除。用户数据和原始模型不属于清理对象。
3. F011–F013：计算重启动与结果合并图分离、空节点有效性、分支祖先路径、点击目标生成完整结果、链式批量实际执行、取消和失败传播。
4. F003–F010：新建作业、候选/正式队列、外部作业纳管、监控选择不丢失、CPU 策略、远程连接/传输/提交；按真实流程验收，不只测按钮存在。
5. 类 Slurm 目标：软件内统一队列、资源分配、后台常驻调度。现有 `LocalQueueRuntimeManager` 等是起点，不能直接称已实现 Slurm 等价架构；常驻生命周期、持久恢复、资源记账和跨节点调度边界需单独核对/设计。
6. F001/F002/F023：浏览器、布局、进程生命周期、安全关闭、重连、配置兼容；Release 及目标机器验证。

## 2026-11-18 F004/F005 原生统一调度（当前轮）

修改前已说明改进：将原生派发接入旧版已经使用的纯 Python 调度核心，统一优先级、CPU/绝对内存、依赖和目录互斥，同时保存执行批次身份。实现定位和完整边界见 [本机调度说明](../../03-features/LOCAL_SCHEDULING.md) 与 [ADR 0010](../../submitter/adr/0010-native-shared-local-scheduler.md)。

已实现 `LocalQueueScheduling`，派发前写入队列和 SQLite；后台重启后仅观察原任务，不自动重放。未知记录不再被清理/删除/直接重排；第二次重启仍登记观察目录。运行进度保存失败保持监控，最终结果保存失败只重试保存；线程启动失败释放分配；相同状态与队列内容不重复写入。修正旧 ODB 存在时绕过活动父作业、同名父目录判断及迟到进度回调。队列页面增加调度提示。原始 G:\Job 未写入，未启动求解。

本轮检查记录：

- 初步专项 13 项、适配器组合 20 项通过；新增专项首轮 10 项、后续加边界后 22 项通过。记录 `GPTWork/scheduler-initial-20261118.xml`、`scheduler-second-20261118.xml`、`native-scheduler-20261118.xml`、`native-scheduler-final-20261118.xml`；这些覆盖重叠，不相加。
- 扩展回归首次 **296 通过/1 失败**，117.57 秒，22531 已退出 1：`GPTWork/native-scheduler-regression-20261118.xml`。失败为 `test_running_items_are_protected_and_corrupt_state_is_not_overwritten`，损坏队列在调度恢复构造期间异常退出，阻断整个服务。已改为保留原文件并让其他 API 启动，修复队列后重试恢复。
- WinUI Release 已构建成功，0 警告/0 错误，22.91 秒，40282 退出 0；`GPTWork/native-scheduler-winui-20261118.log`。不是原生业务页验收。
- 修正后扩展回归 **299 项通过**，369.23 秒，76369 退出 0，`GPTWork/native-scheduler-regression2-20261118.xml`，覆盖全控制面、共享调度/存储/适配器、队列存储、实际本机执行器和壳层契约。该轮后补的未知外部 Core 保守记账由最终专项覆盖。
- 最终专项、适配器与文档导航 **67 项通过**，31.49 秒，33278 退出 0，`GPTWork/native-scheduler-docs-final-20261118.xml`。覆盖第二次重启、未知执行结局、进度保存失败继续监控、损坏队列修复后启动、外部 Core 未知不记作零和文档路径。与 299 项存在重叠，不相加。
- 正式 C# HTTP 关闭客户端 **5 项通过**，8.29 秒，`GPTWork/native-scheduler-close-api-20261118.xml`；真实 loopback 后台配隔离执行器，无求解/SSH。Ruff 与 `git diff --check` 通过。

准确续接点：本轮测试与构建均已结束，首轮失败保留。最终完整包与冻结执行/关闭已经通过，见下一节；旧原生窗口未操作。下一项审查动态内存学习、自有作业持续 RSS，并继续真实 CPU/内存负载、原生业务和真实远程验收。既有“读取目录”居中/加载指示修正和 GIF 两种计时模式保留；不能把构建和模拟派发当作界面或求解验收。GitHub 仍等待此前具体远端确认。

### 本轮完整包与状态投影修正

代码与文档已本地提交 `39541e2ced173cf89174f0a9a85e8125da4b1052`。首个本轮完整包 `GPTWork/release-win-x64-8e27c8c8cb26/AbaqusTools` 构建 85384 退出 0，干净来源；用户账户逐项核对 **1651 文件/19 worker**。包内诊断 `GPTWork/scheduler-bundle-probe-20261118/bundle-probe-dsej4mos/verification.json`、正式主机启动/API/退出均通过，32620 已退出 0。

冻结后台关闭验证 84238 退出 0，`GPTWork/frozen-close-fd075271b206/verification.json` 确认后台继续/取消保留同一任务，停止后正常退出、连接文件移除、测试命令只执行一次、源测试文件未变。PID 193576 已确认结束。只读核对同目录 `scheduler-verification.json` 确认运行记录、队列存储和 SQLite 的执行身份一致，SQLite 为 CANCELED；但随后发现队列 `scheduler_state` 仍为 DISPATCHED。人类状态已经是“已终止”，问题在持久化调度状态投影。已补充每次执行事件同步该字段的修正及完成/未知状态断言，**32 项调度/运行/退出专项通过**，211.09 秒，34248 退出 0，`GPTWork/scheduler-projection-20261118.xml`。命令：`.\.venv\Scripts\python.exe -m pytest tests/control_plane/test_local_scheduling.py tests/control_plane/test_local_queue_runtime_api.py tests/control_plane/test_shutdown_guard.py -q --basetemp=GPTWork/pytest-scheduler-projection --junitxml=GPTWork/scheduler-projection-20261118.xml`。将重建候选后再验收投影一致性。

辅助检查脚本第一次误把内部 `attempt_id` 当成队列 API 的字段，出现 KeyError；改为读取队列存储后身份检查通过，没有为脚本增加多余 API 字段。首包及失败过程保留。未调用 Abaqus、SSH 或操作原生窗口；周额度最近剩余 61%。

### 最终候选与准确续接点

投影修正已本地提交 **`d5b661e91a65fd2ec45a05d27d2dc0d618147ad9`**。完整构建 88507 退出 0；最终目录 **`GPTWork/release-win-x64-b0e12f955ac4/AbaqusTools`**，来源干净。用户账户 `inventory-verification.json` 核对全部 **1651 文件/19 worker**。包内诊断 `GPTWork/scheduler-final-probe-20261118/bundle-probe-0x1kq3mj/verification.json`、正式 C# 主机启动/资源与队列 API/退出均通过（`GPTWork/scheduler-final-host-20261118.log`）。

最终冻结关闭 6679 退出 0，回执 `GPTWork/frozen-close-d76ed1a80c40/verification.json`：后台继续/取消保留同一任务，合作停止后后台自行退出 0、连接文件移除、命令仅一次、源测试文件不变。`scheduler-verification.json` 进一步核对运行记录、队列文件和 SQLite 的执行身份一致，队列 API、队列文件及数据库状态均为 CANCELED。后台 PID 200552 已确认结束。复现命令：`.\.venv\Scripts\python.exe GPTWork/verify_frozen_close_20261118.py GPTWork/release-win-x64-b0e12f955ac4/AbaqusTools GPTWork/release-win-x64-8e27c8c8cb26/host-check-client/ControlPlaneHost.Tests.dll`，只读投影核对为 `.\.venv\Scripts\python.exe GPTWork/verify_scheduler_execution_20261118.py GPTWork/frozen-close-d76ed1a80c40`。C# 客户端是本轮正式源码构建，无本轮代码未包含的旧客户端行为。

所有本轮测试和自有后台已结束，没有启动 Abaqus 求解。最终文档导航 40 项通过；包内文档是构建时快照，本段回执与最终状态在仓库补记。本轮没有新 ZIP、安装程序或 GitHub Release，未替换正在运行的旧原生窗口，未推送。周额度最终剩余 61%，目标保持进行中。下一项按上面的续接点审查内存学习和观察能力，再推进原生与真实场景，不重跑已通过样本。

## 2026-11-18 F001 可撤销关闭、页面草稿与后台继续

修改前已说明改进方案：保存先于关闭决定，提供后台继续/停止并关闭/取消，失败恢复交互；由后台执行已确认退出，避免前端拿旧空闲回执结束整个进程树。实现见 [ADR 0009](../../submitter/adr/0009-reversible-workbench-close.md) 和 [交互说明](../../03-features/UI_INTERACTION.md)。

实际改动：

- `ShutdownProtocol` 为普通 POST 增加在途计数、60 秒准备租约和有限幂等回执；准备、续期、放弃、合作停止、提交统一鉴权。后台继续不取消工作，idle/stop 由后台自身关闭 HTTP 服务并等待清理。
- `ControlPlaneHost.Shutdown` 排空正在创建的操作再确认后台身份；关闭请求固定在该实例。提交断连只查原回执，无法确认不强杀；显式分离路径不发送自动取消。窗口关闭与菜单退出共用流程，重复关闭合并处理。
- 八页登记编辑字段，`WorkbenchSessionStore` 原子保存最近路由、正常窗口位置/大小与最大化状态、原始输入。后处理复用既有工作区，图修改必须成功保存，结果回收站操作必须完成。不可读原草稿保留；失败恢复界面和计时器。队列空闲时的参数编辑不再被轮询覆盖，运行中仍显示后台真实参数。
- 计算资源重新打开时接回同一后台的活动文件传输；没有新增全任务跨后台重启恢复。关闭对话框使用中文任务类型，原生视觉和交互仍未验收。

实际检查：

- 最终全控制面和正式 C# HTTP 客户端 **222 项通过，108.71 秒**，65060 退出 0，`GPTWork/close-full-final-20261118.xml`。包含五种正式客户端场景（后台继续、取消、停止、空闲以及活动传输），使用受控任务/模拟远端，不运行 Abaqus 或真实 SSH。
- 最终关闭协议/退出保护/客户端专项此前 **22 项通过，15.16 秒**，12776 退出 0，`GPTWork/close-final-20261118.xml`；与完整回归重叠，不累计。
- C# 主机 **11 项辅助进程生命周期、1 项创建中关闭竞争、2 项固定实例丢回执、7 项草稿存储**通过；同时保留此前升级 9、合并展示 3、批量恢复 6 和启动选择 11 项。577aa3 退出 0，日志 `GPTWork/close-host-final-20261118.log`。这些是程序/存储检查，不是原生页面验收。
- 输入绑定与壳层 **36 项通过**，八页白名单均指向支持的 XAML 控件。Release 67748 退出 0，0 警告/0 错误，11.17 秒；后续中文显示改动将由完整包再次构建覆盖。相关 lint 通过。
- 文档导航、壳层和草稿绑定最终 **75 项通过**，`GPTWork/close-docs-20261118.xml`，ab4c69 退出 0。

失败与修正保留：首轮旧退出保护 1 失败/12 通过，原因是已封闭后台仍返回准备中错误码，已区分。首轮 C# 草稿测试未捕获 `InvalidDataException`，修正测试异常分类后通过。第一次完整回归 **2 失败/218 通过**（30473 退出 1，`GPTWork/close-full-20261118.xml`），401/503 在 Windows 因未读取的 POST 正文偶发连接重置；服务端仅限时排空受限正文再返回错误，最终完整回归已通过。另补充提交响应连接丢失测试，确保已封闭后台仍自行退出，不悬挂等待客户端。

准确续接点：上述自有测试/构建已结束。新完整目录和冻结后台关闭验收已完成，见下一节；旧 `b53b0f4ca2b4` 保留。旧原生窗口未被操作；下一项是原生八页关闭/取消/重开、草稿保存失败、跨屏窗口恢复及剩余功能迁移审查。真实 SSH、三层连续 ODB 链和无开发环境目标机器仍待验收。周额度最终读取剩余 64%，未触及 15% 暂停阈值。具体 GitHub 远端确认仍未收到，不重新推送。

### 本轮完整目录与冻结关闭验收

运行代码、测试、README 与 Wiki 已本地提交 **`d4d70e5f08530442470e0958396079dd682af61a`**。干净来源完整目录为 `GPTWork/release-win-x64-60ea97c39143/AbaqusTools`；4346 已退出 0，包含中文关闭提示和此前“读取目录”按钮修正。用户账户逐项读取并核对 **1649 文件/19 worker** 的大小与 SHA256，`sourceDirty=false`，回执 `GPTWork/release-win-x64-60ea97c39143/inventory-verification.json`。

- 包内依赖诊断通过，回执 `GPTWork/package-close-user-probe-20261118/bundle-probe-foju9nh1/verification.json`；覆盖默认配置、worker、GIF、绘图、工作簿预览、SSH 加密依赖及不导入 Qt。
- 正式 C# 主机启动包内后台、资源/队列 API 和旧兼容路径空闲安全退出通过，独立目录 `GPTWork/package-close-user-host-20261118`。最新 C# 主机全检查也再次通过。
- `GPTWork/verify_frozen_close_20261118.py` 的最终 49509 退出 0，回执 `GPTWork/frozen-close-f5d19765bc11/verification.json`：正式 C# 客户端选择后台继续、取消关闭后同一后台和本机测试任务仍在运行；随后通过新协议停止，线程清理结束再提交，后台自行退出 0、描述文件由后台移除，测试命令仅启动一次，源测试文件摘要不变。PID 3716 已确认不存在。没有调用 Abaqus、真实 SSH或操作原生 UI。
- 首次辅助脚本 5855 退出 1，证据目录 `GPTWork/frozen-close-44142eb272c6`。测试等待命令没有处理 `terminate` 参数，第二次调用同样等待释放，导致 90 秒清理检查失败；只修改 GPTWork 中的测试命令支持终止释放，没有为测试修改产品代码。已释放该测试夹具，PID 204540 确认结束、描述文件不存在；历史失败目录保留。

新包未覆盖旧运行窗口，未生成本轮 ZIP、安装程序或 GitHub 二进制 Release，未完成原生交互和无开发环境机器验收。包附带构建时文档快照，以上验收回执和最新续接状态在源码仓库补记；不据这些测试宣布整体迁移完成。

## 2026-11-18 F001 全受管后台退出保护（前一阶段）

源代码审查发现旧退出预留仅覆盖批量/合并/升级，但主机会结束整个自有后台进程树，尚在运行的本机作业、后处理和传输未受完整保护。修改前已向用户说明改进：联合检查所有受管工作，确认空闲后同时关闭任务准入；状态不明时保留后台。

已实现九类管理器固定顺序检查与全有或全无预留。五类内存任务共用 `OperationShutdownGuard`，不只检查终态，还检查 Future 已结束；本机队列同时检查调度周期、活动作业和终态后的持久化线程。修复停止调度与已选待启动作业间的竞争；启动登记、队列 STARTING 写入和线程启动由同一锁保护。主机只接受 `all-workers-v1` 回执；旧响应/损坏响应/断连不授权终止后台。实现与保留边界见 [ADR 0008](../../submitter/adr/0008-all-worker-shutdown-fence.md)。这不是完整关闭交互、同步文件/设置操作协调或全任务持久恢复。

已执行：

- 首轮退出专项 9 项通过（52153 已结束）；补充兼容性/索引/远端提交的关闭后准入检查，最终 10 项通过，15.09 秒，20390 退出 0，`GPTWork/shutdown-guard-final-20261118.xml`。
- 全控制面 **208 项通过**，207.72 秒，2004 退出 0，`GPTWork/control-shutdown-regression-20261118.xml`，包含上述 10 项，不能相加当作 218 项。
- C# 测试单独输出至 `GPTWork/host-shutdown-check-20261118`，避免覆盖真实批量验证正在加载的旧测试程序；10 项实际自有辅助进程生命周期、9 升级、3 合并展示、6 批量恢复和 11 启动选择检查通过。仅终止本测试创建的辅助程序，没有终止用户进程。
- WinUI Release 构建 40782 已结束，0 警告/0 错误，42.49 秒；相关 Python lint 通过。文档导航与壳层契约 74 项通过，`GPTWork/shutdown-docs-20261118.xml`。最终完整包在本节后续补记。

真实 F012 验收使用上轮冻结包（来源 `9f5ff64`），不冒充本轮退出修正的验收。`GPTWork/verify_real_batch_20261118.py` 的 43108 已退出 0，`GPTWork/real-result-batch-750883913dd9/verification.json` 为 verified：正式 C# HTTP 客户端完成两目标；V20D 为 8 步/70 帧，U100D 为 12 步/63 帧，保留 4 个无结果帧提示；两者历史输出开启、压缩开启。两次冷启动后整批 ID、两个子操作 ID 及两个 ODB/两份回执的全文件 SHA256 一致，三个源副本的前后全文件摘要一致，中文含空格输出目录通过，临时工作目录已清理。后台 PID 174056/182444 已确认不存在，描述文件已清理。原 `G:\Job` 未修改、未启动求解；本轮只重新核对副本完整摘要，原文件摘要沿用此前证据。只读扫描找到 65 组存在父子 ODB 的 oldjob 关系，最长确认仅两个节点；GJB-15 两目标均为 U40D 的兄弟分支，不能人为串成三层链。

准确续接点：真实双目标与两次启动已完成，不再重复样本。含本轮退出修正的新完整目录与包内主机/冻结任务检查已经完成（如下）；下一项推进完整关闭选择与页面草稿协调。原生关闭选择、业务页交互、真实 SSH、三层连续重启动链及无开发环境机器验收仍待完成。GitHub 推送仍等待此前具体远端确认，自动目标继续不视为授权。当前周额度最近读取剩余 67%。

### 本轮候选构建与包内检查

本轮运行代码、测试、真实双目标证据及 Wiki 已本地提交 `aa0420f6169671ccb605dafa073ca449aae4a61b`；未推送，具体远端审批仍待用户回答。完整目录 `GPTWork/release-win-x64-b53b0f4ca2b4/AbaqusTools` 由该干净提交构建，38401 退出 0。用户账户核对全部 1648 文件/19 worker，回执 `GPTWork/release-win-x64-b53b0f4ca2b4/inventory-verification.json`；正式客户端包内后台启动、资源/队列 API 与安全退出通过（`GPTWork/package-shutdown-user-host-20261118`）。包内依赖检查回执 `GPTWork/package-shutdown-user-probe-20261118/bundle-probe-x_wpcje1/verification.json`，GIF、绘图、表格、SSH 加密依赖与 Qt-free 均通过；未连接真实 SSH。

冻结运行中任务退出保护采用 `GPTWork/verify_frozen_shutdown_20261118.py`，只执行新建隔离目录内的等待 `.cmd`，退出码 7，不调用 Abaqus。首轮 `GPTWork/frozen-shutdown-da47050f6af8`、40234 退出 1：脚本仅等 30 秒，恰好短于生产 launcher 的 30 秒确认期加轮询时间。生产代码未改，测试最终清理仍完成，后台 199036 已结束、描述文件已移除，失败现场保留。第二轮 `GPTWork/frozen-shutdown-5a0019d80438`、13340 退出 1：活动任务拒绝退出、结束后关闭与拒绝新准入均已执行，但辅助脚本误把本机作业中文 `status` 当成英文 `phase`，最后断言失败。持久队列显示“运行失败 / launcher 返回码 7”，是预期的测试命令退出；后台 205244 已结束且描述文件移除。修正为核对实际 `STATUS_FAILED` 与 `phase=failed`，第三轮 `GPTWork/frozen-shutdown-a5b9765a96ec`、18362 退出 0，`verification.json` 为 verified：运行/停止调度后仍有工作时均拒绝退出，任务结束且线程收尾后允许退出并拒绝新队列启动，测试命令仅调用一次，源 fixture 未变；193748 已结束且描述文件已清理。两次失败都只修改验收脚本，生产退出逻辑未改；保留全部现场。

## 2026-11-18 F012 批量执行所有权与阶段恢复

修改前已向用户说明实现思路：把前端内存中的计划、执行位置和共享前置结果移到后台持久管理；使用固定子任务标识、检查已发布结果后接续，避免重复合并和兄弟分支串入。源码入口和用户步骤见 [F012 说明](../../03-features/ODB_RESULT_BATCH.md)，架构见 [ADR 0007](../../submitter/adr/0007-durable-result-batches.md)。

已完成的实现：后台重新计算权威计划并冻结选项；批量 SQLite 保存计划、提交意图、子任务与结果摘要；同批共享祖先只执行一次；界面提交一整批、读取进度及重启后显式继续；停止等待实际子任务清理；退出按批量/单步合并/升级联合预留。来源为文件元数据和三段内容抽样，中间 ODB 与回执为全文件 SHA256。已提交但子任务记录缺失或中断时拒绝重跑。重启动计划不再从多个前置或同名前置中默认选第一个。旧 C# 批量执行器保留作对照，生产入口已切换。

UI 保留已选结果，避免每次轮询重建结果列表和不可变计划；有日志选区时暂不替换文本。恢复时同时显示整批选项及已完成目标，不把子合并当作新的手工任务。成功消息保留无结果帧提示。用户截图中的读取目录按钮此前已改为居中，非活动 ProgressRing 折叠、活动颜色绑定按钮前景；本轮重新核对源码，未重复改动该按钮。

测试过程与失败证据：

- 首轮新测试发现 Windows 同大小/同 mtime 的内容修改不能靠原元数据检查发现；增加三段源内容抽样，已完成结果仍采用完整摘要。
- 异常退出辅助程序改为读取并核对实际 Python worker PID 再终止，避免把 Windows 虚拟环境启动器 PID 当作 worker；没有启动 Abaqus 或终止用户进程。后续进程检查没有发现该测试脚本的遗留进程。
- 隔离恢复/单步回归/重启动计划 37 项通过，`GPTWork/result-batches-tests-20261118.xml`，句柄 29176 已结束；随后新增无结果帧提示恢复检查。
- 第一次全控制面回归 196 passed / 1 failed：F015 升级异常退出测试在并发轮询 JSON 时写入失败。将测试的磁盘轮询改为子进程输出“检查点完成”后再读取文件，避免 Windows 读句柄干扰原子替换；生产升级代码未改。专项 13 项通过，失败现场保留于 `GPTWork/pytest-control-batches-final/test_actual_process_crash_pres0`。
- C# 批量恢复契约 6 项、单步恢复展示 3 项、生命周期 8 项、升级契约 9 项、启动解析 11 项通过；旧批量执行器 10 项通过。
- 首次 WinUI 构建发现历史时间字段使用 string 与 DateTimeOffset 不一致，已统一并修复可空请求访问；修正后 Release 0 警告/0 错误，句柄 68513 已结束。最终构建 22310 已结束，0 警告/0 错误，19.12 秒。

最终完整控制面回归 **198 passed / 245.36 秒**，`GPTWork/control-batch-regression-20261118.xml`，句柄 55644 已退出 0；文档/壳层契约 **74 passed**，最新 C# 主机检查全部通过。随后收紧恢复子任务时的冻结配置身份校验，最新批量与单步恢复专项 **33 passed / 309.26 秒**，`GPTWork/result-batches-final-20261118.xml`，句柄 50650 已退出 0；覆盖 18 项批量和 15 项单步恢复。Ruff 全部通过。以上计数包含重叠用例，不累加成独立用例总数。功能、测试和 Wiki 已本地提交 `ef471f8`。尝试 `git push origin main` 被自动审批拒绝，命令未执行；理由为当前可信授权没有明确指名 `https://github.com/Tch02w/abatool.git`，推送仍待用户确认具体远端。

本轮最终目录候选为 `GPTWork/release-win-x64-6cbfd68f63f6/AbaqusTools`，来自干净提交 `9f5ff6447a93189a99718ed94cb0c6304620ff60`，构建 51942 已退出 0。用户账户核对全部 **1647 文件 / 19 worker**，回执 `GPTWork/release-win-x64-6cbfd68f63f6/inventory-verification.json`。本轮没有新建 ZIP，也未发布二进制 Release。

包内实际恢复证据为 `GPTWork/frozen-batch-recovery-001fad0945b9/verification.json`：2 次冻结后台启动、2 个计划阶段、仅准入 1 个子合并、测试命令只执行 1 次；首阶段失败后不启动后续阶段，重新提交相同批次返回原任务。源测试文件未变、失败隔离工作区已清理、联合退出预留通过，未启动 Abaqus。复现辅助脚本 `GPTWork/verify_frozen_result_batch_20261118.py`，运行句柄 87835 已退出 0；生成的认证 descriptor 已清除。正式 C# 主机在 `GPTWork/package-batch-user-host-20261118` 完成随包启动、资源/队列 API 及安全退出。用户账户包内诊断 `GPTWork/package-batch-probe-20261118/bundle-probe-cn1yv381/verification.json` 通过 GIF/Agg/工作簿/SSH 加密/Qt-free/defaults/worker 检查。这些都是本地隔离测试，不代表原生交互或真实多阶段模型验收。

准确续接点：本轮所有构建与测试已结束；本地功能提交 `ef471f8` 已完成，等待具体 GitHub 远端推送授权。本轮目录候选与冻结恢复验证已完成，继续真实多阶段和原生流程。原生窗口 58461048 仍来自旧候选 `GPTWork/winui-migration-20261118`；本轮重新选择窗口并两次截图均返回 `window capture timed out: timed out waiting on channel`，没有点击、关闭或启动第二个窗口。真实多阶段工程 ODB、原生恢复/继续/停止交互和无开发环境目标机器仍待验收。既有两组 F013 真实内容校验无需重跑。整体迁移目标继续进行。

## 2026-11-18 F013 持久记录、中断恢复与用户可访问候选（原生页面待验收）

上轮完成真实合并、发布候选及推送，是有效进展。本轮周额度初始剩余 73%，继续完整目标。修改前说明方案：先保存任务再启动，恢复历史与请求身份，未确认完成显示中断待核对；不自动重跑外部任务。约束见 [ADR 0006](../../submitter/adr/0006-durable-merge-history.md)。

### 实际改动

- F013 新增单写入者 SQLite 操作记录，启动前/状态边界/结束持久化，每次只更新一条记录；进度与日志按 0.5 秒检查点节流，日志尾部 200 行。保留原始请求签名，避免恢复后自动编号路径破坏去重。
- 恢复终态记录、来源、结果、回执与错误；非终态显示 `ODB_MERGE_INTERRUPTED`，保留未知状态及检查指引。损坏、未知版本、占用或保存失败均禁止新任务，保留数据库和输出。已提交结果与未保存状态分别显示。
- 升级/合并联合原子退出预留，任一不安全则均不预留；合并已预留后仍正常释放线程池与记录锁。
- 原生合并页显示最新任务，修复只显示旧成功而隐藏新失败的问题；还保留无结果帧提醒、校验回执、保存失败警告。页面新加载结果图计划不被历史草稿覆盖。两次查询间出现新活动任务时转入观察。

### 已执行检查与续接点

178 项控制面回归通过，回执 `GPTWork/control-history-regression-20261118.xml`，65885 退出 0；其中 15 项合并恢复检查包含独立测试进程真实终止后重开记录、HTTP 控制面实际重建、原始文件移走后重复请求不重跑、损坏/重复身份/非法成功、文件锁、磁盘失败、提交后状态保护与联合退出。测试进程使用模拟执行器，没有运行 Abaqus 或求解。

日志检查在 600 条连续消息下只写 4 个状态检查点，并确认最后 200 行在重启后一致。C# 3 项恢复信息检查、8 项进程生命周期、9 项升级契约和 11 项启动选择通过。原生 Release 构建 0 警告/0 错误，29122 退出 0，耗时 27.25 秒；文档和壳层契约 73 项通过。原生页面交互、真实外部 Abaqus 运行中崩溃、F012 多目标批量游标续接仍未验收。源码 lint 通过，新增 `packaging/verify_merge_restart.py` 用于完整包的两次冷启动和失败记录去重验证；下一项为候选更新和冻结验证。所有上述测试已结束，无需重跑两组已通过的真实合并模型。

功能提交 `7efd7b8bf60319c858b5f919ad3e22337ef6389c` 已推送 origin/main，返回 `21c2727..7efd7b8 main -> main`。该提交构建 `GPTWork/release-win-x64-ws1xh2gg`，71492 退出 0；1645 文件摘要、19 个 worker 和 ZIP CRC 通过。包内诊断 `GPTWork/package-history-probe/bundle-probe-scrzk38x/verification.json`、正式主机独立启动/退出均通过。`GPTWork/frozen-merge-recovery-jka6iogk/verification.json` 证明包内控制面两次冷启动、失败历史恢复和相同请求仅执行一次测试命令；不调用 Abaqus，测试输入和失败工作区核对通过，85388/24795/63339 均已结束。

交付复核发现该 `tempfile` 目录仅构建账户可读，用户账户读取程序文件被拒绝。这是目录权限问题，不是文件缺失，旧目录完整保留。已将发布目录改为唯一 UUID 名称加普通 `mkdir`，继承项目权限；两种账户对 `GPTWork/release-access-check-20261118/readable.txt` 的访问均通过，没有修改任何既有目录权限。下一步从修正后的构建脚本生成新候选，并在用户账户验证最终文件。当前周额度剩余 72%，整体目标继续 active。

### 最终候选与准确续接点

最终候选为 `GPTWork/release-win-x64-c39d9688d751/AbaqusTools`，由干净提交 `2406e8bfb9eb6516a9ce524aaddd186e0c9a05ce` 构建；63568 退出 0。已从用户账户读取并核对全部 1645 个清单文件和 19 个 worker，直接运行包内控制面成功。最终用户账户证据：`GPTWork/frozen-merge-recovery-658jvpc7/verification.json`（两次冷启动/仅一次测试命令/历史恢复/失败清理）、`GPTWork/package-history-user-probe/bundle-probe-l99g1uzi/verification.json`（包内诊断）、`GPTWork/package-history-user-host`（正式主机独立启动/资源和队列 API/安全退出）。67243/98709/94368 均退出 0。部分验收目录仍按测试进程账户私有，读取时须使用相应账户，不更改权限或把拒绝访问认作文件不存在。

同级 `AbaqusTools-win-x64-2406e8b.zip` 为 149480153 字节，SHA256=`7ab56795f62dffe921647417fdf4a552ed1a948309ba14240a2fd0f28fe31bdf`；CRC 和文件清单校核通过，`archive-verification.json` 记录用户账户验证。代码与文档已推送 origin/main，发布访问修正 push 返回 `7efd7b8..2406e8b main -> main`；构建后的最新交接记录另随文档提交同步。没有发布二进制 GitHub Release。

本轮所有自有构建、后台和测试进程已确认结束，没有操作旧原生窗口或用户求解。下一项：F012 完整结果批量计划/执行游标目前仍在前端内存，需继续迁移其执行所有权及跨后台续接，并验证真实多步骤链；同时推进可操作桌面的原生页面、真实 SSH 与目标机器验收。不要重跑已通过的两组真实单步内容核对，也不能把 F013 的单步恢复称作全应用恢复完成。

## 2026-11-18 F013 合并内容校验（两组真实内容核对通过）

上轮完成随包启动和发布候选，本轮继续真实合并验收。周额度读取剩余 74%，目标保持 active。修改前已说明改进：不能以“文件非空且有帧”作为成功依据，改为逐分析步、逐帧核对来源数据后才发布，保留校验回执。

实现位于 [F013 说明](../../03-features/ODB_MERGE.md)：按原始前序 + 重启动步骤核对顺序/帧/场值与位置/历史输出，双精度回退，全部 ODB 关闭成功后生成回执。控制面显示无结果帧的步骤数量，修复提交后迟到取消误报、并发请求标识冲突和关闭期间新请求准入。源文件标识保护是 stat/inode，不冒充全量内容摘要。进程崩溃恢复、真实多节点批量及原生点击尚未验收。

### 本轮实际证据

- 从 `G:/Job/GJB_ODB/GJB-15` 只读核对 `.com` 的 oldjob，U100D 与 U40D_V20D 都从 U40D 重启动；复制三份 ODB 到 `GPTWork/merge-real-fv8_supj/inputs`，文件完整摘要在 `source-copies.json`。未启动求解。
- Abaqus 读取 `source-structure.json`：U40D 六个分析步；V20D 两个后续步各 11 帧；U100D 实际仅 U50D 11 帧、U60D 4 帧，U70D–U100D 为无结果帧的未来步。不能称 U100D 计算完成。
- V20D 基线合并（历史开、压缩关、copyoriginal 关）54813 退出 0。其后独立运行新校验器，58927 退出 0，`baseline/content-verification.json` 为 verified，8 步/70 帧全部场值和历史数据与来源一致。基线合并执行器是修改前已加载版本，不冒充新发布流程完整验收。
- 第一次增强流程 `enhanced-partial`，15537 退出 1：Abaqus 2025 明确输出关闭历史时移除全部历史数据，旧校验规则错误要求保留 Geo 历史而拒绝发布。该失败目录只剩 `execution.log`，没有残留结果/备份。已按 [官方说明](https://docs.software.vt.edu/abaqusv2025/English/SIMACAEEXCRefMap/simaexc-c-restartjoinproc.htm) 和实测修正为所有步骤历史均省略。新用例专门检查原始步历史删除，保留失败现场。
- 修正后的完整流程 `enhanced-partial-v2`，22343 退出 0；历史关、压缩开、copyoriginal 开。12 步/63 帧通过逐项核对，U70D–U100D 四个空步骤保留并输出提示，回执、备份及最终 ODB 正常发布，隔离工作目录已清理。
- 回归 `GPTWork/merge-regression-20261118.xml`：99 passed，包含内容不一致/双精度/关闭失败、源变化、无效回执、旧目标保护、取消提交时机、请求并发、结果图和文档；45990 退出 0。C# 批量执行器 10 项通过；上述检查不替代真实多节点/业务页操作。

### 准确续接点

已运行 `.venv/Scripts/python.exe GPTWork/verify_real_merge_acceptance.py`，59434 退出 0。`GPTWork/merge-real-fv8_supj/verification.json` 核实原始三份 ODB/输入副本完整摘要不变，源备份与输入一致，无结果帧列表、回执及失败目录清理符合预期。该副本目录由提升权限进程创建，普通读取可能拒绝访问；不要把权限问题当作文件不存在。54813/58927/15537/22343/45990/59434 均已确认结束，无须重跑两组真实样本。下一项为原生点击、真实多节点批量及后台重启恢复验收。

代码、测试和文档功能提交 `16859c4b457a084e2e78019c285a504b98242728` 已推送 GitHub origin/main，push 返回 `3192c19..16859c4 main -> main`。新完整目录 `GPTWork/release-win-x64-g_asfnjp/AbaqusTools` 从该干净提交构建，62767 退出 0。1644 个清单文件摘要全部匹配，19 个 worker 均与源码逐文件相同。包内诊断 `GPTWork/package-merge-probe/bundle-probe-xb9j82ur/verification.json` 与正式 C# 主机独立启动/资源和队列 API/安全关闭均通过；独立数据目录 `GPTWork/package-merge-host`。本轮没有启动或关闭原生窗口。

同级压缩包 `AbaqusTools-win-x64-16859c4.zip` 为 149463345 字节，SHA256=`14c915c80b05bb0e3bad30948436a60798d1b7ecbc2535cc8f72b48250c7ae75`，CRC 和清单核对通过，回执 `archive-verification.json`。目录和 ZIP 是本地候选，尚未上传二进制 Release；包内文档对应功能提交，构建后的验收记录保存在仓库当前文档。最终文档路径检查 38 passed；所有本轮自有构建、合并、检查和测试主机均已结束。周额度复查剩余 74%，整体目标保持 active。

## 2026-11-18 完整目录包与读取目录按钮（已构建，原生/目标机器待验收）

上轮 GIF 复核产出新的解码/测试证据并更新交接，属于进展。此次周额度初始剩余 77%，目标保持 active。

新增 F026：源码/随包控制面启动选择、PyInstaller Qt-free 目录包、.NET 与 Windows App SDK 自包含发布、文件摘要和包内诊断。设计先于修改说明，详见 [ADR 0005](../../submitter/adr/0005-self-contained-winui-control-plane.md) 与 [发布构建](../../05-development/RELEASE.md)。保留 PySide6 对照入口及用户数据位置。

用户补充“读取目录”按钮文字偏右。定位 F021 的 `ScopeProgressRing`：IsActive=False 仍保留布局宽度。已改为空闲 Collapsed、忙时显示并跟随按钮 Foreground；按钮内容和文字垂直居中。该修正已包含在随包构建中，实际界面检查仍待完成。

首个冻结产物 `GPTWork/release-win-x64-j9p1ui36/AbaqusTools/control-plane` 已由正式 C# 主机启动，资源/队列 API 和安全退出通过，11 项启动选择检查通过。首次 publish 因 NuGet 网络不可达失败（NU1301），构建进程 5654 已退出 1；该目录保留为失败现场，后续成功产物见下。

后续发现本机已有运行库缓存。联网 restore 38304 主动停止并确认退出 1；改用 `--source C:/Users/Chiw/.nuget/packages --packages G:/PythonProject/abaqusTool/GPTWork/nuget-release-packages -p:NuGetAudit=false` 本地还原成功，73475 退出 0。此离线还原未执行联网漏洞审计。

完整候选在 `GPTWork/release-win-x64-tq0askay/AbaqusTools`，由 `packaging/build_release.py --no-restore` 生成，63553 退出 0，发布日志没有警告/错误。补齐 Python 依赖声明后共 1642 个清单文件、353870809 字节。已复制到 `GPTWork/release-relocated-86vjsvcj/中文 路径/AbaqusTools` 并逐项核对 SHA256，全部 18 个 worker 与源码相同。回执 `GPTWork/release-relocation-20261118.json`。

包内 `--check-bundle` 在移除 PYTHONHOME/PYTHONPATH、PATH 仅保留 Windows 系统路径后通过：frozen=true、默认配置、18 个 worker、GIF、Agg 绘图、XLSX 预览、SSH 加密依赖、Qt-free 导入；证据 `GPTWork/package-probe-frozen/bundle-probe-8n8836yv/verification.json`。正式 C# 主机在独立 descriptor/用户数据目录启动该 exe，资源/队列 API 及空闲退出通过。进一步通过 `--odb` 复制既有 GJB ODB 到 `GPTWork/package-abaqus-runtime`，由包内兼容性脚本调用 Abaqus 2025 完成只读打开，状态 valid、SHA256 不变；`GPTWork/package-abaqus-runtime/abaqus-verification.json`，2507 退出 0，未启动求解。

相关 Python/文档回归 79 项通过，回执 `GPTWork/package-regression-20261118.xml`；C# 11 项启动选择、8 项主机生命周期及9项升级契约通过。发布脚本 Ruff 通过。已补充 F026 索引、发布说明、ADR 0005、依赖声明和按钮交互约定。

原生检查再次读取到旧候选窗口 58461048（队列运行 0），但两次激活均返回 `failed to activate captured window`。未关闭旧窗口，也未强行终止控制面。新目录包的窗口启动、按钮居中实际画面、干净机器、真实 SSH 和完整八页流程仍未验收。所有本轮构建/测试句柄已结束；准确续接点：恢复可操作桌面后安全关闭旧候选，从完整目录包验证原生窗口和读取目录按钮；独立继续其他业务验收。不要重复已通过的冻结诊断和 ODB 只读检查，除非相关代码变化。

源码与交接文档功能提交 `90d6608` 已推送 origin/main，push 返回 `8cdd9ac..90d6608 main -> main`。随后从该干净提交重新执行完整构建，1805 退出 0；最终目录 `GPTWork/release-win-x64-_eok77y5/AbaqusTools`，清单 sourceDirty=false、sourceCommit=90d6608，共 1642 个文件逐项 SHA256 通过。该最终目录的包内诊断和正式主机启动/API/安全关闭再次通过，诊断回执 `GPTWork/package-final-probe/bundle-probe-zzmw0g3w/verification.json`。离线分发候选为同级 `AbaqusTools-win-x64-90d6608.zip`，149452138 字节，压缩包 SHA256=`03f0d10caf730fe8f48b5b835268c7a7ade9ea058cbf2db7ab3fb18dc681f22e`；文件清单及压缩包记录见同级 `archive-verification.json`。候选仅保存在 GPTWork，GitHub 上传的是源码与文档，尚未发布二进制 Release。周额度最终读取剩余 76%，目标保持 active。

## 2026-11-18 全范围核对与结果浏览补齐

本轮重新读取八页迁移合同和 F001–F025 索引。整体目标仍包含功能对等、真实操作、性能、界面、完整使用与交接文档、README 和 GitHub 上传。用户增加周额度剩余 15% 时暂停，须等待用户确认再继续。额度工具本轮首次读取剩余 79%，该值按账户共享。

### 已完成的开发与检查

- F021 结果浏览补齐「更多 → 移到回收站」。确认所选路径后调用 Windows 文件操作，逐文件统计，部分失败保留已完成数量并刷新索引。范围校验覆盖根目录、导出文件扩展名、文件存在性与链接。F001 关闭等待当前清理和索引整理完成。原来的复制、导出移入同一菜单。
- F021 查询按批次浏览时省去重复子路径判断，分类统计合并为一遍。真实 GJB 批次 797 条、返回 500 条，优化前后各十次交替运行中位数为 51.18 / 30.32 ms，响应逐项相同。证据在 `GPTWork/result-list-performance-20261118.json`，只代表该目录上的本机查询。
- 全量 Python 基线 648 项、9 子检查通过，耗时 229.90 秒，记录 `GPTWork/migration-tests-20261118.xml` 和 `GPTWork/migration-tests-20261118-scoped.log`。包含模拟业务、真实 HTTP/C# 客户端和 Qt 启动检查，适用范围以具体测试为准。
- 修正默认测试发现范围为 `tests`，排除 GPTWork、虚拟环境和构建目录。首次未限定目录的测试在收集期间主动中断，句柄 14516 已返回退出码 1；后续正式测试句柄 91476 退出码 0。
- C# 结果浏览状态、表格检查及 6 项清理路径检查通过。Release 候选位于 `GPTWork/winui-migration-20261118`。
- 新增完整八页使用手册，README、Wiki 与文档入口均接入。

### 整体交付仍需的证据

本轮源码与使用文档已提交并推送到 origin/main，提交 `7b1f6fc`。Git push 退出码 0。周额度复查剩余 78%，目标继续 active。下一轮从上表的原生交互、真实合并/远程、发布部署检查继续推进；本轮所有测试和构建均已结束。

| 范围 | 当前证据 | 准确续接点 |
|---|---|---|
| 新建作业、队列、概览 | 全量测试覆盖命令、依赖、队列状态、外部纳管、失败和取消 | 原生页面输入、日志选区、已有长任务的跨页与恢复验收 |
| 计算资源与远程 | 本地资源及 SSH 替身测试 | 使用可连接的真实服务器核对指纹、传输、任务状态和断网 |
| 重启动链与结果合并 | 图计划、顺序执行及 API 检查 | 现有 ODB 副本的真实合并与原生交互 |
| 后处理与结果浏览 | TASK-001 的真实提取、图例、GIF、表格，以及本轮清理路径验证 | GIF 模式切换、系统回收站、复制、翻页和布局的原生验收 |
| 生命周期与发布 | 控制面测试、Release 构建 | 冷启动、意外退出、后台恢复，以及无开发环境机器安装包验证 |
| 文档与 GitHub | 使用手册、开发与交接导航已形成 | 核对本轮提交、远端回执，后续功能验收继续同步 |

上一轮 Microsoft.UI.Windowing 退出事件尚需复现定位。11 月 18 日 Release 成功启动，原生辅助功能树显示 Abaqus 2025 和控制面已连接，Ctrl+8 成功切换结果浏览，目录输入成功写入既有 GPTWork 结果路径。窗口截屏返回 `window capture timed out`，鼠标点击返回 `coordinate input geometry is unavailable`，视觉及鼠标验收继续待办。当前窗口来自 `GPTWork/winui-migration-20261118/AbaqusTools.WinUI.exe`，本轮未关闭它。系统回收站新入口未操作真实用户结果。

本轮收尾还检查 README 所列 Ruff 范围，修复既有导入顺序与字典构造告警，批次时间显式使用本地时区。升级记录和发布失败沿用既有异常契约，并在相应位置说明 lint 例外理由。Ruff 全部通过。修改后控制面与 WinUI 契约再次通过 195 项，日志 `GPTWork/control-final-20261118.log`，句柄 92236 退出码 0。结果/客户端/文档专项 67 项通过，新增 Wiki 导航检查后文档检查共 36 项通过。六个 C# 检查项目均退出 0，包括布局 13、日志 9、批处理 10、升级契约 9、控制面生命周期 8 项及后处理/结果模型检查。最终 Release 构建退出 0，零警告零错误。测试和构建句柄均已终止，桌面候选窗口仍保留。

本任务是待逐项核对的范围，不表示全部未实现。每项开始时根据当前源码和运行证据判断已完成/待修/待验收，避免重复已完成工作。按原迁移合同维护需求，不为了通过现有测试缩小交付范围。

每完成一个功能，同时写对应文档和测试记录，更新功能索引及当前状态；设计变化补 ADR。只有所有相关验收和必要文档完成后才能关闭对应任务。

F001会话结束下一项的官方依据：[WM_QUERYENDSESSION](https://learn.microsoft.com/en-us/windows/win32/shutdown/wm-queryendsession)、[WM_ENDSESSION](https://learn.microsoft.com/en-us/windows/win32/shutdown/wm-endsession)。需及时响应查询、在实际结束时无提示地保存，并处理会话取消；本轮只核对文档/源码，尚未实现或测试该路径。

## 2026-11-28 · GJB-16 三级结果链保留接触历史

Abaqus 2025 的 `restartjoin history` 给 U40D 中 60 条原本没有父段记录的接触历史多写了一个起始零点。现在仅在父段为空、首条续算记录位于正时间、其余记录与续算数据完全一致时，重新生成场结果并从两份备份重建实数历史。非时间域、复数历史、带载荷工况或不能唯一定位的区域均保留失败状态。目标只使用已有的程序集和节点集。实际核实了 13 个节点集的内部属性和命名空间，并查询两侧实例、节点编号和坐标。重新打开的第一条接触曲线从 0.30000001192092896 开始，8 个样本全部相同。[功能说明](../../03-features/ODB_MERGE.md#分析步与数据规则)

| GJB-16 的结果 | 分析步 | 场帧 | 按步累计历史通道 | 实际历史样本 |
| --- | ---: | ---: | ---: | ---: |
| U40D_Res，共享中间结果 | 6 | 48 | 324 | 7,510 |
| U100D | 12 | 114 | 738 | 15,252 |
| U40D_V20D | 8 | 70 | 462 | 12,421 |

源码后台的公开结果图接口完成了三个阶段。四个真实源文件全文 SHA-256 前后一致，重启后再次提交同一请求，复用了批次和原有三个子操作。三个产物均经过生产逐帧场与历史校验。另一个 Abaqus 进程只读重开全部产物，比对了表内所有样本、通道说明和采样位置。三级验收在 `GPTWork/engineering-merge-gjb16-20261128/case-25ccf9df/verified-publish.json`，独立重开回执在 `GPTWork/native-history-transplant-20261128/leaf-7355785d/checked.json`。加强节点集类型识别和工作区空间控制后的第一阶段生产复测见同目录上一级 `production-55a0ba71/success.json`。

直接传递另一个 ODB 的 HistoryPoint 曾在关闭后重读时停住，临时新建节点集也失去了源集合的内部属性。另一次读取不同种类集合的原生属性试验未返回。这两个停住的探针均按独立目录、PID 和命令行确认后结束。生产解法打开 ODB 时启用 `readInternalSets`，在源和目标各自的程序集仓库内定位节点集。未写入原件，未启动求解。定向回归与文档导航共 117 项通过，见 `GPTWork/native-history-transplant-20261128/qa-67850fee/suite.xml`。并发工程作业期间的一次复测有三项本地接口等待超时，已在同一组 117 项的完整重跑中通过。该验证覆盖源码后台，成品包及原生页面的验收单独记录。

随后使用提交 `328ad47` 的 Windows x64 免安装成品，通过包内冻结后台执行 GJB-16 的共享第一阶段。此次同时启用了「历史输出」和 `copyOriginal`，重建后读回 6 步、48 场帧、324 个历史通道和 7,510 个样本。独立 Abaqus 进程再次逐项核对。首个接触面积通道在 121 个原节点上有 8 个样本，首时刻为 0.30000001192092896，面积为 241622.015625。两份输入副本的 SHA-256 与执行前一致，后台安全退出并清理描述符。成品与重开回执分别为 `GPTWork/native-history-transplant-20261128/frozen-45395582/verified.json` 和同目录 `independent-history.json`。此项验证使用冻结后台的公开接口，未操作前端窗口。

使用同一成品的原生「ODB 合并」页，在全新 G 盘配置中重新读取上述成功记录。仅复制 20 KiB 合并历史库和 32 KiB 空调度库，页面启动草稿仅指定路由。页面自动恢复，以及再次点击「读取后台任务」，均显示实际产物 `full_joined.odb`、原始和重启动 ODB 的备份路径、只读校验回执及 100% 完成状态。原始输入框、重启动输入框、输出框均与旧请求一致。「包含历史输出」和「保留原始 ODB」选中，「压缩合并结果」关闭。窗口的 54 行日志逐行吻合后台记录，末行为 `ABASUB_ODB_VALIDATION_OK`。「打开结果」及「打开所在目录」已启用，本次未调用外部 CAE。

前后台正常退出。恢复前后仅有同一条合并记录，操作号 `6f9d8ce270334595b72f519263001082`、尝试号 `2b187f3e09ea44bc8ba8a638415cf9f2`、版本 67 和整行历史数据一致。没有新增批次、求解作业或调度事件。新目录未复制 ODB，旧输入、产物、备份及验证文件的大小与修改时间一致。实窗回执和数据核对分别为 `GPTWork/native-merge-history-328ad47-20261128/native-3b1200ee/verified.json`、同目录 `audit.json`。首次取证的日志比较仅识别 LF 换行而提前退出；按原生文本框的换行格式比较后通过，未改动应用。

## 2026-11-28 · 合并回执已经出现时后台退出

另用成品 `2c06b77` 的正式后台重放下述两个真实中断检查点。替换前没有发布新的验证回执，替换后按目标与源备份的身份恢复了缺失的 2876 字节回执。同一请求仍返回原任务与原尝试，后台正常退出。使用现有中断记录及其已验证的产物，本次冻结包复核未重新执行合并。回执为 `GPTWork/merge-publication-boundary-20261128/frozen-replay-856cb578/verified.json`。

用 G 盘已验证的 GJB-16 原始段和续算段副本提交公开合并请求。目标预置为同一模型已有的含历史 ODB，本次要求仅合并场结果，并显式覆盖目标。源码后台使用真实 Abaqus 完成场数据校验。在该测试进程中只给最终目标的原子替换设置暂停点，此时两份源备份以及带本次编号的验证回执已经出现在输出目录。专用后台按请求退出，退出码 82。未改动原始模型，未启动求解。

基线公开回执记录 `status=verified`、`includeHistory=false`，其中的 `joinedPath` 指向仍有历史的旧 ODB。该文件长 1,170,347,776 字节，SHA-256 为 `64f43acc55df3c157cee1a87e7b8ea119c06de3f9063e8ce94c238c098491a53`。已验证的场结果仍在本次工作目录，长 1,170,114,396 字节，摘要为 `71988a4172f0f9255a14e7cc629d31ce6549f267b322bb624217cdaccac3b33d`。

使用 `328ad47` 成品冻结后台重新打开同一份作业记录，读到 `ODB_MERGE_INTERRUPTED`、空结果和不可自动重试状态。用原请求编号再次提交时，后台返回原操作及尝试编号。两份输入、旧目标、旧回执和候选场结果均保持原摘要，暂存目录保留，重开的后台正常退出。现场在 `GPTWork/merge-publication-boundary-20261128/case-1df7fc76`。其中 `boundary.json` 记录暂停时的回执、两份 ODB 的大小及摘要，`recovery.json` 记录重开结论。

修复后通过同一公开提交入口和真实 Abaqus 再次验证原子替换前、后两个边界。

- 替换前退出的现场为 `GPTWork/merge-publication-boundary-20261128/case-8744f608`。校验已完成，公开目录只含旧回执。重开后确认目标仍是原文件，没有生成本次成功回执。
- 替换后、写公开回执前退出的现场为同目录下 `case-ef1eddac`。当时目标已是新 ODB，旧目标有私有可恢复副本。重开后核对目标和两份已发布源备份的身份，再生成本次的公开验证回执。原回执和可恢复旧 ODB 的摘要与执行前一致。

两侧都保留 `ODB_MERGE_INTERRUPTED`、空操作结果、原尝试编号；重复同一请求未启动新合并。测试进程在最终替换前或刚刚完成替换时退出，本次没有模拟文件系统断电。两份工程输入和既有文件的 SHA-256 由验收脚本独立复核；生产恢复不重新读取整份 ODB。旧版回执缺少尝试编号或本机文件身份时，保留其历史含义，不据此自动确认本次发布。

合并计划、执行与回滚、单步恢复、公开接口、批量作业及文档导航共 132 项通过，回执在 `GPTWork/merge-publication-boundary-20261128/qa-7da95be8/suite.xml`。其中包含已有目标禁止创建硬链接后的回滚、同内容异身份文件、备份被置换、自动编号和最终进度通知失败。产品及测试文件通过 Ruff 检查。
