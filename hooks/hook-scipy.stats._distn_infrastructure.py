"""保留 SciPy 分布基础模块的源码语义。

该模块使用 ``exec`` 动态清理临时变量；冻结为字节码后 PyInstaller 会错误移除循环
变量 ``obj``，因此需要和 Torch 的兼容钩子一样改用源码收集模式。
"""

module_collection_mode = "py"
