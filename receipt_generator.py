#!/usr/bin/env python3
"""
收据自动生成程序
功能：
1. 通过OCR识别收据申请表和收款信息
2. 根据业务逻辑生成收据Excel文件
3. Win11风格UI界面
"""

import os
import re
from datetime import datetime
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter
from cnocr import CnOcr
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
import shutil


class ReceiptGenerator:
    """收据生成器核心类"""
    
    def __init__(self):
        self.ocr = CnOcr()
        self.template_path = os.path.join(os.path.dirname(__file__), "TestFiles", "收据.xlsx")
        
    def ocr_recognize(self, image_path):
        """OCR识别图片内容"""
        result = self.ocr.ocr(image_path)
        text_lines = []
        for line in result:
            text_lines.append({
                'text': line['text'],
                'score': line['score']
            })
        return text_lines
    
    def parse_application_form(self, ocr_result):
        """解析收据申请表（图1）"""
        data = {
            '开具单位': '',
            '开具账套': '',
            '交款单位': '',
            '收款内容': '',
            '金额': 0.0,
            '备注': '',
            '申请人': '',
            '联系电话': ''
        }
        
        full_text = ' '.join([item['text'] for item in ocr_result])
        
        # 提取开具单位
        for i, item in enumerate(ocr_result):
            if '开票单位' in item['text'] or '开具单位' in item['text']:
                if i + 1 < len(ocr_result):
                    data['开具单位'] = ocr_result[i+1]['text']
                break
        
        # 提取交款单位
        for i, item in enumerate(ocr_result):
            if '交款单位' in item['text']:
                if i + 1 < len(ocr_result):
                    data['交款单位'] = ocr_result[i+1]['text']
                break
        
        # 提取金额
        for i, item in enumerate(ocr_result):
            if '金额' in item['text'] and i + 1 < len(ocr_result):
                amount_text = ocr_result[i+1]['text']
                # 提取数字
                numbers = re.findall(r'\d+\.?\d*', amount_text)
                if numbers:
                    data['金额'] = float(numbers[0])
                break
        
        # 提取收款内容
        for i, item in enumerate(ocr_result):
            if '收款内容' in item['text'] or '内容' in item['text']:
                content_parts = []
                for j in range(i+1, min(i+5, len(ocr_result))):
                    if ocr_result[j]['text'] not in ['金额', '申请日期']:
                        content_parts.append(ocr_result[j]['text'])
                    else:
                        break
                data['收款内容'] = ' '.join(content_parts)
                break
        
        # 提取备注
        for i, item in enumerate(ocr_result):
            if '备注' in item['text']:
                if i + 1 < len(ocr_result):
                    data['备注'] = ocr_result[i+1]['text']
                break
        
        # 提取申请人
        for i, item in enumerate(ocr_result):
            if '申请人' in item['text']:
                if i + 1 < len(ocr_result):
                    data['申请人'] = ocr_result[i+1]['text']
                break
        
        # 提取联系电话
        for i, item in enumerate(ocr_result):
            if '电话' in item['text'] or '联系' in item['text']:
                if i + 1 < len(ocr_result):
                    data['联系电话'] = ocr_result[i+1]['text']
                break
        
        # 提取开具账套
        for i, item in enumerate(ocr_result):
            if '账套' in item['text']:
                if i + 1 < len(ocr_result):
                    data['开具账套'] = ocr_result[i+1]['text']
                break
        
        return data
    
    def parse_payment_info(self, ocr_result):
        """解析收款信息（图2）"""
        data = {
            '收条号': '',
            '收款日期': '',
            '凭证号': '',
            '结算用户名称': '',
            '票面金额': 0.0
        }
        
        full_text = ' '.join([item['text'] for item in ocr_result])
        
        # 提取收条号
        for i, item in enumerate(ocr_result):
            if '收条号' in item['text'] or '收款收条' in item['text']:
                if i + 1 < len(ocr_result):
                    data['收条号'] = ocr_result[i+1]['text']
                break
        
        # 提取结算用户名称
        for i, item in enumerate(ocr_result):
            if '结算用户名称' in item['text']:
                if i + 1 < len(ocr_result):
                    data['结算用户名称'] = ocr_result[i+1]['text']
                break
        
        # 提取收款日期 - 修复：过滤掉标签本身
        for i, item in enumerate(ocr_result):
            text = item['text'].strip()
            # 跳过纯标签行
            if text in ['出票日期：', '收款日期：', '出票日期', '收款日期']:
                if i + 1 < len(ocr_result):
                    next_text = ocr_result[i+1]['text'].strip()
                    # 确保下一行不是另一个标签
                    if next_text and '日期' not in next_text and '到期' not in next_text:
                        data['收款日期'] = next_text
                break
            # 处理 "出票日期: 20260426" 这种格式
            elif '出票日期' in text or '收款日期' in text:
                # 尝试从同一行提取日期
                date_match = re.search(r'(\d{8})', text)
                if date_match:
                    data['收款日期'] = date_match.group(1)
                elif i + 1 < len(ocr_result):
                    next_text = ocr_result[i+1]['text'].strip()
                    if next_text and '日期' not in next_text:
                        data['收款日期'] = next_text
                break
        
        # 提取凭证号
        for i, item in enumerate(ocr_result):
            if '凭证号' in item['text']:
                if i + 1 < len(ocr_result):
                    data['凭证号'] = ocr_result[i+1]['text']
                break
        
        # 提取票面金额
        for i, item in enumerate(ocr_result):
            if '票面金额' in item['text'] or '金额' in item['text']:
                if i + 1 < len(ocr_result):
                    amount_text = ocr_result[i+1]['text']
                    numbers = re.findall(r'\d+\.?\d*', amount_text)
                    if numbers:
                        data['票面金额'] = float(numbers[0])
                break
        
        return data
    
    def generate_receipt(self, app_data, payment_data, output_path):
        """生成收据Excel文件 - 格式与模板完全一致"""
        from openpyxl.styles import Font, Alignment, Border, Side, PatternFill, Color
        
        # 创建工作簿
        wb = Workbook()
        ws = wb.active
        ws.title = "收据"
        
        # 设置列宽（与模板一致）
        ws.column_dimensions['A'].width = 20
        ws.column_dimensions['B'].width = 30
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 20
        
        # 设置行高（与模板一致）
        row_heights = {
            1: 38.15, 2: 68.15, 3: 41.15, 4: 41.15, 5: 41.15,
            6: 70.0, 7: 41.15, 8: 41.15, 9: 41.15, 10: 41.15,
            11: 41.15, 12: 41.15, 13: 71.15, 14: 23.15, 15: 41.15,
            16: 41.15, 17: 41.15, 18: 41.15, 19: 30.0
        }
        for row_num, height in row_heights.items():
            ws.row_dimensions[row_num].height = height
        
        # 定义样式
        # 收据编号字体（黄色背景）
        receipt_label_font = Font(name='宋体', size=16, bold=False)
        receipt_value_font = Font(name='宋体', size=16, bold=False)
        yellow_fill = PatternFill(start_color='FFFFFF00', end_color='FFFFFF00', fill_type='solid')
        
        # 标题字体
        title_font = Font(name='宋体', size=22, bold=True)
        
        # 标签字体（黑色）
        label_font = Font(name='宋体', size=16, bold=False)
        label_font_small = Font(name='宋体', size=14, bold=False)
        label_font_tiny = Font(name='宋体', size=12, bold=False)
        
        # 值字体（蓝色 FF0070C0）
        value_font = Font(name='宋体', size=16, bold=False, color='FF0070C0')
        value_font_small = Font(name='宋体', size=14, bold=False, color='FF0070C0')
        value_font_tiny = Font(name='宋体', size=12, bold=False, color='FF0070C0')
        
        # 灰色填充（用于合计行）
        gray_fill = PatternFill(start_color='FFD9D9D9', end_color='FFD9D9D9', fill_type='solid')
        
        # 边框
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # 对齐方式
        center_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
        left_align = Alignment(horizontal='left', vertical='center', wrap_text=True)
        right_align = Alignment(horizontal='right', vertical='center', wrap_text=True)
        
        # 判断是否需要添加备注
        need_remark = (app_data['交款单位'] != payment_data['结算用户名称'])
        
        # 第1行：收据编号
        ws['C1'] = '收据编号：'
        ws['C1'].font = receipt_label_font
        ws['C1'].fill = yellow_fill
        ws['C1'].alignment = right_align
        ws['C1'].border = thin_border
        
        receipt_no = f"2026{datetime.now().strftime('%m%d')}{datetime.now().strftime('%H%M')}"
        ws['D1'] = receipt_no
        ws['D1'].font = receipt_value_font
        ws['D1'].fill = yellow_fill
        ws['D1'].alignment = left_align
        ws['D1'].border = thin_border
        
        # 第2行：标题（合并A2:D2）
        ws.merge_cells('A2:D2')
        ws['A2'] = '中国宝武钢铁集团有限公司 收据'
        ws['A2'].font = title_font
        ws['A2'].alignment = center_align
        ws['A2'].border = thin_border
        
        # 第3行：开具单位、开具账套
        ws['A3'] = '开具单位'
        ws['A3'].font = label_font
        ws['A3'].alignment = left_align
        ws['A3'].border = thin_border
        
        ws['B3'] = app_data['开具单位'] if app_data['开具单位'] else '中国宝武钢铁集团有限公司'
        ws['B3'].font = value_font
        ws['B3'].alignment = left_align
        ws['B3'].border = thin_border
        
        ws['C3'] = '开具账套'
        ws['C3'].font = label_font
        ws['C3'].alignment = left_align
        ws['C3'].border = thin_border
        
        ws['D3'] = app_data['开具账套'] if app_data['开具账套'] else '1000'
        ws['D3'].font = value_font
        ws['D3'].alignment = center_align
        ws['D3'].border = thin_border
        
        # 第4行：交款单位
        ws['A4'] = '交款单位'
        ws['A4'].font = label_font
        ws['A4'].alignment = left_align
        ws['A4'].border = thin_border
        
        if need_remark:
            ws['B4'] = payment_data['结算用户名称']  # 使用结算用户名称
        else:
            ws['B4'] = app_data['交款单位']
        ws['B4'].font = value_font
        ws['B4'].alignment = left_align
        ws['B4'].border = thin_border
        
        ws['C4'].border = thin_border
        ws['D4'].border = thin_border
        
        # 第5行：收款内容、金额（合并单元格）
        ws.merge_cells('A5:B5')
        ws.merge_cells('C5:D5')
        ws['A5'] = '收款内容'
        ws['A5'].font = label_font
        ws['A5'].alignment = center_align
        ws['A5'].border = thin_border
        ws['B5'].border = thin_border
        
        ws['C5'] = '金额'
        ws['C5'].font = label_font
        ws['C5'].alignment = center_align
        ws['C5'].border = thin_border
        ws['D5'].border = thin_border
        
        # 第6行：收款内容详情、金额（合并单元格）
        ws.merge_cells('A6:B6')
        ws.merge_cells('C6:D6')
        
        content_text = app_data['收款内容']
        ws['A6'] = content_text
        # 根据字数自动调整字体大小
        content_length = len(content_text) if content_text else 0
        if content_length > 50:
            content_font = Font(name='宋体', size=10, bold=False, color='FF0070C0')
        elif content_length > 30:
            content_font = Font(name='宋体', size=12, bold=False, color='FF0070C0')
        elif content_length > 15:
            content_font = Font(name='宋体', size=14, bold=False, color='FF0070C0')
        else:
            content_font = value_font
        ws['A6'].font = content_font
        ws['A6'].alignment = left_align
        ws['A6'].border = thin_border
        ws['B6'].border = thin_border
        
        amount = payment_data['票面金额'] if payment_data['票面金额'] > 0 else app_data['金额']
        ws['C6'] = amount
        ws['C6'].font = value_font
        ws['C6'].alignment = center_align
        ws['C6'].border = thin_border
        ws['D6'].border = thin_border
        
        # 第7行：空行（合并）
        ws.merge_cells('A7:B7')
        ws.merge_cells('C7:D7')
        ws['A7'].border = thin_border
        ws['B7'].border = thin_border
        ws['C7'].border = thin_border
        ws['D7'].border = thin_border
        
        # 第8行：合计金额
        ws['A8'] = '合计金额（人民币）'
        ws['A8'].font = label_font
        ws['A8'].alignment = left_align
        ws['A8'].fill = gray_fill
        ws['A8'].border = thin_border
        
        ws.merge_cells('B8:D8')
        ws['B8'] = f'=SUM(C6:D7)'
        ws['B8'].font = value_font
        ws['B8'].alignment = center_align
        ws['B8'].fill = gray_fill
        ws['B8'].border = thin_border
        ws['C8'].border = thin_border
        ws['D8'].border = thin_border
        
        # 第9行：合计人民币（大写）
        ws['A9'] = '合计人民币（大写）'
        ws['A9'].font = label_font
        ws['A9'].alignment = left_align
        ws['A9'].fill = gray_fill
        ws['A9'].border = thin_border
        
        ws.merge_cells('B9:D9')
        ws['B9'] = '=B8'
        ws['B9'].font = value_font
        ws['B9'].alignment = center_align
        ws['B9'].fill = gray_fill
        ws['B9'].border = thin_border
        ws['C9'].border = thin_border
        ws['D9'].border = thin_border
        
        # 第10行：收条号
        ws['A10'] = '收条号（已收款）'
        ws['A10'].font = label_font
        ws['A10'].alignment = left_align
        ws['A10'].border = thin_border
        
        ws['B10'] = payment_data['收条号']
        ws['B10'].font = value_font
        ws['B10'].alignment = center_align
        ws['B10'].border = thin_border
        
        ws['C10'].border = thin_border
        ws['D10'].border = thin_border
        
        # 第11行：收款日期
        ws['A11'] = '收款日期（已收款）'
        ws['A11'].font = label_font
        ws['A11'].alignment = left_align
        ws['A11'].border = thin_border
        
        ws['B11'] = payment_data['收款日期']
        ws['B11'].font = value_font
        ws['B11'].alignment = center_align
        ws['B11'].border = thin_border
        
        ws['C11'].border = thin_border
        ws['D11'].border = thin_border
        
        # 第12行：收款凭证号
        ws['A12'] = '收款凭证号（已收款）'
        ws['A12'].font = label_font
        ws['A12'].alignment = left_align
        ws['A12'].border = thin_border
        
        ws['B12'] = payment_data['凭证号']
        ws['B12'].font = value_font
        ws['B12'].alignment = center_align
        ws['B12'].border = thin_border
        
        ws['C12'].border = thin_border
        ws['D12'].border = thin_border
        
        # 第13行：备注
        ws['A13'] = '备注\n'
        ws['A13'].font = label_font
        ws['A13'].alignment = left_align
        ws['A13'].border = thin_border
        
        ws.merge_cells('B13:D13')
        if need_remark:
            ws['B13'] = f"{payment_data['结算用户名称']}来款"
        ws['B13'].font = Font(name='宋体', size=16, bold=False)  # 备注用黑色字体
        ws['B13'].alignment = left_align
        ws['B13'].border = thin_border
        ws['C13'].border = thin_border
        ws['D13'].border = thin_border
        
        # 第14行：空行
        ws['A14'].border = thin_border
        ws['B14'].border = thin_border
        ws['C14'].border = thin_border
        ws['D14'].border = thin_border
        
        # 第15行：开票单位（盖章有效）
        ws['A15'] = '开票单位（盖章有效）'
        ws['A15'].font = label_font_small
        ws['A15'].alignment = left_align
        ws['A15'].border = thin_border
        
        ws['B15'].border = thin_border
        ws['C15'].border = thin_border
        ws['D15'].border = thin_border
        
        # 第16行：开具人、开具日期
        ws['A16'] = '开具人'
        ws['A16'].font = label_font_small
        ws['A16'].alignment = left_align
        ws['A16'].border = thin_border
        
        ws['B16'] = app_data['申请人']
        ws['B16'].font = label_font_small
        ws['B16'].alignment = left_align
        ws['B16'].border = thin_border
        
        ws['C16'] = '开具日期'
        ws['C16'].font = label_font_small
        ws['C16'].alignment = left_align
        ws['C16'].border = thin_border
        
        ws['D16'] = datetime.now().strftime('%Y.%m.%d')
        ws['D16'].font = value_font_small
        ws['D16'].alignment = left_align
        ws['D16'].border = thin_border
        
        # 第17行：开户银行
        ws['A17'] = '开户银行'
        ws['A17'].font = label_font_small
        ws['A17'].alignment = left_align
        ws['A17'].border = thin_border
        
        ws['B17'].border = thin_border
        ws['C17'].border = thin_border
        ws['D17'].border = thin_border
        
        # 第18行：账号
        ws['A18'] = '账号'
        ws['A18'].font = label_font_small
        ws['A18'].alignment = left_align
        ws['A18'].border = thin_border
        
        ws['B18'].border = thin_border
        ws['C18'].border = thin_border
        ws['D18'].border = thin_border
        
        # 第19行：地址联系人（合并B19:D19）
        ws['A19'].border = thin_border
        ws.merge_cells('B19:D19')
        contact_info = app_data.get('备注', '')
        if contact_info:
            ws['B19'] = contact_info
            ws['B19'].font = value_font_tiny
            ws['B19'].alignment = left_align
        ws['B19'].border = thin_border
        ws['C19'].border = thin_border
        ws['D19'].border = thin_border
        
        # 保存
        wb.save(output_path)
        
        return output_path


class MainWindow:
    """Win11风格主窗口"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("收据自动生成系统")
        self.root.geometry("900x700")
        
        # Win11风格配色
        self.bg_color = "#F5F5F5"
        self.accent_color = "#0066CC"
        self.root.configure(bg=self.bg_color)
        
        self.generator = ReceiptGenerator()
        self.app_image_path = ""
        self.payment_image_path = ""
        self.app_data = {}
        self.payment_data = {}
        
        self.setup_ui()
    
    def setup_ui(self):
        """设置UI界面"""
        # 标题
        title_frame = tk.Frame(self.root, bg=self.bg_color)
        title_frame.pack(fill=tk.X, padx=20, pady=20)
        
        title_label = tk.Label(
            title_frame,
            text="收据自动生成系统",
            font=("Segoe UI", 24, "bold"),
            bg=self.bg_color,
            fg="#1A1A1A"
        )
        title_label.pack()
        
        # 主内容区
        content_frame = tk.Frame(self.root, bg=self.bg_color)
        content_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # 左侧：图片上传区
        left_frame = tk.Frame(content_frame, bg="white", relief=tk.RAISED, borderwidth=1)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        tk.Label(
            left_frame,
            text="上传图片",
            font=("Segoe UI", 14, "bold"),
            bg="white",
            fg="#1A1A1A"
        ).pack(pady=10)
        
        # 申请表图片
        app_frame = tk.Frame(left_frame, bg="white")
        app_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Button(
            app_frame,
            text="选择收据申请表",
            font=("Segoe UI", 10),
            bg=self.accent_color,
            fg="white",
            relief=tk.FLAT,
            padx=20,
            pady=5,
            cursor="hand2",
            command=self.select_application_image
        ).pack()
        
        self.app_label = tk.Label(
            app_frame,
            text="未选择图片",
            font=("Segoe UI", 9),
            bg="white",
            fg="gray"
        )
        self.app_label.pack(pady=5)
        
        # 收款信息图片
        payment_frame = tk.Frame(left_frame, bg="white")
        payment_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Button(
            payment_frame,
            text="选择收款信息",
            font=("Segoe UI", 10),
            bg=self.accent_color,
            fg="white",
            relief=tk.FLAT,
            padx=20,
            pady=5,
            cursor="hand2",
            command=self.select_payment_image
        ).pack()
        
        self.payment_label = tk.Label(
            payment_frame,
            text="未选择图片",
            font=("Segoe UI", 9),
            bg="white",
            fg="gray"
        )
        self.payment_label.pack(pady=5)
        
        # 识别按钮
        tk.Button(
            left_frame,
            text="开始识别",
            font=("Segoe UI", 12, "bold"),
            bg="#28A745",
            fg="white",
            relief=tk.FLAT,
            padx=30,
            pady=10,
            cursor="hand2",
            command=self.process_images
        ).pack(pady=20)
        
        # 右侧：识别结果展示
        right_frame = tk.Frame(content_frame, bg="white", relief=tk.RAISED, borderwidth=1)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(10, 0))
        
        tk.Label(
            right_frame,
            text="识别结果",
            font=("Segoe UI", 14, "bold"),
            bg="white",
            fg="#1A1A1A"
        ).pack(pady=10)
        
        # 结果文本框
        self.result_text = tk.Text(
            right_frame,
            font=("Segoe UI", 10),
            wrap=tk.WORD,
            padx=10,
            pady=10,
            height=25
        )
        self.result_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # 底部：生成按钮
        bottom_frame = tk.Frame(self.root, bg=self.bg_color)
        bottom_frame.pack(fill=tk.X, padx=20, pady=20)
        
        tk.Button(
            bottom_frame,
            text="生成收据Excel",
            font=("Segoe UI", 12, "bold"),
            bg=self.accent_color,
            fg="white",
            relief=tk.FLAT,
            padx=40,
            pady=15,
            cursor="hand2",
            command=self.generate_receipt
        ).pack()
    
    def select_application_image(self):
        """选择申请表图片"""
        file_path = filedialog.askopenfilename(
            title="选择收据申请表图片",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.bmp *.gif")]
        )
        if file_path:
            self.app_image_path = file_path
            self.app_label.config(text=os.path.basename(file_path))
    
    def select_payment_image(self):
        """选择收款信息图片"""
        file_path = filedialog.askopenfilename(
            title="选择收款信息图片",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.bmp *.gif")]
        )
        if file_path:
            self.payment_image_path = file_path
            self.payment_label.config(text=os.path.basename(file_path))
    
    def process_images(self):
        """处理图片并识别"""
        if not self.app_image_path or not self.payment_image_path:
            messagebox.showwarning("警告", "请先选择两张图片！")
            return
        
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, "正在识别图片...\n\n")
        self.root.update()
        
        try:
            # 识别申请表
            app_ocr_result = self.generator.ocr_recognize(self.app_image_path)
            self.app_data = self.generator.parse_application_form(app_ocr_result)
            
            # 识别收款信息
            payment_ocr_result = self.generator.ocr_recognize(self.payment_image_path)
            self.payment_data = self.generator.parse_payment_info(payment_ocr_result)
            
            # 显示结果
            self.result_text.insert(tk.END, "【收据申请表信息】\n")
            for key, value in self.app_data.items():
                self.result_text.insert(tk.END, f"  {key}: {value}\n")
            
            self.result_text.insert(tk.END, "\n【收款信息】\n")
            for key, value in self.payment_data.items():
                self.result_text.insert(tk.END, f"  {key}: {value}\n")
            
            # 检查是否需要备注
            if self.app_data['交款单位'] != self.payment_data['结算用户名称']:
                self.result_text.insert(tk.END, "\n【注意】交款单位与结算用户名称不一致！\n")
                self.result_text.insert(tk.END, f"  将在备注中注明：{self.app_data['交款单位']}来款\n")
            
            self.result_text.insert(tk.END, "\n识别完成！请点击'生成收据Excel'按钮。\n")
            
        except Exception as e:
            messagebox.showerror("错误", f"识别失败：{str(e)}")
    
    def generate_receipt(self):
        """生成收据"""
        if not self.app_data or not self.payment_data:
            messagebox.showwarning("警告", "请先识别图片！")
            return
        
        output_path = filedialog.asksaveasfilename(
            title="保存收据",
            defaultextension=".xlsx",
            filetypes=[("Excel文件", "*.xlsx")]
        )
        
        if output_path:
            try:
                self.generator.generate_receipt(self.app_data, self.payment_data, output_path)
                messagebox.showinfo("成功", f"收据已生成：{output_path}")
            except Exception as e:
                messagebox.showerror("错误", f"生成失败：{str(e)}")


def main():
    """主函数"""
    root = tk.Tk()
    app = MainWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
