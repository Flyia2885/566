"""核心处理引擎包（成员 A 负责）。

对外公共接口按《光影流水线-完整接口契约文档》：
- 数据模型：``models``
- 单图读写：``image_io.load_image``、``exporter.build_output_path``、``exporter.save_image``
- 批处理入口：``engine.run_batch``
- 水印共享布局：``watermark_layout.compute_watermark_box``
- 处理模块：``modules.adjust``、``modules.crop``、``modules.watermark``
"""
