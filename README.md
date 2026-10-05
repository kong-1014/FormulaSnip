# FormulaSnip

FormulaSnip 是一个简洁的 Windows 本地公式识别工具。选择公式图片或按
`Ctrl+V` 粘贴截图后，程序使用 Pix2Text 在后台识别并给出可编辑、可复制的
LaTeX 代码。

> 当前版本：`1.0.0`

## 已实现功能

- 选择 PNG、JPG、JPEG 图片
- `Ctrl+V` 直接粘贴剪贴板截图
- 左侧原图预览，右侧 LaTeX 编辑区
- 一键复制 LaTeX、重新识别、清空
- 自动移除 ```` ```latex ```` 等 Markdown 代码块标记
- 模型延迟加载与识别均在后台线程运行，界面保持响应
- 识别和图片读取错误显示为中文提示
- 模型加载一次后重复使用
- 成功识别后自动保存本机历史记录，并避免连续重复记录
- 历史记录分页、缩略图缓存、原图详情、搜索、筛选和排序
- 收藏、备注、复制、恢复到主界面、重新识别、删除和清空
- 单条记录导出为 PNG + TXT，全部或当前筛选结果导出为 CSV
- 历史自动保存、最大数量、原图保存和退出清理设置
- SQLite 数据库版本迁移、损坏备份与自动重建
- “设置 → 外观”支持跟随系统、浅色和深色模式，切换立即生效
- 八种柔和主题色与 QColorDialog 自定义 Accent Color
- 自定义 JPG/JPEG/PNG/WEBP/BMP 背景、Cover/Contain/拉伸/居中/平铺
- 背景透明度、明暗遮罩、预处理模糊、实时预览与恢复默认外观
- 30%～95% 卡片不透明度，主卡片、Tab、历史与设置页共享连续玻璃背景

## 外观与个性化

打开主窗口“设置”标签，再进入“外观”。外观设置修改后会立即预览并自动保存，
无需重新启动；主题刷新不会重建 OCR 工作线程，也不会改变待识别的公式图片。
“卡片不透明度”只调节工作区的玻璃材质，不改变整个窗口透明度；LaTeX 编辑器
会自动使用更高的不透明度下限，确保复杂背景下仍然可读。

用户选择的背景会先验证格式、大小和像素尺寸，再复制到 FormulaSnip 私有目录；
程序还会生成最大边长 2560 像素的显示缓存。Pillow 高斯模糊仅在背景或模糊参数
变化时预处理，窗口重绘和缩放不会重复读取原图或实时执行高成本模糊。

```text
%LOCALAPPDATA%\FormulaSnip\appearance\backgrounds\  # 私有背景副本
%LOCALAPPDATA%\FormulaSnip\appearance\cache\        # 优化显示缓存
%LOCALAPPDATA%\FormulaSnip\config\settings.ini      # 外观与历史设置
```

关闭“启用自定义背景”只会恢复主题纯色背景，不会删除私有副本。“恢复默认外观”
同样保留副本；只有“移除背景图片”会删除 FormulaSnip 管理的副本，用户原图始终
不会被修改或删除。卸载程序默认保留这些用户数据。

## 识别历史记录

点击主窗口上方的“历史记录”标签即可查看。列表每页最多显示 30 条，只读取
缩略图；选择一条记录后才在后台读取原图，因此大量记录不会一次加载全部大图。

历史页面支持：

- 搜索 LaTeX 或备注
- 筛选全部、已收藏、今天、最近 7 天
- 按最新或最早排序
- 复制历史 LaTeX
- 将图片和 LaTeX 加载回主界面，或使用原图重新识别
- 收藏/取消收藏、编辑备注
- 删除单条记录或清空全部记录（均有确认提示）
- 将单条记录导出为 PNG 原图和 UTF-8 TXT
- 将全部或当前搜索/筛选结果导出为 UTF-8 with BOM CSV，Windows Excel
  可直接打开中文内容

只有识别成功且 LaTeX 非空时才自动保存。如果本次图片和 LaTeX 与最近一条
记录完全一致，不会重复创建记录。

### 保存位置和隐私

Windows 默认数据根目录为：

```text
%LOCALAPPDATA%\FormulaSnip
```

具体文件：

```text
%LOCALAPPDATA%\FormulaSnip\data\history.db
%LOCALAPPDATA%\FormulaSnip\data\history_images\*.png
%LOCALAPPDATA%\FormulaSnip\cache\history_thumbnails\*.jpg
%LOCALAPPDATA%\FormulaSnip\config\settings.ini
```

数据库只保存相对路径，程序移动或重新安装不会使图片路径失效。所有历史数据
只保存在本机，不会上传，也不包含 API 密钥。原图采用独立 PNG 文件而不是
SQLite BLOB，可避免大图使数据库和 WAL 文件迅速膨胀；删除记录时对应原图和
缩略图会同步清理。

可以为测试或便携场景临时设置 `FORMULASNIP_DATA_DIR` 覆盖数据根目录；正式
使用无需设置。

### 历史设置和数量限制

在“历史记录”页面点击“历史设置”：

- “成功识别后自动保存”：总开关，默认开启
- “最大保存数量”：默认 500 条，可设为 1–10000
- “保存原始图片”：关闭后新记录只保留缩略图，无法恢复、重新识别或导出原图
- “退出时清理”：退出时再次检查数量限制，默认开启

超过数量限制时会优先删除最早的未收藏记录；收藏记录默认不会被自动清理。
如果收藏数量已达到上限，实际记录总数可能暂时超过上限。

### 卸载和彻底删除

删除程序或卸载后，历史记录仍保留在 `%LOCALAPPDATA%\FormulaSnip`，以后重新
安装可以继续使用。若要彻底删除全部本地历史：

1. 先在历史页面点击“清空历史”并确认。
2. 退出 FormulaSnip。
3. 在文件资源管理器地址栏输入 `%LOCALAPPDATA%`，删除其中的
   `FormulaSnip` 文件夹。

第 3 步也会删除本地模型缓存和所有设置，且不可恢复，请先按需导出。

### 数据库损坏处理

启动时程序会执行 SQLite 完整性检查和版本迁移。如果检测到数据库损坏，会把
旧文件备份为：

```text
history.db.corrupt-年月日-时分秒.bak
```

然后自动创建新数据库，并显示中文提示。若用户数据目录不可写，历史标签会提示
暂不可用，但图片识别功能仍可继续使用。可关闭程序后备份并删除
`%LOCALAPPDATA%\FormulaSnip\data\history.db`，下次启动会自动重建。

## 运行环境

- Windows 10/11 64 位
- Python 3.12（必须是 64 位）
- 源码首次识别需要下载 Pix2Text 模型；交付版 EXE 已内置模型，可离线识别
- 建议预留至少 5 GB 磁盘空间和 8 GB 内存

## Windows：从零安装到运行

以下命令均在 PowerShell 中执行。

### 1. 安装 Python 3.12

从 [Python 官方下载页](https://www.python.org/downloads/windows/) 安装
64 位 Python 3.12。安装时建议勾选 **Add python.exe to PATH**。

安装后确认：

```powershell
py -3.12 --version
```

应该看到类似 `Python 3.12.x`。

### 2. 进入项目并创建虚拟环境

```powershell
cd <项目所在目录>\FormulaSnip
py -3.12 -m venv .venv
```

### 3. 激活虚拟环境

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

命令行开头出现 `(.venv)` 表示激活成功。

### 4. 安装依赖

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Pix2Text 会安装 PyTorch、ONNX Runtime 等较大的依赖，耗时较长属于正常情况。

### 5. 运行测试

```powershell
python -m pytest -q
```

### 6. 启动程序

```powershell
python run.py
```

选择仅包含一个公式、背景干净且四周有适量留白的图片，识别效果通常更好。
如果尚未运行模型下载脚本，源码首次识别会下载并加载模型，可能需要几分钟。

## 生成测试图并验证真实识别

```powershell
python scripts\generate_test_formula.py
powershell -ExecutionPolicy Bypass -File scripts\download_model.ps1
python scripts\smoke_recognizer.py
python scripts\smoke_history.py
python scripts\smoke_appearance.py
python scripts\smoke_frozen_bundle.py
```

生成的图片位于 `test_data\simple_formula.png`。真实识别脚本会加载和调用
Pix2Text。正常情况下程序会自动下载模型；如果 Hugging Face API 连接失败，
`download_model.ps1` 会从国内镜像逐文件断点下载并校验两个 ONNX 权重的
SHA256。`smoke_history.py` 还会使用临时用户目录验证真实识别、自动保存、
关闭并重新打开后的持久化以及恢复到主界面，不会接触真实历史数据库。
`smoke_appearance.py` 会使用临时用户目录导入测试背景、切换深色主题并离屏渲染
“设置 → 外观”截图，背景数据不会进入 OCR 输入。
`smoke_frozen_bundle.py` 则直接使用最终 `dist\FormulaSnip\_internal` 中经过
过滤的第三方运行源码和内置模型，验证打包链路未依赖开发机绝对路径。

## 打包 Windows EXE

确保虚拟环境已激活并已安装 `requirements-dev.txt`，然后执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

成品位于：

```text
dist\FormulaSnip\FormulaSnip.exe
```

这是 **onedir** 打包：请保留 `dist\FormulaSnip` 文件夹中的全部文件，不能只
单独复制 EXE。采用 onedir 是因为 Pix2Text、PyTorch 和 ONNX Runtime 体积较大，
同时能显著缩短每次启动前的解压等待。

当前交付版已把经过 SHA256 校验的 MFR 1.5 模型放入成品目录，因此复制完整
`dist\FormulaSnip` 文件夹到新电脑后，可以直接离线识别。

## 制作 Windows 安装包

FormulaSnip 使用 Inno Setup 6 把完整 `onedir` 制作为当前用户安装包。安装到：

```text
%LOCALAPPDATA%\Programs\FormulaSnip
```

不要求管理员权限。安装程序会创建开始菜单快捷方式、提供可选桌面快捷方式，
注册 Windows“设置 → 应用”卸载入口，并在完成页提供“运行 FormulaSnip”选项。

### 1. 先生成 dist

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

确认 `dist\FormulaSnip\FormulaSnip.exe` 和 `_internal` 目录均存在。安装器会
递归收录该目录全部文件，包括 PySide6、Pix2Text、ONNX Runtime 与内置模型。

### 2. 安装 Inno Setup

从 [Inno Setup 官方下载页](https://jrsoftware.org/isdl.php) 安装 Inno Setup 6。
使用默认位置即可；构建脚本会自动查找 `ISCC.exe`。未安装时脚本会显示清晰的
中文提示，也可以通过 `-IsccPath` 指定自定义路径。

### 3. 一键构建

```powershell
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1
```

最终安装包：

```text
release\FormulaSnip-Setup-1.0.0.exe
```

脚本会先检查 onedir 与内置模型、清理旧安装包，再调用 Inno Setup 编译，并
输出文件大小与 SHA-256。

### 修改版本号

下个版本需要同步修改：

1. `formulasnip\__init__.py` 中的 `__version__`。
2. README 顶部版本说明。
3. 构建时传入新版本，例如：

```powershell
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 `
  -Version 1.1.0
```

`installer\FormulaSnip.iss` 中的稳定 `AppId` 不能修改，否则 Windows 会把
新版本视为另一款软件，无法正常覆盖升级。

### 安装、卸载与重装测试

1. 双击 `release` 中的 Setup，检查欢迎页、目录页和桌面快捷方式选项。
2. 安装后从开始菜单和桌面快捷方式分别启动，验证选图、`Ctrl+V`、识别、
   复制和历史记录。
3. 关闭后再次启动，确认历史仍在 `%LOCALAPPDATA%\FormulaSnip`。
4. 在 Windows“设置 → 应用”或开始菜单中运行卸载程序。
5. 确认 `%LOCALAPPDATA%\Programs\FormulaSnip` 已删除；用户数据默认保留。
6. 再次安装相同或更高版本，确认无错误且历史仍可读取。

当前版本没有正式代码签名证书，因此 Windows SmartScreen 可能显示未知发布者。
项目不会使用自签名证书冒充正式签名；Inno Setup 脚本中已预留可信证书配置说明。

## 项目结构

```text
FormulaSnip/
├─ formulasnip/
│  ├─ app.py                  # QApplication 与程序入口配置
│  ├─ main_window.py          # 主窗口与用户交互
│  ├─ settings.py             # 用户目录中的历史和外观设置
│  ├─ appearance/
│  │  ├─ models.py            # 外观配置、默认值和容错归一化
│  │  ├─ palette.py           # 语义调色板与 Accent 预设
│  │  ├─ theme_manager.py     # 系统/浅色/深色主题与动态 QSS
│  │  ├─ background_manager.py# 背景验证、私有复制和模糊缓存
│  │  └─ background_widget.py # 主窗口背景绘制和缩放策略
│  ├─ history/
│  │  ├─ history_models.py    # 历史数据模型
│  │  ├─ history_repository.py# SQLite、查询与迁移
│  │  ├─ history_service.py   # 图片、去重、清理与导出
│  │  └─ history_workers.py   # 历史后台任务
│  ├─ services/
│  │  └─ recognizer.py        # 后台 Pix2Text 识别服务
│  ├─ utils/
│  │  └─ latex.py             # LaTeX 基础清理
│  └─ widgets/
│     ├─ appearance_page.py   # 设置 → 外观与实时预览
│     ├─ image_preview.py     # 自适应图片预览
│     └─ history_page.py      # 历史列表和详情界面
├─ scripts/
│  ├─ generate_test_formula.py
│  ├─ generate_icon.py
│  ├─ smoke_history.py
│  ├─ smoke_frozen_bundle.py
│  ├─ smoke_recognizer.py
│  └─ build_exe.ps1
├─ installer/
│  ├─ FormulaSnip.iss         # Inno Setup 正式安装脚本
│  ├─ build_installer.ps1     # 一键检查、编译、哈希
│  └─ README.md               # 安装器维护说明
├─ tests/
├─ FormulaSnip.spec
├─ requirements.txt
├─ requirements-dev.txt
└─ run.py
```

## Pix2Text 调用依据

本项目使用 Pix2Text 官方的纯公式识别组件 `LatexOCR`：

```python
from pix2text.latex_ocr import LatexOCR

engine = LatexOCR(model_name="mfr-1.5", model_backend="onnx", device="cpu")
result = engine.recognize(image)
latex = result["text"]
```

- [Pix2Text 官方“识别纯公式图片”示例](https://pix2text.readthedocs.io/zh-cn/stable/examples/)
- [Pix2Text 官方 LatexOCR API](https://pix2text.readthedocs.io/zh-cn/stable/pix2text/latex_ocr/)
- [Pix2Text 官方使用文档](https://pix2text.readthedocs.io/zh-cn/stable/usage/)
- [Pix2Text 官方 GitHub](https://github.com/breezedeus/Pix2Text)

`LatexOCR` 正是 Pix2Text 内部用于公式转 LaTeX 的 MFR 引擎。FormulaSnip 指定
CPU 与 ONNX 后端，并且只加载这一个纯公式模型，不额外加载当前版本不需要的
版面、表格和文字识别模型。

## 常见问题

**首次识别很慢或长时间显示加载模型**

源码首次运行需要下载模型并建立本地缓存，请保持网络畅通；也可以运行
`scripts\download_model.ps1` 从镜像下载。交付版 EXE 已内置模型，不需要下载，
但第一次点击识别仍需从磁盘加载模型，通常会等待十几秒。

**提示模型下载失败**

检查网络后点击“重新识别”。国内网络也可参考 Pix2Text 官方模型文档配置镜像。

**识别结果不理想**

请尽量只截取单个公式，避免正文、边框和光标；使用清晰黑字白底图片，并保留
少量四周留白。

**历史记录没有自动出现**

检查“历史记录 → 历史设置”中的自动保存是否开启。只有成功且非空的识别结果
才保存；与最近一条完全相同的图片和 LaTeX 会自动去重。

**关闭“保存原始图片”后有什么影响**

新记录仍保存 LaTeX 和缩略图，但不能从历史恢复原图、重新识别或导出 PNG。
该设置不会删除已经保存的旧原图。

**安装器提示找不到 ISCC.exe**

确认已安装 Inno Setup 6，然后重新打开 PowerShell。若安装在自定义位置，使用
`installer\build_installer.ps1 -IsccPath "完整路径\ISCC.exe"`。

**安装后提示资源或模型缺失**

请勿手工只复制 `FormulaSnip.exe`。重新运行 `scripts\build_exe.ps1`，确认
`dist\FormulaSnip\_internal\models\mfr-1.5-onnx` 存在，再构建安装包。

**如何彻底清除卸载后保留的数据**

正常卸载只删除程序文件，保留 `%LOCALAPPDATA%\FormulaSnip` 中的历史、设置和
模型缓存。彻底清除前请导出历史并退出程序，然后手动删除该目录。
