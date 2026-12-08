#!/usr/bin/env python3
from openpyxl import load_workbook

wb = load_workbook('TestFiles/收据.xlsx')
ws = wb.active

# 获取样式信息
def get_cell_style(cell):
    font_info = f"字体:{cell.font.name}, 大小:{cell.font.size}, 粗体:{cell.font.bold}"
    if cell.font.color and cell.font.color.rgb:
        font_info += f", 颜色:{cell.font.color.rgb}"
    fill_info = "填充:"
    if cell.fill.patternType:
        if cell.fill.fgColor and cell.fill.fgColor.rgb:
            fill_info += f"{cell.fill.patternType} {cell.fill.fgColor.rgb}"
        else:
            fill_info += f"{cell.fill.patternType}"
    else:
        fill_info += "无"
    align_info = f"对齐:水平{cell.alignment.horizontal}, 垂直{cell.alignment.vertical}"
    return f'{font_info} | {fill_info} | {align_info}'

print('单元格样式详情:')
for row in range(1, 20):
    for col in ['A', 'B', 'C', 'D']:
        cell = ws[f'{col}{row}']
        if cell.value:
            print(f'{col}{row}: {repr(cell.value)[:30]}')
            print(f'  {get_cell_style(cell)}')
            print()

# 获取行高
print('\n行高:')
for row in range(1, 20):
    height = ws.row_dimensions[row].height
    if height:
        print(f'  行{row}: {height}')
