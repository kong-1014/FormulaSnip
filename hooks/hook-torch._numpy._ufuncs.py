"""让 PyInstaller 以源码形式收集 torch._numpy._ufuncs。

PyInstaller 把这个模块冻结为字节码时，会错误处理模块级循环中的 ``name`` 变量，
导致打包版导入 torchvision 时抛出 ``NameError``。源码收集模式让 Python 在启动时
正常编译该模块，同时不改动第三方依赖本身。
"""

module_collection_mode = "py"
