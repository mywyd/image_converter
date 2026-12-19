# Image Converter

A desktop tool for batch-converting images to smaller WebP, JPG, or PNG files. Built with Python, PySide6, and Pillow.

## Features

- Batch convert BMP / PNG / JPG / TIFF / GIF / WebP to WebP, JPG, or PNG
- Adjustable output quality (1–100) for WebP and JPG
- Recursive folder scanning
- Multi-threaded conversion with live progress and per-file size comparison
- Handles transparent channels (auto-composited on white for JPG)
- EXIF orientation correction, optional EXIF preservation
- Never overwrites source files; conflicting names get a `_converted` suffix
- PNG output uses maximum compression (lossless)

## Requirements

- Python 3.10+
- PySide6
- Pillow (with WebP support)

## Run from source

```bash
pip install PySide6 Pillow
python image_converter.py
```

## Build a Windows executable

Requires PyInstaller:

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed \
  --name "ImageConverter" \
  --collect-all PIL \
  image_converter.py
```

The output is `dist/ImageConverter.exe`.

A GitHub Actions workflow is included at `.github/workflows/build-windows.yml`. Pushing a tag matching `v*` builds the exe on a Windows runner and attaches it to a GitHub Release. Manual runs are also supported via the Actions tab.

## Usage

1. Click **Add Images…** or **Add Folder…** to load files.
2. Pick an output format and quality.
3. Leave **Output Directory** empty to write next to the source files, or choose a target folder.
4. Click **Start Conversion**.

Results appear in the table with original size, new size, and percentage change. Failures are logged at the bottom.

## Notes

- **JPG** cannot store alpha; transparent images are flattened onto white.
- **PNG** ignores the quality slider — it is lossless. Use WebP if you need smaller files with quality control.
- Animated GIFs and other multi-frame images are not supported and will be reported as errors.
- `--onefile` builds may trigger antivirus false positives. Switch to folder mode (remove `--onefile`) or use Nuitka if this becomes an issue.

## Author

Li Ming — December 19, 2026

---

# 图片格式转换器

一个桌面工具，用于批量把图片转换为体积更小的 WebP、JPG 或 PNG。基于 Python、PySide6 和 Pillow 实现。

## 功能

- 批量将 BMP / PNG / JPG / TIFF / GIF / WebP 转为 WebP、JPG 或 PNG
- WebP 和 JPG 支持质量调节（1–100）
- 支持递归扫描文件夹
- 多线程转换，实时进度，逐文件对比转换前后大小
- 自动处理透明通道（JPG 输出时合成白底）
- 自动修正 EXIF 方向，可选保留 EXIF
- 不覆盖原图，同名时自动追加 `_converted`
- PNG 输出采用最大压缩（无损）

## 环境要求

- Python 3.10+
- PySide6
- Pillow（需支持 WebP）

## 从源码运行

```bash
pip install PySide6 Pillow
python image_converter.py
```

## 构建 Windows 可执行文件

需要 PyInstaller：

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed \
  --name "ImageConverter" \
  --collect-all PIL \
  image_converter.py
```

产物位于 `dist/ImageConverter.exe`。

仓库内附带 GitHub Actions 工作流 `.github/workflows/build-windows.yml`。推送匹配 `v*` 的 tag 后，会在 Windows runner 上自动构建 exe 并挂到 GitHub Release；也可以在 Actions 页面手动触发。

## 使用说明

1. 点击 **添加图片…** 或 **添加文件夹…** 载入文件。
2. 选择输出格式和质量。
3. **输出目录** 留空则写入原图所在目录，也可以指定目标文件夹。
4. 点击 **开始转换**。

表格中会显示原大小、新大小和变化百分比，失败信息输出在底部日志区。

## 注意事项

- **JPG** 不支持透明通道，透明图会合成到白底。
- **PNG** 忽略质量滑块，输出为无损。需要质量可控的小体积文件请选 WebP。
- 多帧动图（如 GIF 动画）暂不支持，会作为错误上报。
- `--onefile` 打包可能被杀毒软件误报。遇到这种情况可以改用文件夹模式（去掉 `--onefile`），或换用 Nuitka。

## 作者

李 明 — 2026年12月19日
