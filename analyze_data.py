#!/usr/bin/env python3
"""分析收据图片和Excel表格结构"""

import os
from openpyxl import load_workbook
import easyocr
from PIL import Image

# 初始化OCR
print("正在初始化OCR引擎...")
reader = easyocr.Reader(['ch_sim', 'en'], gpu=False)

# 1. 读取Excel文件
print("\n" + "="*60)
print("1. 分析收据.xlsx 表格结构")
print("="*60)

excel_path = r"c:\Users\ASUS\Desktop\AITest\AutoOperation\TestFiles\收据.xlsx"
wb = load_workbook(excel_path)
ws = wb.active

print(f"\n工作表名称: {ws.title}")
print(f"数据范围: {ws.dimensions}")
print(f"最大行数: {ws.max_row}, 最大列数: {ws.max_column}")

print("\n表格内容:")
for row_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=min(10, ws.max_row), values_only=True), 1):
    print(f"  行{row_idx}: {row}")

# 2. 识别图片内容
print("\n" + "="*60)
print("2. 识别收据图片内容")
print("="*60)

for img_name in ["image_1.png", "image_2.png"]:
    img_path = os.path.join(r"c:\Users\ASUS\Desktop\AITest\AutoOperation\TestFiles", img_name)
    print(f"\n--- {img_name} ---")
    
    # 获取图片尺寸
    with Image.open(img_path) as img:
        print(f"图片尺寸: {img.size}")
    
    # OCR识别
    result = reader.readtext(img_path)
    
    print("识别到的文字:")
    if result:
        for (bbox, text, conf) in result:
            print(f"  [{conf:.2f}] {text}")
    else:
        print("  未识别到文字")

print("\n" + "="*60)
print("分析完成")
print("="*60)
