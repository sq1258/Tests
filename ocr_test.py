#!/usr/bin/env python3
"""使用cnocr识别收据图片"""

import os
from PIL import Image
from cnocr import CnOcr

print("使用 CnOcr 进行识别...")
ocr = CnOcr()

# 识别图片
for img_name in ["image_1.png", "image_2.png"]:
    img_path = os.path.join(r"c:\Users\ASUS\Desktop\AITest\AutoOperation\TestFiles", img_name)
    print(f"\n{'='*60}")
    print(f"识别: {img_name}")
    print('='*60)
    
    # 获取图片尺寸
    with Image.open(img_path) as img:
        print(f"图片尺寸: {img.size}")
    
    # 使用cnocr识别
    result = ocr.ocr(img_path)
    print("识别结果:")
    for line in result:
        print(f"  {line['text']} (置信度: {line['score']:.2f})")

print("\n" + "="*60)
print("识别完成")
print("="*60)
