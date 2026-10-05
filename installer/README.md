# FormulaSnip 安装包

本目录使用 Inno Setup 6，把 PyInstaller 的 `onedir` 成品制作成普通 Windows
安装程序。安装范围是当前用户，不需要管理员权限。

`languages\ChineseSimplified.isl` 来自 Inno Setup 官方翻译页列出的简体中文
维护文件，因此构建机无需额外安装语言包。

## 前置条件

1. 已运行 `scripts\build_exe.ps1`，且 `dist\FormulaSnip\FormulaSnip.exe`
   和 `dist\FormulaSnip\_internal` 均存在。
2. 已安装 [Inno Setup 6](https://jrsoftware.org/isdl.php)。

## 一键构建

在项目根目录执行：

```powershell
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1
```

脚本会自动寻找常见安装位置中的 `ISCC.exe`，检查完整 onedir 和内置公式模型，
清理旧版 FormulaSnip 安装包，编译并输出文件大小与 SHA-256。

如果 Inno Setup 位于自定义目录：

```powershell
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 `
  -IsccPath "D:\Tools\Inno Setup 6\ISCC.exe"
```

## 发布新版本

稳定的 `AppId` 位于 `FormulaSnip.iss`，升级时不得修改。将应用源码中的版本号
同步更新后，可直接传入三段式版本号：

```powershell
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 `
  -Version 1.1.0
```

最终文件为 `release\FormulaSnip-Setup-<版本>.exe`。

## 安装与数据

- 默认目录：`%LOCALAPPDATA%\Programs\FormulaSnip`
- 开始菜单快捷方式：总是创建
- 桌面快捷方式：安装向导中可选，默认不勾选
- 卸载入口：Windows“设置 → 应用 → 已安装的应用”
- 用户设置、历史、缓存：`%LOCALAPPDATA%\FormulaSnip`

覆盖升级时，安装器只会先清理安装目录中的
`_internal\runtime_sources`，再复制新版本文件，避免旧缓存残留；不会触碰用户
数据目录。

卸载默认保留用户数据和模型缓存，以便重装后继续使用。彻底清除时，应先退出
程序、正常卸载，再手动删除 `%LOCALAPPDATA%\FormulaSnip`。该操作会永久删除
历史记录、设置和模型缓存，请先导出需要保留的数据。

## 数字签名

项目目前没有正式代码签名证书，因此不会伪造签名或使用自签名证书。
`FormulaSnip.iss` 已预留 `SignTool` 注释；获得可信证书后，在构建电脑上安全
配置签名工具，再启用相应两行。不要把证书、私钥或密码写入仓库。
