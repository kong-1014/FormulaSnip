# FormulaSnip 项目迁移报告

生成时间：2026-08-01

## 结论

D 盘项目已完成安全复制和验证。C 盘原项目在整个迁移过程中均未移动、未删除、未覆盖。

## 路径与空间

| 项目 | 结果 |
| --- | --- |
| 原项目 | `C:\Users\kongs\Desktop\Formula2latex` |
| 新项目 | `D:\Projects\FormulaSnip` |
| 迁移前原项目总大小 | 4,791,812,072 bytes（约 4.46 GiB） |
| Robocopy 完成时 D 盘副本 | 1,947,114,786 bytes（约 1.81 GiB） |
| 当前 D 盘项目大小 | 4,665,421,243 bytes（包含新 `.venv` 与本次 D 盘构建目录） |
| 当前 C 盘原项目大小 | 4,801,271,402 bytes（仍完整保留） |
| D 盘剩余空间 | 56,591,044,608 bytes（约 52.70 GiB） |

## 复制范围与排除项

已复制：源代码、README、requirements、PyInstaller spec、installer、assets、`.runtime/models`、tests、scripts、`dist`、release 安装包、隐藏 `.gitignore`、迁移清单和项目文档。

原项目未发现 `.git`，因此没有可迁移的 Git 历史、分支或工作区状态。

以下为可再生内容，未通过 Robocopy 迁移：

| 原 C 盘目录 | 大小 | 原因 |
| --- | ---: | --- |
| `.venv` | 2,403,115,143 bytes | 虚拟环境内含旧路径，已在 D 盘重建。 |
| `.venv_partial_311` | 14,630,805 bytes | 不完整虚拟环境。 |
| `.python311` | 78,891,069 bytes | 可重新安装的便携 Python。 |
| `build` | 310,395,375 bytes | PyInstaller 中间产物。 |
| `.build_runtime` | 1,324,855 bytes | 构建缓存；D 盘已重新生成。 |
| `tools` | 36,809,072 bytes | 可重新下载的安装器。 |
| `.pytest_cache`、`__pycache__` | 3,762 bytes | 测试/字节码缓存。 |
| `.runtime/cache`、`.runtime/appdata-smoke` | 各 147,941 bytes | 临时缓存/测试数据；保留 `.runtime/models`。 |

正式模型保留在 D 盘：`D:\Projects\FormulaSnip\.runtime\models`（119,654,633 bytes）。

## 路径依赖处理

- 应用用户数据继续使用 `%LOCALAPPDATA%\FormulaSnip`，不依赖项目所在盘符。
- PyInstaller spec、构建脚本和安装脚本均使用相对项目路径；最终 EXE 使用 PyInstaller 资源目录。
- README 中旧项目目录名已改为 `FormulaSnip`。
- `requirements.txt` 的中文注释已改为 ASCII，解决中文 Windows 上 pip 按 GBK 读取无 BOM UTF-8 文件的失败。
- 冒烟脚本已禁止向 `dist` 运行时源码写入 `__pycache__`。
- 构建日志未出现旧项目路径 `C:\Users\kongs\Desktop\Formula2latex`。

## D 盘开发环境

- Python：`D:\Projects\FormulaSnip\.venv\Scripts\python.exe`
- Python 版本：3.12.0
- 依赖：从现有 requirements 安装，并以原环境导出的 105 个精确版本作为约束。
- 关键导入：Pix2Text、PySide6、PyInstaller 成功。
- `pip check`：`No broken requirements found.`
- 备注：PyInstaller 构建期间 Ultralytics 自动补装了可选依赖 `lap 0.5.13`；未修改 C 盘环境或项目 requirements。

## 验证结果

| 验证项 | 结果 |
| --- | --- |
| 关键文件 SHA-256 比较 | 16/16 一致 |
| 全部自动测试 | 40 passed（3.28 秒） |
| D 盘 PyInstaller 构建 | 成功 |
| D 盘 onedir 真实公式识别 | 成功，结果 `\mathrm{x}^{2}+\mathrm{y}^{2}=\mathrm{z}^{2}` |
| D 盘独立 EXE 启动 | 成功，进程路径为 `D:\Projects\FormulaSnip\dist\FormulaSnip\FormulaSnip.exe`，窗口响应正常 |
| 界面可见元素 | 作者标识、选择图片、Ctrl+V、LaTeX、复制、历史记录入口均已确认 |
| 历史、搜索、删除、持久化、导出等逻辑 | 由 40 项临时目录自动测试覆盖并通过 |
| D 盘最终 dist 运行时 `__pycache__` | 0 个 |
| D 盘 Inno Setup 安装包 | 成功 |

为避免向真实 `%LOCALAPPDATA%\FormulaSnip` 历史数据库写入验收记录，GUI 上传/粘贴的端到端识别没有直接操作真实用户数据；等价流程已由临时数据目录冒烟测试和自动测试验证。

## 发布产物

- EXE：`D:\Projects\FormulaSnip\dist\FormulaSnip\FormulaSnip.exe`
- 安装包：`D:\Projects\FormulaSnip\release\FormulaSnip-Setup-1.0.0.exe`
- 安装包大小：444,843,382 bytes（约 424.24 MiB）
- SHA-256：`308C5B9F9B745B34474C7DF20BD495B04CF3AD2908754D26940297F64ECEF699`

## C 盘项目外相关位置（仅检查，未删除）

| 类型 | 路径 | 大小 | 处理建议 |
| --- | --- | ---: | --- |
| 用户历史、设置、数据库 | `%LOCALAPPDATA%\FormulaSnip` | 129,469 bytes | 必须保留；包含历史、收藏、备注和设置。 |
| 当前已安装应用 | `%LOCALAPPDATA%\Programs\FormulaSnip` | 1,380,761,491 bytes | 独立于源码迁移；可继续使用或以后通过 Windows 卸载。 |
| pip 全局缓存 | `%LOCALAPPDATA%\pip\Cache` | 2,347,100,641 bytes | 可通过 pip 缓存命令清理，但可能影响其他 Python 项目；本次不处理。 |
| Ultralytics 全局设置 | `%APPDATA%\Ultralytics` | 505 bytes | 很小的全局依赖设置；不必移动。 |
| Hugging Face / Torch 用户缓存 | 常见目录均不存在 | 0 bytes | 无需处理。 |

## 可以在新会话中考虑清理的内容

仅在确认 D 盘项目和安装包满足需求后：

1. 重新用 Codex 打开 `D:\Projects\FormulaSnip`，复查本报告和 D 盘测试结果。
2. 确认 C 盘原项目不再需要后，由**新 Codex 会话**执行旧项目清理；当前会话不会删除它。
3. 旧项目删除后，如需释放额外空间，可单独评估 C 盘旧 `.venv`、`build`、`.python311`、`.build_runtime`；这些都位于旧项目内，随旧项目一并处理即可。
4. 不要删除 `%LOCALAPPDATA%\FormulaSnip`，除非明确希望永久删除 FormulaSnip 历史记录、数据库、收藏、备注和设置。
5. 不要直接移动或删除 pip、Hugging Face、Torch 等全局缓存；它们可能被其他 Python 项目共享。

## 密钥提醒

迁移过程中未发现项目根目录 `.env` 文件。若后续新增 `.env` 或其他密钥文件，请只在受控环境中复制，勿将其提交到版本控制或上传到公开位置。
