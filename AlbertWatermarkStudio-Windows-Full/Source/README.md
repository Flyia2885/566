# Albert 水印工坊 · Windows 课程设计版

一款基于 **Python + PySide6 + Pillow** 的 Windows 桌面图片处理工具。支持批量裁剪、文字／图片水印、自由拖拽定位、纯绘制图片拼接和基础调色，所有图片均在本地处理。

## 功能

### 图片处理

- **JPG／PNG 导出**：统一两种输出格式；JPG 支持质量设置，透明区域自动铺白底，PNG 保留透明通道。
- **批量比例裁剪**：支持 1:1、4:5、3:4、9:16、16:9；固定执行“调色 → 裁剪 → 水印”。
- **基础调色**：亮度、对比度、饱和度三个滑杆，使用 RGB 矩阵变换，不包含滤镜库。
- **图片拼接**：横排、竖排、网格；支持外边框宽度、背景色、圆角和图片间距，全部使用 Pillow 纯绘制。
- **自由拖拽水印**：在预览图中直接拖动文字或图片水印，使用归一化坐标映射到原始导出图片。
- **原有水印能力**：文字水印、Logo 水印、平铺水印、摄影信息条、EXIF 保留和逐图独立参数。

## Windows 开发环境

- Windows 10／11 x64
- Python 3.11 或更高版本（推荐 3.12）

在项目根目录打开命令提示符：

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
```

如果 `py` 命令不可用，请先安装 Python，并在安装界面勾选“Add Python to PATH”。

## 使用说明

1. 点击“选择图片”或“选择文件夹”，也可以直接把图片拖进窗口。
2. 在“图像工具”中选择“基础调色”或“图片拼接”。
3. 普通批量模式会对每张图片独立执行调色、裁剪和水印。
4. 拼接模式会把文件列表中的全部图片合成一张，再添加水印并导出；至少需要两张图片。
5. 启用文字或图片水印后，可在预览图上按住鼠标左键拖动。两者同时启用时优先拖动文字水印；如需拖动 Logo，可暂时关闭文字水印。
6. 点击九宫格位置可退出自由定位，恢复边距和九宫格布局。
7. 在“导出设置”中选择 JPG 或 PNG，然后点击“导出”。

## 运行测试

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试覆盖调色矩阵、透明通道、拼接布局、自由坐标、批量裁剪、JPG／PNG 导出和主窗口参数快照。

## 打包 Windows 程序

```bat
.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm build_watermark_win.spec
```

产物位于：

```text
dist\AlbertWatermarkStudio\AlbertWatermarkStudio.exe
```

分发时请复制整个 `AlbertWatermarkStudio` 文件夹，不能只复制 `.exe`。目标电脑无需安装 Python。当前打包版本未购买代码签名证书，首次运行时可能出现 Windows SmartScreen 提示。

## GitHub Actions

`.github/workflows/build-all.yml` 已配置为 Windows 自动测试和打包：

- 推送到 `main`、提交 Pull Request 或手动触发时，运行测试并生成 Windows 构建产物。
- 推送 `v*` 标签时，可将 ZIP 附加到 GitHub Release。

## 项目结构

```text
src/watermarker/
├── core/
│   ├── adjust.py       # 亮度、对比度、饱和度矩阵变换
│   ├── collage.py      # 拼接布局与纯绘制参数
│   ├── batch.py        # 批量处理、先裁剪后水印、拼接导出
│   ├── crop.py         # 比例裁剪
│   ├── watermark.py    # 九宫格与自由坐标水印
│   └── image_io.py     # JPG／PNG 读写
├── ui/
│   ├── main_window.py  # 界面、滑杆、拖拽与参数快照
│   ├── preview_worker.py
│   └── worker.py
└── assets/             # 内置字体与图标
tests/                  # 自动化测试
build_watermark_win.spec
run.py
```

## 命令行入口（可选）

```bat
.venv\Scripts\python.exe wm.py 输入图.jpg 输出图.jpg
.venv\Scripts\python.exe batch_wm.py 输入文件夹 输出文件夹
```

命令行和 GUI 均使用项目内置字体，不依赖 macOS 字体路径。

## 字体与图标授权

- **思源宋体（Source Han Serif）**：SIL Open Font License 1.0。
- **MiSans**：遵循《MiSans 字体知识产权许可协议》，使用时需注明字体来源，不得改编字体文件或单独分发字体。
- `assets/icons/` 中的相机品牌 Logo 为对应品牌商标，仅作界面品牌选项展示，相关权利归品牌方所有。

## 许可证

MIT License，见 [LICENSE](LICENSE)。字体与品牌图标资源保留其各自授权，不随 MIT 许可证一并授权。
