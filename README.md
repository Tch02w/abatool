# Abaqus Tools

Abaqus Tools 是面向 Windows 的 Abaqus 作业管理与 ODB 后处理工作台。当前原生前端使用 C#、.NET 10 和 WinUI 3。Python 3.14 控制面复用经过验证的提交、调度、SSH、ODB 与结果处理核心。PySide6 实现暂时保留为兼容与回滚入口，不参与原生页面渲染。

## 第一次启动

打开工作台后按 **F1** 查看当前页的[操作说明](docs/repowiki/user-guide.md#查看当前页面的帮助)。也可以直接用浏览器打开程序目录内的 `Help/index.html`，按 / 搜索变量或操作名称。开发者从「帮助 → 开发与交接」查看项目文档。

| 你拿到的文件 | Windows x64 上的操作 |
|---|---|
| 安装程序 `AbaqusTools-…-win-x64-setup.exe` | 运行安装向导，随后从 Windows 开始菜单打开工作台。[安装与升级](docs/05-development/INSTALLATION.md#使用) |
| 含 `AbaqusTools.WinUI.exe` 的完整程序目录 | 整体解压后双击该程序。保留同目录的 `control-plane`、运行库和文档。随包 `README.md` 记录这份程序对应的源码提交。 |
| GitHub 源码或「Code → Download ZIP」 | 源码包内可见 `pyproject.toml`、`winui` 和 `docs`。按下方步骤从源码启动。源码包不包含工程数据和本机验收文件。 |

换电脑后想确认程序能否启动，可在完整程序目录使用随包的 `Check-Workbench.ps1`。[只查文件或试开八个页面](docs/repowiki/user-guide.md#在新电脑上检查工作台)均可用系统自带的 Windows PowerShell 完成，无需安装开发工具。完整检查会核对实际加载的 .NET、WinUI 和 Python 是否来自当前程序包。窗口关闭后会自动重开一次，检查能否回到「结果浏览」并正常退出。

多屏使用时，正常关闭会保存窗口位置和最大化状态。如果原屏幕已断开，程序会在可用工作区内重新定位。[窗口、菜单和侧栏](docs/repowiki/user-guide.md#启动和环境)

### 从源码启动

在 Windows x64 上准备 Git、uv 和 .NET 10 SDK。第一次获取代码时，在准备存放项目的目录打开 PowerShell。已经解压源码 ZIP 的用户可直接在包含 `pyproject.toml` 的目录执行第二组命令。

```powershell
git clone https://github.com/Tch02w/abatool.git
Set-Location .\abatool
```

```powershell
uv sync --locked --group dev
dotnet restore .\winui\AbaqusTools.WinUI\AbaqusTools.WinUI.csproj -p:Platform=x64
dotnet run --project .\winui\AbaqusTools.WinUI\AbaqusTools.WinUI.csproj -p:Platform=x64 --no-restore
```

uv 会按仓库要求准备 Python 3.14 和项目 `.venv`。首次同步与还原需能获取锁定的 Python 包和 NuGet 包。窗口打开后，等底部「控制面」显示「已连接」，进入「计算资源」，选择「本机」并点击「刷新所选资源」，即可查看本机 CPU 和内存。此操作无需模型。实际求解、读取 ODB 和出图需配置可用的 Abaqus。

按页面找操作请看[八页使用手册](docs/repowiki/user-guide.md)，开发和交接请看[RepoWiki](docs/repowiki/README.md)与[当前状态](docs/08-handoff/CURRENT_STATUS.md)。

同一个前置阶段有多个后续工况时，按[创建分支并检查合并目标](docs/repowiki/user-guide.md#创建分支并检查合并目标)分别生成各条路径，共用的前段只合并一次。若从重启动链进入后前置作业发生变化，在合并页点[重新预览](docs/repowiki/user-guide.md#更新重启动计划)，核对来源、步骤和输出路径后再执行。若提交后没有收到回执，按[重开工作台后核对合并](docs/repowiki/user-guide.md#重开工作台后核对合并)找回原任务，避免重复提交。

核对重启动提取结果时，可在「ODB 合并」勾选「包含历史输出」，检查计划并执行。遇到重名时，按[实际编号和复制进度](docs/03-features/ODB_MERGE.md#输出编号和复制进度)核对最终路径，合并后查看目标旁的 `*.merge-validation.json`。在「结果浏览」选中 CSV 或日志可直接查看中文内容，包括 Windows 工具保存的 GBK 及带编码标记的 UTF-16 文件。[历史采样的核对方式](docs/03-features/ODB_MERGE.md#分析步与数据规则) · [结果预览](docs/repowiki/user-guide.md#结果浏览)

## 按需提取与查看结果

关闭窗口选择「后台继续」后，重开若只看到本次操作的文件，等操作结束后点顶部的[恢复完整列表](docs/repowiki/postprocessor.md#重开后只看见部分模型)，即可核对分组、勾选和可沿用的检查结果。

在「结果浏览」可[查看工程表格和求解报告](docs/repowiki/user-guide.md#查看工程表格和求解报告)。长报告点「查看末尾」可直接核对最后几行。

选中 CSV、TSV 或 Excel 工作表，点预览标题旁的「定位」，即可输入行号和可选列标。比如行 `99`、列 `AA` 可直达第 99 行第 27 列。[行号规则与操作示例](docs/repowiki/user-guide.md#跳到某一行或单元格) · [放大预览](docs/repowiki/user-guide.md#放大预览)

在「ODB 后处理」发现并勾选模型，点[顶部第二行](docs/repowiki/postprocessor.md#顶部三行怎样使用)的「选择输出变量…」，分别勾选数据、静图和 GIF。保存后点「读取结构与默认参数」，核对分析步、集合、加载方向和分组，再点「运行后处理」。已有参数时也可直接修改输出选择。旧工作区默认保留完整输出。运行时可在[每个模型所在行](docs/repowiki/postprocessor.md#怎么看每个模型的进度)查看本阶段耗时、已绘动画帧和绘帧剩余时间估计。[快速读取与完整目录](docs/repowiki/postprocessor.md#读取绘图参数和浏览完整目录) · [从旧版继续处理](docs/repowiki/postprocessor.md#从-pyside-接着处理旧工程)

队列结束后，点「打开结果浏览」。只有一个已发布模型时会直接选中它。多个模型可按需选择本次的时间目录或模型，缺少索引时自动补建。若显示「部分完成」，在执行区选失败组核对原因。切回后处理页保留当前列表，新增模型后可手动刷新。[查看分组进度和失败原因](docs/repowiki/postprocessor.md#怎样看分组进度和失败原因)

如果只想换一项静图，请保留其他勾选，关闭「本次强制重扫」，再运行后处理。来源和绘图条件相同时，运行日志中「分变量复用」会列出沿用的图，「本次重绘」列出重新生成的图。[如何看同组 CAE 的启动和释放](docs/repowiki/postprocessor.md#判断-cae-启动和打开模型各用了多久)

在 Abaqus 2025 中自动选帧时，符合条件的模型会按分析步核对混凝土损伤输出。拉伸损伤达到阈值时，程序会读取该帧混凝土区域的全部积分点，计算环向覆盖率。保留已有参数即可。[怎样读懂扫描日志](docs/repowiki/postprocessor.md#损伤扫描读了多少帧)

要同时导出应力静图和位移动画，先选择所需数据，清除其他图像勾选。在「桩身混凝土 Mises 应力」行勾选「静图」，在「桩身位移大小」行勾选「GIF」。保存前检查显示「静图 1 · GIF 1」。

只取加载点的位移和反力时，点「仅 U3 + RF3」，或点右侧箭头改选方向 1、2。这会替换当前勾选。要同时保留多个方向，直接在加载点行追加勾选。已经选好工程数据、这次想省去绘图时，点「仅保留数据」。保存前检查静图和 GIF 的数量是否都为 0。[查看两种选择导出的工作表](docs/repowiki/postprocessor.md#从混合输出切换到只取荷载和位移)

「运行后处理」不可用时，先看运行范围下方的模型路径与原因。若提示缺纵筋集合，可核对该模型的提取参数，或只选此次需要且不依赖纵筋的变量。保存后会重新检查已有结构。[查看运行前检查示例](docs/repowiki/postprocessor.md#结构已读完为什么还不能运行)

**只调整等待组的成员**　在「提取队列」选中目标组，打开「编辑等待组」，勾选模型、上移或下移，再点「保存到等待组」。点「还原」可以撤回本次编辑。取消全部勾选后仍需确认才会跳过整组。[成员与顺序](docs/repowiki/postprocessor.md#只调整队列中的成员) · [关窗后接回原队列](docs/repowiki/postprocessor.md#关窗后怎样接回原队列)

**同时修改成员与输出**　先改页面上的输出选择，再到「提取队列」选中目标组，点「编辑等待组 → 同步本页的成员、顺序、参数、图例及输出」。核对成员、变量数、图例与强制重扫设置后点「保存到等待组」。其他组沿用入队时的配置。[如何核对等待组的设置](docs/repowiki/postprocessor.md#如何核对等待组的设置)

在「编辑提取参数」选择关键帧（自动）、仅末帧、手动帧序号或全部帧。手动输入会保留，切回自动或全部帧时不会参与计算。需要全程截面力时，还要在输出设置勾选逐帧计算截面力。[选帧方法与加载点批读](docs/repowiki/postprocessor.md#选择提取帧与加载点批读) · [怎样看时间轴批读](docs/repowiki/postprocessor.md#怎样看时间轴批读)

在 Abaqus 2025 上，同一个模型的预扫描、工程表计算与绘图可共用一次 CAE 启动。查看[启动与打开模型分别耗时多久](docs/repowiki/postprocessor.md#判断-cae-启动和打开模型各用了多久)。

从中间分析步开始时，Abaqus/CAE 2025 会核对已保存的步末时间，减少重复读帧。较慢的模型可在[运行日志中查看当前分析步和帧数](docs/repowiki/postprocessor.md#预扫描读到了哪一帧)。

只需要少数时刻的截面结果时，按[自选工程表步骤](docs/repowiki/postprocessor.md#只算几个时刻的截面力)选帧计算。加载点、原始历程和动画仍保留各自的完整时间轴。更新绘图入口后，第一次生成同一组图时需要重绘。

只想看加载点曲线、位移静图和应力动画，可按[三个输出怎么选](docs/repowiki/postprocessor.md#只取两列加载点数据一张静图和一段动画)操作。更新绘图脚本后首次运行会重新出图。新版会逐帧核对色标，并逐行读取纵筋表，减少绘图准备时的内存占用。

如果只想[补透明底或白底](docs/repowiki/postprocessor.md#已有白底图怎么补透明底)，保留原批次和缓存，切换 PNG 选项再运行。已通过校验的自选 GIF 可单独沿用。

首次完整出图时，工作台可在绘图期间[提前制作白底和透明底帧图](docs/repowiki/postprocessor.md#运行日志里的提前校验和提前制作是什么意思)。单进程和[单模型并行绘图](docs/repowiki/postprocessor.md#单模型并行绘图)均支持此功能。自选输出仍只制作所选项目。

完整输出也能[批量切换逐帧图底色](docs/repowiki/postprocessor.md#完整输出有上千张图时)。保留原始绘图批次与首次转换批次，后续可直接核对已转换的图片。

需要保留每一帧的 PNG 时，在同一窗口点「恢复完整输出 → 保存」，确认页面显示「完整输出」。使用像素尺寸时，程序可在绘制期间编码和校验 GIF，完整输出还可提前制作透明图。「同步编码 333 帧」指所有变量的源帧合计，例如 9 个变量各 37 帧。[读懂图像整理日志](docs/repowiki/postprocessor.md#运行日志里的提前校验和提前制作是什么意思)

4K 动画可以在绘图时提前编码。进程数降至 0 后，若执行区显示「正在完成 GIF 编码」或「正在校验并整理图像」，请等队列显示已发布结果目录。内存紧张时，程序会在绘图结束后再编码。

多个模型一起提取时，已经完成 GIF 编码的模型可先行整理。运行日志的「后处理用时」显示实际经过时间。「各模型累计用时」用于查看耗时环节，并行执行时各项之和可能超过整批用时。

若进度显示 99% 且所有模型都已返回，请看进度旁的说明。程序还要核对来源并发布报告。遇到等待时可点「停止当前操作」，重试时保留已验证的缓存。[读懂结构读取日志](docs/repowiki/postprocessor.md#结构读取停在-99-怎么办)

同一 ODB 的多个副本可以各自保留结构、范围预扫描和数值缓存。再次运行相同请求时，关闭「本次强制重扫」即可复用有效记录。[多份副本如何复用](docs/repowiki/postprocessor.md#同一模型有多份副本时会重扫吗)

[先选择需要的变量再读结构](docs/repowiki/postprocessor.md#读取绘图参数和浏览完整目录)，可以让加载点、原始历程、荷载分担及桩身和土体场共用装配级检查。已有数据后追加这些静图或动画，通常可以沿用检查结果。添加纵筋场或截面内力时，程序会自动核对所需单元类型。

只需要面积时，在「接触历程」勾选 [CAREA](docs/repowiki/postprocessor.md#只导出接触面积)，会得到各区域的原始采样表。已经导出原始接触历程时，可以[加选荷载分担](docs/repowiki/postprocessor.md#已有历程如何加选荷载分担)。覆盖完整时可沿用原采样和已核对的对齐结果。

只需要荷载分担与原始曲线时，可在「选择输出变量」勾选「荷载分担」，再开启[全程曲线](docs/repowiki/postprocessor.md#只要荷载分担和历程时如何跳过损伤扫描)。自动选帧的模型可以跳过损伤扫描，手动帧和模型原参数保持不变。 同组有多份 ODB 时，工作台可[连续读取多份模型](docs/repowiki/postprocessor.md#为什么读取的模型比-cae-启动次数多)，减少 Abaqus Python 的启动次数。

| 想做什么 | 操作 |
|---|---|
| 读取结构后提示「请选择加载方向」 | 选中该模型，点「编辑提取参数」，按实际工况选择「加载方向」，点「保存参数」。[输出分量与加载方向的区别](docs/repowiki/postprocessor.md#为什么选了-u3-仍要选择加载方向) |
| 钢筋提取提示缺少参考截面积 | 检查单元和截面定义。[填写单根钢筋的面积](docs/repowiki/postprocessor.md#统一参考截面积怎么填)，不同截面积分开提取。 |
| 取第 3 方向的荷载和位移 | 点「仅 U3 + RF3」，保存后确认「数据 2 · 静图 0 · GIF 0」。在「结果浏览」选 `load_point_raw.csv` 或 Excel 的 `Load_Raw` 表，点[预览末页](docs/repowiki/user-guide.md#怎么直接看最后一级荷载)查看加载终点。 |
| 同时取荷载、位移、静图和动画 | 按实际加载方向选择一对 U 和 RF 分量，再勾选「桩身位移大小」的静图与「桩身混凝土 Mises 应力」的 GIF。保存后确认「数据 2 · 静图 1 · GIF 1」。[按变量选择示例](docs/repowiki/postprocessor.md#按变量选择数据静图和动画) |
| 在一组模型上对比位移和损伤 | 选加载方向的 U、RF，位移和拉伸损伤同时选逐帧极值、静图及 GIF，Mises 应力只选静图。[逐项勾选和文件核对](docs/repowiki/postprocessor.md#同一组模型比较位移和拉伸损伤) |
| 给独立模型再加一张图或一段动画 | 在「选择输出变量」保留原勾选，追加所需静图或 GIF，保存后运行。保留原批次和缓存，不勾选「本次强制重扫」。在日志中查看「来源本模型」。升级后首次运行需要重画。[补画示例](docs/repowiki/postprocessor.md#同样的模型为什么又画了一遍) |
| 在另一对比组只改静图，保留动画 | 在「输出与计算设置」勾选「跨组复用相同云图」。使用手动选帧或仅末帧，保留原图和缓存。动画条件一致且校验通过时，程序只重绘受影响的静图。 |
| 不同模型帧数不同，都只要最后状态的静图 | 将「提取帧选择」设为[仅末帧](docs/repowiki/postprocessor.md#选择提取帧与加载点批读)。逐个模型确定末帧，加载点、历程和 GIF 仍保留全过程。 |
| 想改静图末帧，同时保留全程 GIF | 按变量自选输出时，将手动序号 `10,100` 改成 `10,50` 或 `50`，程序会[复用不受选帧影响的动画](docs/repowiki/postprocessor.md#只改静图的末帧)。修改分析步、视角或动画色标会触发重绘。 |
| 再次导出同样的图像 | 保留原批次和缓存，取消「本次强制重扫」。同一模型换了对比组，可在「输出与计算设置」勾选「跨组复用相同云图」。按变量分别核对静图和动画，只重绘发生变化或无法核验的部分。[查看复用条件](docs/repowiki/postprocessor.md#同样的模型为什么又画了一遍) |
| 已经提取 U1、RF1，想换到第 3 方向 | 在「选择输出变量」点「仅 U3 + RF3」再运行。程序会[复用同一加载点的完整分量](docs/repowiki/postprocessor.md#改选加载点方向还要重读吗)，只导出当前选择。 |
| 已经提取轴力和 U3，想补 RF3 | 日志若显示缓存了反力，直接选 RF3 再运行。程序只导出勾选分量。[查看单节点配对缓存条件](docs/repowiki/postprocessor.md#提取工程表后再选位移或反力) |
| 改选接触历程或加载点，还要再算轴力和弯矩吗 | 保留需要的工程表，勾选新变量再运行。同参数、同选帧且校验通过时，程序[复用同一份旧结果里的工程表](docs/repowiki/postprocessor.md#怎样减少工程表的等待时间)。日志会列明复用的表名。 |
| 画完静图想追加 GIF | 勾选同一变量的「GIF」后再运行。程序会[只补齐完整时程缺少的范围](docs/repowiki/postprocessor.md#有了静图如何追加动画)，再按本组各模型重新汇总动画色标。 |
| 单个模型同时画多段动画 | 许可和内存充足时，把「并行 Abaqus 进程」设为至少 2，勾选[单模型并行绘图](docs/repowiki/postprocessor.md#单模型并行绘图)。默认关闭。Abaqus 2025 手动选帧时可分别绘制桩身动画和一种土体切片动画。日志显示各路有效帧数。 |
| 只比较几帧的应力 | 给目标变量只勾「静图」。手动选 `0,1,2`，组色标使用这三帧，图片显示第 2 号帧。修改选帧后会[只补读缺少的静图范围](docs/repowiki/postprocessor.md#修改静图帧后还要重新扫描吗)。[静图选帧和色标](docs/repowiki/postprocessor.md#减少只画静图时的等待) |
| 扩选静图帧或加选应力动画 | 同一 ODB 保留原缓存和分析步设置，取消「本次强制重扫」。看到「复用时间轴」时，程序正在[逐帧核对需要补读的变量](docs/repowiki/postprocessor.md#加选一个变量要重读整个模型吗)。 |
| 检查自动选帧 | 在「运行日志」按模型名查看「帧选择」。日志说明首次达标、断裂前帧和静图末帧，或说明只有末帧的原因。[自动选帧示例](docs/repowiki/postprocessor.md#怎么看自动选择了哪些帧) |
| 换一批数据并保留图 | 点「清空数据勾选」，再勾选新的数据。程序会[核对原图](docs/repowiki/postprocessor.md#只换数据保留静图和动画)并[补读新增变量](docs/repowiki/postprocessor.md#加选一个变量要重读整个模型吗)。 |
| 保留部分静图或动画 | 在原对比组取消不需要的图像，重新运行。满足[复用条件](docs/repowiki/postprocessor.md#减少出图变量)时，程序只复制本次选中的图。 |
| 改变 GIF 速度 | 在「GIF 播放方式」选择帧率或时长后重新运行。[播放速度与重绘条件](docs/repowiki/postprocessor.md#只改-gif-播放速度) |
| 核对纵筋与桩身轴力 | 按需选「纵筋分层内力」「桩身轴力」或「桩身内力与弯矩」。[核对纵筋截面方向](docs/repowiki/postprocessor.md#怎样核对纵筋截面方向)可判断使用的是当前节点坐标、位移还是初始方向。 |
| 只查纵筋内力或荷载分担 | 清空输出选择，再勾选需要的[工程表](docs/repowiki/postprocessor.md#怎样减少工程表的等待时间)。选择荷载分担时，预扫描会准备好加载点与接触历程。合选轴力、弯矩和纵筋表时仍按需要读取截面帧，保留完整分担曲线。另选原始历程、静图或 GIF 也可使用。轴力和弯矩另见[截面计算日志](docs/repowiki/postprocessor.md#首次计算轴力和弯矩时怎么看日志)。 |
| 提示缺少 CFT1、CFT2 等历程 | 到失败组的运行日志核对模型，检查所选分析步。点「选择输出变量」可一次取消不需要的缺项。[如何保留必需变量](docs/repowiki/postprocessor.md#一次提示多个接触历程缺失怎么办) |
| 队列提示荷载分担缺项 | 打开 `summary.xlsx` 中的 `Summary` 和 `Load_Sharing`，查看缺少的方向和帧。空白不能按零统计。[读表及旧表复核](docs/repowiki/postprocessor.md#荷载分担有空白怎么办) |
| 查看处理进度 | 预扫描日志分列「视口确认」和「原始场核对」的帧数，两者之和是本次检查的时间点数。各变量的[缺场帧数](docs/repowiki/postprocessor.md#预扫描进行到哪里了)单独显示。单选模型可点「补全结构并浏览可用输出…」查看实际场目录。 |
| 分组提取时连接中断 | 在「ODB 后处理」点「刷新队列状态」，先核对后台的当前组和已完成模型。等待查询时避免重复提交。[进度查询与连接](docs/repowiki/postprocessor.md#查看进度会重新连接后台吗) |
| 查看动画进度 | 自选 GIF 时，日志中的「已写出 92/101 帧」表示该变量的原图进度。像素图幅在资源允许时会边绘图边编码。等到动画校验和批次发布成功后，再到结果浏览查看。[绘图与编码耗时说明](docs/repowiki/postprocessor.md#怎样看首次绘图的耗时) |
| 运行中复制提取日志 | 在「ODB 后处理」选中日志片段，复制后点「有新日志 · 查看最新」恢复跟随。[回看和复制](docs/repowiki/postprocessor.md#运行中复制日志) |
| 核实计算是否完成 | 读取结构后查看模型行和侧栏。若出现「求解未完成」，提取成功只说明已写入的帧可以使用。请核对实际末帧的时间和位移。[求解状态与提取状态](docs/repowiki/postprocessor.md#看到求解未完成还能提取吗) |
| 在求解日志中查警告 | 在「作业概览」侧栏搜索并选中作业。列表持续更新所有作业的状态，日志只读取选中项。可保留文本选区、查看「STA 增量」，点「查看最新」回到末尾。[作业概览和日志](docs/repowiki/user-guide.md#作业概览和日志) |

## 工作台概览

第一次提交本机作业时，在「新建作业」选择 INP，点「命令预览」核对作业名、源文件和工作目录。点「提交作业（加入队列）」后，在「作业队列」确认并行上限，再点「开始队列」。运行日志在「作业概览」查看。[新建作业与队列使用说明](docs/repowiki/user-guide.md#新建作业)

从 PySide 升级时，「新建作业」和「ODB 合并」可读取旧版显式保存的设置，已有 WinUI 草稿优先。原先保存的服务器节点可在「计算资源」里继续使用。结果索引缺失或损坏时可先直接浏览模型，再在同一工具栏建索引。[升级后的操作方法](docs/repowiki/user-guide.md#启动和环境)

刷新结果索引时可以继续查看文件。若取消刷新或遇到写入失败，当前列表与预览仍可使用。合并 ODB 时如果工作台意外关闭，可在「ODB 合并」读取后台任务，核对已有目标和本次验证回执的状态。[结果浏览](docs/03-features/POSTPROCESSING.md#刷新已有结果索引) · [合并与恢复](docs/03-features/ODB_MERGE.md)

队列支持对齐的行列线与保留选区的刷新。后处理支持运行中追加对比组、编辑等待组、取消单组后继续，并能在重开前台时接回队列。各项的工程测试、桌面实测及待验范围见[当前状态](docs/08-handoff/CURRENT_STATUS.md)。

队列中的并行上限支持居中输入，左边的浅底减号减少一个作业名额，右边的浅底加号增加一个。悬停在参数旁的 **i** 可查看说明。[队列工具栏实图](docs/repowiki/images/queue-parallel-limit.png)

在「ODB 后处理」中要从大目录排除少数文件，可以先点「全不选」，勾选要排除的文件，再点「反选」。重新扫描同一目录会按文件路径恢复勾选。[选择步骤](docs/repowiki/postprocessor.md#在几千个文件中只排除少数模型)

在「ODB 后处理」检查文件时，若显示「状态待确认」，点「查询原检查」可接回进度或结果。正常退出后再打开工作台，也能找回已保存的回执。[兼容性检查与恢复](docs/repowiki/postprocessor.md#兼容性检查显示状态待确认怎么办)

## 功能

后处理导出 GIF 时逐帧写入，适用于较长的高分辨率云图时程。可以为各模型指定相同的帧率或相同的单轮时长。数值工作簿首页列出本模型实际使用的纵筋配置与计算方法。[后处理说明](docs/03-features/POSTPROCESSING.md)

在「ODB 后处理」按 `Ctrl+8` 可浏览当前工程的提取结果。有多个结果目录时可选择要打开的一个。在「结果浏览」选中已建索引的时间目录，勾选「内部」并切到「说明与日志」，即可查看索引所对应的目录、更新时间和文件条数。[结果浏览手册](docs/repowiki/user-guide.md#结果浏览)

浏览尚未建索引的提取结果时，可以选择模型、点「直接浏览当前目录」，逐层查看并导出文件。大目录每页最多显示 500 项。点「大小」可优先查看最大的文件，点「修改时间」可优先查看最新结果，再点一次反向排列。排序覆盖当前筛选范围的全部页。在「全部结果」或某个对比组点「补建缺失索引」，可以一次处理多个时间目录。[结果浏览手册](docs/repowiki/user-guide.md#结果浏览)

首次发现的模型各自使用自己的云图上下限。要对比几个工况，勾选相应模型，输入同一个组名，点「应用分组」。要让某组先出结果，在「选择与对比组 → 对比组执行顺序」里将它上移。运行前可以查看完整顺序。[分组与色标](docs/repowiki/postprocessor.md#边提取边安排后续组)

在「ODB 后处理」选中多个已读取结构的模型，点「对照提取参数…」可并排查看各自的分析步、集合、配筋和帧设置。可以逐个修改，或勾选少数字段复制到其余模型，保存前会标出哪些模型需要修正。「新建对比组…」支持先建空组，稍后再添加模型。[后处理使用说明](docs/repowiki/postprocessor.md)

以下是功能范围，不代表全部迁移验收已经完成。当前后处理可运行核心与剩余缺口见 [交接状态](docs/08-handoff/CURRENT_STATUS.md)；后续开发先从 [功能定位索引](docs/03-features/FUNCTION_INDEX.md) 找到代码与测试。

- 新建本机或远程作业，校验路径和资源参数并预览实际 Abaqus 命令。
- 本机启动前先检查工作目录、LCK 和输入，再逐文件准备；复制失败保留该文件旧目标，已接受的取消不再启动新进程。[准备与归档边界](docs/03-features/LOCAL_WORKSPACE.md)。
- 本机归档先复制并校验再发布，可选清理原计算目录；中断后可从作业概览「恢复归档」，核对已有副本继续处理，不重新求解。界面区分计算与归档结果，部分归档不用于 Restart。[归档及恢复限制](docs/03-features/LOCAL_ARCHIVE.md)、[候选版本变化](docs/05-development/CHANGELOG.md)。
- WinUI 新建作业和队列编辑可配置 GPU、Explicit 计算精度及 ODB 场输出精度；默认沿用环境，预览/本机/远端共用校验和参数，持久恢复保留选择。已在 WinUI 验证草稿恢复、命令预览和队列编辑。尚未验证实际 GPU 求解和加速，应用不独占分配 GPU。见 [选项说明](docs/03-features/EXECUTION_OPTIONS.md)。
- 扫描候选 INP，入队前可修改参数和重启动依赖，也可批量设置计算和归档目录。正式队列按优先级、CPU、绝对内存及依赖分配本机作业，后台重启后核对已有任务。[调度和恢复边界](docs/03-features/LOCAL_SCHEDULING.md)
- 外部作业扫描期间仍可读取队列状态，多目录共享进程查询；扫描结束不会覆盖期间修改的记录，忙碌和跳过结果明确提示。
- 队列调度减少重复的历史内存文件查询；数据检查失败同样支持结束提醒和重启补查。实际进程验证范围及工程负载限制见 [验收记录](docs/06-testing/VALIDATION.md)。
- 观测本机作业的进程内存，区分当前占用、峰值和估计；结合历史及安全余量分配资源，多作业共享扫描。[内存口径与限制](docs/03-features/MEMORY_MONITORING.md)。
- 查看作业日志与 STA/MSG/DAT，管理本机和远端计算资源及文件传输。
- 远端通信较慢时，资源页可先显示最近一次完整状态，并明确提示更新中及旧采样；已知忙时不重复排入资源刷新，命令仍保留服务器身份校验。见 [连接状态说明](docs/03-features/REMOTE_JOBS.md)。
- 本机/远端作业结束后集中显示提醒，按执行身份去重；独立归档结果落盘后可在崩溃重启时补发，清除队列也保留已读历史；[提醒与保存边界](docs/03-features/JOB_NOTIFICATIONS.md)。
- 远端作业按完成输出、进程/锁及稳定文件确认结束；断线与后台重启可连接原服务器继续跟踪，恢复不重复提交。支持离线取消意图保存，未知状态明确显示。[远端确认与恢复边界](docs/03-features/REMOTE_JOBS.md)。
- 编辑并校验 Restart/oldjob 依赖链。
- 异步合并 ODB，支持逐步逐帧内容校验、校验回执、无结果帧提示、持久任务记录、重启去重与中断提示，以及取消、冲突策略和失败清理；[规则与边界](docs/03-features/ODB_MERGE.md)。
- 按独立结果图批量生成完整 ODB，后台保存计划与阶段，重启后检查并继续；[批量恢复边界](docs/03-features/ODB_RESULT_BATCH.md)。
- 定期保留页面输入、结果图、后处理工作区及未确认弹窗草稿；恢复时先核对原配置和来源，不自动确认参数。[草稿恢复与限制](docs/03-features/POSTPROCESSING.md)。
- 扫描与升级 ODB，按对比组提取、渲染和生成动画。运行时可追加组、修改等待组或取消当前组并继续，已发布的结果可单独浏览。[分组队列使用说明](docs/repowiki/postprocessor.md)
- 预览文本、表格、图片和动画。Excel 工作簿可切换可见工作表，并翻看宽表右侧的列。已有索引时可按用途筛选；时间目录或模型目录缺少有效索引时，点「直接浏览当前目录」可逐层查看、预览和导出已有文件。
- 关闭前保存页面草稿，支持后台继续、停止后关闭或取消；联合检查受管任务及线程收尾，未知状态保留后台；[退出与恢复边界](docs/03-features/UI_INTERACTION.md)。

## 开发与打包

源码启动后，WinUI 会自动从项目 `.venv` 启动控制面，连接本机随机端口。自定义解释器可设置 `ABAQUS_TOOLS_PYTHON`，非标准源码布局可设置 `ABAQUS_TOOLS_ROOT`。[控制面协议](docs/api-contract.md)

需要在其他机器使用时，可在 **Git 克隆目录** 完成上述依赖准备，然后运行 `.\.venv\Scripts\python.exe packaging/build_release.py`。命令最后输出的 `BUNDLE=` 是本次完整程序目录，包含界面、随包控制面和离线手册。复制整个目录即可分发。[构建与诊断](docs/05-development/RELEASE.md)

## 兼容入口

迁移验收期间仍保留以下 PySide6 入口，用于行为对照与回滚：

```powershell
uv run python .\main.py
uv run abaqus-submitter
uv run abaqus-odb-post
uv run abaqus-odb-results
```

## 项目结构

```text
winui/AbaqusTools.WinUI/   原生 WinUI 3 客户端
modules/control_plane/     Qt-free 本机 HTTP 控制面
modules/submitter/         作业、队列、调度、SSH 与 ODB 合并核心
modules/postprocessor/     ODB 批处理、渲染、缓存与结果浏览核心
modules/common/            路径与 JSON 等共享基础设施
tests/                     领域、API 与 WinUI 契约测试
docs/                      架构、协议、ADR 与 RepoWiki
```

## 开发验证

从本项目 G 盘目录执行。下例将临时文件放入新的 GPTWork 目录，ODB 验证文件必须留在 G 盘。此命令运行离屏自动回归；可见窗口启动、鼠标交互和工程出图各有独立验收步骤。[维护工作流](docs/05-development/WORKFLOW.md) · [原生页面验收](docs/06-testing/NATIVE_ACCEPTANCE.md)

```powershell
$verificationTemp = Join-Path (Get-Location) ('GPTWork/temp-' + [guid]::NewGuid().ToString('N'))
if ((Get-Location).Drive.Name -ne 'G') { throw '请在 G 盘项目目录验收' }
New-Item -ItemType Directory -Path .\GPTWork -Force | Out-Null
if ((Get-Item -LiteralPath .\GPTWork).LinkType) { throw '检查 GPTWork 路径' }
New-Item -ItemType Directory -Path $verificationTemp | Out-Null
if ((Resolve-Path $verificationTemp).Path -ne $verificationTemp) { throw '临时目录解析异常' }
$env:TEMP = $verificationTemp
$env:TMP = $verificationTemp
$env:TMPDIR = $verificationTemp
$env:QT_QPA_PLATFORM = 'offscreen'
$env:ABAQUS_SUBMITTER_DATA_DIR = Join-Path $verificationTemp 'submitter'
$env:ABAQUS_POSTPROCESSOR_DATA_DIR = Join-Path $verificationTemp 'postprocessor'
.\.venv\Scripts\python.exe -m ruff check modules\control_plane tests\control_plane tests\winui
.\.venv\Scripts\python.exe -m pytest tests -q --ignore=tests/submitter/test_native_window_startup.py --basetemp (Join-Path $verificationTemp 'pytest')
dotnet build .\winui\AbaqusTools.WinUI\AbaqusTools.WinUI.csproj -p:Platform=x64 --no-restore
```

虚拟环境、IDE 配置、测试临时目录、`bin/obj`、ODB 和求解器输出均不提交。应用配置、队列、SSH 非敏感配置和运行数据库位于用户应用数据目录，不写入源码树。

## 文档

- [软件使用手册](docs/repowiki/user-guide.md)

- [文档与交接总入口](docs/INDEX.md)
- [智能体持续维护规则](AGENTS.md)：每完成一个功能同步完成对应文档更新。
- [功能 → 代码 → 测试索引](docs/03-features/FUNCTION_INDEX.md)
- [当前状态与准确续接点](docs/08-handoff/CURRENT_STATUS.md)
- [RepoWiki](docs/repowiki/README.md)
- [整体架构](docs/architecture.md)
- [控制面 API 契约](docs/api-contract.md)
- [WinUI 迁移与验收合同](docs/winui-migration.md)
