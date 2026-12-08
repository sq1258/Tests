#!/usr/bin/env python3
"""读取Excel表格结构"""

from openpyxl import load_workbook

excel_path = r"c:\Users\ASUS\Desktop\AITest\AutoOperation\TestFiles\收据.xlsx"
wb = load_workbook(excel_path)
ws = wb.active

print(f"工作表名称: {ws.title}")
print(f"数据范围: {ws.dimensions}")
print(f"最大行数: {ws.max_row}, 最大列数: {ws.max_column}")

print("\n表格内容:")
for row_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=ws.max_row, values_only=True), 1):
    print(f"  行{row_idx}: {row}")

# 检查是否有图片
print("\n图片信息:")
print(f"  图片数量: {len(ws._images)}")
