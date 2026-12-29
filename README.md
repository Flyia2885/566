# 566

## 光影流水线 —— 批量照片处理系统

Windows / macOS 双端桌面应用，基于 Python + PySide6 + Pillow。支持调色、按比例裁剪、网格/长图拼接、文字与图片水印（可自由拖拽定位）、JPG/PNG 导出，以及 SQLite 预设与历史记录。

## 环境要求

- Python 3.11+

## 安装与运行

### 1. 获取代码

首次克隆：

```bash
git clone https://github.com/Flyia2885/566.git
cd 566
```

已克隆的成员直接更新：

```bash
git pull origin main
```

### 2. 创建虚拟环境并安装依赖

Windows（PowerShell / CMD）：

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

macOS / Linux：

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 3. 启动程序

**注意：必须先切换到仓库根目录再执行**，否则找不到 `glowline` 包。

Windows：

```bash
.venv\Scripts\python -m glowline.ui.main_window
```

macOS / Linux：

```bash
.venv/bin/python -m glowline.ui.main_window
```

### 运行测试（可选）

```bash
pip install pytest
python -m pytest tests -q
```

## 目录结构

| 路径 | 说明 |
|---|---|
| `glowline/core/` | 处理引擎：调色、裁剪、拼接、水印、共享布局、导入导出 |
| `glowline/ui/` | 主窗口界面与预览交互 |
| `glowline/data/` | SQLite 数据层（预设与历史） |
| `glowline/assets/fonts/` | 随包开源字体（Noto Sans SC，OFL 授权） |
| `tests/` | 单元测试 |

## 当前功能状态

- 已可用：图片导入与勾选、预览联动处理、水印拖拽定位、拼接预览、预设保存与加载、历史记录
- 开发中：`engine.run_batch` 批量执行器与一键批量导出入口

## 其他说明

- 数据库默认位于用户主目录 `~/.glowline/store.db`，程序不会覆盖原始照片。
- 随包字体授权见 `glowline/assets/fonts/OFL.txt`，项目许可见根目录 `LICENSE`。
