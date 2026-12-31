# 回归验证

## 准备

在 Windows x64 项目根目录使用项目虚拟环境。在非系统盘设置独立的临时目录和配置。真实源文件只读，准备隔离样例，在运行前核对临时文件和输出的实际路径。[开发流程](../05-development/WORKFLOW.md)列出了环境设置和分项命令。

## 自动化检查

```powershell
.\.venv\Scripts\python.exe -m pytest tests/common/test_documentation_navigation.py tests/common/test_release_readme.py -q --basetemp=GPTWork/pytest-docs
.\.venv\Scripts\python.exe -m pytest tests/control_plane/test_execution_options.py -q --basetemp=GPTWork/pytest-execution
```

使用空的专用测试目录。根据[功能索引](../03-features/FUNCTION_INDEX.md)补充所改模块的测试。每次记录源码版本、运行环境、通过数、失败项和未执行的检查。

## 结果核对

| 范围 | 复测内容 |
|---|---|
| 作业与资源 | 参数传递、选择保持、进程身份、状态增量更新、上游依赖和中断恢复 |
| 远端 | 主机身份、断开重连、提交回执丢失、失败重试和传输目标保护 |
| 后处理 | 自选输出、方向和单位、缺失通道、截面积分、组色标、缓存失效、取消与重试 |
| 图像与结果 | PNG 背景、动画帧数和时长、索引范围、连续翻页、导出文件内容 |
| 发布 | 清单、离线手册、打包运行时、启动和关闭、安装升级与窗口配置恢复 |

## 验收边界

按[业务页面步骤](NATIVE_ACCEPTANCE.md)记录真实窗口操作。用已知参考值检查计算结果，分别记录冷启动和复用路径。性能对照须保持输入、选项和执行环境可比。对未准备的模型、许可证、目标机或远端环境标记未执行，详见[发布核对表](COMPLETION_AUDIT.md)。
