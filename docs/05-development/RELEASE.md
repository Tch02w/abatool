# Windows 发布构建（F026）

[开发者构建](#开发者构建) · [启动与配置](#启动与配置) · [随包自检](#随包自检) · [候选验证](#候选验证) · [安装与升级](INSTALLATION.md#使用)

## Abaqus 脚本版本

控制面使用项目的 Python 3.14。随包后处理脚本需符合 Abaqus 2025 自带的 Python 3.10 语法。Ruff 按文件目录设置目标版本。构建开始前用 3.10 语法规则解析脚本，另在含 Abaqus 的机器执行实际导入与提取检查。新增 `rebar_fields.py` 为必备负载。

## 开发机候选包 35a919c

2026-12-30，干净提交 `35a919ce640c073b83b662dafabbc76a6c13fd22` 的目录包位于 `GPTWork/release-win-x64-82a04e3c61d8/AbaqusTools`。清单 SHA-256 为 `1715def240377367e72e09e76c8e7a2d8afa144f89e836af9cbe28dd541338cc`。1,708 个文件的摘要全部匹配，另核对 26 个 Abaqus 脚本和 7 篇 Wiki 与源码一致，包内 ODB 为 0。见 `GPTWork/restart-snapshot-1230/verified-bundle.json`、[重启动图谱实测](../06-testing/VALIDATION.md#35a919c-重启动图谱及队列恢复)和[安装升级](INSTALLATION.md#开发机候选包-35a919c)。

## 开发机候选包 888fe59

2026-12-30，从干净提交 `888fe596263ab1f727ccd3d0dc4bb302873269ca` 构建独立包 `GPTWork/release-win-x64-4514e45c4c01/AbaqusTools`，发布清单 SHA-256 为 `a22f7768a51c132ef208e0ed42ca56c35686defed675dc4c1f49e7cca0f211e0`。1,708 个文件的摘要逐一核对通过，26 个 Abaqus 脚本和 7 篇 Wiki 与源码一致，未打包 ODB。见 `GPTWork/pending-editor-1230/verified-bundle.json` 及[开发机升级验证](INSTALLATION.md#开发机候选包-888fe59)。

## 开发机候选包 254e2b2

2026-12-30，干净提交 `254e2b2ec3ddc539b72e85624ca615351af73348` 的独立包位于 `GPTWork/release-win-x64-328698d37315/AbaqusTools`，发布清单 SHA-256 为 `870599b98f6f6efd5c5c3e275fc2f0acb9312c1ab973a01c3267c2913b7ad860`。逐一比对 1,708 个文件，另核对 26 个 Abaqus 脚本和 7 篇 Wiki 与源码一致，未打包 ODB。见 `GPTWork/resource-count-1230/verified-bundle.json`、[队列异常复验](../06-testing/VALIDATION.md#254e2b2-队列文件恢复)和[安装验证](INSTALLATION.md#开发机候选包-254e2b2)。

## 开发机候选包 1fcd866

2026-12-30，从干净提交 `1fcd86662f1d10d90f355bd98e8c1bb0beb307f2` 构建，目录为 `GPTWork/release-win-x64-2e40d2170742/AbaqusTools`。发布清单 SHA-256 为 `0d14b2e5cb0d52ce53fd5d76d46cc7723ce28ccab3e2355be3327dc7b086ec01`。逐一核对 1,708 个文件，7 篇 Wiki 与 26 份 Abaqus 脚本和源码一致，包内无 ODB。记录见 `GPTWork/queue-live-1230/verified-bundle.json`、[跨页刷新](../06-testing/VALIDATION.md#1fcd866-跨页刷新)与[升级核对](INSTALLATION.md#开发机候选包-1fcd866)。

## 开发机候选包 2f7dcbb

2026-12-30，基于干净提交 `2f7dcbbf51c0b34c5b1bba05325d34900591e4c6` 构建。开发机目录为 `GPTWork/release-win-x64-188ff1f76055/AbaqusTools`。发布清单 SHA-256 为 `bfd8fc0aac4d18e110ddec5ca077efc3217e0d96ef5cb924be2d1e588aa915c7`。逐项核对 1,708 个文件，26 份 Abaqus 脚本及 7 篇 Wiki 与提交一致，未包含 ODB。记录见 `GPTWork/root-switch-1230/verified-bundle.json`、[分组发布位置](../06-testing/VALIDATION.md#2f7dcbb-分组发布位置) 和[本机升级](INSTALLATION.md#开发机候选包-2f7dcbb)。

## 开发机候选包 9db0cff

2026-12-30，干净提交 `9db0cffc8e112c20f330aef1b50109c530d2b221` 的目录包为 `GPTWork/release-win-x64-d6bd28b3e78a/AbaqusTools`。发布清单 SHA-256 为 `eaa1673845321fd8ef4a2808b14c08f2d1a371f863f4e5d12f7be1549331a588`。已逐项核对完整目录和 1,708 个文件摘要，无 ODB。26 个后处理脚本及 7 篇 Wiki 与提交一致。记录见 `GPTWork/gif-verify-1230/bundle-verified.json`、[方向数据与绘图测试](../06-testing/VALIDATION.md#9db0cff-加载点方向和动画校验)及[隔离安装](INSTALLATION.md#开发机候选包-9db0cff)。

## 开发机候选包 4826f5d

2026-12-30，干净提交 `4826f5d2497702896f75017970180646296b8195` 的目录包为 `GPTWork/release-win-x64-935ed162c708/AbaqusTools`。发布清单 SHA-256 为 `64cd0504ede1f0d3bd606b97d77252f2dac8e74de8f168a635abf4be35b141da`。已逐项核对完整目录和 1,708 个文件摘要，无 ODB。26 个后处理脚本及 7 篇 Wiki 与提交一致。记录见 `GPTWork/hires-render-1230/bundle-verified.json`、[独立包绘图测试](../06-testing/VALIDATION.md#4826f5d-并行绘图对照)及[隔离安装](INSTALLATION.md#开发机候选包-4826f5d)。

## 开发机候选包 95ee74d

2026-12-30，从干净提交 `95ee74de811aaebe98253b4fccef473b5ad8223e` 构建 `GPTWork/release-win-x64-23db86e78a96/AbaqusTools`。清单 SHA-256 为 `46ac7a6e33863a9fc76286179ab9f02943dd651f5d5d701328bc36461db70a74`。已核对目录文件集和 1,708 个文件的摘要，无 ODB。26 个后处理工作脚本和 7 篇 Wiki 与源码逐份一致，见 `GPTWork/first-render-1230/bundle-verified.json`。另见[首次提取与两份重启动验收](../06-testing/VALIDATION.md#95ee74d-首次提取对照)及[隔离安装](INSTALLATION.md#开发机候选包-95ee74d)。

## 开发机候选包 87a45e8

2026-12-30，已按干净提交 `87a45e8fe84fe8f89f30881be91d86c437bf6788` 构建 `GPTWork/release-win-x64-4b5017038e09/AbaqusTools`。清单 SHA-256 为 `72f062e17518f1af79200dc3d2b45fb1d373e8d83317fb9e5514ff93ec0b49bb`。按清单核对 1,708 个文件和文件集，包中不含 ODB。26 个 Abaqus 工作脚本、7 篇 Wiki 已逐份对照来源摘要，记录在 `GPTWork/dual-speed-1230/bundle-verified.json`。另见[双动画计时](../06-testing/VALIDATION.md#87a45e8-双动画复测)和[隔离升级](INSTALLATION.md#开发机候选包-87a45e8)。

## 开发机候选包 ab337e1

2026-12-30，由干净提交 `ab337e1353961a019629ef993d6a5ce46d15bed5` 构建 `GPTWork/release-win-x64-17dcc56a454c/AbaqusTools`，清单 SHA-256 为 `29d0f7fff0e1f70372b67c7c016b71aa9907b6ff811fabc6d9e7181a08db0331`。独立校验 1,708 个文件，包中未发现 ODB。26 个 Abaqus 脚本、7 篇 Wiki 与项目源文件一致。记录见 `GPTWork/plot-speed-1230/bundle-verified.json`、[改帧与双动画测试](../06-testing/VALIDATION.md#ab337e1-改帧与双动画)及[隔离升级](INSTALLATION.md#开发机候选包-ab337e1)。

## 开发机候选包 11e79d6

2026-12-30，干净版本 `11e79d653dbbcb91e25c0e7b513ef93810dadb6b` 构建于 `GPTWork/release-win-x64-9a40aec8ae6e/AbaqusTools`。清单 SHA-256 为 `f2d1ad45dc1cca9d5c4be6767dc16352c171812946f5fd8b9d9971b859fef810`。逐项核对 1,708 个文件，另对照源码检查 26 个工作脚本和 7 篇 Wiki。记录见 `GPTWork/prescan-cost-1230/bundle-verified.json`。[两代缓存与三批改选](../06-testing/VALIDATION.md#11e79d6-配对缓存与旧版兼容性)和[开发机升级](INSTALLATION.md#开发机候选包-11e79d6)均有独立回执。

## 开发机候选包 a929b3b

2026-12-30，代码提交 `a929b3b366fc93dce7e1e50e2e86e88e457860d9`。独立目录版位于 `GPTWork/release-win-x64-5f35ac249003/AbaqusTools`，清单 SHA-256 为 `ea711c47c2cf4f8ca006baa37899149cf005248a1b348f034d691faaf5b99fee`。逐文件核对 1,708 个文件和 26 个 Abaqus 脚本、7 篇 Wiki 正文。回执见 `GPTWork/render-pass-1230/bundle-verified.json`。

## 开发机候选包 9126d8f

2026-12-30，干净提交 `9126d8faa3eeb9521aee3f2d85ffd715b8951de5` 对应 `GPTWork/release-win-x64-021b5b81bf65/AbaqusTools`。清单 SHA-256 为 `89d4c15f18aa7846aa22b27f4a061fa4df71ed03e74914a90229acad2d4e0bb5`。按清单逐一核对 1,708 个文件，并对照源码复核 26 个 Abaqus 脚本和 7 份 Wiki 正文，证据见 `GPTWork/result-read-1230/bundle-verified.json`。

已完成[长表翻页、工程历程表、CSV 及 GIF 原生复验](../06-testing/VALIDATION.md#9126d8f-原生结果浏览)和[隔离升级、八页启动与卸载](INSTALLATION.md#开发机候选包-9126d8f)。[连续翻页耗时对照](../06-testing/VALIDATION.md#长-excel-表相邻翻页)是后台读取计时，未包含界面绘制。

## 开发机候选包 505950b

2026-12-30，提交 `505950bfbdd13631d3d9194f771c9e1c24fbb1cc` 对应 `GPTWork/release-win-x64-5653f1e39548/AbaqusTools`。清单 SHA-256 为 `d7725da379c04962e02e79b62dd2fea2f4327fface397fbb282d9e05b644a3f8`。核对 1,708 个文件、26 个 Abaqus 脚本及两份随包 Wiki，见 `GPTWork/merge-check-1230/bundle-check-verification.json`。

已完成[工程合并与重开](../06-testing/VALIDATION.md#505950b-合并进度与日志)、[按变量输出和资源表核对](../06-testing/VALIDATION.md#505950b-按变量输出与资源表)及[开发机隔离升级和八页启动](INSTALLATION.md#开发机候选包-505950b)。合并改动的适用条件和计时范围见[校验顺序对照](../06-testing/VALIDATION.md#合并校验顺序对照)。[独立电脑的自检步骤](../repowiki/user-guide.md#在新电脑上检查工作台)仍待执行。

## 开发机候选包 a9dcd91

2026-12-30，干净提交 `a9dcd91673d956df3f3089a9aa106584d4fa19e7` 对应 `GPTWork/release-win-x64-45406f140af0/AbaqusTools`。清单 SHA-256 为 `f7193656b01f156330d053f656cd452ef1db209e25d4479a65b395f68f75b4d2`。按清单逐个核对 1,708 个文件，另核对 26 个 Abaqus 脚本及两份随包 Wiki 与源码一致，见 `GPTWork/graph-native-1230/bundle-graph-verification.json`。

已完成[原生分支合并与重开](../06-testing/VALIDATION.md#a9dcd91-原生分支图与双末端合并)、[不同变量分开输出](../06-testing/VALIDATION.md#a9dcd91-分别选择静图与动画)、[资源表核对](../06-testing/VALIDATION.md#a9dcd91-资源表的列对齐和刷新)和开发机[升级、八页启动与卸载](INSTALLATION.md#开发机候选包-a9dcd91)。跨机器验证按[新电脑自检](../repowiki/user-guide.md#在新电脑上检查工作台)执行。

## 开发机候选包 21dc4e9

2026-12-30，使用干净提交 `21dc4e94d8d211df7386df2f06aae86e60430e2e` 构建 `GPTWork/release-win-x64-4d8f46586c37/AbaqusTools`。清单 SHA-256 为 `4ffda2e2ba965b5c75b9e16b4f4642d09b105040bbf31c401f4e9c6b977dab06`。按清单逐个校验 1,708 个文件，另核对 26 个 Abaqus 脚本、用户指南和后处理手册与源码一致。回执见 `GPTWork/merge-path-1230/bundle-merge-verification.json`。

已核对[原生合并和复制中断](../06-testing/VALIDATION.md#21dc4e9-合并与复制中断)以及[隔离升级和卸载](INSTALLATION.md#开发机候选包-21dc4e9)。本机有开发环境，独立电脑仍需按[使用手册](../repowiki/user-guide.md#在新电脑上检查工作台)验证。

## 开发机候选包 27f493a

2026-12-30，干净提交 `27f493a2714f23cca131c51904495382d1d2eb4d` 构建 `GPTWork/release-win-x64-13541f26b0f1/AbaqusTools`。清单 SHA-256 为 `d3079ed69214fd315d6543e1f73a8942c875fe73955d17746e07f50a7edfdf69`。已按清单校验 1,708 个文件，另将 26 个 Abaqus 脚本和用户指南、后处理手册逐一与源码比较。回执为 `GPTWork/log-live-1230/bundle-pair-verification.json`。

已完成[两种窗口和历史日志复验](../06-testing/VALIDATION.md#27f493a-原生复验)及[隔离升级与卸载](INSTALLATION.md#开发机候选包-27f493a)。本机安装了开发工具，独立 Windows 验收仍需进行，见[新电脑检查步骤](../repowiki/user-guide.md#在新电脑上检查工作台)。

## 开发机候选包 7ff55c6

2026-12-30，干净提交 `7ff55c6e2905018a3de166b81c98a919fa9c461d` 构建 `GPTWork/release-win-x64-2197feca1ac7/AbaqusTools`。清单 SHA-256 为 `74f4e67b2698f111338db78745805a9e55453a16d966f0df37cd8c08db30ccaa`。已校验 1,708 个文件、26 个 Abaqus 脚本和两份操作手册，见 `GPTWork/log-live-1230/bundle-gpu-verification.json`。此版通过[安装升级](INSTALLATION.md#开发机候选包-7ff55c6)和 GPU 重开检查，在[最小窗口](../06-testing/VALIDATION.md#最小窗口下的队列编辑)发现折叠标题未完全显示。

## 开发机候选包 dfa6d22

2026-12-30，干净提交 `dfa6d22dfdaba2ce57d0de73e8b3ca4375510666` 构建 `GPTWork/release-win-x64-3e7556354931/AbaqusTools`。清单 SHA-256 为 `e1add52b20ecfd618364ade47b496e59069b13c680f9f3452367cee70106ed19`。逐一校验 1,708 个文件、26 个 Abaqus 脚本和两份操作手册，见 `GPTWork/log-live-1230/bundle-verification.json`。已核对[隔离安装](INSTALLATION.md#开发机候选包-dfa6d22)和[作业概览](../06-testing/VALIDATION.md#dfa6d22-作业概览与执行选项)。此版本复现了 GPU 草稿恢复错误，仅保留为测试对照。

## 开发机候选包 567d466

2026-12-30，从干净提交 `567d466d892e130acd1264aa847a82445e6c24be` 构建 `GPTWork/release-win-x64-4f7ccff33345/AbaqusTools`。清单 SHA-256 为 `dc62d545727b0d3e5329b789093622a273df1e1a54730c24205214236a6c76a4`。核对 1,708 个文件，另将 26 个 Abaqus 脚本、用户手册和后处理 Wiki 与源文件逐一比较。回执见 `GPTWork/table-jump-1230/bundle-min-verification.json`。

按[新电脑检查](../repowiki/user-guide.md#在新电脑上检查工作台)在开发机独立桌面运行随包脚本。后台七项自检、原生八页打开与关闭通过，确认实际加载随包 .NET、WinUI、Python 和 27 个 Python 扩展。回执为 `GPTWork/table-jump-1230/checkpack/workbench-check-5b7d25997f414a8a8a1d135f48946a82/report.json`。本机具备开发环境，报告保留 `cleanMachine=not-assessed`。参见[两种窗口的预览](../06-testing/VALIDATION.md#567d466-结果预览复测)和[隔离升级](INSTALLATION.md#开发机候选包-567d466)。

## 开发机候选包 8e073e8

2026-12-30，从干净提交 `8e073e86ccc18a5360d5489a17fdecef289a19fd` 构建 `GPTWork/release-win-x64-0b005252afe1/AbaqusTools`。清单 SHA-256 为 `fa43fe606f0bf127d27d551e43bbee67135018756b424ee822c89c15ce5704ae`。核对了 1,708 个文件，并将 26 个 Abaqus 脚本和后处理 Wiki 与源文件逐一比较。回执见 `GPTWork/group-members-1230/bundle-next-verification.json`。初轮 da5a41c 构建见同目录 `bundle-final-verification.json`。参见[运行前提示与双模型实测](../06-testing/VALIDATION.md#8e073e8-自选变量与多成员等待组)和[独立安装标识](INSTALLATION.md#开发机候选包-8e073e8)。

## 开发机候选包 63a1d91

2026-12-30，从干净提交 `63a1d91b28b65fc5b600a4ec83eea56e69fae0f1` 构建 `GPTWork/release-win-x64-0c0d9e8863ee/AbaqusTools`。清单 SHA-256 为 `17f8d9cfc87f4d904339cf038fbc7035364f6214bfb9b2ab7c1c3e1e2277fe15`。已逐一核验 1,708 个文件、其中 26 个 Abaqus 脚本及随包后处理 Wiki。回执见 `GPTWork/pending-group-1230/bundle-stable-verification.json`。参见[分组队列复验](../06-testing/VALIDATION.md#63a1d91-展开队列时的更新与冲突)及[独立安装标识](INSTALLATION.md#开发机候选包-63a1d91)。

## 开发机候选包 2467d8a

2026-12-30，从干净提交 `2467d8a4965492d472e997a9a23e413587e6d206` 构建 `GPTWork/release-win-x64-ea641757715c/AbaqusTools`。清单 SHA-256 为 `5134c08d1c55510d5e72aa183879919bee93aae0ab0af266a32c3e209bf6665c`。逐项核对 1,708 个文件，其中 26 个 Abaqus 脚本及后处理 Wiki 与源码一致。回执为 `GPTWork/pending-group-1230/bundle-final-verification.json`。见[五组自选输出与重开](../06-testing/VALIDATION.md#2467d8a-等待组与自选输出)及[开发机隔离升级](INSTALLATION.md#开发机候选包-2467d8a)。

## 开发机候选包 00558e7

2026-12-30，从干净提交 `00558e78f30d76e1fe73c07401b1721005a852a7` 构建 `GPTWork/release-win-x64-84fc1b4d712b/AbaqusTools`。清单 SHA-256 为 `468f0f12c6fa9ae5e5b032cfd4570323cbc10e1abb400616f1cb1694bca6c702`。核对全部 1,708 个文件和其中 26 个 Abaqus 脚本，随包 Wiki 内容与源码相同。见 `GPTWork/legend-eval-1230/bundle-final-verification.json`、[队列计时](../06-testing/VALIDATION.md#取消后的窗口恢复计时)、[原生图例与自选输出](../06-testing/VALIDATION.md#00558e7-分组图例与自选输出)和[安装记录](INSTALLATION.md#开发机候选包-00558e7)。

## 开发机候选包 d2e7752

2026-12-30，从干净提交 `d2e77523032d01202e59104dc76aea86a86fc012` 构建 `GPTWork/release-win-x64-fb22d626f3e0/AbaqusTools`。清单 SHA-256 为 `cc4f8853a225e76f534b24dc2cf6949f11df408a59435cada2dbec911b868029`。核对 1,708 个文件及其中 26 个 Abaqus 脚本。包内后处理 Wiki 与源码一致，已包含取消与重跑说明。见 `GPTWork/odb-stop-1230/bundle-frame-verification.json`、[原生取消和自选输出](../06-testing/VALIDATION.md#d2e7752-原生取消与重跑)和[隔离安装记录](INSTALLATION.md#开发机候选包-d2e7752)。

## 开发机候选包 62de745

2026-12-30，从干净提交 `62de7457d2b6306fd7d219a18ecb1eb624b5f269` 构建 `GPTWork/release-win-x64-f96149ca4762/AbaqusTools`。清单 SHA-256 为 `bbef9347d720452460f91a6b2abb61ea6c70b6eacac9d594210864222626185b`。逐项核对 1,708 个文件，其中 26 个 Abaqus 脚本与源码一致，包含 `cae_load_series.py`，后处理 Wiki 与仓库一致。见 `GPTWork/odb-pass-1230/bundle-frame-verification.json`、[原生选帧和导出](../06-testing/VALIDATION.md#62de745-原生选帧与批读)和[安装记录](INSTALLATION.md#开发机候选包-62de745)。

## 开发机候选包 9f69641

2026-12-30，从干净提交 `9f69641938fda9671f21ec2d3753311ab1ad25fa` 构建 `GPTWork/release-win-x64-cfc55821bfae/AbaqusTools`，清单 SHA-256 为 `f924dff47d05605e1653a4d722b2ab919af576d612102d7d1e9f8db456462fa1`。1,707 个文件逐项校验通过，其中 25 个 Abaqus 脚本与源码相同，随包后处理 Wiki 含本次合选工程表与读取量说明。见 `GPTWork/odb-scale-1230/bundle-final-verification.json`、[原生导出记录](../06-testing/VALIDATION.md#9f69641-原生混合工程表与进程采样)和[安装记录](INSTALLATION.md#开发机候选包-9f69641)。

## 开发机候选包 1d5655e

2026-12-30，从干净提交 `1d5655e84b5874215a5f8979d1dde21b2c5fe023` 构建 `GPTWork/release-win-x64-63ba83a60f45/AbaqusTools`，清单 SHA-256 为 `108cdb6d530134a20aa17ea715423e6a87bf08dd4eec655e10aca38ff474ae3b`。1,707 个文件的摘要与清单一致。25 个 Abaqus 脚本均匹配源码，包含连续处理使用的 `cae_session_worker.py`。随包后处理 Wiki 与仓库一致。回执为 `GPTWork/cae-reuse-1230/bundle-final-verification.json`。见[原生两批输出](../06-testing/VALIDATION.md#1d5655e-原生进程复用与出图)和[安装记录](INSTALLATION.md#开发机候选包-1d5655e)。

## 开发机候选包 90de91e

2026-12-30，从干净提交 `90de91e69e68602a800ff102940f5e99cf887a22` 生成 `GPTWork/release-win-x64-undefined/AbaqusTools`，清单 SHA-256 为 `undefined`。已逐一核对 1,706 个文件，24 个 Abaqus 脚本与源码一致，随包后处理 Wiki 包含预扫描日志说明。校验记录在 `GPTWork/frame-access-1230/bundle-final-verification.json`。参见[原生窗口](../06-testing/VALIDATION.md#90de91e-多步时间轴原生验收)和[安装升级](INSTALLATION.md#开发机候选包-90de91e)。

## 开发机候选包 a50e9ce

2026-12-30，源码 `a50e9ce438c230534e6556cba31749f32ce01a87`，构建时工作树干净。目录 `GPTWork/release-win-x64-204959ba2052/AbaqusTools`，清单 SHA-256 为 `b72beee2ea2a204a63656f65855b736b7dd188cdaccbcd9d69d18cffc07a3c96`。已复查 1,706 个文件、24 个 Abaqus 脚本和随附后处理 Wiki。回执为 `GPTWork/mixed-scan-1230/bundle-final-verification.json`。见[原生窗口实测](../06-testing/VALIDATION.md#a50e9ce-自选工程表原生复验)和[安装检查](INSTALLATION.md#开发机候选包-a50e9ce)。

## 开发机候选包 86f78a0

2026-12-30，干净提交 `86f78a0c745ccccdc847cf6addd7342d8fc285ac` 生成 `GPTWork/release-win-x64-994c2dd70357/AbaqusTools`。清单 SHA-256 为 `57deecbcb73236d82e2a0924cd5376ebef614e22975ac164861f806dbd7df08d`。已核对 1,706 个文件、24 份 Abaqus 脚本和随包后处理 Wiki。回执为 `GPTWork/cut-viewport-1230/bundle-final-verification.json`。已验证[原生输出](../06-testing/VALIDATION.md#86f78a0-原生出图与截面复验)及[独立标识升级](INSTALLATION.md#开发机候选包-86f78a0)。

## 开发机候选包 fecf3eb

2026-12-30，干净提交 `fecf3ebb01c26a7656ba232e44357c4ef650dd29` 生成 `GPTWork/release-win-x64-3825f1b46c9a/AbaqusTools`。清单 SHA-256 为 `cebc227632d7400c48e3bf8ad30dbcfd86c19a5573d1b114cefd417a4c8a886f`。核对 1,706 个负载文件及 24 份 Abaqus 脚本，后处理 Wiki 与相应提交一致。回执为 `GPTWork/rebar-cost-1230/bundle-final-verification.json`。已验证[原生混合输出和仅数据复用](../06-testing/VALIDATION.md#fecf3eb-原生纵筋导出)及[独立标识升级](INSTALLATION.md#开发机候选包-fecf3eb)。

## 开发机候选包 1d0a5ee

2026-12-30 从干净提交 `1d0a5ee76dddd3599a16628f5077070de2e55f8d` 构建 `GPTWork/release-win-x64-a689b54c5f8e/AbaqusTools`。清单 SHA-256 为 `8bdb78774dd644bec793cdd111c96ac163c6dd8fbb9387dad8231839e6c99a6d`。核对 1,705 个负载文件及 23 份随包 Abaqus 脚本，随包 Wiki 与仓库对应版本相同。记录在 `GPTWork/frame-cost-1230/bundle-final-verification.json`。已通过[混合输出复验](../06-testing/VALIDATION.md#纵筋静图与位移动画混合输出)和[独立安装标识验证](INSTALLATION.md#开发机候选包-1d0a5ee)。此前 8595660 的目录版用于复现直接调用的变量顺序问题，不作为本轮候选。

## 开发机候选包 1ff5b11

2026-12-30。用 `1ff5b110f01312fbeb752a093bd73fa08973519c` 的干净工作树构建 `GPTWork/release-win-x64-b961f5383710/AbaqusTools`。清单 SHA-256 为 `96870e0774773c2ffba8f2405822a6c2ee2634c5ab7f320ab4a4b9551cab9e23`。1,704 个负载文件逐项核对通过，22 份 Abaqus 脚本与当前源码相同，随包 Wiki 已包含同组数据预扫描日志说明。见 `GPTWork/scan-measure-1230/bundle-verification.json`、[原生窗口验收](../06-testing/VALIDATION.md#1ff5b11-五批原生输出切换)及[安装检查](INSTALLATION.md#开发机候选包-1ff5b11)。

## 开发机候选包 bc8c4e8

2026-12-30。从干净的 `bc8c4e8eae76383acc5f8eae66c5e1f520781341` 构建 `GPTWork/release-win-x64-ad8c605c1c0b/AbaqusTools`。清单 SHA-256 为 `222aa6474f43d3a11f157ebf3d93b7ccfa7fc883bd20d501a8cc1b7c13fd7ed9`。已核对 1,704 个文件的路径与摘要、22 份 Abaqus 脚本和随包 Wiki 的全程曲线说明。见 `GPTWork/curve-path-1230/bundle-verification.json`、[原生四批切换](../06-testing/VALIDATION.md#bc8c4e8-全程曲线原生切换)及[安装检查](INSTALLATION.md#开发机候选包-bc8c4e8)。

## 开发机候选包 2e84c8b

2026-12-30。使用项目解释器从干净的 `2e84c8baded5638be57e2896a3bef3d90617a308` 构建 `GPTWork/release-win-x64-bca3af6b86bb/AbaqusTools`。清单 SHA-256 为 `f7bdf2755742fcaf8bf12802cf4aa392a870b50299b96b05445118a30f7f5d74`。1,704 个文件逐一校验通过，22 份 Abaqus 脚本与源码一致。随包 Wiki 已包含数值恢复及新计时说明。见 `GPTWork/input-reuse-1230/bundle-verification.json`、[原生界面核对](../06-testing/VALIDATION.md#2e84c8b-数值恢复与原生输出选择)与[安装检查](INSTALLATION.md#开发机候选包-2e84c8b)。

## 开发机候选包 02f8bd3

2026-12-30。使用项目虚拟环境从无未提交修改的 `02f8bd3db28ab81a1fe9955024801fc615ff4ab9` 运行 `packaging/build_release.py --no-restore`。输出位于 `GPTWork/release-win-x64-604c1bd04081/AbaqusTools`，清单 SHA-256 为 `7430ce3a04f0d120a136d5f5658a07ec169b2a5c2a9389801bf9bcec6d566a3b`。全部 1,704 个文件通过逐项核验，22 个 Abaqus 脚本与项目源码一致，随包 Wiki 含多副本缓存说明。记录见 `GPTWork/scan-isolation-1230/bundle-verification.json`。[原生窗口复验](../06-testing/VALIDATION.md#02f8bd3-从出图切换到仅保留数据) · [安装与升级](INSTALLATION.md#开发机候选包-02f8bd3)。

## 开发机候选包 6ac9954

2026-12-30。由干净提交 `6ac995435865b57d007149569e4e640a7eeeee8f` 使用项目解释器执行 `packaging/build_release.py --no-restore` 构建。目录为 `GPTWork/release-win-x64-a4757a542631/AbaqusTools`。清单 SHA-256 为 `1a23d99fdd80d7568c126f2eaf6cac17e136ed04a30baab418e3c6ea8cd4cca9`。1,704 个文件摘要全部匹配，22 个 Abaqus 脚本与源码相同，随包 Wiki 包含结果目录说明。回执在 `GPTWork/log-display-1230/bundle-verification.json`。本包是日志修正后的免安装验证版，安装生命周期记录仍对应 [de1e218](INSTALLATION.md#开发机候选包-de1e218)。[原生窗口日志复验](../06-testing/VALIDATION.md#6ac9954-后处理日志与结果路径)通过。

## 开发机候选包 de1e218

2026-12-30。从无未提交改动的 `de1e2181f28c797adaf75a91404c27febebbffaf` 用项目解释器运行 `packaging/build_release.py --no-restore`，生成 `GPTWork/release-win-x64-83bd267c2480/AbaqusTools`。清单 SHA-256 为 `15a15c83803634e1bbf3b4923a9f14117c7fb003dfbdad4485c30ddcb6b6a8c3`。逐项验证 1,704 个文件和摘要，另核对 22 个 Abaqus 脚本与仓库一致以及随包 Wiki 耗时说明。见 `GPTWork/parallel-finish-1230/bundle-verification.json`。[双模型窗口验收](../06-testing/VALIDATION.md#de1e218-原生双模型整理) · [测试标识升级](INSTALLATION.md#开发机候选包-de1e218)。

## 开发机候选包 dfe95fe

2026-12-30。在干净提交 `dfe95fecabadeba11b2e7567daa31c5d559df415` 使用项目虚拟环境执行 `packaging/build_release.py --no-restore`。生成 `GPTWork/release-win-x64-bc35cf9989e7/AbaqusTools`，清单 SHA-256 为 `e98de6dc4704eedfa1b03cedb9796d2eda8cada34ac1b42b134b23c9542a8d37`。逐项核对了 1,704 个文件和摘要，22 个 Abaqus 脚本与仓库一致，随包 Wiki 含共享编码的操作说明。记录在 `GPTWork/large-gif-1230/bundle-verification.json`。[原生窗口](../06-testing/VALIDATION.md#dfe95fe-高分辨率自选输出) · [安装验收](INSTALLATION.md#开发机候选包-dfe95fe)。

## 开发机候选包 245af44

2026-12-30。使用项目解释器在干净提交 `245af4429f9ca918805c0b056dc9bea09d98f5e3` 运行 `packaging/build_release.py --no-restore`，生成 `GPTWork/release-win-x64-8b604d4c1df2/AbaqusTools`。清单 SHA-256 为 `2f9f5573b49d0d20890f3f01b0823293862b73d799c5a9f1ea6636efbc99882b`。已核对 1,704 个文件及其摘要、随包 Wiki 并行说明、22 个 Abaqus 脚本。记录在 `GPTWork/balance-1230/bundle-verification.json`。[连续操作](../06-testing/VALIDATION.md#245af44-并行补画与完整重画) · [独立标识安装验收](INSTALLATION.md#开发机候选包-245af44)。

## 开发机候选包 fa21fa8

2026-12-30。项目解释器在干净提交 `fa21fa8a10fee0fd4020c6aa69749bc71ba1ddae` 执行 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-d7e83f9371d8/AbaqusTools`，清单 SHA-256 为 `acc938391fb1d9bf18a478bfe2a6d24ee80dc35dcd795b25abe2e5e92730e4af`。已逐一核验 1,704 个文件、随包 Wiki 的独立模型说明和 22 个 Abaqus 脚本，回执为 `GPTWork/render-more-1230/bundle-verification.json`。[连续追加与纯数据](../06-testing/VALIDATION.md#fa21fa8-连续追加与纯数据) · [安装验收](INSTALLATION.md#开发机候选包-fa21fa8)。

## 开发机候选包 97df377

2026-12-30。项目解释器在干净提交 `97df377469959cb8c7bae09d424b5818988d7931` 上执行 `packaging/build_release.py --no-restore`。输出 `GPTWork/release-win-x64-110c11f61593/AbaqusTools`，清单 SHA-256 为 `3f28d838fe5fff8c1f7704bfd84c64626157862716badacc1afdc25c0d9f1851`。已独立核对 1,704 个文件、随包 Wiki 和 22 个 Abaqus 脚本，见 `GPTWork/scan-timing-1230/bundle-verification.json`。[按变量提取](../06-testing/VALIDATION.md#97df377-按变量追加图像) · [安装验收](INSTALLATION.md#开发机候选包-97df377)。

## 开发机候选包 feab37e

2026-12-30。干净提交 `feab37e8d2a26cd9498b12cd0deccd4c4bfc899e` 由项目解释器运行 `packaging/build_release.py --no-restore`，目录为 `GPTWork/release-win-x64-784c731be421/AbaqusTools`。清单 SHA-256 为 `1069bb0e50bb6f0f230b7643638d77b5091ced6f59f793f8ba995f29be3ab52c`。另核对 1,704 个目录文件、随包 Wiki 及 22 个 Abaqus 脚本与仓库对应内容，见 `GPTWork/display-1230/bundle-verification.json`。[提取验证](../06-testing/VALIDATION.md#feab37e-仅保留数据) · [安装升级](INSTALLATION.md#开发机候选包-feab37e)。

## 开发机候选包 b96d9ce

2026-12-30。项目解释器从干净提交 `b96d9ce93ccd86f6f6e91c663c0f291bfd268a68` 运行 `packaging/build_release.py --no-restore`。目录包为 `GPTWork/release-win-x64-dd30a784a46d/AbaqusTools`，清单 SHA-256 为 `1596d0ebb4202a6ac18eff635d1e044f37dda54b3960de915333fb1eafd4cb8e`。独立核对 1,704 个文件及 4 个提取脚本，见 `GPTWork/csv-nav-1230/c3-files.json`。[长表预览对照](../06-testing/VALIDATION.md#b96d9ce-长表预览) · [安装升级](INSTALLATION.md#开发机候选包-b96d9ce)。

## 开发机候选包 cc4e485

2026-12-30。使用项目解释器从干净提交 `cc4e4853c19ff7ed47a95e6f3a60ccde5aaead43` 运行 `packaging/build_release.py --no-restore`。免安装版在 `GPTWork/release-win-x64-624b6a001f72/AbaqusTools`，清单 SHA-256 为 `6795f07a88f5d83619175ebbe5a76de5dd3eced07ae6df25d2593ffa95d813f1`，逐一核对 1,704 个文件及 4 个提取脚本，见 `GPTWork/runtime-origin-1230/rt-files.json`。目录版和安装版均完成[实际运行库核对](../06-testing/VALIDATION.md#cc4e485-随包运行库来源)。后续 4628950 修订了[外部验收器](INSTALLATION.md#开发机候选包-cc4e485)、测试及文档，复测使用同一批二进制。

## 开发机候选包 ac616eb

2026-12-30。使用项目解释器从干净提交 `ac616ebcee8a43aaddef57048fe4dacbf87e7214` 执行 `packaging/build_release.py --no-restore`，生成 `GPTWork/release-win-x64-26162c33fe7c/AbaqusTools`。清单 SHA-256 为 `ab18c69bdf3cafb5cc86663a63d2fd81b51a2247b8b1543b5a15b05a5a058996`。逐项核对 1,704 个文件的名称、大小和 SHA-256，另核对 4 个提取脚本与源码一致。回执为 `GPTWork/remote-evidence-1230/ev-files.json`。见[原生远端日志复核](../06-testing/VALIDATION.md#ac616eb-远端长日志结束复核)和[安装检查](INSTALLATION.md#开发机候选包-ac616eb)。

## 开发机候选包 503e2a6

2026-12-30。使用项目解释器从干净提交 `503e2a66f221dcf95ccc781901e97ce100856d87` 执行 `packaging/build_release.py --no-restore`，生成 `GPTWork/release-win-x64-8d77bb068504/AbaqusTools`。清单 SHA-256 为 `dca3815a3d76af3d235f7e84a245fe025350ddbba2160349b83f16962feef68e`。逐项核对 1,704 个文件的名称、大小和 SHA-256，另核对 4 个提取脚本与源码一致。回执为 `GPTWork/log-tail-1230/lg-files.json`。见[原生交互与自选输出](../06-testing/VALIDATION.md#503e2a6-作业概览与自选输出)和[安装检查](INSTALLATION.md#开发机候选包-503e2a6)。

## 开发机候选包 14da635

2026-12-30。从干净提交 `14da6353a8639266c766c5c285da996257d1a15b` 使用项目解释器执行 `packaging/build_release.py --no-restore`，生成 `GPTWork/release-win-x64-ea76ebeca8d5/AbaqusTools`。清单 SHA-256 为 `b375fa69d589a13ad1fd12b502e5e97a285e983472fbf75071968bb3263ff009`。1,704 个文件的名称、大小、摘要均与清单一致，四个 Abaqus 脚本与源码一致。回执位于 `GPTWork/resource-grid-1230/pg-files.json`。见[多节点原生窗口](../06-testing/VALIDATION.md#14da635-多节点定位与三屏刷新)和[安装与升级](INSTALLATION.md#开发机候选包-14da635)。

## 开发机候选包 97ab4a5

2026-12-29。项目解释器运行 `packaging/build_release.py --no-restore`，从干净的 `97ab4a5b41cab23e9d17f5e5e5570719ab5c6a29` 生成 `GPTWork/release-win-x64-ed255820674f/AbaqusTools`。清单 SHA-256 为 `02dd05488d26a960455293e8e7dd8735ad23f40c4633838323eea12126609408`。对照清单核验 1,704 个文件的名称、大小、摘要，另核对四个 Abaqus 入口与源码一致，见 `GPTWork/remote-resume-1229/files.json`。前台及随包控制面完成[八页与远端终止](../06-testing/VALIDATION.md#97ab4a5-远端终止与两次断线)和[测试标识升级](INSTALLATION.md#开发机候选包-97ab4a5)。

## 开发机候选包 df23a63

2026-12-29。使用项目解释器执行 `packaging/build_release.py --no-restore`，干净提交 `df23a631be2ec402d5c3b320c0629e19bfabc439` 生成 `GPTWork/release-win-x64-7c98ba416567/AbaqusTools`。清单 SHA-256 为 `7b29a88585336edfa985ce7528f645e2247be3d89f2befebd0b61cda8a5959ac`，随包的 selected_values、extract_job、scan_legend_limits 与 extract_job_worker 逐项对照源码和清单。开发机复验 `GPTWork/axes-pages-1229/pages/run-d503243/workbench-check-28ff05781b9e4159acc5589955b7dab8/report.json` 通过 1,704 文件、八页启动、前后台退出及连接描述移除检查。另见[自选数据和云图实测](../06-testing/VALIDATION.md#df23a63-接触力方向与队列提示)与[安装记录](INSTALLATION.md#开发机候选包-df23a63)。

## 开发机候选包 9801c0e

2026-12-29。项目解释器执行 `packaging/build_release.py --no-restore`，从干净提交 `9801c0ebd6a522d24841c550aa459be902d221c0` 生成 `GPTWork/release-win-x64-3fbe68c81f36/AbaqusTools`。清单 SHA-256 为 `3a062f107a14a29826173382b9539bbea2c70d8f64933634be13180578fc8122`，列出 1,704 份文件。四个 Abaqus 脚本与源码、清单逐一核对，见[五组输出对照](../06-testing/VALIDATION.md#9801c0e-荷载分担与历程补读)。另有[候选安装器与隔离升级记录](INSTALLATION.md#开发机候选包-9801c0e)。未替换日常安装，未发布安装程序。

## 开发机候选包 31a2001

2026-12-29。项目解释器执行 `packaging/build_release.py --no-restore`，由干净提交 `31a20019eac669ea12f893113ee6739d9a48fece` 生成 `GPTWork/release-win-x64-a75a5184c826/AbaqusTools`。清单 SHA-256 为 `c922a4a5900c97b6f4146fdc0b8e1fea6a629a11cfe5458faeb5b26b23511453`。随包绘图脚本与仓库摘要一致。自检在 `GPTWork/viewport-pages-1229/pages/run-ee0dc97/workbench-check-e2bd4f176c3b45cd9ca43ae4d6f9ec72/report.json`，核对 1,704 个文件、依赖、八页启动、前后台退出和连接描述移除。见[变量导出复验](../06-testing/VALIDATION.md#31a2001-并行绘图视口复验)和[安装回执](INSTALLATION.md#开发机候选包-31a2001)。本地开发机候选包，未对外分发。

## 开发机候选包 38e11b9

2026-12-29。使用项目解释器执行 `packaging/build_release.py --no-restore`，从干净提交 `38e11b9195a06153c07e6869408fb05f3ed7bdf7` 构建 `GPTWork/release-win-x64-c81299963585/AbaqusTools`。清单 SHA-256 为 `8262b9814a9a61a8836283f96fd2318d356893fdb9d73678d2347e64abdffd0e`。自检回执 `GPTWork/frame-profile-pages-1229/pages/run-9921931/workbench-check-c5765f071543467194bf0208c9c14535/report.json` 核对 1,704 份文件、随包依赖和八页启动，前后台已退出且连接描述已移除。另见[正式队列与 WinUI](../06-testing/VALIDATION.md#38e11b9-单模型并行绘图)、[安装器](INSTALLATION.md#开发机候选包-38e11b9)。只在开发机隔离环境验收，尚未对外分发。 另一次复验发现视口差异，保留为历史对照。

## 开发机候选包 b1fee0e

2026-12-29。提交 `b1fee0e2bfa7244d1a201bce456fc0ac4d3dccfd` 的干净工作树构建产物为 `GPTWork/release-win-x64-44b03a7ddf53/AbaqusTools`。发布清单 SHA-256 为 `9a2ffe4dd025fb0017d3cc3a52b1829fd6f5243dc92fcbd57f69a076dc22b062`。自检回执 `GPTWork/image-upgrade-pages-1229/pages/run-a21219e/workbench-check-06ffdc1c90384a29a48774ab75f094b8/report.json` 确认 1,704 份文件、随包依赖和八页启动检查通过。前后台已退出，连接描述已移除。另见[应用导出与分组核对](../06-testing/VALIDATION.md#b1fee0e-静图追加动画与分组色标)和[升级、卸载复验](INSTALLATION.md#开发机候选包-b1fee0e)。候选包留在本机验收目录，未作为正式版发布。

## 开发机候选包 77062d7

2026-12-29。用项目解释器在提交 `77062d757e79aa82a6edef13ff9e79f9366dd4ba` 的干净工作树执行 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-a1a4f8b158d6/AbaqusTools`，清单 SHA-256 为 `07921d7eb25a3ffb637e268ba66fb31b2f64d4d99c2b7cd5420182f8051da92a`。报告 `GPTWork/vector-scan-pages-1229/pages/run-4d62cb0/workbench-check-137189feec2a4bc58340edaa994e64ed/report.json` 确认 1,704 份文件、随包依赖和八页启动检查通过。前后台均已退出，连接描述已移除。另见[五组方向切换和图表对照](../06-testing/VALIDATION.md#77062d7-加载点换向与图表对照)。本次没有安装或替换用户版本。

## 开发机候选包 f8e7881

2026-12-29。用项目解释器在提交 `f8e7881bf651336cd22a5c277fe4a829f8186c11` 的干净工作树运行 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-d4acb166ff80/AbaqusTools`，清单 SHA-256 为 `441c4dbd0ecf1546bbb3f9020c15b33d21a7a60d1a852986bd75a39a4f469107`。报告 `GPTWork/timeline-pages-1229/pages/run-f8cdc48/workbench-check-f877ceabca494c3c93574288edbdfdf0/report.json` 核对 1,704 份文件、七项随包检查和八页启动，前后台退出后连接描述已移除。另验[两版后处理输出](../06-testing/VALIDATION.md#f8e7881-同一模型的两版出图对照)。本次未替换用户安装。

## 开发机候选包 c4a914a

2026-12-29。用项目解释器在提交 `c4a914ae279997fb056395589acce5bc39d9a1fd` 的干净工作树执行 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-3acd98e56c4e/AbaqusTools`，清单 SHA-256 为 `1b41ba34b65b026470795d9f2f99b9a2fbdce55c7d1c6cd8d580a2d25697ccdb`。报告 `GPTWork/scan-fields-pages-1229/pages/run-5383e34/workbench-check-2e044977019e429194b42b6bb01ef3a0/report.json` 确认 1,704 份文件、七项随包检查和八页启动退出通过。前后台均已退出，连接描述已移除。另见[五组输出和原生窗口检查](../06-testing/VALIDATION.md#c4a914a-改选静图和动画)。本次为开发机目录包验收，未安装到用户环境。

## 开发机候选包 3c15b8a

2026-12-29。用项目解释器在提交 `3c15b8a7239b338a3a38f2aef317936f8a701363` 的干净工作树执行 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-6ee689bb28da/AbaqusTools`，清单 SHA-256 为 `9d7e4ff372023aeadbd549ba53f61414c476523634e1495f4701f18715bbf7ef`。开发机报告 `GPTWork/render-ahead-pages-1229/pages/run-f1bf1ed/workbench-check-2c2493733c5d4ca3b853791a74645a34/report.json` 记录 1,704 份文件、七项随包检查和八个页面通过。前后台退出并移除连接描述。另见[两次完整导出和一次原生自选导出](../06-testing/VALIDATION.md#3c15b8a-目录包复验)。本轮未覆盖安装到用户环境。

## 开发机候选包 af52225

2026-12-29。项目解释器从干净提交 `af522251bcb54022328c3d1e27ef1a8187726fac` 运行 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-fb49667c88d2/AbaqusTools`，清单 SHA-256 为 `9bc26745b4b138b283cc06357ceebfce1ba8ab7c06c4386b12de615b5201e268`。在 `GPTWork/legend-draw-pages-1229/pages/run-ab55b1b` 验证 1,704 份文件、七项随包检查、八页启动、前后台退出和临时连接描述清除。另用隔离配置验证[按变量输出、完整导出与含纵筋出图](../06-testing/VALIDATION.md#af52225-目录包复验)。未安装到当前用户环境。

## 开发机候选包 dd3394a

2026-12-29。项目解释器从干净提交 `dd3394a1c7b6f035d2a793b938f572c5c681c32b` 运行 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-7a1b737b3fbf/AbaqusTools`，清单 SHA-256 为 `021ce6a16539f57114626564f2205db535275e2bfc57863da2504085acba1ce2`。`GPTWork/local-poll-pages-1229/pages/run-bbb80a0` 核对 1,704 份文件、七项随包检查和八页启动，前后台正常退出并清除临时连接描述。[计算资源与自选输出](../06-testing/VALIDATION.md#dd3394a-本机刷新按钮)使用新的隔离配置。仅在开发机验收，未安装到当前用户环境。

## 开发机候选包 dc86310

2026-12-29。项目解释器从干净提交 `dc86310c8d97eb0acc9b3540c4a827923a650669` 构建，命令为 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-07426df78a46/AbaqusTools`，清单 SHA-256 为 `02bb8e69997f17b63359d35f68a3a31bd670159cfc7eb300581e7fcae840536c`。在 `GPTWork/gif-pages-1229/pages/run-c10c82c` 核对 1,704 份文件、随包后台检查和八页启动。前后台已退出，临时连接描述已移除。原生完整导出、日志选区与回执见[实测结果](../06-testing/VALIDATION.md#dc86310-完整模式同步编码验收)。原生测试还复现了自动轮询短暂禁用本机刷新按钮的问题，修复见后续版本。

## 开发机候选包 111950a

2026-12-29。项目解释器从干净提交 `111950a10f5e0139832814be4947568b8c22b379` 构建，命令为 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-9063f162117e/AbaqusTools`，清单 SHA-256 为 `78992afb8ea65b8896e8b1b9e57739fd8f7985b5632258644aff6726c50dceab`。随包检查在 `GPTWork/scan-pages-1229/pages/run-3bcef55` 核对 1,704 份文件、七组后台依赖与功能检查和八页启动。前后台均已退出，临时连接信息已移除。另见[原生读取及输出实测](../06-testing/VALIDATION.md#111950a-结构读取和缓存等待)。仅在开发机隔离目录验收，未覆盖现用程序或安装到独立机器。

## 开发机候选包 11d0a46

2026-12-29。使用项目解释器从干净提交 `11d0a463978eed5d912d2d27299acd87119cf383` 执行 `packaging/build_release.py --no-restore`，目录为 `GPTWork/release-win-x64-ba7c068a03f1/AbaqusTools`。清单 SHA-256 为 `72b704fc4bb98682b02428c642cc8ef36690f9f8d0588760bb7748659810634d`。随包检查在 `GPTWork/transfer-1229/pages/run-5998bbc` 核对了 1,704 份文件、后台依赖和八个业务页。客户端与后台均退出，临时连接信息已移除。仅构建隔离验收目录，未替换现用程序。

## 开发机候选包 c222e9a

2026-12-29。使用项目解释器从干净提交 `c222e9a37f4ab58bafeffd5fba43b36a90f026c0` 执行 `packaging/build_release.py --no-restore`。开发机目录为 `GPTWork/release-win-x64-72e0062eaab6/AbaqusTools`。清单 SHA-256 为 `34bb429d97563d97f26f03e18bc9750bd350dcfbcd750ba9dbdaf08a80c19749`。随包自检核对 1,704 份文件、后台依赖、八页启动以及退出。开发机现用程序未替换。[分变量重绘检查](../06-testing/VALIDATION.md#分变量重绘检查)

## 开发机候选包 0ca8d73

2026-12-29。干净提交 `0ca8d7306225eafc55459634060e0b820be8de6c`，用项目解释器运行 `packaging/build_release.py --no-restore`。开发机目录为 `GPTWork/release-win-x64-6551f3e58e9c/AbaqusTools`。清单 SHA-256 为 `65ba7b629c81b5743d29ddbc1128a7365a259dd8d933d3b2b7d0f695bc4f37f5`。自检通过 1,704 份文件、后台依赖和八页启动、退出检查。另见[跨组复用和色标变化验收](../06-testing/VALIDATION.md#0ca8d73-跨组复用与色标变化)。仅构建目录包，未替换已安装版本。

## 开发机候选包 93bb131

2026-12-29。从干净提交 `93bb131d1ae994be0c5cedbc4caebbabef68df6e` 使用项目解释器执行 `packaging/build_release.py --no-restore`。开发机目录为 `GPTWork/release-win-x64-427e8acccac3/AbaqusTools`。清单 SHA-256 为 `a9336fb6655512921f15c91a2d86831ae8276290f5b4b063d1b1e461aa932cfd`。随包自检逐项核对 1,704 份文件并试开八页。另见[按变量输出与进度连接验收](../06-testing/VALIDATION.md#93bb131-分组查询与输出核对)。本轮仅构建目录版，未安装到用户环境。

## 开发机候选包 3302437

2026-12-29。干净提交 `33024378b540dcfa05b17e2d3e15d2fd4ba2f887`，项目解释器执行 `packaging/build_release.py --no-restore`。目录为 `GPTWork/release-win-x64-43e989981e86/AbaqusTools`，清单列出 1704 个文件，清单 SHA-256 为 `c4ddbbce063fd9ca8b8212586468828e6403c6cd046a76532b4f10a1300a039b`。随包自检已通过八页启动和退出。另行核对了[原生界面与分组复用](../06-testing/VALIDATION.md#3302437-原生操作和三次分组运行)。

本轮生成 Windows x64 开发机候选目录，未更新正式安装程序。独立净机、混合 DPI、真实断线、GPU/MPI 和签名仍按[交付清单](../06-testing/COMPLETION_AUDIT.md)跟踪。

## 开发机候选包 27b66ea

2026-12-29。从干净提交 `27b66eaa2e7cd454b619b4762439635ad93fd618` 执行项目的 `packaging/build_release.py --no-restore`，生成 `GPTWork/release-win-x64-b64c0a5e1e97/AbaqusTools`，清单列出 1704 个文件，清单 SHA-256 为 `bc0049c350f57753d582160e021651967d6c256ec0fd9b98d7d71732a5f60ad7`。开发机完整目录包自检已逐页启动八页并关闭。本轮未签名、未发布安装程序。

[三级真实链与中断夹具](../06-testing/VALIDATION.md#27b66ea-三级链与冷启动)分别验证完成后的恢复和保存中断。 [重复预扫描及自选输出](../06-testing/VALIDATION.md#27b66ea-自选输出与重复预扫描)核对了 4 组结果。

## 开发机候选包 78cc970

2026-12-29。干净提交 `78cc970233bfc3f2f03178c461cbdcb916d7298e`，在项目 Python 下运行 `packaging/build_release.py --no-restore`。程序为 `GPTWork/release-win-x64-5ede8aec5df7/AbaqusTools/AbaqusTools.WinUI.exe`，清单 SHA-256 为 `0cf16ab1a272e87fa0a91baf3d3fb812b61c8d5c19137b8539011ac89cad3d00`。开发机随包检查 `GPTWork/soak-1229/second/run-bd6dafc` 核对 1,704 份文件、后台依赖和八个页面。三屏复验 `screens-618e5810` 九项通过。显示器均为 96 DPI。独立净机与混合 DPI 尚未验证。

已复测[三种输出与日志选区](../06-testing/VALIDATION.md#78cc970-自选输出与资源刷新)、[25 组连续重绘](../06-testing/VALIDATION.md#连续六模型重绘与队列查询)和[隔离测试标识升级](INSTALLATION.md#开发机候选包-78cc970)。

## 开发机候选包 f91c33f

2026-12-29。源提交 `f91c33f7a6e74caba2850d25018b4862027d267d`，目录版为 `GPTWork/release-win-x64-ef9fb3a177ba/AbaqusTools/AbaqusTools.WinUI.exe`。清单 SHA-256 为 `87ed825be0e09ddfc2761e7cae723ff8f2e56226f2211524399c1f518a8f176e`。开发机随包自检核对 1,704 个文件、7 项依赖、八个页面和前后台退出，见 `GPTWork/soak-1229/barcheck/run-2ef335f`。[三屏重开](../06-testing/VALIDATION.md#三屏重开与工作区边界)、[自选输出](../06-testing/VALIDATION.md#三屏版本的自选输出)及[测试标识升级](INSTALLATION.md#开发机候选包-f91c33f)通过。未签名，未在独立净机测试。

## 开发机候选包 819e884

2026-12-29。干净提交 `819e88460f2d2500dc9d67d628026cb1c41a209a`，使用项目 Python 运行 `packaging/build_release.py --no-restore`。免安装程序位于 `GPTWork/release-win-x64-388f3d2dbe87/AbaqusTools/AbaqusTools.WinUI.exe`。清单 SHA-256 为 `0081241eff0d998159625c41b08bba33e188f03d32d61f46fb6a4eea2302e709`。随包自检在开发机核对 1,704 份文件、7 项后台依赖、8 页启动、前后台退出和连接描述文件移除。回执在 `GPTWork/engineering-1229/barcheck/run-159e9e8`。独立净机仍为 `not-assessed`。本次未构建安装器或签名。[窗口验收](../06-testing/VALIDATION.md#原求解未完成时的原生窗口验收)

## 开发机候选包 6b1039f

2026-12-29。Windows x64 免安装目录 `GPTWork/release-win-x64-e5ded093dbe0/AbaqusTools`，程序入口为 `AbaqusTools.WinUI.exe`。源码提交 `6b1039f92f9986e550539abaec0fdac5faa28ecc`，工作树干净。清单 SHA-256 为 `16709740cb442946868f7c7fb50ed246caa489c50274135912bcf1593899438f`。开发机随包自检核对 1,704 份文件、7 项后台依赖、8 个原生页面、前后台退出和连接描述文件清理，见 `GPTWork/prefracture-1229/barcheck/run-324bf0b`。包内 22 份后处理 worker 脚本与 4b2ec34 的 SHA-256 逐项相同。配筋校验的改动位于 WinUI 和控制面。独立净机为 `not-assessed`。未重建安装器或签名。[任务记录](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#自选输出与空纵筋集合)

## 开发机候选包 4b2ec34

2026-12-29。Windows x64 免安装目录 `GPTWork/release-win-x64-6ec687f4e443/AbaqusTools`，入口为 `AbaqusTools.WinUI.exe`。构建时源码为干净提交 `4b2ec34f3af6d983b051a50c8ebf907cf54f439b`，发布清单 SHA-256 为 `1a3c9a021bdd4882066aa2be102e6a2dbc81449dc4b999a6a08867bfd5c191fd`。开发机 Windows PowerShell 5.1 核对 1,704 份文件、7 项依赖和八页启动，前后台正常退出并清理连接描述文件。自检结果为 `GPTWork/prefracture-1229/selfcheck/run-891e369`。独立净机为 `not-assessed`。未重建安装器或签名。[自动选帧与发布核对](../06-testing/VALIDATION.md#免安装版双模型重绘对照)

## 开发机候选包 2873fbd

2026-12-29。Windows x64 免安装目录 `GPTWork/release-win-x64-8b95eb70a36d/AbaqusTools`，入口为 `AbaqusTools.WinUI.exe`。从干净的源提交 `2873fbd492cf0ed9101e559a623518eca5f0cb46` 构建，清单 SHA-256 为 `b1182da1d5a05ed1ccfb8645af9e723c5897b7ffa6159a776ae5018bfda2d033`。在开发机用随包 PowerShell 5.1 自检，1,704 份文件、7 项依赖、八页导航、前后台退出和连接描述文件清理全部通过，证据在 `GPTWork/sustained-1229/finalselfcheck/run-f9271ba`。独立净机为 `not-assessed`。本轮未重建安装器或签名。[后处理日志实测](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#后处理日志阅读) · [线程池与内存](../06-testing/VALIDATION.md#控制面线程池和私有提交量)

## 开发机候选包 0c99179

2026-12-29。Windows x64 免安装目录 `GPTWork/release-win-x64-eee0fcdb8326/AbaqusTools`，干净的源码提交 `0c99179e0461a9ce003cddfb50b39e7c2688e4b2`。清单 SHA-256 为 `4f519f935f546e382b4778665aa479ffdbba1d4903a2c9d8f8dd193799d06e28`。随包自检通过 1,704 份文件、7 项依赖、八页导航和退出，见 `GPTWork/sustained-1229/selfcheck/run-6fd1073`。已在真实窗口验证[后处理日志选区和查看最新](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#后处理日志阅读)。独立净机为 `not-assessed`。

## 开发机候选包 01dc295

2026-12-29。Windows x64 免安装版位于 `GPTWork/release-win-x64-b9fd5facf243/AbaqusTools`，入口为 `AbaqusTools.WinUI.exe`。从干净的源提交 `01dc295f931de1e059db9d3683e89d56443ac10e` 构建，清单 SHA-256 为 `3d9686960bc6787a9589960fe7217de8539ec90ec297a74b657251a8347ba4ad`。在开发机用 Windows PowerShell 5.1 运行随包检查，核对 1,704 份文件、7 项依赖、八页导航、前后台退出和连接描述文件清理。回执在 `GPTWork/gif-cost-1229/selfcheck/run-e1b1b26`。独立净机为 `not-assessed`。本轮没有重建安装程序或签名。[性能、文件和取消测试](../06-testing/VALIDATION.md#动画提前编码与取消重试)

## 开发机候选包 1870b46

2026-12-29。Windows x64 免安装版 `GPTWork/release-win-x64-32f81b82d73b/AbaqusTools`，入口 `AbaqusTools.WinUI.exe`。干净的源提交 `1870b46b82a1205ad29f8358057b8fe5444549c0`，清单 SHA-256 为 `8d8e519263f2431c9f357026c05f44ffa3636caef3d2c46f112f205d7bddc107`。开发机 Windows PowerShell 5.1 已核对 1,704 份文件和运行依赖，八页启动、前后台退出和连接描述文件清理通过。见 `GPTWork/scan-cost-1229/selfcheck/run-f7000d7`。独立净机为 `not-assessed`。本轮没有重建安装程序或签名。[预扫描与工程表核验](../06-testing/VALIDATION.md#预扫描场目录与工程表首次提取)

## 开发机候选包 c6f4068

2026-12-29。Windows x64 免安装目录 `GPTWork/release-win-x64-803dce4fef74/AbaqusTools`，入口 `AbaqusTools.WinUI.exe`。从干净的源提交 `c6f4068d0552dd2044c6b84073186e114e53c802` 构建，清单 SHA-256 为 `3183e243498ae1bacfdc9809ba0f0829c4049585c1a1587552310acc11de165e`。Windows PowerShell 5.1 随包自检通过 1,704 份文件、7 项依赖、八页导航、前后台退出和连接描述文件移除。完整验收机为开发机，独立净机状态 `not-assessed`。没有重建安装程序或签名。[新旧包分组出图性能及文件核对](../06-testing/VALIDATION.md#当前视口核对与原始帧核对的性能比较)

## 开发机候选包 52effda

2026-12-29。Windows x64 免安装版位于 `GPTWork/release-win-x64-18eb5dae15a8/AbaqusTools`，入口为 `AbaqusTools.WinUI.exe`。源提交 `52effdadc1a23c3171ad2db46ef540ef04763ec6`，构建时工作区干净。清单 SHA-256 为 `5daf77f2d7568b952e178fbdf115722bfe2518906201d0c2aa34b0843fdcf84f`。该版本包含 79381bc 的图像复用和[窄窗口资源刷新修复](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#资源列表滚到最右后的刷新)。随包自检通过 1,704 份文件、7 项依赖、八页和前后台退出。独立净机状态仍为 `not-assessed`，未重新制作安装版或签名。

## 开发机候选包 79381bc

2026-12-29。Windows x64 免安装版位于 `GPTWork/release-win-x64-e15b89a1f6b0/AbaqusTools`，入口为 `AbaqusTools.WinUI.exe`。由干净的源提交 `79381bc92f98642cef0c5a7b9f26a291ef66cc1c` 构建。清单 SHA-256 为 `552cc69feb556b9df9a4f9dccfddae0f9c1d5c62ec210b21936f2c7047090516`。Windows PowerShell 5.1 随包自检已核对 1,704 份文件、7 项依赖、八个原生页面及前后台退出。独立净机状态为 `not-assessed`，本次未重建安装版或签名。[双模型出图与回执核对](../06-testing/VALIDATION.md#缩减静图和动画的双模型对照)

## 开发机候选包 0be8722

2026-12-29。Windows x64 免安装版放在 `GPTWork/release-win-x64-011e42eb9137/AbaqusTools`，入口为 `AbaqusTools.WinUI.exe`。源提交 `0be87223504b1ae019081a7b47a34c9765086758`，构建时工作区干净。清单 SHA-256 为 `0716426bfbc9e233338a27a013d8a818ff016969e172e3f35b1516607721bd91`。开发机 Windows PowerShell 5.1 自检通过 1,704 份文件、7 项依赖、8 页导航和前后台正常退出。独立净机状态为 `not-assessed`。本次未重建安装器或签名。另见[静图预扫描和完整动画验收](../06-testing/VALIDATION.md#静图选帧及完整动画的双模型对照)。

## 开发机候选包 ba7b467

2026-12-29。Windows x64 免安装版位于 `GPTWork/release-win-x64-88c1bcf9bf1e/AbaqusTools`，启动 `AbaqusTools.WinUI.exe`。从干净的源提交 `ba7b4678d0b90023f150f7ab20cfb50911a3e625` 构建。清单 SHA-256 为 `801dbcbb500964e53719f096e688e0ad1f9fe3d002437aeae3b311af88781583`。开发机使用 Windows PowerShell 5.1 对免安装版和[隔离升级后的安装版](INSTALLATION.md#开发机候选包-ba7b467)分别检查 1,704 份文件、7 项依赖、八页和正常退出。两份回执均通过，独立净机状态均为 `not-assessed`。另有[后处理实测](../06-testing/VALIDATION.md#绘图参数与强制重绘的四轮对照)。尚未完成正式签名或目标机验收。

## 开发机候选包 59fbd47

2026-12-29。Windows x64 免安装版位于 `GPTWork/release-win-x64-9c973136fc83/AbaqusTools`，入口为 `AbaqusTools.WinUI.exe`。源提交 `59fbd477dfbdc60eff3432e6b180b55563f6f6ac`，构建时工作区干净。清单 SHA-256 为 `7e4d28567df2acb59781fb6f02db86d6c5669a8899490aaae156f24dfc8cdd3e`。开发机 Windows PowerShell 5.1 随包自检通过，核对 1,704 个文件、7 项依赖、八页导航及前后台关闭。另见[快速读取、分组输出与重绘验收](../06-testing/VALIDATION.md#按步读取帧数的双模型对照)。本次未重新构建安装器、签名或验证独立净机。

## 开发机候选包 e5943e1

2026-12-29。Windows x64 免安装版位于 `GPTWork/release-win-x64-7783edc75af8/AbaqusTools`。源提交为 `e5943e1a44555ce23315fee214e272c7bde0b0e5`，构建时工作区干净。清单 SHA-256 为 `88c2ad31244cf32c2ffb77005a43f1b695f0cf065793774ff5b0eff7f20d0b33`。在开发机使用 Windows PowerShell 5.1 完成随包自检，1,704 项文件、7 项依赖、8 页和退出流程通过。另有[加载点与接触历程验收](../06-testing/VALIDATION.md#加载点和接触历程的首次结构读取)。本次未更新安装器或执行正式签名，独立净机状态仍待核对。

## 开发机候选包 b3cff7f

2026-12-29。Windows x64 免安装目录为 `GPTWork/release-win-x64-49d0389deb2f/AbaqusTools`，源码为干净提交 `b3cff7f3ba2700a764f3ec6195adea278bbcb102`，清单 SHA-256 为 `69fcfade8abeb2b3961c0de110e1653cd544f21a072fcd117091fbf0180c8c0c`。开发机 Windows PowerShell 5.1 随包检查通过 1,704 份文件、7 项依赖、八页导航和正常退出。另用原生窗口和随包后台完成[按变量输出及图像复用](../06-testing/VALIDATION.md#保留图像更换数据的双模型对照)。本轮未重新制作安装器或执行正式签名。安装升级记录仍以 e9c5f18 为准。

## 开发机候选包 bdbed97

2026-12-29。源码提交 `bdbed976b698df30ea657eee76eb1340ddde5840` 的 Windows x64 目录为 `GPTWork/release-win-x64-c6f00113493a/AbaqusTools`。清单 SHA-256 为 `a63403a726881b403731ed18724abc3b61d576ea15e104797333650868761e3b`。Windows PowerShell 5.1 的随包检查通过 1,704 个文件、7 项依赖、8 个页面导航和退出检查。详见[工作表实测](../06-testing/VALIDATION.md#excel-分块读取实测)及[原生窗口](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#分块读取成品验收)。本次核对免安装版。上次安装升级验证的源码为 e9c5f18。

## 开发机候选包 e9c5f18

2026-12-29。干净提交 `e9c5f18f61bcceeebec692bcfc1a3f733eabdc7b` 的 Windows x64 目录为 `GPTWork/release-win-x64-577d38339c51/AbaqusTools`。清单列出 1,704 个文件，清单自身 SHA-256 为 `d63209fced9c7604113b1d88401d2f9d5d7e62d265dea5cc05e7402fd324b305`。已逐项检查程序文件、86 份 Markdown 的 1,618 处本地链接，复核随包控制面返回的长表数据和工作表切换。升级后的测试安装版也已核对相同清单、7 项依赖和 8 页。详见[成品实测](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#长表优化成品实测)和[安装生命周期](INSTALLATION.md#开发机候选包-e9c5f18)。

## 开发机候选包 019da4c

2026-12-29。干净提交 `019da4c1a15ca0550061bfe392ddacb4c955b202` 的 Windows x64 目录为 `GPTWork/release-win-x64-964dd299427a/AbaqusTools`。发布清单 SHA-256 为 `7d6bbcf415583f497d125ac969ca5984a9687915fc3fd7feacfc64bd42d9b0f2`。清单列出 1,704 份文件。已用构建校验器检查所有文件并解析 86 份 Markdown 中 1,604 处本地链接。随包启动检查在免安装版和[升级后的测试版](INSTALLATION.md#开发机候选包-019da4c)各通过一次。两版自检报告均对应上述提交和清单。独立机器、签名及正式标识验收仍待完成。

## 随包自检

`packaging/build_release.py` 将带 UTF-8 BOM 的 `packaging/Check-Workbench.ps1` 复制到程序目录，纳入发布清单和安装器负载。使用 Windows PowerShell 5.1 x64 运行，命令和排查步骤见[新电脑检查](../repowiki/user-guide.md#在新电脑上检查工作台)。本地清单用于发现缺失或损坏，不能鉴别发布者。

两种模式均核对来源状态、架构、启动文件、八页 XBF 及清单全部内容。按程序实际目录逐项读取，发现链接、额外文件、缺项或摘要变化时在启动前失败。完整模式先运行冻结后台的 `--check-bundle`，然后从同一程序目录启动 WinUI。子进程的 PATH 限于系统目录，移除源码启动、Python 和 .NET 开发变量，配置及临时目录指向新工作目录。按本次进程号选择窗口，逐页检查选项卡、标题和两个控件，复查连接及退出后的进程和描述文件。

在第八页检查连接后，`Test-RuntimeOrigins` 读取本次前台和后台的模块列表。前台必须加载根目录的 `coreclr.dll` 与 `Microsoft.UI.Xaml.dll`，发现 `hostfxr.dll`、`hostpolicy.dll` 或 `Microsoft.WindowsAppRuntime.dll` 时也核对。后台必须加载 `control-plane/_internal` 中带版本号的 Python 运行库及至少一个 `.pyd`，单独的 `python3.dll` 不能证明解释器版本。每个匹配模块都按完整路径与启动前已核验的文件比对，包含扩展和兼容库。无法读取、缺少必需项或出现包外同名组件都会在 `runtime-origins` 阶段失败，仍尝试正常关闭本次窗口。

完整报告用 `runtimeOrigins` 记录 `coreClr`、`winUI`、`python` 三个布尔值和 `pythonExtensions` 数量，不写模块路径。`-FilesOnly` 跳过进程检查，不生成此字段。安装升级用 `--check-desktop` 时还要求 x64 自检、清单内文件总数一致（`filesVerified` 不含清单自身，`manifestSha256` 单独核对清单）、扩展数量在当前包范围内。旧报告缺少来源记录时不能用于本项验收。此检查只覆盖采样时加载的上述组件。

报告中只有 `status=passed` 且 `scope=files-and-startup` 才表示启动检查完成。超时或异常时保留报告和现场，不强制结束进程。中断后先核对本次进程状态。报告不收集主机名、配置内容或令牌，`cleanMachine=not-assessed` 表示需另行记录独立机器的环境。

## 开发机候选包 e6cc542

Windows x64 免安装入口为 `GPTWork/release-win-x64-ee0be000cea8/AbaqusTools/AbaqusTools.WinUI.exe`。源码提交 `e6cc5425de9f86dfc9054fd7a5ea7669eb1a9210`，清单 SHA-256 为 `857219a4a6776a83a148aa5e64c2247af50e96a20254b982f37d10c0b0fa0d39`。已核对 1,703 份文件（另有清单）、86 份 Markdown 中的 1,574 处本地链接、22 份工作脚本与 7 项随包自检。

在开发机用 WinUI 和随包后台核对了 CSV 与 Excel 直达末页、保留列组、文件更新拦截和重读。参考[长表使用说明](../repowiki/user-guide.md#怎么直接看最后一级荷载)、[实测记录](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#表格翻页成品验收)及[隔离安装升级](INSTALLATION.md)。

## 历史候选包 76b8c80

Windows x64 免安装入口为 `GPTWork/release-win-x64-08c3e59d1ce0/AbaqusTools/AbaqusTools.WinUI.exe`。源码提交 `76b8c801298e9efc39dae88cd428c727f0f23ac2`，清单 SHA-256 为 `ac80f788979cd9fe19b79506a364d45f5256cbde0bad482b1981fd6eb4821192`。已核对 1,703 份文件（另有清单）、86 份 Markdown 中的 1,537 处本地链接、22 份工作脚本与 7 项随包自检。

本版重点验证「作业概览」中的恢复和取消归档。启动后可按[用户手册](../repowiki/user-guide.md)操作。见[成品归档验收](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#成品归档验收)和[安装升级](INSTALLATION.md)。独立无 SDK 的 Windows 环境仍待验证。

## 历史候选包 a79910d

Windows x64 免安装入口为 `GPTWork/release-win-x64-f207eca1d63c/AbaqusTools/AbaqusTools.WinUI.exe`。源提交 `a79910d9d895fa4ecf9d0b5506393d8cca44ef3b`，清单 SHA-256 为 `ebfcb3f38594509ac248f0bbb112af984c8d6ceb2d3748f2c3556489c0b70829`。已核对 1,703 份文件、1,510 处本地链接、22 份工作脚本及 7 项随包自检。开发机上仅保留系统搜索路径，逐项核对加载的 105 个包内模块。该测试不覆盖独立无 SDK 设备。详见[八页运行和模块来源](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#目录包和安装)、[安装程序](INSTALLATION.md)和[使用手册](../repowiki/user-guide.md)。

## 历史候选包 dc7aec0

Windows x64 免安装入口为 `GPTWork/release-win-x64-d9f8b9622c30/AbaqusTools/AbaqusTools.WinUI.exe`。源提交 `dc7aec0c1f7b12acfa1cc5e1eba5a279b5b6262a`，清单 SHA-256 为 `68a23d2ca61129c8d37de56f32298acfba0cb974d2ee0b52da5d220d2a998436`。本机的 `GPTWork/render-flow-1229/package-verified.json` 与 `probe.log` 核对 1,703 份负载、22 个工作脚本、1,476 个本地链接及 7 项检查。实窗完成八页导航、两份动画同批提取和日志验证。待独立无 SDK 机器验收。[开发机记录](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#多变量图像整理候选包) · [安装程序](INSTALLATION.md) · [使用手册](../repowiki/user-guide.md)

## 历史候选包 52ce77a

Windows x64 免安装入口为 `GPTWork/release-win-x64-5d3c2322d4e3/AbaqusTools/AbaqusTools.WinUI.exe`。源提交 `52ce77a58ce4777ce4cd973e863a00151803fffc`，清单 SHA-256 为 `e8a3d323098e3b91d3e7c3a48017aeb9adcc94dd78b286f24529d7a8b679851d`。本机文件回执 `GPTWork/fields-1229/package-verified.json`，另见同目录 `probe.log`。核对 1,703 份负载、22 个 Abaqus 脚本和 7 项随包检查。程序已在开发机运行，覆盖八页导航、按变量同批输出、日志和分组色标。独立无 SDK 机器仍待验。[原生窗口与双模型实测](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#预扫描候选包与整体验收) · [安装候选](INSTALLATION.md) · [使用手册](../repowiki/user-guide.md)

### 历史版本 60b4882

Windows x64 免安装入口为 `GPTWork/release-win-x64-055f46b37ef4/AbaqusTools/AbaqusTools.WinUI.exe`，源提交 `60b48820dbc27cd2b143331997666f49e51883f8`。清单 SHA-256 为 `2f2fea30b9a325403224bd2d335d81bcd1adba3e203bf91729ff7abbe35a1d7a`。构建回执 `GPTWork/runtime-perf-release-20261202/release.json` 核对了 1701 份负载、20 个 Abaqus 脚本和 7 项随包检查。八页原生导航回执为 `GPTWork/navigation-runtime-perf-60b4882/native-e6929a9d/verified.json`。[使用手册](../repowiki/user-guide.md) · [安装程序](INSTALLATION.md)

### 历史版本 11f5550

免安装入口为 `GPTWork/release-win-x64-c92d2fae8c5c/AbaqusTools/AbaqusTools.WinUI.exe`。八页导航和浅底加减按钮已在原生窗口核对。构建回执为 `GPTWork/workspace-guide-20261202/release.json`。[窗口实测](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)

### 历史版本 3ce1350

该版的程序代码与 `11f5550` 相同。旧包随附的手册写反了重新排队与编辑的先后。免安装入口为 `GPTWork/release-win-x64-0ec711ff48da/AbaqusTools/AbaqusTools.WinUI.exe`，构建回执为 `GPTWork/workspace-collision-20261202/release.json`。[作业恢复记录](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#ssd-同名输入及前置文件)

### 历史版本 bba95d9

该版免安装入口为 `GPTWork/release-win-x64-36368ab7669d/AbaqusTools/AbaqusTools.WinUI.exe`，清单 SHA-256 为 `a42f2722f6ca629339a9537f6b42f3c25ad51ad650f7402b6ea2a691c3c17897`。构建回执为 `GPTWork/literal-groups-20261202/release.json`。[窗口与回归](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#含分号组名版本的成品验收)

### 历史版本 741dc4e

该版免安装入口为 `GPTWork/release-win-x64-67c3d777b9a2/AbaqusTools/AbaqusTools.WinUI.exe`。清单 SHA-256 为 `22411afdbf4520038d574c5666c7b1ba32af071f3b3505a9482c969b0cdb4104`。回执在 `GPTWork/legacy-workspace-20261202/release.json`。[旧工程导入与回归](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#旧后处理工程的窗口验收与回归)

### 历史版本 d427a9a

`GPTWork/release-win-x64-c86a16bad742/AbaqusTools/AbaqusTools.WinUI.exe` 来自干净提交 `d427a9a370e74da3affbcac19e8377c2dc8328ea`。该版清单 SHA-256 为 `e6e4df92d733333febdeb49ee6fa92db002d9b36cfc9ad338988f2ba34cd614a`，回执为 `GPTWork/group-parity-20261201/release.json`。[工程与页面](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#独立模型和对比组的前端对照)

### 历史版本 237da5d

该版 Windows x64 免安装入口为 `GPTWork/release-win-x64-0f43629d4458/AbaqusTools/AbaqusTools.WinUI.exe`，应用来自干净提交 `237da5d1a8554b666caa5bb4d74f058ae0ca725b`。已逐文件核对 1701 份负载，清单 SHA-256 为 `cc5e369b339f664c8f784709131b5af838a4fc1399fa6a2a090477eec450b88c`。回执为 `GPTWork/post-parity-20261201/release.json`。[八页导航及功能核对](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#后处理页的大目录与两代前端核对)

### 历史版本 f4b46a1

该版 Windows x64 免安装入口为 `GPTWork/release-win-x64-1c54a8e0153c/AbaqusTools/AbaqusTools.WinUI.exe`，应用来自干净提交 `f4b46a14e9c25d6eabf6f5451dd7895bffd808bf`。已核对 1700 个负载文件，清单 SHA-256 为 `40c1e2a96b7d2d06c0cd78cc604605fa59f70ff9b495d26b7f86a391ec55d0f6`。回执为 `GPTWork/release-queue-portable-f4b46a1-20261201-202428/verification.json`。[八页导航与回归](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#f4b46a1-成品与八页导航)

### 历史版本 d182781

该版 Windows x64 免安装入口为 `GPTWork/release-win-x64-ed769fcb4fe6/AbaqusTools/AbaqusTools.WinUI.exe`，应用来自干净提交 `d182781e63f72a4b15df957d84dbf53e77db0932`。已核对 1700 个负载文件，清单 SHA-256 为 `1bf2cc274372cab685bde7cc2039ccfd03ebcac7091871b19e035b48d7787c35`。回执为 `GPTWork/release-queue-portable-d182781-20261201-192940/verification.json`。[兼容性检查恢复](../08-handoff/ACTIVE_TASKS/TASK-001-postprocessing.md#兼容性检查超时和中断恢复) · [安装与升级](INSTALLATION.md)

### 历史版本 273d867

该版 Windows x64 免安装入口为 `GPTWork/release-win-x64-d46a4759b030/AbaqusTools/AbaqusTools.WinUI.exe`。应用来自干净提交 `273d867de23b71f683c97dc02198baaeeb8dc774`。已核对 1700 个负载文件，清单 SHA-256 为 `36ec3d2d78dc6543630874c90199f72ab779a9978b2d00261aa3d1ce9c694ff2`。回执为 `GPTWork/release-queue-portable-273d867-20261128-183431/verification.json`。[索引运行中重开窗口](../08-handoff/ACTIVE_TASKS/TASK-001-postprocessing.md#单目录索引在关闭前台后继续运行)

### 历史版本 73d4711

该版 Windows x64 免安装入口为 `GPTWork/release-win-x64-1063286508d9/AbaqusTools/AbaqusTools.WinUI.exe`。应用来自干净提交 `73d471176a0605a62c7f593d84ca2f7ace9b0c49`，1700 个负载文件和编译后的前端、后台、界面资源已核对。清单 SHA-256 为 `feabaed1c1e9733b7dbe30ac3a8d1bd31deda463f852e03f18c105e432a7f3bc`，回执为 `GPTWork/release-queue-portable-73d4711-20261128-181555/verification.json`。[整队终止](../03-features/LOCAL_SCHEDULING.md#终止整个本机队列)

### 历史版本 175e683

该版 Windows x64 免安装入口为 `GPTWork/release-win-x64-730de6c2879b/AbaqusTools/AbaqusTools.WinUI.exe`。应用来自干净提交 `175e683c9e1b18ed8dbdedea428e76994925b7d1`，已逐项核对 1700 个文件。清单 SHA-256 为 `c4a2a0d456d9d7231c5556888c38060d4cfc0872c30f65b54cda219bd9eedb0e`。原始回执为 `GPTWork/release-queue-portable-175e683-20261128-174926/verification.json`。[使用手册](../repowiki/user-guide.md) · [安装与升级](INSTALLATION.md)

本版修复作业概览的下拉框被轮询关闭，并在后处理选中单个 ODB 时显示文件大小与本地修改时间。[作业选择](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#作业概览的下拉列表与轮询) · [文件详情](../08-handoff/ACTIVE_TASKS/TASK-001-postprocessing.md#发现列表中单个-odb-的修改时间)

### 历史版本 cf58e9e

该版 Windows x64 免安装程序为 `GPTWork/release-win-x64-b22a52850b3c/AbaqusTools/AbaqusTools.WinUI.exe`，来自干净提交 `cf58e9e04f196d7ec21b4e281c27f168f7550053`。已核对 1700 个文件、客户端、随包后台和编译后的界面资源。清单 SHA-256 为 `01829a672d8dfe93cd801aebfa9f5b5a58be504b5ab8f0fe5b6f445bff1ce320`，回执为 `GPTWork/release-queue-portable-cf58e9e-20261128-172322/verification.json`。新包实测了旧服务器配置往返、四组菜单键盘访问，以及从所选模型直接浏览、重建索引并保留文件预览。[使用手册](../repowiki/user-guide.md) · [安装与升级](INSTALLATION.md)

### 历史版本 2c06b77

该版免安装程序为 `GPTWork/release-win-x64-8a9e9268b45a/AbaqusTools/AbaqusTools.WinUI.exe`。1700 个文件、20 个 Abaqus 脚本、7 项冻结后台自检及正式客户端读取队列与退出均已核对。清单 SHA-256 为 `9f680c7167a2e2953df2d412255799a0f842b0ebbf15213992872860fabbfa39`，回执为 `GPTWork/release-queue-portable-2c06b77-20261128-164455/verification.json`。

包内后台分别重开 GJB-16 最终目标替换前后两份真实中断记录，只有确认目标和两份备份属于本次验证时才补齐公开回执。迁移前 PySide 生成的索引能被该后台读取，重建后的新索引也能在迁移前的结果窗口读回。结果图已用同一成品两次启动，核对节点与最后编辑的三个字段均可恢复。[中断恢复](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--合并回执已经出现时后台退出) · [旧索引兼容](../08-handoff/ACTIVE_TASKS/TASK-001-postprocessing.md#迁移前结果索引的互读与写入恢复) · [安装包](INSTALLATION.md)

该成品的队列工具栏使用左减、居中数值、右加的排列。已从正式窗口截取浅色主题下的按钮并核对两端浅底、点击区域和数字位置。[实窗截图](../repowiki/images/queue-parallel-limit.png) · [测量记录](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)

### 历史版本 328ad47

该版 Windows x64 免安装入口为 `GPTWork/release-win-x64-085ee6dcbe13/AbaqusTools/AbaqusTools.WinUI.exe`，来自干净提交 `328ad47577fd3a3d8068634ea1ce4089bd640ff2`。1699 个文件均已核对，清单 SHA-256 为 `ae92fbeace3a9e4e0d513a9708d89c533c4b11fa07f93514d89aae518850077b`。校验包含编译后的界面、20 个 Abaqus 脚本及正式客户端的队列读写。本版包含接触历史重建、作业概览在远端写入时的刷新和中文结果预览。回执为 `GPTWork/release-queue-portable-328ad47-20261128-152719/verification.json`。

成品窗口使用自身后台核对了八个结果文件，涵盖 GJB 工程状态汇总原件、不同中文编码的另存副本、带前导零和内嵌换行的小表、两种日志及编码错误。延迟启动成品后台时，窗口也能恢复上次的直接浏览子目录，并保留输入栏中尚未读取的路径。相应回执位于 `GPTWork/result-preview-text-20261128/frozen-4fb319de/receipt.json` 及 `GPTWork/native-direct-bookmark-328ad47-20261128/frozen-4d2bf476/verified.json`。[工程与页面实测](../08-handoff/ACTIVE_TASKS/TASK-001-postprocessing.md) · [安装与升级](INSTALLATION.md)

成品后台在启用历史输出及原始副本的条件下重新合并 GJB-16。再次只读打开 ODB，核对了 324 条按步累计的通道和 7510 个源样本。[工程验收](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#2026-11-28--gjb-16-三级结果链保留接触历史)

在该成品队列页实际截图后，核对了数值居中、左右同尺寸的浅底减加键和说明图标。96 DPI 的 516 × 48 工具栏区域与 `cbe221e` 逐像素一致。[队列工具栏实图](../repowiki/images/queue-parallel-limit.png) · [测量与原始回执](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#队列工具栏的浅底增减按钮)

### 历史版本 cbe221e

此版 Windows x64 免安装入口为 `GPTWork/release-win-x64-ea1bf854f0f6/AbaqusTools/AbaqusTools.WinUI.exe`，来自干净提交 `cbe221ec4068bc16dd5ab06a37473022daceb6e8`。随包 1698 个文件已核对，清单 SHA-256 为 `14b32b500fc6b2d374bc457d14d444b3e1a84270a693deeff2d48d57aac8c44e`。远端提交恢复、中途续算校验、首次操作历史写入及八页 Wiki 使用说明均在该候选中。回执为 `GPTWork/release-queue-portable-cbe221e-20261128-141914/verification.json`。

在独立的空配置实际打开此包后，窗口和已认证后台在 13.15 秒内就绪。草稿持续被占用时，普通关闭被取消；仅向测试窗口送达系统结束消息后，重开恢复了最后一次成功保存的作业名，并接回原后台。回执为 `GPTWork/session-window-c876875-20261128/native-75654c74/verification.json`，同目录 `release.json` 记录实际执行文件。

数字框沿用已经实窗核对的第 2 款布局和第 3 款浅底圆角按钮。与旧成品相比，数字框编译模板逐字节相同。[队列工具栏实图](../repowiki/images/job-queue-toolbar.png) · [安装说明](INSTALLATION.md)

### 历史版本 c876875

该版免安装入口为 `GPTWork/release-win-x64-6ace159593c4/AbaqusTools/AbaqusTools.WinUI.exe`，应用提交 `c87687527f1be1971997f14cee4ac2a54b1f71e1`。此次包含多工作表预览、逐帧 GIF 编码、工作簿修订和跨页远端菜单修复。1698 个文件已通过校验，清单 SHA-256 为 `1bf0c2b5a0ccbcf956d23878b029f4343fc5708eac6879bdb58782b547f28e6c`。包内原生窗口启动、队列与资源接口、退出及真实工程工作表切换均已实测。回执为 `GPTWork/release-queue-portable-c876875-20261128-131626/verification.json` 和 `GPTWork/native-workbook-preview-20261128/run-d76107b7/verification.json`。

### 历史版本 41c104c

Windows x64 免安装入口为 `GPTWork/release-win-x64-fda6686733d1/AbaqusTools/AbaqusTools.WinUI.exe`，应用提交 `41c104c4f7ce424505ecc01e1543a2c8ebe2fcc3`。已校验 1698 个文件，清单 SHA-256 为 `59dcadb949148ba50d43005f5e7c15668768b62a6e1f17898fd5072342cf1dee`。目录内程序、实际后台的依赖探测、队列读写和关闭均通过。数字框编译资源与实窗截图使用的模板相同，SHA-256 为 `58592d0a249a20113f5b31ed152a8778b4fceebdc9a8c46e768374b169732cd1`。回执为 `GPTWork/release-queue-portable-41c104c-20261128-123907/verification.json`。

### 历史版本 827a45f

Windows x64 免安装程序 `GPTWork/release-win-x64-c267b384c114/AbaqusTools/AbaqusTools.WinUI.exe` 来自干净提交 `827a45f04001c65ed18824a91acb27d12f0b0b8b`。修复包括结果浏览切页、远端文件下载和后处理尺寸单位。1698 项文件已核对，清单 SHA-256 为 `d72e103086aff95fce72084c480c1a4aad3dc2138109656009ef0c3ded0dfbd3`。冻结后台探测、正式客户端队列读写及关闭的回执为 `GPTWork/release-queue-portable-827a45f-20261128-120245/verification.json`。

### 历史版本 1b899eb

`GPTWork/release-win-x64-6f351f8e595d/AbaqusTools/AbaqusTools.WinUI.exe` 来自干净提交 `1b899eb03f3b10246e2fd9f3a3ccbcc8f8279a52`。此版恢复全范围结果排序、资源状态筛选及私钥文件选择。1698 项清单文件已核对，清单 SHA-256 为 `4e616d16b0d7606476b3646fd477df906d25b2947f2009d19658bdcbed7f273b`。包内完整性及正式客户端回执为 `GPTWork/release-queue-portable-1b899eb-20261128-053528/verification.json`。

### 历史版本 5a056db

`GPTWork/release-win-x64-95266ae051fc/AbaqusTools/AbaqusTools.WinUI.exe` 来自干净提交 `5a056db4e4d42b1fcfe5e27344ff687f107af869`。此版新增本机作业的 STA 增量表，随包 README 可直接打开程序与离线手册。1698 个文件逐项校验，清单 SHA-256 为 `b0f38bc8344a6f22f9c5edc9257882be50e287bba11c911b6f0f5be7ec214690`。包内完整性及正式客户端回执为 `GPTWork/release-queue-portable-5a056db-20261128-050539/verification.json`。

### 前一版 de319eb

`GPTWork/release-win-x64-dc388a3f01e3/AbaqusTools/AbaqusTools.WinUI.exe` 来自干净提交 `de319eb788291bebe8560cace72b0d73266eba40`，包含整组补索引、未确认参数恢复和首次启动优化。1697 个文件逐项核对，清单 SHA256 为 `88798ccc496a8a6990d14853fdc86ccb1dedd778f029230b8eeb0ed87ec9e576`。包内后台与正式客户端验证回执为 `GPTWork/release-queue-portable-de319eb-20261128-043326/verification.json`。

### 历史版本 c847e05

`c847e05` 的免安装入口为 `GPTWork/release-win-x64-af10c900a70a/AbaqusTools/AbaqusTools.WinUI.exe`。应用和随包后台来自干净提交 `c847e05206b7e906b99062eeda3fe9ac9edb0070`，包含整组结果补索引及未确认提取参数恢复。1697 个文件逐一校验，清单 SHA256 为 `6014f76273b8cc50d9921483844dbaf0279b66ae8933dde25f7012996083c13b`。数字框样式资源与前一版相同，SHA256 为 `58592d0a249a20113f5b31ed152a8778b4fceebdc9a8c46e768374b169732cd1`。包内资源、冻结后台、正式客户端队列读写和安全关闭回执在 `GPTWork/release-queue-portable-c847e05-20261128-032628/verification.json`。[用户操作](../repowiki/postprocessor.md)

### 前一版 a20e35d

`a20e35d` 的免安装入口为 `GPTWork/release-win-x64-3f6c82f499dd/AbaqusTools/AbaqusTools.WinUI.exe`。本版含队列自动刷新及历史库启动修复。1697 个文件逐项校验，发布清单 SHA256 为 `6d294fc66fd9acfb93d13d68ea1646a0b94cecd99287ad54f29c28178fc38dc5`。正式 C# 客户端与包内后台完成读写及空闲关闭检查，默认读取、无等待读取在空闲时返回相同的两条正式作业。完整回执为 `GPTWork/release-queue-portable-a20e35d-20261128-024839/verification.json`。

### 前一版 850f753

免安装入口为 `GPTWork/release-win-x64-d76d5340404a/AbaqusTools/AbaqusTools.WinUI.exe`。应用和安装器均来自干净提交 `850f75314d48692549e0316b6bfa7cc54f58b92e`。本版包含 SSH 主机密钥更换时的指纹确认、大结果目录浏览的内存优化和重启动依赖编辑修复。1697 个文件已逐项校验，发布清单 SHA256 为 `0423c4a350227f15623692b4fcdee3e219071d5171b677b5a9e5851a9465d5af`，目录包回执为 `GPTWork/release-queue-portable-850f753-20261128-013239/verification.json`。

同一负载的安装程序 SHA256 为 `ee8ad45b2464f0d9ca8c6b9c8f44f1a01ed866e9dfbb5643fdf09a8c5f68ee45`。测试标识的中文向导、从 `3ff3fa2` 升级及卸载均已实际验证，三份安装日志均无异常或抑制弹窗。测试身份、数据保留范围及独立目标机的待验条件见[当前安装候选](INSTALLATION.md)。

上一版 `3ff3fa2` 的目录包回执为 `GPTWork/release-queue-portable-3ff3fa2-20261128-011319/verification.json`。同版原生后处理页对产品自带 2021 教程 ODB 的取消、升级、备份与 2025 只读数值复核见[旧版 ODB 升级说明](../03-features/POSTPROCESSING.md)。

### 上一免安装版 c4bbe73 与修正版安装器

`c4bbe7314bd53753fd31e5063e59b851b1434ae8` 的免安装入口为 `GPTWork/release-win-x64-b3de1167dc27/AbaqusTools/AbaqusTools.WinUI.exe`。该包包含浮动通知、左减右加的浅底数字键、队列编辑和无索引结果浏览。1697 项清单文件逐一核对大小和 SHA256，16 个 XBF、应用 PRI 和主 DLL 与本次编译输出一致。冻结后台依赖、正式客户端启动和关闭、队列目录编辑及失效选择回滚通过。回执为 `GPTWork/release-queue-portable-c4bbe73-20261128-004448/verification.json`，发布清单 SHA256 为 `0eedc41cec45e545cd5acdc6d3abbd47f0251f39e7c1929e5d34152a28c8459d`。

同负载安装候选使用修复后构建器 `648f5b4`，正式安装程序 SHA256 为 `2f0a625e5a21a7dd11178f6af312fc6f372d5641a778758928fb818358eed247`。专用标识在中文向导中完成安装，并分别验证了旧版升级与卸载的 8 项检查。修正版向导和升级日志均无异常或被抑制的错误框。此前使用旧构建器的安装程序已撤回，原免安装版可继续使用。正式标识的安装和独立无开发环境机器仍待验收。[安装程序位置与实测范围](INSTALLATION.md)

### 上一安装候选 9d862b5

该目录包位于 `GPTWork/release-win-x64-d47edac3dd05/AbaqusTools`。此版本包含队列表格行列线、手册中的明暗主题示例及缺少混凝土损伤场时的提取修复。清单含 1694 条文件记录，其 SHA256 为 `c5c09bd897e97adb52aaddc114d3ea5d7ca56918edf4a6c4d7f0dd3705d0d677`。[Windows 安装候选](INSTALLATION.md)

本次对照了随包的 19 个 Abaqus worker 与源码，以及工程验收时的 9 份生产输入摘要。15 个编译页面资源与原生验收版本相同，冻结后台通过 7 项依赖检查，正式客户端可读取队列历史并正常退出。逐文件结果为 `GPTWork/release-damage-9d862b5-20261127/verification.json`。目录包的后台还实际调用 Abaqus/CAE 完成 GJA 工程 B 组的 `Pile_Gra` 两帧提取。两份数值 CSV 与源码版逐字节一致。[出图与数值验收](../08-handoff/ACTIVE_TASKS/TASK-001-postprocessing.md)

### 上一候选 98d1bc7

目录为 `GPTWork/release-win-x64-1fcb773bec3c/AbaqusTools`，包含对比组执行顺序和历史作业的远端文件修复。

清单内 1692 个文件均已逐项校验，清单自身 SHA256 为 `de052ed24a863127fb44316e8d3233422d9c3612684e914340514ad66c4b090d`。15 个编译界面文件与原生验收资源一致。124 个界面源文件中，远端目录弹窗与其单独复测的源码一致，其余与对比组排序验收源码一致。包内后台通过 7 项依赖检查并核对 19 个 worker 脚本。客户端实际读取了资源以及部分完成、已取消的分组队列历史，随后正常关闭后台。完整回执为 `GPTWork/release-group-order-98d1bc7-20261127/verification.json`。

11 月 25 日运行项目 Python 测试集，1131 个常规用例和 9 个子测试通过。单独运行的 Windows 原生 Qt 主窗口启动用例也通过，两份报告均为零失败、零错误、零跳过。JUnit 回执分别为 `GPTWork/scoped-postprocess-20261124/regression-20261125-003422/results.xml` 与 `GPTWork/job-output-origin-20261125/native-qt.xml`。专用测试标识的升级和数据保留结果见[安装实测](INSTALLATION.md)。

### 历史候选

`1fc22fd` 的目录包为 `GPTWork/release-win-x64-9f04c1da2255/AbaqusTools`，对应回执为 `GPTWork/release-scoped-1fc22fd-20261125/verification.json`。该版包含多模型提取参数对照、预建分组、精确出图范围及手工合并受理后的停止按钮。

`4d55265` 首次包含多模型对照及空组，目录 `GPTWork/release-win-x64-397d70dbcf93/AbaqusTools`。其独立回执位于 `GPTWork/release-parameter-comparison-4d55265-20261124/verification.json`。`39564cd` 增加确切运行范围，目录 `GPTWork/release-win-x64-b92a31121560/AbaqusTools`，回执为 `GPTWork/release-scoped-39564cd-20261124/verification.json`。

`b85c24b` 的分组队列目录包为 `GPTWork/release-win-x64-b4a1453081df/AbaqusTools`，对应回执为 `GPTWork/release-group-queue-b85c24b-20261124/verification.json`。以下包名和回执均对应各自的历史版本。

2026-11-24 从干净提交 `ee1f79f5fa1fb6d3cd66cf783d042a734845c4ba` 生成 `GPTWork/release-win-x64-15bec5c3e691/AbaqusTools`。它包含两张队列表的对齐与浅色行列线、重启动依赖校验、ODB 合并执行修复和已发布结果的目录选择。清单 1691 个文件的大小及 SHA256 全部匹配，清单 SHA256 为 `7b78c1919b9b9f1d454659a74eed6ccb1efb4cadf0843303c57e733478388bf5`。

检查覆盖 19 个 Abaqus worker 和 16 项 WinUI 资源，队列表格和作业队列等 6 项 XBF 与联合开发版相同。C# 客户端实际启动冻结后台、读取资源及队列，验证 GPU/精度预览、入队与复位，空闲退出成功。7 项依赖检查及摘要见 `GPTWork/release-chain-navigation-ee1f79f-20261124/verification.json`。[安装候选](INSTALLATION.md)

早期候选 `51cc69f` 已在本机验证安装、升级、卸载与数据保留，历史回执为 `GPTWork/installer-lifecycle-f59eb537070a/verification.json`。当次升级目标 `ee1f79f` 的测试标识安装情况见[安装说明](INSTALLATION.md)。

## 应用资源发布门槛（2026-11-18）

真实目录包启动发现既有 `dotnet publish` 没有收集本应用的 XBF 和 PRI，主窗口加载报 `Cannot locate resource from 'ms-appx:///MainWindow.xaml'`，退出 `0xc000027b`。旧目录/安装候选的摘要、依赖、后台和安装生命周期通过只证明这些范围，**不证明原生程序能启动**。缺少应用资源的旧候选保留追溯，撤出可运行候选；准确新入口见当前状态。

`winui/AbaqusTools.WinUI/AbaqusTools.WinUI.csproj` 的 `PublishWorkbenchXamlResources` 在 `ComputeFilesToPublish` 后把 SDK 本次生成的 `GeneratedXamlDest` 与应用 PRI 加入发布列表，保持相对目录；源编译资源缺失即失败，不用历史输出目录的宽泛通配复制。`packaging/build_release.py` 在生成清单前检查资源，`packaging/build_installer.py` / `verify_winui_resources` 在接受负载时再次检查。检查覆盖根目录、Pages 和 Controls 当前 XAML 对应的 XBF 及 `AbaqusTools.WinUI.pri`，在本候选中共 16 个。空文件或遗漏资源会导致构建失败。新增 XAML 若放到其他目录，须同时扩展发布门槛和功能索引。

`tests/common/test_installer_manifest.py` 覆盖主窗口、页面、数字控件与 PRI 的缺失/空文件，且证明旧库存读取模式不能生成缺资源安装器。清单检查不是资源语义/原生启动证明；最终候选仍须从实际发布目录启动，核对包内后台、草稿和退出。

升级验收旧测试安装器时可显式使用 `packaging/verify_installer.py ... --legacy-old`：只允许旧负载按其历史清单核对，用来验证从缺资源旧候选升级；新负载始终通过完整门槛。报告记录 `legacyOldInventoryOnly=true`，不称旧负载具备完整界面资源，也不能用此开关构建新安装器。

F026 已新增按用户安装、独立版本目录、活动任务拒绝、标准卸载及全摘要检查。安装器与使用步骤见[安装说明](INSTALLATION.md)；目录包仍是应用负载，安装器源码与负载源码分别记账。下方旧日期记录中的“没有安装程序”为当时状态。当前正式标识候选的准确产物见[当前状态](../08-handoff/CURRENT_STATUS.md)，不能把测试标识安装器交付用户。

本页说明如何构建和验证完整目录包。**当前候选路径与准确源码提交只以 [当前状态](../08-handoff/CURRENT_STATUS.md) 为准**；正式交付需要复制整个目录，不能单独复制exe。无开发环境目标机、原生业务页面、真实SSH/MPI及工程负载仍有待验项，候选包不等于正式安装版。Abaqus及许可证由目标机提供，不随软件分发。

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

## 11 月 18 日批量恢复候选

上一轮本地目录为 `GPTWork/release-win-x64-6cbfd68f63f6/AbaqusTools`，来源干净提交 `9f5ff64`，含 F012 后台批量计划与恢复。用户账户完成 1647 文件/19 worker 核对、两次冻结后台启动去重、正式主机启动/API/退出及包内诊断。回执与准确边界见 [TASK-002](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md)。本轮尚无新 ZIP、二进制 GitHub Release 或无开发环境目标机器验收；源码推送被自动审批拦截，等待具体远端授权。旧窗口需正常退出后才可使用新目录，不能强制终止用户正在运行的任务。


### 11 月 18 日退出保护候选

前一阶段完整目录为 `GPTWork/release-win-x64-b53b0f4ca2b4/AbaqusTools`，来源干净提交 `aa0420f`，新增九类受管工作及线程收尾的退出保护，保留 GIF 两种播放模式和读取目录按钮修正。用户账户核对 1648 文件/19 worker，正式主机启动、资源/队列 API、安全退出与包内依赖检查通过。冻结任务检查使用隔离等待命令，证明运行中与停止调度后的收尾均阻止后台退出，结束后退出预留拒绝新任务；没有运行 Abaqus 或真实 SSH。准确回执与两次验收脚本失败记录见 [TASK-002](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md)。

新包尚未完成原生业务页和无开发环境目标机器验收；没有覆盖仍打开的旧程序，也没有发布新 ZIP、安装程序或二进制 Release。GitHub 源码推送仍等待具体远端确认。

F028 提交参数的冻结验证：正式 C# 主机 `--launch-bundle <完整目录> <GPTWork隔离数据> --execution-options`，在包内后台执行预览、入队、旧式编辑保留和明确撤销参数，再核对正常退出；只保存微小 INP 夹具，不启动求解。实际本机/远端 Windows 参数回显由 `tests/control_plane/test_execution_options.py` 单独验证。

### 11 月 18 日连接状态响应候选

该阶段完整目录 `GPTWork/release-win-x64-f4d22485d254/AbaqusTools`，干净来源 `6890ffa`，包含 F008 慢通信期间的连接视图和错误显示修正。用户账户核对 1658 文件/19 worker，通过包内依赖、正式客户端启动/API/退出，以及冻结状态接口和两次启动的配置恢复。准确回执见 [验收记录](../06-testing/VALIDATION.md)；慢通信由源码隔离夹具验证，没有进行真实 SSH/原生点击。旧候选保持原样，未发布本轮 ZIP/安装程序/二进制 Release；包内文档是构建时快照，最终回执在源码仓库补记。


## 历史候选记录（仅供追溯）

以下段落保留原阶段记录；其中的“最新”只指当时阶段，不作为当前下载入口。

提醒补发候选为 `GPTWork/release-win-x64-10aba0ad350a/AbaqusTools`（干净e31a358），1662文件/19worker、依赖/正式主机、新提醒补发与原归档恢复真实进程验证通过。`packaging/verify_archive_notifications.py <完整目录或--source> <ControlPlaneHost.Tests.exe>` 只中断自己的微型生产者，清除夹具队列后核对正式客户端补发/已读和第二次重启，证据见[当前状态](../08-handoff/CURRENT_STATUS.md)。以下8791f815c891为前一归档恢复候选，保留原记录。

上一阶段已验证的目录为 `GPTWork/release-win-x64-8791f815c891/AbaqusTools`，干净源码6cb343d，1662文件/19worker、依赖、正式主机及归档中断恢复通过。前一89d3b6ab518e候选的状态读取超时和修正证据保留，详见[当前状态](../08-handoff/CURRENT_STATUS.md)及[验收记录](../06-testing/VALIDATION.md)。原生业务页面、跨卷大文件与目标机未验收，不是正式安装版。

当前产物为 Windows x64 完整目录候选。必须复制整个目录；无开发环境机器验收和正式安装包评审仍需完成。Abaqus 本身和许可证由目标机器提供，不随本软件分发。

F028 当时的目录为 `GPTWork/release-win-x64-d1ad1556cf70/AbaqusTools`（干净 `35b2372`），1658 文件/19 worker、依赖及正式主机冻结参数流程验证通过；前一阶段 F027 的冻结通知证据保留。原生窗口和真实环境仍待验收，完整回执见 TASK-002。

提醒冻结验证使用项目解释器运行 `packaging/verify_local_memory.py --bundle <完整AbaqusTools目录> --notifications --host-client <当前C#主机测试DLL>`。它只在 GPTWork 创建隔离数据，实际启动两次包内后台及 96 MiB 等待 helper；验证两次取消提醒、已读确认、冷启动恢复和新的执行身份，不启动 Abaqus 或连接 SSH。后台、helper、连接文件必须确认结束/移除，保存 verification.json；不能以它代替原生弹层与真实求解验收。

该阶段目录为 **`GPTWork/release-win-x64-b2bb97c3929a/AbaqusTools`**（干净 `11ee6ff`），加入远端完成证据/稳定确认及日志去重，保留内存和此前界面修正。用户账户 1654 文件/19 worker 的完整清单、依赖探针和正式主机启动/API/退出通过。50 项相关检查含生产 PowerShell 本机夹具，不代表真实 SSH/远端求解或原生交互验收。以下是前阶段包记录，最终回执见 [TASK-002](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md)。

11 月 18 日该阶段目录为 `GPTWork/release-win-x64-5a09eb59688b/AbaqusTools`，干净来源 `a4e8212`，包含本机内存观测/历史估计，以及共享调度、关闭/草稿、GIF 与读取按钮修正。用户账户核对 1653 文件/19 worker、依赖和正式主机启动/API/退出通过；冻结包实际 96 MiB helper 的两次后台启动、PID/创建时间/内存、历史恢复、明确重新排队及安全退出通过，详见 [TASK-002](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md)。没有调用求解，原生业务和目标机器仍未验收，旧候选保留。包内文档为构建时快照，最终验证回执补记于仓库。
