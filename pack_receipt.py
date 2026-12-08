#!/usr/bin/env python3
"""
打包收据生成程序为单文件exe
使用PyInstaller打包
"""

import PyInstaller.__main__
import os

# 打包参数
params = [
    'receipt_generator.py',         # 主程序文件
    '--onefile',                      # 单文件模式
    '--windowed',                    # 无控制台窗口
    '--name=收据自动生成系统',       # 输出文件名
    '--icon=NONE',                   # 无图标（可后续添加）
    '--add-data=TestFiles;TestFiles',  # 包含测试文件
    '--hidden-import=openpyxl',
    '--hidden-import=cnocr',
    '--hidden-import=onnxruntime',
    '--clean',                       # 清理缓存
]

print("开始打包...")
print(f"打包参数: {' '.join(params)}")
print("-" * 60)

PyInstaller.__main__.run(params)

print("-" * 60)
print("打包完成！")
print(f"可执行文件位于: {os.path.join(os.getcwd(), 'dist', '收据自动生成系统.exe')}")
