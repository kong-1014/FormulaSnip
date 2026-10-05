# 迁移前路径依赖检查

检查日期：2026-08-01

## 已确认无需改动的运行路径

- `formulasnip/runtime.py` 使用 `%LOCALAPPDATA%\\FormulaSnip` 保存设置、历史记录、缩略图和日志，不依赖项目所在盘符。
- `FormulaSnip.spec` 通过 `Path(".runtime/models/...").resolve()` 取得构建时模型；它是相对项目根目录的路径，迁移到 D 盘后会自动指向新目录。
- 打包运行时使用 PyInstaller 的 `sys._MEIPASS` 资源目录，正式 EXE 不依赖开发项目路径。
- `scripts/build_exe.ps1` 使用相对 `.venv\\Scripts\\python.exe`。
- `installer/FormulaSnip.iss` 使用相对 `dist`、`assets` 和 `release` 路径；安装后的用户数据仍在 `%LOCALAPPDATA%\\FormulaSnip`。

## 已处理或排除的开发期绝对路径

| 位置 | 内容 | 处理 |
| --- | --- | --- |
| `.build_runtime/ultralytics/settings.*` | 包含原项目下的 `datasets` 绝对路径 | 这是 PyInstaller 临时构建缓存，迁移时排除并由 D 盘重新构建。 |
| `.build_runtime/matplotlib/fontlist-*` | Windows 字体的 C 盘绝对路径 | 临时字体缓存，迁移时排除并重新生成。 |
| `.runtime/cache`、`.runtime/appdata-smoke` | 测试/模型缓存与临时数据 | 迁移时排除；保留 `.runtime/models` 以支持 D 盘重新打包。 |
| README | 旧项目目录名 `Formula2latex` | 已改为 `FormulaSnip`，不再提示旧目录名。 |

## 不应迁移的用户级路径

- `%LOCALAPPDATA%\\FormulaSnip`：用户历史记录、SQLite 数据库、收藏、备注、设置和缩略图；保持原地，不随源码目录迁移。
- Hugging Face、PyTorch、pip 等全局缓存：可能被其他项目共享，只做检查和统计，不能在本次迁移中移动或删除。
