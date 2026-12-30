# Windows 安装、升级与卸载（F026）

[安装、升级与卸载步骤](#使用) · [数据与失败处理](#数据与失败处理) · [新电脑自检](../repowiki/user-guide.md#在新电脑上检查工作台) · [开发者构建与核验](#构建与核验)

## 开发机候选包 35a919c

2026-12-30，未签名安装候选为 `GPTWork/installer-win-x64-7047b97fb097/AbaqusTools-0.1.0-win-x64-setup.exe`，127,667,543 字节。SHA-256 为 `af616490fa80cc5ecbd078a16342dcd8445676bada8929cda5d2cb9545699167`。已核对[目录包来源](RELEASE.md#开发机候选包-35a919c)和安装文件摘要，未使用正式标识安装。

开发机用隔离标识 `57229e89e534` 从 888fe59 升级至 35a919c，两份测试构建目录为 `GPTWork/installer-win-x64-6f7dfba7dcad` 及 `GPTWork/installer-win-x64-9fdeae03391e`。9 项检查通过，含目录保护、占用保护、升级、八页打开、正常退出和卸载。升级前 2 份、卸载前 15 份隔离用户数据的摘要保持一致。无新求解、强制清理、残留注册项或所属进程。见 `GPTWork/installer-lifecycle-b8b667a768e7/verification.json`。独立无开发工具机器仍待验证。

## 开发机候选包 888fe59

2026-12-30，[目录包](RELEASE.md#开发机候选包-888fe59)对应的未签名安装候选为 `GPTWork/installer-win-x64-cea3d08e3e03/AbaqusTools-0.1.0-win-x64-setup.exe`，127,663,897 字节，SHA-256 为 `aad08e9cbff3cbedd45eeeca5919939c301a07594441d870d0acbf883c044213`。正式标识包已核对文件和摘要，未安装。

开发机用隔离标识 `57229e89e534` 和测试包 `GPTWork/installer-win-x64-92cffc595fdc`、`GPTWork/installer-win-x64-6f7dfba7dcad` 从 254e2b2 升级至 888fe59。外部目录和联接保护、占用保护、安装、升级、宿主、八页启动、退出及卸载等 9 步通过。升级前 2 份、卸载前 15 份用户数据摘要均保留，无启动求解、强制清理、残留注册项或所属进程。见 `GPTWork/installer-lifecycle-df48ca055c05/verification.json`。仍需独立无开发工具的 Windows 机器复验。

## 开发机候选包 254e2b2

2026-12-30，基于[目录包](RELEASE.md#开发机候选包-254e2b2)构建的未签名安装候选为 `GPTWork/installer-win-x64-764cceca41c9/AbaqusTools-0.1.0-win-x64-setup.exe`，127,656,696 字节，SHA-256 为 `5a330abfddcbb2184ee3e9faee9f3e1d72b82e10afb08de5771791be9240f6bc`。该正式标识候选只核对文件和摘要，未安装。

开发机用独立测试标识 `57229e89e534` 从 1fcd866 升级至 254e2b2，测试包分别位于 `GPTWork/installer-win-x64-68bfe710c9f4` 和 `GPTWork/installer-win-x64-92cffc595fdc`。拒绝外部目录和联接、占用保护、负载摘要、升级、安装后宿主与八页启动、正常退出及卸载等 9 步通过。升级前 2 份用户数据、卸载前 15 份用户数据逐一校验保留。无求解、强制清理、注册项或测试进程残留。见 `GPTWork/installer-lifecycle-dccbfc133261/verification.json`。独立无开发工具 Windows 仍待验收。

## 开发机候选包 1fcd866

2026-12-30，[目录包](RELEASE.md#开发机候选包-1fcd866)对应的未签名安装候选为 `GPTWork/installer-win-x64-9570e8c1fe72/AbaqusTools-0.1.0-win-x64-setup.exe`，127,649,805 字节，SHA-256 为 `fc7a0d0af3056d62e65a7d448163ef57f5e2ddcf3992df6be66736b46e6002e5`。正式标识包只构建、核对文件和摘要，未执行安装。

开发机在 G 盘用独立测试标识 `57229e89e534` 从 2f7dcbb 升级至 1fcd866，测试包目录分别为 `GPTWork/installer-win-x64-3eda4e19518a` 和 `GPTWork/installer-win-x64-68bfe710c9f4`。9 步均通过，包括拒绝外部目录和联接、占用时保护、文件摘要、宿主和八页启动、退出及卸载。升级前 2 份、卸载前 15 份用户数据的摘要均保留。未启动求解，无强制清理，无注册项或测试进程残留。见 `GPTWork/installer-lifecycle-ed53d75b49c4/verification.json`。独立新机器仍待验收。

## 开发机候选包 2f7dcbb

2026-12-30，[目录包](RELEASE.md#开发机候选包-2f7dcbb)对应的未签名安装候选为 `GPTWork/installer-win-x64-a5514c1aa702/AbaqusTools-0.1.0-win-x64-setup.exe`，127,639,446 字节，SHA-256 为 `cfc75743831b324c1a3f83c9928d1136fbb361378b8026f445b9484df5222024`。仅核对正式标识包的编译与摘要，未用它覆盖正式安装。

开发机以测试标识 `57229e89e534` 从 9db0cff 升级至 2f7dcbb，两个安装程序目录依次为 `GPTWork/installer-win-x64-9d004b509caf` 和 `GPTWork/installer-win-x64-3eda4e19518a`。9 项检查通过，包括外部目录与联接拦截、使用中拒绝升级和卸载、安装内容、宿主启动、八页打开与关闭、卸载和数据保留。升级前 2 份、卸载前 15 份用户文件均保留原摘要。未启动求解，无强制清理和进程残留。回执见 `GPTWork/installer-lifecycle-bfb3ec98a116/verification.json`。仍需独立 Windows 环境验收。

## 开发机候选包 9db0cff

2026-12-30，[目录包](RELEASE.md#开发机候选包-9db0cff)的未签名候选为 `GPTWork/installer-win-x64-65019d44f8c2/AbaqusTools-0.1.0-win-x64-setup.exe`，127,634,346 字节，SHA-256 为 `82ef7bc363b2f19da28201f96f1912fd9ba086be55abb806c296d3230e8c4334`。未安装正式标识包。

仅使用隔离测试标识 `57229e89e534` 从 4826f5d（`703068c30906`）升级至 9db0cff（`9d004b509caf`）。64 项宿主检查及 9 项安装流程通过。升级前 2 份、卸载前 15 份测试用户文件摘要均保持一致。核对安装目录 1,708 个文件及八页启动，前后台正常退出，无强制清理、注册或进程残留。记录见 `GPTWork/installer-lifecycle-0b3282c724bf/verification.json` 的 `desktopReceipt`。未启动求解，独立干净 Windows 仍待验。

## 开发机候选包 4826f5d

2026-12-30，[目录包](RELEASE.md#开发机候选包-4826f5d)的未签名候选为 `GPTWork/installer-win-x64-1debc6b1bb5b/AbaqusTools-0.1.0-win-x64-setup.exe`，127,628,192 字节，SHA-256 为 `c7855caaf92506df1cfad8c300a6d38b41c6cae2b776e1f87cbfbb28f08b5309`。未安装正式标识包。

仅使用隔离测试标识 `57229e89e534` 从 95ee74d（`e4a3dfc11eb4`）升级至 4826f5d（`703068c30906`）。64 项宿主检查及 9 项安装流程通过。升级前 2 份、卸载前 15 份测试用户文件摘要均保持一致。核对安装目录 1,708 个文件及八页启动，前后台正常退出，无强制清理、注册或进程残留。记录见 `GPTWork/installer-lifecycle-7af83efc11ae/verification.json` 的 `desktopReceipt`。未启动求解，独立干净 Windows 仍待验。

## 开发机候选包 95ee74d

2026-12-30，[目录包](RELEASE.md#开发机候选包-95ee74d)的未签名安装候选为 `GPTWork/installer-win-x64-f0e5259bcc4a/AbaqusTools-0.1.0-win-x64-setup.exe`，127,621,633 字节，SHA-256 为 `511f3e31f65a65804dfc52fa4bb36ca4e31f2074936e6906f46bf96a9d92c75a`。未安装正式标识包。

专用标识 `57229e89e534` 从 87a45e8（`9f8936bcbaf5`）升级到 95ee74d（`e4a3dfc11eb4`）。64 项宿主检查及 9 项安装流程通过。升级前 2 份、卸载前 15 份隔离用户文件的 SHA-256 保持一致。核对 1,708 个文件、桌面八页启动与正常退出。测试未强制清理进程，无测试注册和自有进程残留。记录见 `GPTWork/installer-lifecycle-7a9f732e56ed/verification.json` 及其 `desktopReceipt`。未启动求解，未验证独立干净 Windows。

## 开发机候选包 87a45e8

2026-12-30，[目录包](RELEASE.md#开发机候选包-87a45e8)对应的未签名安装候选为 `GPTWork/installer-win-x64-3f2f5824f2a7/AbaqusTools-0.1.0-win-x64-setup.exe`，127,618,033 字节，SHA-256 为 `74de4016dc96a26ebeab4d90ee9843b9f4b672de4ac80aea5904892454b9f9d8`。未安装正式标识包。

专用标识 `57229e89e534` 从 ab337e1（`21ff1991a04f`）升级到 87a45e8（`9f8936bcbaf5`）。64 项宿主检查及 9 项安装流程通过。升级前 2 份、卸载前 15 份隔离用户文件的 SHA-256 保持一致。独立桌面检查核对 1,708 个文件和八页启动，前后台正常退出。没有强制终止、遗留进程或测试注册。记录在 `GPTWork/installer-lifecycle-c8adaadb5b53/verification.json` 和对应的 `desktopReceipt`。未启动求解，独立干净 Windows 仍待验证。

## 开发机候选包 ab337e1

2026-12-30，由[已核对的目录包](RELEASE.md#开发机候选包-ab337e1)生成未签名安装候选 `GPTWork/installer-win-x64-057f1aabc42c/AbaqusTools-0.1.0-win-x64-setup.exe`，127,612,157 字节，SHA-256 为 `b6664618eb8079b1f1f902d60e7aa0e639b0883e52cf37fe9e70c0a4ac0d1f32`。没有安装正式标识包。

隔离测试标识 `57229e89e534` 从 11e79d6（`0949e4003630`）升级到 ab337e1（`21ff1991a04f`）。64 项宿主检查和 9 项安装流程通过。开发机的独立检查核验 1,708 个文件，八个页面启动并正常退出。升级前 2 份、卸载前 15 份隔离用户文件均通过 SHA-256 比对。没有强制终止、遗留测试进程或注册。记录为 `GPTWork/installer-lifecycle-45f5c956c415/verification.json` 及其 `desktopReceipt`。未启动求解，独立干净 Windows 仍待验证。

## 开发机候选包 11e79d6

2026-12-30，[独立候选包](RELEASE.md#开发机候选包-11e79d6)对应未签名安装程序 `GPTWork/installer-win-x64-aaf4d03e1390/AbaqusTools-0.1.0-win-x64-setup.exe`。核对 127,606,295 字节，SHA-256 为 `e720e39f979c9f607ecc51669074b05672dd137362a70f55b8650bc4f6e4e74c`。未将正式标识包安装至用户目录。

专用测试标识 `57229e89e534` 从 a929b3b（`8276a8f9a025`）升级至 11e79d6（`0949e4003630`）。64 项宿主检查与 9 项安装流程通过，含运行期间保护、退出后升级、文件校验、卸载保留用户文件。独立检查复核 1,708 个文件和八页启动，升级前 2 份、卸载前 15 份隔离用户文件的 SHA-256 保持一致。前后台正常退出，没有强制清理、测试进程和注册残留。验收文件为 `GPTWork/installer-lifecycle-a5d6d66f9534/verification.json` 和其中的 `desktopReceipt`。本机未启动求解，未验证独立干净电脑。

## 开发机候选包 a929b3b

2026-12-30，[目录包 a929b3b](RELEASE.md#开发机候选包-a929b3b)的未签名安装候选为 `GPTWork/installer-win-x64-80f402025e5e/AbaqusTools-0.1.0-win-x64-setup.exe`，127,598,542 字节。已验证 SHA-256 为 `4b027fce4ab44b3dea709161c4a6add05dc6cbf67a03b57b3d46e98b1265c1d2`。未安装正式标识版本。

使用专用测试标识 `57229e89e534`，在开发机 G 盘从 9126d8f（`07c9c9753ac8`）升级至 a929b3b（`8276a8f9a025`）。64 项宿主检查与 9 项安装流程通过。后台使用中阻止升级和卸载，正常退出后升级。随包检查核对 1,708 个文件，八页启动通过，前后台正常退出。升级前 2 份、卸载前 15 份测试用户文件均保留且摘要一致。没有强制清理、测试进程或卸载注册残留，未启动求解。记录见 `GPTWork/installer-lifecycle-c90f3faff045/verification.json` 和其中的 `desktopReceipt`。仍需无开发环境的独立电脑验证。

## 开发机候选包 9126d8f

2026-12-30，[目录包 9126d8f](RELEASE.md#开发机候选包-9126d8f)的未签名安装候选位于 `GPTWork/installer-win-x64-79593bd4f9e3/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,592,018 字节，SHA-256 为 `5b7fa5d6fdb1361696ad9451f89a8faabde28807f8ded8a6d0f8b8e13d6c047a`。未安装正式标识版本。

开发机 G 盘使用独立测试标识 `57229e89e534`，由 505950b 的 `8f02c4faa8eb` 升级至 `07c9c9753ac8`。64 项宿主检查及 9 项安装流程通过。后台运行时拒绝升级和卸载，正常退出后升级，验证 1,708 个文件、随包 .NET、WinUI、Python 和 27 个扩展，八页均启动并正常退出。升级前 2 份、卸载前 15 份测试用户文件的摘要均保持一致。无强制清理、进程或注册残留。见 `GPTWork/installer-lifecycle-e3e17ea3e2da/verification.json` 及其 `desktopReceipt`。独立电脑仍待验收。

## 开发机候选包 505950b

2026-12-30，[目录包 505950b](RELEASE.md#开发机候选包-505950b)的未签名安装候选为 `GPTWork/installer-win-x64-01ebc6153036/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,583,468 字节。SHA-256 为 `a5164c156697f06ec21fed1ebb5c8cca14078e44d0e2d09d27331ff4d6541b89`。未用正式标识执行安装。

在开发机 G 盘以测试标识 `57229e89e534` 从 a9dcd91 的 `0eb52b09ca7c` 升级到 `8f02c4faa8eb`。64 项宿主检查及 9 项安装流程通过。后台运行时拒绝升级和卸载。正常关闭后完成升级，核对 1,708 个文件和随包 .NET、WinUI、Python 及 27 个扩展，八个原生页面均能启动和退出。升级前 2 份、卸载前 15 份测试用户文件均保留，摘要一致。未强制清理，测试进程及注册项均无残留。见 `GPTWork/installer-lifecycle-eec29cc720e6/verification.json` 及其 `desktopReceipt`。

## 开发机候选包 a9dcd91

2026-12-30，[目录包 a9dcd91](RELEASE.md#开发机候选包-a9dcd91)的未签名安装候选为 `GPTWork/installer-win-x64-c5e1783211f8/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,578,629 字节。SHA-256 为 `521d9c782723b1cac176e7c6cbecca3f89c9a987b934557a06289986929c91a1`。正式标识只构建，未安装。

开发机 G 盘使用独立测试标识，从 21dc4e9 的 `8c699367eebb` 升级至 `0eb52b09ca7c`。64 项宿主检查及 9 项安装流程通过。后台运行时拒绝升级及卸载，正常关闭后升级，核实 1,708 个文件、随包 .NET、WinUI、Python、27 个扩展及原生八页启动退出。升级前 2 份、卸载前 15 份测试用户文件全部保留且摘要一致。未强制清理，无测试进程及注册残留。回执见 `GPTWork/installer-lifecycle-bf1b18b9c9fd/verification.json` 和其中的 `desktopReceipt`。

## 开发机候选包 21dc4e9

2026-12-30，[目录包 21dc4e9](RELEASE.md#开发机候选包-21dc4e9)的未签名安装候选为 `GPTWork/installer-win-x64-25160f8e4726/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,571,708 字节。SHA-256 为 `a63e5f85f58206d03a2e753afaaaf105a61eb187dbf066a5efc3cc0161d88a30`。正式标识只构建，未安装。

开发机 G 盘独立测试标识从 27f493a 的 `1359aef290ca` 升级至 `8c699367eebb`。64 项宿主检查和 9 项安装流程通过。后台运行时会阻止升级及卸载。正常关闭后完成升级，验证 1,708 个文件、随包 .NET、WinUI、Python、27 个扩展和八页启动退出。升级前 2 份及卸载前 15 份测试用户文件均保留且摘要一致。无强制清理，无测试进程和注册残留。见 `GPTWork/installer-lifecycle-be5a1a65b9da/verification.json` 及其 `desktopReceipt`。

## 开发机候选包 27f493a

2026-12-30，[目录包 27f493a](RELEASE.md#开发机候选包-27f493a)的未签名安装候选为 `GPTWork/installer-win-x64-f55fb3714601/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,565,511 字节。SHA-256 为 `e6a3aae87768229e15923ab95069ba3f0ebcd2330f145e6b0c3455542a4b7353`。正式标识仅构建，未安装。

开发机 G 盘独立测试标识从 7ff55c6 的 `8cb027dc45f8` 升级到 `1359aef290ca`。64 项宿主检查与 9 项安装生命周期检查通过。运行中拒绝升级及卸载，正常退出后升级。安装后检查 1,708 个文件、随包 .NET、WinUI、Python 与 27 个扩展，七项自检和八页启动与退出均通过。升级前 2 份、卸载前 15 份隔离用户数据的摘要保留。未启动求解，未强制结束进程，无进程或注册残留。回执在 `GPTWork/installer-lifecycle-af2e65a02510/verification.json`，其中 `desktopReceipt` 指向八页检查报告。报告中的 `cleanMachine` 为 `not-assessed`。

## 开发机候选包 7ff55c6

2026-12-30，[目录包 7ff55c6](RELEASE.md#开发机候选包-7ff55c6)的未签名安装候选为 `GPTWork/installer-win-x64-81b4aa12b104/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,565,148 字节。SHA-256 为 `d400537137b465e7a3a7b4fa11e3440de3b19492bd87fa6b6e8b8b04d809b6d4`，正式标识未安装。

隔离测试标识从 dfa6d22 的 `ef17054e2c19` 升级到 `8cb027dc45f8`。64 项宿主检查和 9 项安装生命周期检查通过。运行中拒绝升级和卸载，关闭后可升级。随包运行库和 27 个 Python 扩展、八页启动及退出经核验。升级前 2 份、卸载前 15 份隔离用户数据摘要保留，未强制退出，无进程及注册残留。见 `GPTWork/installer-lifecycle-5ee1827506a1/verification.json`。

## 开发机候选包 dfa6d22

2026-12-30，[目录包 dfa6d22](RELEASE.md#开发机候选包-dfa6d22)的未签名安装候选位于 `GPTWork/installer-win-x64-b638f2761df5/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,560,571 字节。SHA-256 为 `be10f5afda02ce3fffd59e6f1947c7ca4c795fe6462eb4ded7500c54c16c522d`，正式标识未安装。

隔离测试标识从 567d466 的 `1bad6d390834` 升级到 `ef17054e2c19`。64 项宿主检查和 9 项安装生命周期检查通过。运行中拒绝升级和卸载，关闭后升级通过。核对随包运行库和 27 个 Python 扩展、八页启动及正常退出，升级前 2 份和卸载前 15 份用户数据摘要均保留，未强制退出，无进程及注册残留。见 `GPTWork/installer-lifecycle-9a5e0d8274ce/verification.json`。本机具备开发环境。

## 开发机候选包 567d466

2026-12-30，[目录包 567d466](RELEASE.md#开发机候选包-567d466)的未签名安装候选为 `GPTWork/installer-win-x64-8a2de046f2bf/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,554,005 字节。SHA-256 为 `03d0b73c650612cc4126bd7ae9a690f677f178b91cbba8056dca40b72b4f31ad`。正式标识仅构建，未安装。

开发机 G 盘使用独立测试标识从 8e073e8 的 `21779e5cb0d2` 升级至 fa67099 的 `8636d62e2284`，另从 fa67099 升级至 567d466 的 `1bad6d390834`。两轮分别通过 64 项宿主检查及 9 项安装生命周期检查。运行中拒绝升级及卸载，正常关闭后升级。已核对新文件、安装后八页启动与退出。各轮升级前 2 份、卸载前 15 份隔离用户数据摘要保持一致，未启动求解，无强制清理、进程或注册残留。回执为 `GPTWork/installer-lifecycle-1e9b2cd4148a/verification.json` 和 `GPTWork/installer-lifecycle-868987845a29/verification.json`。独立 Windows、签名与正式标识安装仍待核对。

## 开发机候选包 8e073e8

2026-12-30，[目录包 8e073e8](RELEASE.md#开发机候选包-8e073e8)的未签名候选程序为 `GPTWork/installer-win-x64-43c5e9d31753/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,542,601 字节，SHA-256 为 `fe26259538a8db28d8a88ec3fdb6b56ef743885c98df1d0dc489b1dfeb418361`。仅生成候选文件，未安装正式标识。

开发机 G 盘使用独立测试标识，从 63a1d91 的 `installer-win-x64-dc09ac308e2e` 升级至 da5a41c 的 `installer-win-x64-8694d33bc712`，另从 da5a41c 升级至 8e073e8 的 `installer-win-x64-21779e5cb0d2`。两次分别通过 64 项宿主检查及 9 项生命周期检查，覆盖运行中保护、文件核对、八页启动、关闭、升级与卸载。升级前 2 份、卸载前 15 份隔离数据摘要均保持一致。未启动求解，无强制清理、进程或注册残留。回执为 `GPTWork/installer-lifecycle-93119f0302d8/verification.json` 与 `GPTWork/installer-lifecycle-b5e511cd807a/verification.json`。独立净机、正式标识与签名仍待核对。

## 开发机候选包 63a1d91

2026-12-30，[目录包 63a1d91](RELEASE.md#开发机候选包-63a1d91)的未签名安装程序为 `GPTWork/installer-win-x64-79e608fd82a6/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,535,816 字节。SHA-256 为 `db412031df8064065033f0841a518e72027c0506385b5f349568aaa964683b3c`。未安装正式标识。

在开发机 G 盘用独立测试标识从 2467d8a 的 `installer-win-x64-fd78c7e65ae3` 升级至 `installer-win-x64-dc09ac308e2e`。64 项宿主检查与 9 项生命周期检查通过，涉及目录及运行中保护、文件校验、升级、接口和桌面八页启动、关闭与卸载。升级前 2 份、卸载前 15 份隔离用户数据的摘要保持一致。未启动求解，未强制清理，无测试进程及注册项残留。见 `GPTWork/installer-lifecycle-6c08d04938fb/verification.json`。独立净机、正式标识与签名仍需另验。

## 开发机候选包 2467d8a

2026-12-30，[目录包 2467d8a](RELEASE.md#开发机候选包-2467d8a)生成的未签名程序为 `GPTWork/installer-win-x64-0381bf83f112/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,534,242 字节，SHA-256 为 `4df1e90253580a58fc254e6f863161373944ded3d82ba977af6586ad565407e2`。未安装正式标识。

以独立测试标识在 G 盘从 00558e7 的 `installer-win-x64-cddc789fe66f` 升级至 `installer-win-x64-fd78c7e65ae3`。64 项宿主预检、9 项安装检查通过，覆盖错误目录、运行中保护、安装、升级、八页启动、退出和卸载。升级前 2 份及卸载前 15 份隔离用户数据摘要保持一致。没有启动求解、强制清理或遗留进程和注册项。回执见 `GPTWork/installer-lifecycle-e288b46a6f6f/verification.json`。独立净机、正式标识和签名仍待验。

## 开发机候选包 00558e7

2026-12-30，[目录包 00558e7](RELEASE.md#开发机候选包-00558e7)的未签名安装程序为 `GPTWork/installer-win-x64-83e75b023a3d/AbaqusTools-0.1.0-win-x64-setup.exe`，共 127,526,548 字节，SHA-256 为 `e9b980f9b3120eaff8bb67cf3c91411174e5ac5507224343d684fc5062d9bd9e`。正式标识未安装。

G 盘独立标识从 d2e7752 的 `installer-win-x64-7a4f4e5debbe` 升级至 00558e7 的 `installer-win-x64-cddc789fe66f`。64 项宿主预检与 9 项安装检查通过，含目录防护、运行中保护、程序清单、升级、接口、桌面八页及卸载。升级前 2 份、卸载前 15 份测试用户数据摘要不变。未启动求解或强制清理，无遗留测试进程或注册项。回执为 `GPTWork/installer-lifecycle-12c0f88cb8c1/verification.json`。尚需独立净机、正式标识与签名验收。

## 开发机候选包 d2e7752

2026-12-30，[目录包 d2e7752](RELEASE.md#开发机候选包-d2e7752)的未签名安装程序位于 `GPTWork/installer-win-x64-afff8f3e2631/AbaqusTools-0.1.0-win-x64-setup.exe`。大小为 127,521,321 字节，SHA-256 为 `f8c3b66197986290d329a4252cc92f1840571b3128368eb077a3fb5f47d0dbf4`。正式标识未安装。

G 盘隔离测试标识从 62de745 的 `installer-win-x64-d61ff16816fa` 升级至 d2e7752 的 `installer-win-x64-7a4f4e5debbe`。开发机宿主 64 项预检和 9 项安装检查通过。核对目录防护、运行中保护、清单与摘要、升级、接口、八页启动和卸载。升级前 2 份、卸载前 15 份隔离应用数据的摘要保留。没有启动求解、强制清理、残留进程或注册项。见 `GPTWork/installer-lifecycle-123d55bf85bf/verification.json`。独立无开发环境的 Windows、签名与正式标识尚未验收。

## 开发机候选包 62de745

2026-12-30，[目录包 62de745](RELEASE.md#开发机候选包-62de745)生成的未签名安装程序位于 `GPTWork/installer-win-x64-8a07e256fd40/AbaqusTools-0.1.0-win-x64-setup.exe`。大小为 127,511,197 字节，SHA-256 为 `b4bb191c95569e24a49e55990d5e60bdcec94b337727eab3a882cc33bcdbd5f3`。该文件仅在本地保留，未部署到正式标识。

开发机 G 盘隔离测试标识从 `installer-win-x64-3183bb571064` 的 9f69641 升级至 `installer-win-x64-d61ff16816fa` 的 62de745。宿主预检 64 项、安装验收 9 项通过，包括目标目录保护、文件清单、运行中保护、升级、接口、八页启动及卸载。升级前 2 份及卸载前 15 份隔离应用数据的摘要均保留。无强制清理、残留进程或注册项，未启动求解。见 `GPTWork/installer-lifecycle-2838f3d1b317/verification.json`。独立无开发环境 Windows、签名和正式标识仍待验。

## 开发机候选包 9f69641

2026-12-30，[目录包 9f69641](RELEASE.md#开发机候选包-9f69641)的未签名安装程序位于 `GPTWork/installer-win-x64-0d91fc8f0a66/AbaqusTools-0.1.0-win-x64-setup.exe`。大小为 127,501,842 字节，SHA-256 为 `104d52581ae5509fdac2157d206ec60b48fefd5b972e375b4b23203aa2b53499`。仅生成本地候选，未安装正式标识，未向 GitHub 上传安装文件。

开发机 G 盘中文隔离目录使用独立测试标识，从 `installer-win-x64-d2d8b9f0b878` 的 1d5655e 升级到 `installer-win-x64-3183bb571064` 的 9f69641。宿主预检 64 项和九项安装检查通过。核对了目录保护、清单、运行中的升级与卸载保护、升级、后台接口、桌面八页、卸载和数据保留。升级前 2 份及卸载前 15 份隔离数据的摘要均保持一致。没有启动求解，无强制清理、残留进程或注册项。记录见 `GPTWork/installer-lifecycle-a67957104420/verification.json`。未覆盖独立无开发工具的 Windows 或已签名的正式标识。

## 开发机候选包 1d5655e

2026-12-30，从[1d5655e 目录包](RELEASE.md#开发机候选包-1d5655e)生成未签名候选 `GPTWork/installer-win-x64-ce09418a0523/AbaqusTools-0.1.0-win-x64-setup.exe`，127,497,700 字节，SHA-256 为 `a703a5e7b87826cffd1fa95e3a76810085bdb6897abdabb5dcd7cdab986e69ed`。未安装正式标识，未上传二进制文件。

在 G 盘中文目录用独立测试标识，从 90de91e 的 `installer-win-x64-bb4eabb756a9` 升级到 `installer-win-x64-d2d8b9f0b878`。64 项宿主预检和九项安装检查均通过，涵盖外来目录和路径重定向保护、包内文件、运行中保护、升级、后台接口、原生八页和卸载。升级前 2 份、卸载前 15 份隔离数据均通过摘要校验。未启动求解，无强制清理、残留进程或注册项。记录见 `GPTWork/installer-lifecycle-48aee46fe2c0/verification.json`。正式签名及无开发环境的独立 Windows 仍待验证。

## 开发机候选包 90de91e

2026-12-30，从[90de91e 目录包](RELEASE.md#开发机候选包-90de91e)生成本地未签名候选 `GPTWork/installer-win-x64-6c83d22ac941/AbaqusTools-0.1.0-win-x64-setup.exe`，127,486,900 字节，SHA-256 为 `7de14af2e6bb43eaa72654a423d8cede70872271d64b63db9dc9a421e8522b30`。未安装正式标识，未上传二进制文件。

在 G 盘中文目录用独立测试标识，从 a50e9ce 的 `installer-win-x64-15abe719d8ed` 升级到 `installer-win-x64-bb4eabb756a9`。九项通过，包括外来目录及重定向保护、安装文件核对、活动进程保护、升级、后台 API、桌面八页和卸载。升级前的 2 份、卸载前的 15 份测试数据均通过摘要校验。未启动求解，无强制清理、残留进程或注册信息。验收记录为 `GPTWork/installer-lifecycle-9509e74661a7/verification.json`。净机和正式签名升级另验。

## 开发机候选包 a50e9ce

2026-12-30，使用 [a50e9ce 目录包](RELEASE.md#开发机候选包-a50e9ce)生成本地未签名候选 `GPTWork/installer-win-x64-9466314295f6/AbaqusTools-0.1.0-win-x64-setup.exe`，127,479,391 字节，SHA-256 为 `5125aff636e2ceed15f7ae4921b1f6627ab056c233f3538d704f190c1b585850`。未安装正式标识，也未上传二进制文件。

在 G 盘中文目录使用独立测试标识，从 86f78a0 的 `installer-win-x64-28b3becd23db` 升级至 `installer-win-x64-15abe719d8ed`。九项均通过，覆盖外来目录和重定向保护、全部安装文件、活动进程保护、升级、后台 API、八页启动、卸载和数据保留。升级前 2 份、卸载前 15 份测试数据摘要核对一致。无强制清理、残留进程或注册项。回执为 `GPTWork/installer-lifecycle-4939f4c2dc92/verification.json`。净机与正式签名升级仍待验收。

## 开发机候选包 86f78a0

2026-12-30，[86f78a0 目录版](RELEASE.md#开发机候选包-86f78a0)的未签名候选文件为 `GPTWork/installer-win-x64-f7ac41e954dc/AbaqusTools-0.1.0-win-x64-setup.exe`。大小 127,470,073 字节，SHA-256 为 `8584fce5386bb42f60174a1bf85c380b51dd4ec9a6a4d4e95d61dbc32045feaf`。未安装正式标识，未上传二进制文件。

使用独立测试标识从 fecf3eb 的 `installer-win-x64-efcaeb922a9c` 升级至 `installer-win-x64-28b3becd23db`。九项均通过，包含外来目录和重定向保护、安装后摘要、活动进程保护、升级、后台 API、八页启动、卸载和数据保留。升级前 2 份、卸载前 15 份用户数据的摘要均保持一致。无强制清理、残留进程或注册项。回执为 `GPTWork/installer-lifecycle-62562ca93bbc/verification.json`。独立净机、签名和正式标识升级仍待验证。

## 开发机候选包 fecf3eb

2026-12-30，[fecf3eb 目录版](RELEASE.md#开发机候选包-fecf3eb)的正式标识文件为 `GPTWork/installer-win-x64-c596546c05f8/AbaqusTools-0.1.0-win-x64-setup.exe`。大小 127,466,420 字节，SHA-256 为 `c01331243fbd4754b50fb7560278b04bbf6415120ea890bfa347658797114abd`。这是开发机上的未签名候选文件。未安装正式标识，未上传二进制文件。

测试使用独立标识，从 1d0a5ee 的 `installer-win-x64-4027ee4b0e64` 升级到 `installer-win-x64-efcaeb922a9c`。核对外来目录与重定向保护、安装、活动进程保护、升级、后台 API、安装后八页启动及退出、卸载和用户数据保留，9 项通过。升级前 2 份、卸载前 15 份数据摘要保持一致。无强制清理、遗留注册项或进程。回执为 `GPTWork/installer-lifecycle-02b537a7cc36/verification.json`。独立净机、签名及正式标识升级待验。

## 开发机候选包 1d0a5ee

2026-12-30，[1d0a5ee 目录版](RELEASE.md#开发机候选包-1d0a5ee)的候选安装文件为 `GPTWork/installer-win-x64-c2d46112b119/AbaqusTools-0.1.0-win-x64-setup.exe`。大小为 127,459,077 字节，SHA-256 为 `fdf3d73448f808b6544001fdca40281642d9a6a6ef4014b0e60f52fb9ad71aee`。本地未签名候选，未安装正式标识，未上传二进制文件。

独立测试标识从 1ff5b11 的 `installer-win-x64-a4cdfef6f82b` 升级到 `installer-win-x64-4027ee4b0e64`。测试覆盖拒绝外来目录与重定向、初次安装、后台运行时阻止升级与卸载、升级后文件校验、后台启动与 API、原生八页、卸载及用户数据保留。九项均已通过，升级前 2 份、卸载前 15 份独立数据的 SHA-256 保持一致。没有强制清理、遗留进程或注册项。测试未启动求解。回执为 `GPTWork/installer-lifecycle-622b1655e6dc/verification.json`。此处为开发机验证，独立净机、签名与正式安装标识仍需单独核对。

## 开发机候选包 1ff5b11

2026-12-30。[目录版](RELEASE.md#开发机候选包-1ff5b11)对应的未签名候选安装文件为 `GPTWork/installer-win-x64-ff1831fc10b4/AbaqusTools-0.1.0-win-x64-setup.exe`，127,454,318 字节。已核对 SHA-256 为 `db4f20bdc0aa7138514a402c281d235829ae6f8954d94d59010aeab6463019f5`。仅保留在开发机，未安装正式标识，未上传安装文件。

独立测试标识从 bc8c4e8 的 `installer-win-x64-25e73cc4bef2` 升级至 `installer-win-x64-a4cdfef6f82b`。九项核对通过，涵盖拒绝外来目录和路径重定向、初次安装、后台运行时拒绝升级及卸载、升级与保留旧版、后台接口、原生八页、卸载与保留用户文件。升级前 2 份和卸载前 15 份数据的摘要保持一致，未强制清理，无遗留注册项及进程。见 `GPTWork/installer-lifecycle-14bdd1008b06/verification.json`。未启动求解，独立净机和签名仍待核实。

## 开发机候选包 bc8c4e8

2026-12-30。[目录版](RELEASE.md#开发机候选包-bc8c4e8)对应的未签名候选安装包 `GPTWork/installer-win-x64-dda89cf6999c/AbaqusTools-0.1.0-win-x64-setup.exe` 为 127,448,819 字节，SHA-256 为 `4c82e6cf480e8cf7523cf3219ac8a5df4098df3e56fff86960b75399f5cd5523`。仅存开发机，未使用正式标识安装，未发布二进制。

独立测试标识从 2e84c8b 的 `installer-win-x64-79036e59824b` 升级到 `installer-win-x64-25e73cc4bef2`。九项通过，覆盖拒绝外来目录与路径重定向、首次安装及逐文件校验、后台占用期间阻止升级和卸载、升级保留旧版与用户文件、随包后台接口、八页启动和关闭、卸载清理与用户数据摘要。升级前 2 份和卸载前 15 份隔离数据分别核对通过。未启动求解，无强制清理、遗留进程或注册项。见 `GPTWork/installer-lifecycle-97bd540b6c38/verification.json`。独立净机及签名仍需另验。

## 开发机候选包 2e84c8b

2026-12-30。[免安装目录](RELEASE.md#开发机候选包-2e84c8b)对应的未签名安装文件为 `GPTWork/installer-win-x64-502a80d7bf38/AbaqusTools-0.1.0-win-x64-setup.exe`，127,441,641 字节，SHA-256 为 `f82ca39566feedffd1b24c70c90ba8475a5ace3b2a13c2f568e7c7e18c68bfdf`。保留在开发机，未安装正式标识，未上传二进制。

独立测试标识从 02f8bd3 的 `installer-win-x64-50d1862f6c67` 升级至本版的 `installer-win-x64-79036e59824b`，九项通过。拒绝外来目录和路径重定向，核对文件摘要、运行中拒绝升级及卸载且不终止后台、升级保留旧版和用户文件、生产后台接口、安装版八页启动和关闭、卸载清理及数据保留。升级前 2 份、卸载前 15 份数据文件的摘要分别核对通过。无强制清理，无遗留注册项或测试进程，未求解。见 `GPTWork/installer-lifecycle-e711afecd2cb/verification.json`。不覆盖独立净机、正式标识与签名。

## 开发机候选包 02f8bd3

2026-12-30。[免安装目录](RELEASE.md#开发机候选包-02f8bd3)生成的未签名候选包为 `GPTWork/installer-win-x64-14e52bdbbf74/AbaqusTools-0.1.0-win-x64-setup.exe`，127,434,872 字节，SHA-256 为 `b558ddd7bc7ccab1636260084c53545473b188f28cc47baa8ab403377f55d353`。只在本地构建，未安装正式标识或上传二进制。

独立测试标识从 de1e218 的 `installer-win-x64-6f18b27d7518` 升级到 02f8bd3 的 `installer-win-x64-50d1862f6c67`，通过九项检查。覆盖拒绝外来目录及目录重定向、安装摘要、运行中阻止升级及卸载、保留旧版本和用户文件、后台接口、安装版八页及正常退出、卸载清理和数据保留。升级前 2 个数据文件与卸载前 15 个数据文件均逐项核对摘要，未发生强制清理，未遗留测试进程及注册项。回执见 `GPTWork/installer-lifecycle-a2969bceb4b0/verification.json`。开发机回执不覆盖净机、正式标识和签名。

## 开发机候选包 de1e218

2026-12-30。使用[目录版](RELEASE.md#开发机候选包-de1e218)生成 `GPTWork/installer-win-x64-ea9008011319/AbaqusTools-0.1.0-win-x64-setup.exe`，127,424,817 字节，SHA-256 为 `e7c69aa6e766b42f23bce6cec192a81ac0e8a9d2d0b63a4762f55a682087b4bc`。候选包未签名，未安装正式标识或对外发布二进制文件。

在独立测试标识下，从 dfe95fe 的 `installer-win-x64-249bfaaac2d6` 升级至 de1e218 的 `installer-win-x64-6f18b27d7518`。九项检查通过，包含拒绝外来目录与重定向目录、逐文件校验、运行中阻止升级和卸载、升级保留旧版本及用户文件、后台接口与八个业务页、卸载与数据保留。升级前 2 个和卸载前 15 个数据文件的摘要均保留，未遗留测试注册项或进程。记录见 `GPTWork/installer-lifecycle-d73699946920/verification.json`。此项在开发机完成，未覆盖独立净机。

## 开发机候选包 dfe95fe

2026-12-30。使用[免安装版](RELEASE.md#开发机候选包-dfe95fe)生成 `GPTWork/installer-win-x64-3a076e6e8128/AbaqusTools-0.1.0-win-x64-setup.exe`，127,418,588 字节，SHA-256 为 `f14d9d79cd3b0e4ecc6cd78470414be2475ac39755b4d57f8fdcc827ee36eaeb`。候选包未签名，未安装正式标识或对外发布二进制文件。

独立测试标识使用 `GPTWork/installer-win-x64-58aad1f3269c` 和 `GPTWork/installer-win-x64-249bfaaac2d6` 的构建报告。运行 `packaging/verify_installer.py`，启用 `--check-desktop`。从 245af44 升级至 dfe95fe 的九项检查通过，含占用保护、目录和摘要检查、八页启动、正常关闭、卸载与保留用户数据。升级前 2 份、卸载前 15 份测试数据摘要不变。未启动求解，无强制清退、遗留进程或注册。记录见 `GPTWork/installer-lifecycle-81e2e4497fd2/verification.json`。正式标识与独立净机待验。

## 开发机候选包 245af44

2026-12-30。由[免安装版](RELEASE.md#开发机候选包-245af44)生成 `GPTWork/installer-win-x64-dea993565a59/AbaqusTools-0.1.0-win-x64-setup.exe`，127,412,625 字节，SHA-256 为 `aa39d2111a22bac0c3e850cc31b6f69871c83dfc0f321189c788c11c9becb3dc`。该候选包未签名，未安装正式标识，也未将二进制文件发布到外部。

使用 `GPTWork/installer-win-x64-8191f03ce7a6` 与 `GPTWork/installer-win-x64-58aad1f3269c` 的测试标识和构建报告运行 `packaging/verify_installer.py`，启用 `--check-desktop`。从 fa21fa8 升级到 245af44，九项检查通过。覆盖进程占用时阻止升级与卸载、受控后台启动和关闭、原生八页、升级文件摘要、卸载清理与用户数据保留。升级前 2 份、卸载前 15 份测试文件摘要不变。无强制清退或本轮进程、注册残留。未启动求解。证据在 `GPTWork/installer-lifecycle-20eb934830d0/verification.json`。独立净机和正式标识验收仍待完成。

## 开发机候选包 fa21fa8

2026-12-30。[目录版](RELEASE.md#开发机候选包-fa21fa8)对应的未签名候选为 `GPTWork/installer-win-x64-c013c759b54c/AbaqusTools-0.1.0-win-x64-setup.exe`，127,406,288 字节，SHA-256 为 `9e1daf7b9740cd7f122133ed697ea2cf36526274fe7a463053edd0d90192f636`。未安装或外发正式标识的安装包。

使用 `GPTWork/installer-win-x64-9653db7e4c7f` 和 `GPTWork/installer-win-x64-8191f03ce7a6` 的独立测试标识与构建报告，通过 `packaging/verify_installer.py` 和 `--check-desktop` 验证从 97df377 升级到 fa21fa8。九项检查通过，覆盖运行中保护、后台接口、原生八页、关闭与卸载。升级前 2 个和卸载前 15 个测试数据文件的摘要均保持一致。未启动求解，无强制清退、本次进程或注册残留。证据在 `GPTWork/installer-lifecycle-62f91f540756/verification.json`。开发机结果不代替独立净机验证。

## 开发机候选包 97df377

2026-12-30。由[目录版](RELEASE.md#开发机候选包-97df377)生成未签名候选 `GPTWork/installer-win-x64-7a3ea85224d7/AbaqusTools-0.1.0-win-x64-setup.exe`，127,396,839 字节，SHA-256 为 `2dbb03d1c94828ff7616013320b3092784d5933812e21e68680c71750b9ffa94`。未安装或对外发布正式标识。

以 `GPTWork/installer-win-x64-f058b4f0e1ea` 和 `GPTWork/installer-win-x64-9653db7e4c7f` 的专用测试报告运行 `packaging/verify_installer.py`，启用 `--check-desktop`。从 feab37e 升级到 97df377 的九项检查通过，含运行中保护、后台、原生八页、卸载和数据保留。升级前 2 份和卸载前 15 份测试文件摘要未变，无强制清退和残留的本次进程或注册。未启动求解。回执见 `GPTWork/installer-lifecycle-5afa442cd4f4/verification.json`。仍需无 Python 和 .NET SDK 的独立环境验证。

## 开发机候选包 feab37e

2026-12-30。由[目录包](RELEASE.md#开发机候选包-feab37e)生成未签名候选 `GPTWork/installer-win-x64-5dfd3f19ca6e/AbaqusTools-0.1.0-win-x64-setup.exe`，127,395,425 字节，SHA-256 为 `0753460a5f1b3817b8a446b814f69f18ed62eb5b0a3a1ba360c366b412fb73df`。未安装正式标识，未发布安装包。

`packaging/verify_installer.py --check-desktop` 使用 `GPTWork/installer-win-x64-11952b06b6de` 和 `GPTWork/installer-win-x64-f058b4f0e1ea` 的专用测试报告，从 b96d9ce 升级到 feab37e。目录、链接、安装、运行中保护、升级、后台、八页、卸载和数据保留九项通过。已核对运行中加载的随包 CoreCLR、WinUI、Python 和 27 个扩展。升级前 2 份、卸载前 15 份用户测试数据摘要一致，未强制清退，未残留自有进程或测试注册。回执 `GPTWork/installer-lifecycle-cebb9eecc0c2/verification.json`。独立干净电脑仍待验。

## 开发机候选包 b96d9ce

由[目录版](RELEASE.md#开发机候选包-b96d9ce)生成未签名候选安装程序 `GPTWork/installer-win-x64-a50ec69b9914/AbaqusTools-0.1.0-win-x64-setup.exe`，127,389,444 字节，SHA-256 为 `3e8bc8d3db4f4854284a5f05944bb35ce2f82beaebab159d21091ac65f96fc30`。未安装或发布正式标识。

2026-12-30 使用 `packaging/verify_installer.py --check-desktop` 验证独立标识从 cc4e485 到 b96d9ce。输入为 `GPTWork/installer-win-x64-9c98d55bb425` 和 `GPTWork/installer-win-x64-11952b06b6de` 的构建报告及测试宿主。目录、链接、安装、运行中保护、升级、后台、八页、卸载、数据保留九项通过。实测加载随包 CoreCLR、WinUI、Python 和 27 个 Python 扩展。升级前 2 份和卸载前 15 份数据摘要一致，未强制结束进程，未残留自有进程或测试注册。见 `GPTWork/installer-lifecycle-4bc34935fc29/verification.json`。

## 开发机候选包 cc4e485

由[目录版](RELEASE.md#开发机候选包-cc4e485)生成未签名候选包 `GPTWork/installer-win-x64-c9211cfcfc70/AbaqusTools-0.1.0-win-x64-setup.exe`，127,381,046 字节，SHA-256 为 `113ab7970a3a367a4deb7ac3610ebc845fd3017915dad368682c4c41df63dcb0`。正式标识未安装、未发布。

2026-12-30 使用独立标识从 ac616eb 升级至 cc4e485。输入为 `GPTWork/installer-win-x64-4e013701166a` 和 `GPTWork/installer-win-x64-9c98d55bb425` 的构建报告、测试宿主及 `--check-desktop`。首次验收器对清单文件多计一项，见[复现与清理](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#随包运行库来源)。修订验收器 4628950 用同一对安装包重跑，目录和联接点保护、首次安装、运行中保护、升级、后台启停、八页和运行库来源、卸载及用户数据保留共九项通过。升级前 2 份、卸载前 15 份文件摘要一致，未残留测试标识或进程。见 `GPTWork/installer-lifecycle-998a8129db5b/verification.json`。

## 开发机候选包 ac616eb

从[目录版](RELEASE.md#开发机候选包-ac616eb)生成未签名候选安装包 `GPTWork/installer-win-x64-e95ab7cff065/AbaqusTools-0.1.0-win-x64-setup.exe`，127,377,606 字节，SHA-256 为 `200cf44d5cfd743e881d246a0efa930a03d4073992e4583fbe66537aa5de9051`。正式标识未安装、未发布。

2026-12-30 在开发机用独立测试标识从 503e2a6 升级。向 `packaging/verify_installer.py` 提供 `GPTWork/installer-win-x64-f680f96a182b` 和 `GPTWork/installer-win-x64-4e013701166a` 的构建报告及测试宿主，启用 `--check-desktop`。目录和联接点保护、首次安装、运行中保护、升级、后台启停、八页打开与退出、卸载、隔离用户数据保留九项通过。升级前 2 份、卸载前 15 份用户文件的 SHA-256 均保留。未启动求解，未强制清退进程，未残留本轮进程或注册。见 `GPTWork/installer-lifecycle-2be3f6585f12/verification.json`。

## 开发机候选包 503e2a6

从[目录版](RELEASE.md#开发机候选包-503e2a6)生成未签名候选安装包 `GPTWork/installer-win-x64-99d75ade51c1/AbaqusTools-0.1.0-win-x64-setup.exe`，127,371,962 字节，SHA-256 为 `4cc1012a948bd873c3e1762becf3d9a1c0aa4f031a48b409d81c0d290dc1d949`。正式标识未安装、未发布。

2026-12-30 在开发机用独立测试标识从 14da635 升级。向 `packaging/verify_installer.py` 提供 `GPTWork/installer-win-x64-b5b416778f2c` 和 `GPTWork/installer-win-x64-f680f96a182b` 的构建报告及测试宿主，启用 `--check-desktop`。目录和联接点保护、首次安装、运行中保护、升级、后台启停、八页打开与退出、卸载、隔离用户数据保留九项通过。升级前 2 份、卸载前 15 份用户文件的 SHA-256 均保留。未启动求解，未强制清退进程，未残留本轮进程或注册。见 `GPTWork/installer-lifecycle-90adcb26c7f3/verification.json`。

## 开发机候选包 14da635

2026-12-30。由[目录包](RELEASE.md#开发机候选包-14da635)生成未签名的 `GPTWork/installer-win-x64-f9c718119321/AbaqusTools-0.1.0-win-x64-setup.exe`，127,364,795 字节，SHA-256 为 `ac59ad03cea65acf22178fdeb4ff5c076ccc1dd3f2f191a4f673d6a135612ead`。未安装或发布正式标识版本。

用独立测试标识从 97ab4a5 升级。将 `GPTWork/installer-win-x64-8d5ce4bcd78e` 和 `GPTWork/installer-win-x64-b5b416778f2c` 中的构建报告传给 `packaging/verify_installer.py`，启用 `--check-desktop`。目录保护、联接点保护、安装、运行中保护、升级、后台启动和退出、桌面八页、卸载及隔离用户数据保留共九项通过。升级前 2 份和卸载前 15 份用户文件保持原摘要。无求解、强制清理或残留测试进程。回执为 `GPTWork/installer-lifecycle-79c894d5b1ed/verification.json`。

## 开发机候选包 97ab4a5

2026-12-29。由[目录包](RELEASE.md#开发机候选包-97ab4a5)生成未签名的 `GPTWork/installer-win-x64-23e455797bc4/AbaqusTools-0.1.0-win-x64-setup.exe`，127,361,503 字节，SHA-256 为 `95fd8f4aecff44dcdc2d8b4f0588a0d5151de7f0dfd3dc28f0868040b893478f`。正式标识安装器未安装、未公开发布。

独立测试标识由 df23a63 升级至 97ab4a5。将 `GPTWork/installer-win-x64-3e686bf3036b` 与 `GPTWork/installer-win-x64-8d5ce4bcd78e` 下的构建报告传给 `packaging/verify_installer.py`，启用 `--check-desktop`。见 `GPTWork/installer-lifecycle-45b8d8f087eb/verification.json`。非所属目录、联接点、首次安装、运行保护、保留旧版升级、后台和八页启停、卸载及文件保留共九项通过。升级前 2 份、卸载前 15 份隔离用户文件摘要不变，无强制清理或测试进程残留。

## 开发机候选包 df23a63

2026-12-29。由[同一干净提交](RELEASE.md#开发机候选包-df23a63)生成未签名的 `GPTWork/installer-win-x64-c02168db3518/AbaqusTools-0.1.0-win-x64-setup.exe`。文件 127,357,158 字节，SHA-256 为 `036ad6c9cc5034e57fec620462183889025aeb152fbb94e241492482e90ecfca`。未将正式标识包安装到用户环境或公开发布。

使用独立测试标识验证 9801c0e 至 df23a63 的升级。将 `GPTWork/installer-win-x64-8ab10a7f7d52` 与 `GPTWork/installer-win-x64-3e686bf3036b` 的构建报告传给 `packaging/verify_installer.py`，启用 `--check-desktop`。在中文路径复核非所属目录及联接点保护、首次安装文件摘要、后台运行时保护、关闭后升级与旧版本保留、后台及八页启动和退出、卸载清除注册。升级前 2 份、卸载前 15 份隔离用户文件均按原摘要保留。`GPTWork/installer-lifecycle-77dd834806cc/verification.json` 九项通过，无求解、强制清理或所属进程残留。

## 开发机候选包 9801c0e

2026-12-29。[免安装目录](RELEASE.md#开发机候选包-9801c0e)来自 9801c0e。构建脚本在干净的 2c54fc6 上执行，该提交仅更新 README 和文档。候选安装器 `GPTWork/installer-win-x64-f38fb54bd21d/AbaqusTools-0.1.0-win-x64-setup.exe` 共 127,341,402 字节，SHA-256 为 `ad693f433f9d3dce3023fadb9a21af654e827f3f2eba1fa6379040903e242c69`。已核对，未签名。未安装正式标识版本，未对外发布二进制文件。

独立测试标识以 31a2001 为升级起点，使用 `GPTWork/installer-win-x64-56d4a48c18af` 和 `GPTWork/installer-win-x64-8ab10a7f7d52` 的构建报告执行 `packaging/verify_installer.py` 并启用 `--check-desktop`。`GPTWork/installer-lifecycle-0f56b9215739/verification.json` 九项通过。拒绝非所属目录和联接点，首次安装逐文件核验，后台运行中拒绝升级、卸载，关闭后升级保留旧版和用户文件。升级后后台和八页启动、退出通过。卸载后移除测试注册，升级前 2 份和卸载前 15 份隔离用户文件的 SHA-256 均保持不变。无强制清理和所属进程残留，无求解。独立净机和正式签名仍待验证。

## 开发机候选包 31a2001

2026-12-29。正式标识候选安装器 `GPTWork/installer-win-x64-2cf97b48a64f/AbaqusTools-0.1.0-win-x64-setup.exe` 共 127,329,931 字节。SHA-256 为 `1b9ad8e2962564e8c1c963d0308b540b9965eb9d7108bf33d55a0f31492c6eee`。已编译并复核摘要。未签名，未安装至日常环境。

独立测试标识从 38e11b9 升级至 31a2001，分别使用 `GPTWork/installer-win-x64-b831538c577d` 与 `GPTWork/installer-win-x64-56d4a48c18af`。运行 `packaging/verify_installer.py` 并启用 `--check-desktop`。回执 `GPTWork/installer-lifecycle-b5ad8d92d891/verification.json` 的 9 项均通过，包括拒绝非所属目录及联接点、首次安装文件核验、运行中阻止升级与卸载、升级保留、随包后台与八页自检、关闭卸载和用户数据核对。升级前 2 份和卸载前 15 份隔离用户文件的摘要均保持一致。无强制清理、残留所属进程或安装登记。未启动求解。另需独立 Windows 净机验证。

## 开发机候选包 38e11b9

2026-12-29。正式标识候选安装包 `GPTWork/installer-win-x64-ddebef1222b3/AbaqusTools-0.1.0-win-x64-setup.exe` 为 127,326,133 字节，SHA-256 为 `d2fa9ae20d7f0ee8c8d394596d4b45b9771bcebbfcb100980de20908ea76f500`。已编译和核对摘要，未签名，未安装到日常环境。

隔离测试标识从 b1fee0e 升级至 38e11b9。两套测试安装器分别在 `GPTWork/installer-win-x64-b2079e2cd9e9` 和 `GPTWork/installer-win-x64-160e6fe53ff2`。 回执 `GPTWork/installer-lifecycle-1d90e21fd9e2/verification.json` 的 9 项通过。覆盖非所属目录与联接拒绝、安装摘要、运行时阻止升级卸载、保留升级、随包后台、八页桌面和卸载。升级前 2 份、卸载前 15 份隔离用户文件的摘要一致。未强制结束进程，无残留所属进程或安装登记。独立 Windows 净机仍待验证。

## 开发机候选包 b1fee0e

2026-12-29。正式标识候选安装器 `GPTWork/installer-win-x64-e334c0fa9e69/AbaqusTools-0.1.0-win-x64-setup.exe` 为 127,312,203 字节，SHA-256 为 `59e9ffe1f93cfd3f87391aa87a1afd5c4bb0813e6ef6e07dcf6d1c117dd0335c`。该文件只完成构建及摘要核验，尚未签名或安装。

使用独立测试标识，从 77062d7 升级至 b1fee0e。前后两个安装器分别在 `GPTWork/installer-win-x64-4966c3596079`、`GPTWork/installer-win-x64-9be43b6d1e8c`。回执 `GPTWork/installer-lifecycle-856b435d4160/verification.json` 的 9 项通过，含拒绝非所属目录与联接点路径、首次安装核验、运行中阻止升级与卸载、升级保留、随包后台和八页桌面启动、正常关闭与卸载。升级前 2 份、卸载前 15 份隔离用户文件的摘要逐一核对一致。无强制清理、残留所属进程或安装登记。没有更改日常应用或启动求解，仍需验证独立 Windows 净机。

## 开发机候选包 78cc970

正式标识安装包位于 `GPTWork/installer-win-x64-2156c3cc58ee/AbaqusTools-0.1.0-win-x64-setup.exe`，127,206,950 字节，SHA-256 为 `134ce8ccda9fc597d5badbe5801fadaa9aab7d1eff3cb2098d82527c11ef3a08`。核对[目录版](RELEASE.md#开发机候选包-78cc970)提交和安装器摘要，未安装正式标识，未签名、未上传二进制文件。

隔离测试标识从 `f91c33f` 升级至 `78cc970`，两个测试安装器的目录为 `GPTWork/installer-win-x64-c5074187229e` 和 `GPTWork/installer-win-x64-f6132263a36a`。两批重绘正在运行时，首次安装旧版超过验收工具 180 秒时限，未进入升级。工具强制清理两个自有安装进程，回执确认无残留进程和安装登记。失败现场保存在 `GPTWork/installer-lifecycle-8ef3a08f6003/verification.json`。

两套连续重绘均结束后，按相同 180 秒时限在新测试目录复验，9 项通过。核对安装内容、运行中保护、升级保留、安装版后台与八页启动、正常关闭、卸载及数据留存。升级前 2 份、卸载前 15 份测试数据的 SHA-256 均未改变。没有强制清理、残留进程或登记。详见 `GPTWork/installer-lifecycle-d3d75013dffb/verification.json`。

## 开发机候选包 f91c33f

2026-12-29。与[免安装版](RELEASE.md#开发机候选包-f91c33f)匹配的正式标识安装候选为 `GPTWork/installer-win-x64-2e3791886848/AbaqusTools-0.1.0-win-x64-setup.exe`。127,198,420 字节，SHA-256 为 `9b4cae97c2488220d8f19d059ca1511a4e58107b5c2367810278cd5507e8735d`。仅编译和核对，未安装正式标识，未签名或发布二进制文件。

同一程序的测试标识由 `ba7b467` 升至 `f91c33f`。安装、升级、运行中保护、启动、关闭、卸载和数据留存等 9 项检查通过。升级前 2 份和卸载前 15 份隔离数据文件均保留原摘要。确认无强制清理、残留安装登记或测试进程。回执见 `GPTWork/installer-lifecycle-05b3417bd090/verification.json`，安装包记录分别在 `GPTWork/installer-win-x64-24fc3b5af36f` 和 `GPTWork/installer-win-x64-c5074187229e`。

## 开发机候选包 ba7b467

2026-12-29。对应[免安装版](RELEASE.md#开发机候选包-ba7b467)的本地安装候选为 `GPTWork/installer-win-x64-7dddb73af97a/AbaqusTools-0.1.0-win-x64-setup.exe`，127,121,283 字节，SHA-256 为 `4285158875c13ef6b4899536b4340914f24d8c7efa8605aa7b0606d545172b53`。本次编译并核对正式标识候选，未安装该标识，未签名或发布安装程序。

用相同负载的测试标识从 e9c5f18 升至 ba7b467。开发机验证了目录保护、逐文件核对、运行中保护、安装后主机与八页启动、关闭、卸载和数据保留。九项通过。升级前 2 个、卸载前 15 个隔离数据文件均保留原摘要。未发现异常或被静默压下的弹窗，无强制清理、遗留测试进程或安装登记。[记录与复核位置](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#绘图参数与运行前校验)

## 开发机候选包 e9c5f18

2026-12-29。与[长表优化版](RELEASE.md#开发机候选包-e9c5f18)配套的安装候选为 `GPTWork/installer-win-x64-d812f216cad2/AbaqusTools-0.1.0-win-x64-setup.exe`，127,095,407 字节。SHA-256 为 `bc4ae4fcfc99af4d631a37ba77d754ed300b0c6164a436aa366b384187c89514`。这是本地候选，仍未运行正式标识安装程序或完成签名验收。

开发机以测试标识从 019da4c 升级到 e9c5f18。安装、升级、运行中保护、安装目录八页、正常关闭、卸载及数据保留共九项通过。升级前 2 个文件和卸载前 15 个文件保留原摘要。无异常、被压下的安装对话框、强制清理、残留进程或注册。详见[本版实测](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#长表优化成品实测)。

## 开发机候选包 019da4c

2026-12-29。安装候选为 `GPTWork/installer-win-x64-92fabf98337d/AbaqusTools-0.1.0-win-x64-setup.exe`，127,085,671 字节，SHA-256 为 `06546b1c27665e76ba56be3d2f8240ffb139a5dfbb330c5efcc81f5508a34466`。源码和负载同[免安装版](RELEASE.md#开发机候选包-019da4c)。仅在本地构建，未安装正式标识或公开发布二进制。

测试标识从 e6cc542 升至 019da4c。除原有八项外，新加的第九项从实际升级目录运行 Windows PowerShell 5.1 自检，打开八页、检查依赖和关闭，退出后再次逐项核对程序目录。升级前 2 个、卸载前 15 个测试数据文件内容一致。无残留注册、测试进程或强制清理，未发现安装异常及静默压下的弹窗。详见[开发机实测](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#随包自检的实窗和安装验收)。

## 在目标机检查随包程序

从开始菜单快捷方式定位当前的 `versions/<负载编号>`，在该目录按[工作台自检步骤](../repowiki/user-guide.md#在新电脑上检查工作台)运行 `Check-Workbench.ps1`。脚本和程序文件都随版本安装。工作文件夹选在安装目录以外，便于升级后从相同位置比对两份报告中的提交号和清单摘要。每次都使用新配置。

开发机隔离安装的命令可在文末 `packaging/verify_installer.py` 的参数后加 `--check-desktop`。须使用有交互桌面的 Windows 会话，旧安装包可不含自检，新版本必须包含。只允许对同一测试身份的前后两版运行。升级后会实际打开安装目录中的工作台，核对返回的八个页面、七项依赖、提交号、清单摘要及退出记录，并再次校验安装文件。未指定此参数时沿用原有后台和客户端检查。

## 开发机候选包 e6cc542

Windows x64，0.1.0，未签名。安装包位于 `GPTWork/installer-win-x64-de840eb5fb8a/AbaqusTools-0.1.0-win-x64-setup.exe`，127075799 字节，SHA-256 为 `e75caaa1e0441fc4b925e4f02cb5708b5f8b3f4ddf7b5d5eaf461bee6f603574`。只在开发机生成候选，未上传 GitHub Releases。

开发机上以独立测试标识从 76b8c80 升级到 e6cc542，核对首次安装、目录及占用保护、升级、启动与关闭、卸载和数据保留，共 8 项。升级前 2 项、卸载前 15 项用户数据的 SHA-256 保持一致。测试标识已清除，未替换正式安装。独立净机、正式安装标识和签名信誉待验证。[验收记录](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#表格翻页成品验收) · [免安装包](RELEASE.md)

## 历史候选包 76b8c80

Windows x64，0.1.0，未签名。安装包位于 `GPTWork/installer-win-x64-1bf6b0d93acb/AbaqusTools-0.1.0-win-x64-setup.exe`，127063558 字节，SHA-256 为 `5c7c8cf92a444045cd550c922e022062c17dd8e4326d11a20fa7aaa6d404f45d`。未上传 GitHub Releases。

开发机使用同一负载和独立测试标识，从 a79910d 升级到 76b8c80。已验证目录保护、首次安装、占用拦截、升级、安装后启动与关闭、卸载和数据保留，共八项。升级前两项、卸载前十五项测试数据摘要保持一致。没有替换正式安装。此轮没有重验交互向导、正式标识或独立净机。[验收记录](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#成品归档验收) · [免安装包](RELEASE.md)

## 历史候选包 a79910d

Windows x64，0.1.0，未签名。候选位于 `GPTWork/installer-win-x64-bc0c88cb93d8/AbaqusTools-0.1.0-win-x64-setup.exe`，127049826 字节，SHA-256 为 `41e6ddb8b82ea7935a1bc85c1d4fd05fa7f6a5d168c2f8968b9d46d0b03d400e`。未上传 GitHub Releases。

开发机上用相同负载和独立测试标识从 dc7aec0 升级，八项安装生命周期和中文向导已验证。含清单共 1,704 份负载，安装后检查 67 份 Markdown 和 1,510 处本地链接。升级前和卸载前分别核对 2 项及 15 项用户数据。正式安装标识、签名信誉和无 SDK 的独立 Windows 仍待验。[原生验证](../08-handoff/ACTIVE_TASKS/TASK-004-ui-interaction.md#目录包和安装) · [免安装包](RELEASE.md)

## 历史候选包 dc7aec0

Windows x64，0.1.0，未签名。安装文件为 `GPTWork/installer-win-x64-c486e7106438/AbaqusTools-0.1.0-win-x64-setup.exe`，127039804 字节，SHA-256 为 `e187dfa21f8df14728f2b0e6a641ed3f29de070e57d8ad0cfe9785c4431624c5`。未上传 GitHub Releases。

相同负载使用独立测试标识从 52ce77a 升级，完成八项安装生命周期及中文向导。1,704 份文件（含清单）、67 份说明与 1,476 个本地链接通过核对。已检查运行中保护、数据保留、控制面启动及卸载后的登记与快捷方式清除。正式安装标识、签名信誉及独立无 SDK 机器仍待验证。[实测记录](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#多变量图像整理候选包) · [免安装包](RELEASE.md)

## 历史候选包 52ce77a

Windows x64，0.1.0，未签名。位置为 `GPTWork/installer-win-x64-3ec3b70d4239/AbaqusTools-0.1.0-win-x64-setup.exe`，127030401 字节，SHA-256 为 `58feca2170e4e7c5c62ef97c3ce6f3fa18b4af2e595cfe42b76911bbe8e9833f`。该文件仅供本机候选验收，未上传 GitHub Releases。

相同负载使用独立测试标识从 `60b4882` 升级，八项检查和中文向导通过。安装后核对 1,704 份文件（含清单）、67 份说明和 1,448 个本地链接。升级前 1 份、卸载前 14 份隔离用户数据的摘要均保留。测试注册和快捷方式已清除。正式标识安装、签名信誉及独立无 SDK 机器仍待验。汇总见 `GPTWork/fields-1229/installer-verified.json`、[升级和卸载详情](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#安装和升级)及[免安装入口](RELEASE.md)。

## 历史版本 60b4882

Windows x64 安装程序位于 `GPTWork/installer-runtime-perf-60b4882/source/GPTWork/installer-win-x64-3dd5f508190b/AbaqusTools-0.1.0-win-x64-setup.exe`，版本 0.1.0，源码为 `60b4882`。安装程序未签名，共 126789287 字节，SHA-256 为 `6bf9e26fff6427627dde52f3039853d551f063146337b69646036dbbc83f7df3`。开发机使用独立安装标识从 `11f5550` 升级，已核对八项安装生命周期、中文向导、随包手册和 1701 份负载。回执为 `GPTWork/installer-runtime-perf-60b4882/verified.json`。独立无 SDK 机器仍待核验。[免安装入口及清单](RELEASE.md)

## 历史版本 11f5550

该版安装程序位于 `GPTWork/installer-workspace-guide-11f5550/source/GPTWork/installer-win-x64-d0e68dcbbc98/AbaqusTools-0.1.0-win-x64-setup.exe`，SHA-256 为 `cb4348be2ffd0d65c54ae56de29ff80c1873221ec4cab70ef478c26ba4335ca3`。

开发机使用独立测试标识，从 `bba95d9` 升级到 `11f5550`。八项安装生命周期和中文向导均通过。已核对 1701 份负载、67 份说明及 1194 个本地链接，并在实际安装的手册中核对「重新排队 → 编辑目录 → 保存 → 开始队列」。升级和卸载后分别核对 1 份、13 份用户数据，卸载后相关进程、快捷方式、测试登记均已清除。回执为 `GPTWork/installer-workspace-guide-11f5550/verified.json`。无开发环境的独立 Windows、正式标识安装及签名信誉仍待验。

## 历史版本 3ce1350

该版安装程序为 `GPTWork/installer-workspace-collision-3ce1350/source/GPTWork/installer-win-x64-2dfc3f1ef832/AbaqusTools-0.1.0-win-x64-setup.exe`，共 126782233 字节，SHA-256 为 `06d3a51f6116059685bb491e43ed50cf44308f0a9a7c1630e0d855c542162939`。开发机隔离安装的八项检查及中文向导回执为 `GPTWork/installer-workspace-collision-3ce1350/verified.json`。

## 历史版本 bba95d9

该版安装程序为 `GPTWork/installer-literals-bba95d9/source/GPTWork/installer-win-x64-2206e3dc1434/AbaqusTools-0.1.0-win-x64-setup.exe`，版本 0.1.0。未签名安装包为 126761531 字节，SHA-256 为 `a913f5b714168798bed7f09767b1bb3089f64ca599a4562083bcba349acae1d9`。

开发机的隔离标识已从 `741dc4e` 升级到本版，八项安装检查及中文向导通过。核对 1701 份负载、67 份使用说明及 1149 个本地链接。升级和卸载后分别核对 1 份和 13 份用户文件，测试标识的注册、快捷方式和进程已清除。回执为 `GPTWork/installer-literals-bba95d9/verified.json`。正式标识、SmartScreen 和无开发工具的独立 Windows 机器仍待验证。

## 历史版本 741dc4e

该版安装程序为 `GPTWork/installer-legacy-741dc4e/source/GPTWork/installer-win-x64-2931230fd475/AbaqusTools-0.1.0-win-x64-setup.exe`，版本 0.1.0。未签名安装包为 126756816 字节，SHA-256 为 `8a2d97a55aa8a0698ed4416eb41c30f1b35efceffc1a3b808c2b5c452687cb71`。

在开发机使用独立测试标识从 `d427a9a` 升级，八项安装检查和中文向导均通过。核对了 1701 份负载、67 份说明及 1141 个本地链接。升级后 1 份及卸载后 13 份用户文件的摘要一致，测试注册、快捷方式和测试进程均已清除。回执为 `GPTWork/installer-legacy-741dc4e/verified.json`。无开发工具的独立 Windows、正式标识和 SmartScreen 尚待实测。

## 历史版本 d427a9a

该版安装程序为 `GPTWork/installer-groups-d427a9a/source/GPTWork/installer-win-x64-8632aa5c2fca/AbaqusTools-0.1.0-win-x64-setup.exe`，应用与构建程序来自干净提交 `d427a9a`，版本为 0.1.0。文件 126737334 字节，SHA-256 为 `dd197d88c11cb96a1a75379a3405d1aa5b93c22062aff1d478218f28fc242072`。

已在开发机使用独立测试标识完成从 `237da5d` 升级、运行时保护、启动、卸载等八项检查及中文向导。已核对安装后的 1701 份负载、67 份说明中的 1124 个本地链接，升级后 1 份及卸载后 13 份用户文件的摘要一致。测试注册及快捷方式已清除。回执为 `GPTWork/installer-groups-d427a9a/verified.json`。独立无开发工具 Windows、正式标识及 SmartScreen 仍待验收。

## 历史版本 237da5d

该版 Windows x64 安装程序为 `GPTWork/installer-postselection-20261201/source/GPTWork/installer-win-x64-48f60868d7e8/AbaqusTools-0.1.0-win-x64-setup.exe`。应用和安装器均来自干净提交 `237da5d`，版本为 0.1.0。文件 126736404 字节，SHA-256 为 `8c53ac34c236da937c4f80c5b99741c9e077be066a1ec35b382e86dfef4aaa70`。

开发机的隔离安装测试覆盖从 `f4b46a1` 升级、后台运行时保护、启动和卸载等八项检查。中文向导实际走通，安装目录的 1701 份负载、67 份说明文档及 1105 个本地链接已核对。升级后核对 1 份用户文件，卸载后核对 13 份，内容摘要均保持一致，测试注册项已清除。回执为 `GPTWork/installer-postselection-20261201/verified.json`。独立无开发工具 Windows、正式标识及 SmartScreen 仍待验证。

## 历史版本 f4b46a1

该版 Windows x64 安装程序为 `GPTWork/installer-gifstep-20261201/source/GPTWork/installer-win-x64-ed26a3fd990b/AbaqusTools-0.1.0-win-x64-setup.exe`。应用及安装器来自干净提交 `f4b46a1`，版本为 0.1.0。文件 126723649 字节，SHA-256 为 `c875429846ddf136d0720363838e1a371f0f10e46b1ff6f7f9a3f1d70fab4689`，为未签名安装包。[免安装程序](RELEASE.md)

在开发机的专用测试标识下，八项安装生命周期及中文向导均通过，包括从 `d182781` 升级、后台运行时保护和卸载。已逐一核对 1700 个负载文件、67 份随包文档及 1075 个本地链接。升级后 1 份、卸载后 13 份既有用户文件的摘要保持一致。测试快捷方式与注册项已清除。回执为 `GPTWork/installer-gifstep-20261201/verified.json`。无开发工具的独立 Windows、正式标识及 SmartScreen 仍待验证。

## 历史版本 d182781

该版 Windows x64 安装程序为 `GPTWork/installer-compatibility-20261201/source/GPTWork/installer-win-x64-694423cfc52a/AbaqusTools-0.1.0-win-x64-setup.exe`。应用与安装器来自干净提交 `d182781`，版本 0.1.0，文件 126718440 字节，SHA-256 为 `07550f1f0e0a2ed9e20a52881d8a9122d4e628f763e75e59c2a64a3ae398bcc1`，尚未签名。[免安装程序](RELEASE.md)

已在开发机专用测试标识下完成从 `273d867` 升级、运行中保护及卸载等八项检查，也走完中文安装向导。逐一验证了 1700 个负载文件、67 份随包文档及其中的 1059 个本地链接。升级前的 1 份和卸载前的 13 份用户数据摘要一致，测试快捷方式和注册项已清除。回执为 `GPTWork/installer-compatibility-20261201/verified.json`。无开发工具的独立 Windows、正式标识和 SmartScreen 尚待验证。

## 历史版本 273d867

该版 Windows x64 安装程序为 `GPTWork/installer-workbench-273d867-20261128/source/GPTWork/installer-win-x64-f8fd91d7009a/AbaqusTools-0.1.0-win-x64-setup.exe`。应用与安装器来自干净提交 `273d867`，版本 0.1.0，文件 126706519 字节，SHA-256 为 `3cf45c20a13b6b3bdcda5a67b32b62d6c9a2be4f058fd197acce2c9031e24ad5`。

在开发机独立标识下，从 `73d4711` 升级、运行中保护和卸载等八项通过，安装后的 1700 个负载文件、67 份文档内的 1043 个链接经过核对。升级前的 1 份及卸载前的 12 份应用数据摘要一致。中文安装向导和旧设置往返均通过。回执为 `GPTWork/installer-workbench-273d867-20261128/verified.json`。无开发工具的独立 Windows、正式标识和 SmartScreen 仍待验证。

## 历史版本 73d4711

该版 Windows x64 安装程序为 `GPTWork/installer-whole-queue-20261128/source/GPTWork/installer-win-x64-f160f0cb5067/AbaqusTools-0.1.0-win-x64-setup.exe`。应用与安装器均来自干净提交 `73d4711`。版本 0.1.0，文件 126703224 字节，SHA-256 为 `d888d8c8a654ba7247d9b9267582f813b9a06f3beace867860f577c01c42916a`。

在开发机独立安装标识下，从 `175e683` 升级及卸载等八项检查通过。中文安装向导实测覆盖 G 盘安装目录、1700 个负载文件、67 份文档及 1025 个本地链接。升级前后 1 份、卸载前后 12 份测试数据保持原摘要。程序运行时会阻止升级和卸载，正常退出后可以继续。回执为 `GPTWork/installer-whole-queue-20261128/verified.json`。无开发工具的独立 Windows、正式安装标识及 SmartScreen 尚待实测。

## 历史版本 175e683

该版 Windows x64 安装程序为 `GPTWork/installer-overview-selector-20261128/source/GPTWork/installer-win-x64-11e255680e90/AbaqusTools-0.1.0-win-x64-setup.exe`。应用与安装器均由干净提交 `175e683` 构建，版本 0.1.0，大小 126683467 字节，SHA-256 为 `6e3ef3a7f522e845dc34b17af8b98ec0e9d59a6d258ffc0ec77b753868e2f882`，尚未签名。

在开发机独立测试标识下，从 `cf58e9e` 升级与卸载的八项检查均通过。运行中的安装目录触发保护，后台退出后完成升级。升级前的 1 份测试数据与卸载前的 12 份测试数据均保持原摘要。中文安装向导复核 1700 个负载文件、67 份文档和 989 个本地链接。安装目录中的 WinUI 读取迁移前保存的作业配置，编辑后重开显示新作业名，旧 PySide 仍能读回原值。测试注册、快捷方式和自有进程已清理。原始回执为 `GPTWork/installer-overview-selector-20261128/verified.json`。

首次测试在旧后台退出后，安装器提示无法确定运行程序的位置并停止，旧版保持已安装。事后查询能读到其余四个工作台进程的位置，均位于其他目录。首次日志没有记录进程号，不能确定当时是哪一个进程位置不可读。核对并卸载测试标识的旧版后，在新目录重新完成八项检查。首次记录为 `GPTWork/installer-overview-selector-20261128/source/GPTWork/installer-lifecycle-31f4f0b4da92/upgrade-new.log`。正式身份与独立无开发工具 Windows 设备仍待实测。

## 安装或卸载时提示进程位置不明

当 Windows 没有返回某个工作台或后台程序的位置时，安装器会按该进程号重新查询。若它已退出，或其可执行文件位于另一安装目录，可以继续。若程序在本次安装目录中运行，请先在工作台内结束任务并退出。复查仍读不到位置时，会提示具体进程号，旧版继续保留。安装日志记录发生复查的进程号及结果。

开发时可用项目 Python 运行 `packaging/verify_installer_process_check.py <ISCC.exe>`。该检查在独立目录创建三个同名测试进程，对比目录内运行、目录外运行和已经退出三种情况；持续无法取得位置的分支使用空 WMI 属性检查。验证程序在写入安装文件前退出。[实测记录](../08-handoff/ACTIVE_TASKS/TASK-002-migration.md#安装器复查同名进程的位置)

## 历史版本 cf58e9e

该版 Windows x64 安装程序为 `GPTWork/installer-legacy-workbench-20261128/source/GPTWork/installer-win-x64-d053fe8ae824/AbaqusTools-0.1.0-win-x64-setup.exe`。应用与安装程序均从干净提交 `cf58e9e` 构建，版本 0.1.0，大小 126676263 字节，SHA-256 为 `5f1caf673daaa2371c0e2477d76c8eaac4f2d4448e5ca91e046ef630abe0c0f4`，尚未签名。

在开发机上使用独立测试标识，从 `2c06b77` 安装、升级、卸载的八项检查通过。运行中升级与卸载均被阻止，退出后台后可继续。升级前 1 份、卸载前 12 份测试数据的摘要保持一致。中文向导复核了 G 盘安装目录、1700 个负载文件、67 份文档及 967 个本地链接。卸载后测试注册项和快捷方式已移除，验收进程均已退出。

从实际安装目录打开新版时，旧 PySide 保存的作业名、3 核、17 GB 内存、Abaqus 命令、输入与归档路径均读回。修改作业名并重开后 WinUI 显示新名，同一旧配置仍可由历史版本 PySide 打开，原文件摘要一致。首次检查时测试脚本缺少哈希命令，在应用启动前失败；改用 .NET SHA-256 后，在新隔离目录重跑中文向导和两次应用启动均通过。回执为 `GPTWork/installer-legacy-workbench-20261128/verified.json` 和 `GPTWork/native-legacy-workbench-20261128/package-94b0807e/package-reopen.json`。正式标识安装及独立无开发工具 Windows 设备仍待实测。[本机设置的迁移范围](../03-features/UI_INTERACTION.md#从旧版工作台接续本机设置)

## 历史版本 2c06b77

该版 Windows x64 安装程序为 `GPTWork/installer-index-recovery-20261128/source/GPTWork/installer-win-x64-db199b3d97d0/AbaqusTools-0.1.0-win-x64-setup.exe`。应用和安装程序均从干净提交 `2c06b77` 构建，版本 0.1.0，大小 126663986 字节，SHA-256 为 `ef2ead96c44034acf716710b4875175b9355ed8ea315e99298e525a61e22ad1d`，尚未签名。

本机使用独立测试标识从 `328ad47` 升级，八项安装、升级和卸载检查通过。后台运行时安装程序会阻止升级和卸载，关闭后可继续。升级前 1 份、卸载前 12 份测试数据的摘要逐一吻合。中文向导在带空格的 G 盘目录完成安装，返回上一步时保留原路径。已核对 1700 个应用负载文件及随包清单、67 份文档和 924 个本地链接。卸载后，测试注册项、快捷方式和版本文件均已移除。三份安装日志均无异常，测试进程正常退出。

回执为 `GPTWork/installer-index-recovery-20261128/verified.json`。正式标识安装和独立无 Python、无 .NET SDK 的 Windows 环境仍待验证。

## 历史版本 328ad47

该版 Windows x64 安装程序为 `GPTWork/installer-history-preview-20261128/source/GPTWork/installer-win-x64-6cf67a992614/AbaqusTools-0.1.0-win-x64-setup.exe`。应用提交为 `328ad47`，版本 0.1.0，大小 126641061 字节，SHA-256 为 `9d7af4703cc76e6549a2f809a8a2e3fbccce7471f4ad07c11c68f47a3bd5cc9d`，签名状态为 NotSigned。

本机用独立测试标识从 `cbe221e` 升级。八项安装与卸载检查通过，包括运行中阻止升级或卸载、退出后升级，以及升级前 1 份、卸载前 12 份测试数据逐文件核对。中文向导可选带空格的 G 盘路径，点“上一步”后保留选择。已安装的 1699 个应用文件、67 份文档和 886 个本地链接通过核对。正式安装标识及单独一台没有 Python 和 .NET SDK 的 Windows 机器仍待验。

首次运行验收工具时，外层测试配置使调度数据库写到了另一个测试目录。已让验收工具显式向已安装客户端指定数据目录，并使用同一对安装包从首次安装重新跑完八项检查。独立配置中的测试文件及其摘要均得到保留，卸载后测试注册项与快捷方式已移除，所有本轮进程正常退出。完整回执为 `GPTWork/installer-history-preview-20261128/verified.json`，目录隔离复测见同目录 `profile-regression.json`。

## 历史版本 cbe221e

该版 Windows x64 安装程序为 `GPTWork/installer-remote-merge-20261128/source/GPTWork/installer-win-x64-a8b37404cc42/AbaqusTools-0.1.0-win-x64-setup.exe`，源码 `cbe221e`，版本 0.1.0，大小 126621879 字节，SHA-256 为 `8a9f6b1bbd0ceb06c49899671ceb9d13458497cfac334e3db099195760e67bb7`，签名状态为 NotSigned。

在本机用独立测试标识从 `c876875` 升级，核对了安装、运行中保护、升级、客户端连接、用户数据保留及卸载，八项通过。中文向导内的 1698 个应用文件、67 份文档和 858 个链接已经核对。升级前 1 份、卸载前 12 份测试数据文件的摘要保持一致。首次检查旧后台遇到 30 秒启动等待超时，重试在原已升级实例完成了数据保留与卸载验证。详细回执为 `GPTWork/installer-remote-merge-20261128/verified.json`。

另一份程序复制到独立中文路径后，在移除开发工具的进程 PATH 下，前台 174 个、后台 88 个已加载模块全部来自程序目录或 Windows。退出后前后台和连接描述符均已清理。回执为同目录的 `run-f9c1b754/verification.json`。独立无 SDK 目标机与正式安装标识的首次安装仍待验。

## 历史版本 c876875

该版 Windows x64 安装程序为 `GPTWork/installer-menu-gif-20261128/source/GPTWork/installer-win-x64-8b5011fbf087/AbaqusTools-0.1.0-win-x64-setup.exe`。源码提交 `c876875`，版本 0.1.0，大小 126606267 字节，SHA-256 为 `6d2ef52651ffed472404ce24bca04f5b8d64d9bda7bed5c8c6e894199897403e`，签名状态为 NotSigned。

以独立测试标识从 41c104c 升级，本机安装、运行中保护和卸载的 8 项检查已通过。升级前 1 个、卸载前 16 个数据文件的摘要均保留，快捷方式、注册项和测试进程已清理。中文向导完成后核对了 1698 个应用文件、67 份文档和其中的 825 条链接。第一次向导检测在正常写盘期间触及固定时间限制，改为依据安装写入进展等待后完整通过。回执为 `GPTWork/installer-menu-gif-20261128/verified.json` 和同目录的 `wizard-retry.json`。

开发机上另一份中文路径的免安装程序在无开发工具的 PATH 下运行。前台 174 个、后台 88 个加载模块全部来自成品或 Windows，程序正常退出。回执为 `GPTWork/installer-menu-gif-20261128/run-5cce0916/verification.json`。独立无开发工具 Windows 及正式标识的安装生命周期仍待验收。

## 历史版本 41c104c

Windows x64 安装程序为 `GPTWork/installer-queue-index-20261128/source/GPTWork/installer-win-x64-a4d196da215b/AbaqusTools-0.1.0-win-x64-setup.exe`。应用及安装器来自提交 `41c104c`，版本 `0.1.0`，大小 126589848 字节，SHA-256 为 `0da3162fcbaf3744c01219787c5a8a40640ee1ecb2a060ea51c6c2d07259c215`，签名状态为 NotSigned。免安装入口和清单摘要见[发布记录](RELEASE.md)。

使用同一负载的独立测试标识从 `827a45f` 升级，安装、运行时保护与卸载共 8 项通过。中文向导也已实际完成安装、返回和卸载。1698 个应用文件逐一匹配清单，已安装的 67 份说明中 806 个相对文件链接均可访问。升级前 1 个、卸载前 16 个应用数据文件的摘要均保留，三份安装日志无异常，测试标识、快捷方式和自有进程已清理。回执为 `GPTWork/installer-queue-index-20261128/verified.json`。独立无开发工具 Windows 及正式安装标识的生命周期仍待测试。

另将此版本放到 G 盘独立中文目录，逐一校验 1698 个应用文件和清单。在 PATH 无 Python、.NET 与 Abaqus 的独立进程环境下打开 WinUI，前台 174 个、后台 87 个加载模块全部来自程序目录或 Windows，退出码为 0，后台及连接描述文件已清理。回执为 `GPTWork/installer-queue-index-20261128/run-72e86c58/verification.json`。本机 Windows Sandbox、Hyper-V 均处于禁用状态，实际设备范围见 `GPTWork/installer-queue-index-20261128/environment.json`。

## 历史版本 827a45f

`GPTWork/installer-transfer-context-20261128/source/GPTWork/installer-win-x64-46bcbbe7d191/AbaqusTools-0.1.0-win-x64-setup.exe` 来自应用提交 `827a45f`，版本 `0.1.0`，大小 126576854 字节，SHA-256 为 `3434b2ad49720d1b225cbea08f0af62d445d1d1043fa6788a540de8b64012336`，尚未签名。

本机从 `1b899eb` 升级独立标识的安装，8 项检查全部通过。中文向导完整走过安装、返回以及卸载。1698 份负载与清单逐项一致，安装目录中 67 份文档的 778 个相对链接均可达。升级前 1 份数据文件和卸载前 16 份数据文件均保留原摘要。三份日志均无异常，无残留测试登记、快捷方式或自有进程。回执为 `GPTWork/installer-transfer-context-20261128/verified.json`。

免安装包在 G 盘独立中文路径启动，PATH 中无 Python、.NET 或 Abaqus，前台加载 174 个模块、后台加载 87 个模块，全都来自成品目录或 Windows。窗口和后台正常退出，回执为 `GPTWork/installer-transfer-context-20261128/run-71767467/verification.json`。独立无开发工具 Windows 环境和正式安装标识仍待实测。

## 历史版本 1b899eb

`GPTWork/installer-result-sort-20261128/source/GPTWork/installer-win-x64-c09329df1efe/AbaqusTools-0.1.0-win-x64-setup.exe` 对应应用提交 `1b899eb`，版本 `0.1.0`，大小 126566445 字节，SHA-256 为 `99e0dcb315735bcbb380ff8bc35d4936186af71dd3b6257504e21cc50938ff59`，尚未签名。

本机使用独立安装标识从 `5a056db` 升级，通过 8 项检查。中文向导完成安装，1698 个负载文件与清单逐项一致，67 份文档的 752 个相对文件链接均可达。升级前 1 份、卸载前 16 份数据的摘要保持一致，安装、升级和中文向导三份日志均无异常。免安装程序另在 G 盘独立中文目录启动，PATH 中无 Python、.NET 与 Abaqus，加载的 174 个前台模块和 87 个后台模块均来自程序目录或 Windows。前后台正常关闭。回执在 `GPTWork/installer-result-sort-20261128/verified.json` 和 `GPTWork/installer-result-sort-20261128/run-a65f9f13/verification.json`。独立无开发工具 Windows 上的实际安装仍待验证。

## 历史版本 5a056db

`GPTWork/installer-current-5a056db-20261128/source/GPTWork/installer-win-x64-614f8574eaba/AbaqusTools-0.1.0-win-x64-setup.exe` 对应干净提交 `5a056db`。版本 `0.1.0`，大小 126550417 字节，SHA-256 为 `83fbed26b3717249e800943721281c56a8a582b05817dc17207c5c034f765ddd`，签名状态为 NotSigned。

在 G 盘用独立安装标识完成了从 `de319eb` 到 `5a056db` 的 8 项生命周期核对，以及普通中文向导的选择目录、返回、安装和完成操作。已安装的 1698 个负载文件与清单一致，安装目录内 README 的提交号正确，4 个相对链接可打开。升级和卸载分别保留 1 份及 16 份已核对的应用数据。三份安装日志均无异常或被抑制的弹窗。回执 `GPTWork/installer-current-5a056db-20261128/verified.json`。本机未使用正式标识安装，独立无开发工具的 Windows 环境仍待验收。

## 历史版本 de319eb

`GPTWork/installer-current-de319eb-20261128/source/GPTWork/installer-win-x64-fe1496f9bb88/AbaqusTools-0.1.0-win-x64-setup.exe` 和免安装入口 `GPTWork/release-win-x64-dc388a3f01e3/AbaqusTools/AbaqusTools.WinUI.exe` 均来自干净提交 `de319eb`。安装程序版本为 `0.1.0`，大小为 126532011 字节，SHA-256 为 `91b0e57e9c908a19f3ae5d7fe89f322f7e7e63440fee2f2db6db03562856ff96`，签名状态为 NotSigned。

11 月 28 日使用同一负载的独立测试标识，从 `c847e05` 升级至 `de319eb` 的 8 项检查一次通过。后台运行中会阻止升级或卸载。正常退出后升级成功，从安装目录启动的后台可读取资源和队列并安全退出。普通中文向导也已实测，返回上一步能保留选定的 G 盘中文目录，安装后的 1697 个文件及发布清单逐项匹配。

升级前 1 个、卸载前 16 个应用数据文件的 SHA-256 保持一致，用户保留文件仍可读回。旧版安装、新版升级和新版中文向导三份日志均为零异常、零抑制弹窗，测试登记及快捷方式已移除，无残留自有进程。完整回执为 `GPTWork/installer-current-de319eb-20261128/verified.json`。正式标识安装及无 Python/.NET SDK 的独立 Windows 环境仍待验收。

## 历史版本 c847e05

`c847e05` 的 Windows x64 安装程序为 `GPTWork/installer-current-c847e05-20261128/source/GPTWork/installer-win-x64-b126d3e5d7af/AbaqusTools-0.1.0-win-x64-setup.exe`。免安装入口为 `GPTWork/release-win-x64-af10c900a70a/AbaqusTools/AbaqusTools.WinUI.exe`。安装程序版本为 `0.1.0`，大小为 126526172 字节，SHA-256 为 `c99641885bcba69db3c938ecc57a73dbec7ee40dc4ade8441bc45f8d14c76f97`，签名状态为 NotSigned。

在 G 盘独立测试标识下，从 `a20e35d` 升级至 `c847e05` 的 8 项验收通过，覆盖运行中拒绝升级和卸载、正常退出后升级、从安装目录读取资源和队列、卸载后保留数据。普通中文向导另验选择目录、返回上一步、安装与完成。安装后的 1697 项负载及发布清单逐文件匹配。升级前 1 个、卸载前 16 个应用数据文件的 SHA-256 均保留，用户文件仍在，测试登记及快捷方式均已清除。旧安装、新升级、新向导三份日志均记录成功，异常与受抑制弹框均为 0。完整回执在 `GPTWork/installer-current-c847e05-20261128/verified.json`。正式标识安装与独立无 Python/.NET SDK 的 Windows 环境仍待验收。

同一负载在整套回归运行期间曾出现两次后台启动超时。首次从已安装目录启动和在原配置重试都未能及时取得连接信息，日志从创建至最后一次写入分别为 28.12 秒与 55.04 秒。测试标识最终正常卸载，失败回执及重试记录在 `GPTWork/installer-current-c847e05-20261128/source/GPTWork/installer-lifecycle-1294727b3979`。整套运行结束并静置两分钟后，在全新 G 盘配置中以相同宿主默认时限启动免安装包，1.837 秒取得已认证的健康响应，2.213 秒完成正常退出。随后在另一个空目录执行上述 8 项检查。从安装目录启动、查询资源与队列并退出，日志跨度为 5.34 秒。冷启动记录在 `GPTWork/installer-current-c847e05-20261128/cold-f38b95c6/verification.json`。并发负载下的启动稳定性仍需跟踪。

## 历史版本 a20e35d

`a20e35d` 的 Windows x64 安装程序为 `GPTWork/installer-current-a20e35d-20261128/source/GPTWork/installer-win-x64-49d5f499d912/AbaqusTools-0.1.0-win-x64-setup.exe`。免安装入口为 `GPTWork/release-win-x64-3f6c82f499dd/AbaqusTools/AbaqusTools.WinUI.exe`。安装程序版本为 `0.1.0`，大小为 126508806 字节，SHA-256 为 `3a7a84787ce1cf99262175b9695234199180a05210e3c360fdefab32f28be79e`，签名状态为 NotSigned。

11 月 28 日使用相同负载及独立测试标识，在中文向导中选择 G 盘中文目录、返回上一步，再完成安装。安装后的 1697 个文件和发布清单均与源包一致。另从 `850f753` 升级到 `a20e35d`，8 项检查通过。后台运行中会拒绝升级和卸载，正常退出后升级成功。从新安装目录启动后，正式客户端可读取资源和队列并安全退出。

升级前的 1 个、卸载前的 16 个应用数据文件均逐项核对 SHA-256，用户自行保留的文件也可读回。测试安装登记和快捷方式已移除，无残留自有进程。旧版安装、新版升级、新版中文向导三份日志均记录了安装成功，异常和被抑制的弹窗均为 0。回执为 `GPTWork/installer-current-a20e35d-20261128/verified.json`。正式标识的安装生命周期及独立无 Python/.NET SDK 的 Windows 机器仍待验收。

## 上一版 850f753

`850f753` 的 Windows x64 安装程序为 `GPTWork/installer-current-850f753-20261128/source/GPTWork/installer-win-x64-0edc18aea1b3/AbaqusTools-0.1.0-win-x64-setup.exe`。免安装入口为 `GPTWork/release-win-x64-d76d5340404a/AbaqusTools/AbaqusTools.WinUI.exe`。安装版本为 `0.1.0`，大小为 126495187 字节，SHA256 为 `ee8ad45b2464f0d9ca8c6b9c8f44f1a01ed866e9dfbb5643fdf09a8c5f68ee45`，签名状态为 NotSigned。

在 G 盘独立测试标识下，中文向导完成了目录选择、返回、安装和完成，安装后逐文件核对了 1697 项负载及发布清单。另从 `3ff3fa2` 升级至 `850f753`，8 项检查通过，覆盖运行中拒绝升级和卸载、退出后升级、从实际安装目录读取资源和队列、卸载后保留用户文件。旧版安装、新版升级和新版普通向导三份日志均为零异常、零抑制弹窗。升级前 1 个、卸载前 16 个应用数据文件的 SHA256 保持一致，测试登记和快捷方式均已移除。完整回执为 `GPTWork/installer-current-850f753-20261128/verified.json`。正式标识安装与独立无开发环境 Windows 仍待验收。[免安装包校验](RELEASE.md)

上一轮从 `c4bbe73`（构建器 `648f5b4`）升级至 `3ff3fa2` 的 8 项检查、普通向导和数据保留回执为 `GPTWork/installer-current-3ff3fa2-20261128/verified.json`。

## 上一修正版（构建器 648f5b4）

浮动通知版的 Windows x64 安装程序为 `GPTWork/installer-final-c4bbe73-20261128/source/GPTWork/installer-win-x64-1357614b12b3/AbaqusTools-0.1.0-win-x64-setup.exe`。直接启动同版本可打开项目目录下的 `GPTWork/release-win-x64-b3de1167dc27/AbaqusTools/AbaqusTools.WinUI.exe`。[免安装版发布记录](RELEASE.md)

安装程序版本为 `0.1.0`，应用标识为 `AbaqusTools.Workbench.WinUI3`。安装器构建脚本取自干净提交 `648f5b4`，应用负载取自 `c4bbe73`。文件大小为 126480996 字节，SHA256 为 `2f0a625e5a21a7dd11178f6af312fc6f372d5641a778758928fb818358eed247`，签名状态为 NotSigned。普通安装器和专用测试安装器使用相同的 1697 个文件和发布清单。汇总回执为 `GPTWork/installer-final-c4bbe73-20261128/verified-fix.json`。

本机 G 盘的测试标识已实际走过中文向导的目标位置、准备安装、上一步、安装和完成。返回时保留所选中文路径，安装文件与清单逐项一致，随后卸载并核对了快捷方式和登记的移除。向导记录为 `GPTWork/installer-final-c4bbe73-20261128/wizard-e90ae0d2e3/stages.json`。另从 `9d862b5` 旧包升级至本版，8 项检查通过，覆盖运行中阻止升级和卸载、退出后升级、已安装后台的资源与队列读取，以及正常卸载。升级前 1 个、卸载前 16 个数据文件摘要逐项一致。修正版向导和修正版静默升级日志均为 0 个异常、0 个被抑制的提示框。正式标识的实际安装和无开发环境的独立 Windows 机器仍待验收。

11 月 28 日撤回使用旧构建器生成的安装候选（包括 `069e05f63988` 和下列历史安装包）。旧版文件校验使用仍含 `{app}` 的目标路径，导致中文安装向导逐文件弹错；静默操作会抑制错误框并返回成功。重现日志为 `GPTWork/installer-final-c4bbe73-20261128/wizard-638132640b/wizard.log`。修正版将清单 SHA256 写入 Inno 的文件条目，编译时按文件核对摘要，解包写入时由 Inno 检查数据。验收同时读取安装日志并重新计算磁盘文件摘要。独立修改测试夹具的 XBF 后，真实编译器拒绝生成安装器。[Inno 文件校验说明](https://jrsoftware.org/inno-setup/documentation/topic_filessection.htm)

## 已撤回的历史安装候选

上一版 Windows x64 安装候选为 `GPTWork/installer-win-x64-3cb0dabd8612/AbaqusTools-0.1.0-win-x64-setup.exe`，版本 `0.1.0`，应用标识 `AbaqusTools.Workbench.WinUI3`。构建脚本和完整负载均取自干净提交 `9d862b58f2f6f6e1dd66909f39907721f64d2789`。文件大小 126373281 字节，SHA256 为 `2bfb23aaf9c60be85e2b8673bdc70763bd7b9626d08361b3d11850602b155b14`。[目录包与校验回执](RELEASE.md)

普通安装器当前未签名。专用测试安装器位于 `GPTWork/installer-win-x64-04eb75c80023/AbaqusTools-0.1.0-win-x64-setup.exe`，SHA256 为 `8fc70f8f4487d7879439b39dc22e25ff1425ca5d3084260033c15880e0d9e777`。其标识 `AbaqusTools.Workbench.WinUI3.Test.fa0dbad4b19e` 用于隔离验收。两份安装器均含 1694 个清单条目及发布清单自身。

历史正式候选中，`98d1bc7` 位于 `GPTWork/installer-win-x64-d7cfe7a56959`，`1fc22fd` 位于 `GPTWork/installer-win-x64-166c12194af4`，`b85c24b` 位于 `GPTWork/installer-win-x64-69f4b496676b`，`ee1f79f` 位于 `GPTWork/installer-win-x64-7f9e23f7bf10`。

上一目录包 `51cc69f` 的测试标识安装验收回执为 `GPTWork/installer-lifecycle-f59eb537070a/verification.json`。运行中的后台能阻止升级和卸载，空闲后正常升级和卸载，用户数据摘要保持一致。

## 旧版升级实测

11 月 27 日在 G 盘，用专用标识把 `98d1bc7` 升至 `9d862b5`。8 项检查全部通过，覆盖安装目标保护、首次安装、运行中阻止升级和卸载、退出后升级、升级后客户端读取及正常卸载。升级后 1 个、卸载后 16 个数据文件的 SHA256 均与操作前一致。用户文件保留，登记和快捷方式已移除，测试进程均已退出。回执为 `GPTWork/installer-lifecycle-1a53a627112c/verification.json`，复核为 `GPTWork/lifecycle-damage-9d862b5-20261127/run/complete.json`。

11 月 27 日在本机 G 盘新建的中文路径，使用专用标识从 `1fc22fd` 升级至 `98d1bc7`。8 项检查全部通过。安装器拒绝陌生目录和目录联接，首次安装后逐文件校验。后台运行时升级与卸载均被阻止，后台正常退出后升级成功，客户端从新安装目录读取资源及队列并正常关闭。升级前的 1 个、卸载前的 16 个应用数据文件逐项 SHA256 一致。正常卸载后用户文件保留，两个程序版本、测试登记及菜单快捷方式已移除，自有测试进程全部退出。原始回执为 `GPTWork/installer-lifecycle-329183fe8a13/verification.json`，独立复核为 `GPTWork/lifecycle-group-order-98d1bc7-20261127/retry/complete.json`。本次采用静默安装，交互式安装向导仍待验证。

11 月 25 日在本机 G 盘以专用测试标识从 `ee1f79f` 升级至 `1fc22fd`。测试安装器使用与上述候选相同的 1692 个负载文件。8 项检查通过，覆盖拒绝占用目录和目录联接、全文件校验、后台运行时保护升级与卸载、退出后升级、安装后的客户端访问和正常卸载。升级前的 1 个、卸载前的 16 个应用数据文件均逐项核对 SHA256。用户文件保留，程序版本、测试登记和快捷方式已移除，自有测试进程均已结束。回执为 `GPTWork/installer-lifecycle-94df87bd0361/verification.json`。

`ee1f79f` 的测试标识安装程序位于 `GPTWork/installer-win-x64-a2fc9bd03b73`。在本机 G 盘的中文路径，从同一测试标识的 `51cc69f` 升级至 `ee1f79f`。首次安装、运行中拒绝升级/卸载、正常退出后升级、安装后访问冻结后台、卸载与数据保留共 8 项通过。升级前的 1 个文件与卸载前的 14 个数据文件逐项摘要一致。测试登记及快捷方式已移除，用户文件保留。回执为 `GPTWork/installer-lifecycle-34e68d8d7ff7/verification.json`。

## 使用

1. 正常结束任务并退出工作台，再运行 `AbaqusTools-0.1.0-win-x64-setup.exe`。如果曾选择“后台继续”，先重新打开工作台，等待任务结束后正常退出。
2. 默认按用户安装到 `%LOCALAPPDATA%/Programs/AbaqusTools`，不要求管理员权限。也可选择本机空目录；拒绝磁盘根目录、网络路径、目录链接及含其他文件的陌生目录。
3. 从开始菜单打开“Abaqus Workbench”。安装后不会自动启动应用或求解。Abaqus 及许可证仍由目标机提供。
4. 升级时运行新包并选择原安装目录。该目录的程序或后台仍在运行时明确拒绝，不替用户终止计算。
5. 通过 Windows 应用列表或安装目录的 `unins000.exe` 卸载。卸载同样拒绝活动后台，只移除安装器登记的程序文件和入口；队列、配置、工程模型及结果不在卸载清单中。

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

在可用的交互桌面上，为上述命令追加 `--check-desktop`，可在升级后、卸载前运行[完整自检](RELEASE.md#随包自检)。验收器使用新包清单的 `files` 计算文件数，并单独比较清单摘要。若报告缺少 `runtimeOrigins` 或统计不符，先保存本次 `verification.json` 和自检报告，确认测试注册和正在运行的进程后再处理。

检查器应构建到普通GPTWork目录，如 `dotnet build tests/winui_host/ControlPlaneHost.Tests.csproj --no-restore -o GPTWork/installer-lifecycle-host`，避免不同Windows执行账户无法访问pytest创建的私有目录。验证器在任何安装前执行检查器纯状态检查；工具不可运行则直接停止，不留下新安装。后台正常退出后记录data/post-data/installed-host内实际数据库及旁文件，升级和卸载分别核对完整文件清单与SHA256；这些数据必须完整保留。该项不等于验证所有历史配置的数据库格式迁移。

测试标识的本机向导与静默安装分别验收。正式身份、签名/SmartScreen 及无开发环境目标机仍待验证。

## 工具依据

采用[按用户安装规则](https://jrsoftware.org/inno-setup/documentation/topic_setup_privilegesrequired.htm)，关闭[自动结束应用](https://jrsoftware.org/inno-setup/documentation/topic_setup_closeapplications.htm)，利用[安装/卸载事件](https://jrsoftware.org/inno-setup/documentation/topic_scriptevents.htm)检查前置条件和[文件回调](https://jrsoftware.org/inno-setup/documentation/topic_scriptinstall.htm)验证摘要。下载遵循[官方签名校验说明](https://jrsoftware.org/inno-setup/downloads/verify)。
