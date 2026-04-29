import os
from datetime import datetime, timedelta
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.axis import DateAxis
from openpyxl.utils.dataframe import dataframe_to_rows
import pandas as pd
from config import Config
from database import Database


class ExcelReporter:
    def __init__(self):
        self.report_path = Config.REPORT_PATH
        self._ensure_report_directory()
        
        self.header_font = Font(bold=True, size=12)
        self.title_font = Font(bold=True, size=16)
        self.center_alignment = Alignment(horizontal='center', vertical='center')
        self.thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        self.header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
        self.normal_fill = PatternFill(start_color='E2EFDA', end_color='E2EFDA', fill_type='solid')
        self.warning_fill = PatternFill(start_color='FFE699', end_color='FFE699', fill_type='solid')
        self.alarm_fill = PatternFill(start_color='FFC7CE', end_color='FFC7CE', fill_type='solid')
    
    def _ensure_report_directory(self):
        if not os.path.exists(self.report_path):
            os.makedirs(self.report_path)
            print(f"创建报表目录: {self.report_path}")
    
    def generate_daily_report(self, date=None):
        if date is None:
            date = datetime.now().date() - timedelta(days=1)
        
        db = Database()
        try:
            data = db.get_daily_data(date)
            alarms = db.get_unacknowledged_alarms()
            
            if not data:
                print(f"{date} 没有数据，跳过报表生成")
                return None
            
            workbook = self._create_workbook(data, alarms, date)
            
            filename = f"泳池监测报表_{date.strftime('%Y%m%d')}.xlsx"
            filepath = os.path.join(self.report_path, filename)
            
            workbook.save(filepath)
            print(f"报表已生成: {filepath}")
            
            return filepath
        finally:
            db.close()
    
    def _create_workbook(self, data, alarms, date):
        wb = Workbook()
        
        data_sheet = wb.active
        data_sheet.title = "监测数据"
        
        chart_sheet = wb.create_sheet("数据图表")
        
        alarm_sheet = wb.create_sheet("报警记录")
        
        self._fill_data_sheet(data_sheet, data, date)
        self._fill_chart_sheet(chart_sheet, data, date)
        self._fill_alarm_sheet(alarm_sheet, alarms, date)
        
        return wb
    
    def _fill_data_sheet(self, sheet, data, date):
        sheet.merge_cells('A1:F1')
        sheet['A1'] = f"游泳馆泳池监测日报 - {date.strftime('%Y年%m月%d日')}"
        sheet['A1'].font = self.title_font
        sheet['A1'].alignment = self.center_alignment
        sheet.row_dimensions[1].height = 30
        
        headers = ['时间', '水温(°C)', 'pH值', '水量(%)', '状态', '备注']
        for col, header in enumerate(headers, 1):
            cell = sheet.cell(row=3, column=col, value=header)
            cell.font = self.header_font
            cell.alignment = self.center_alignment
            cell.border = self.thin_border
            cell.fill = self.header_fill
        
        for row_idx, record in enumerate(data, 4):
            timestamp = record['timestamp']
            temperature = float(record['temperature'])
            ph = float(record['ph'])
            water_level = float(record['water_level'])
            
            status = '正常'
            status_fill = self.normal_fill
            
            if (temperature < Config.ALARM_TEMP_LOW or temperature > Config.ALARM_TEMP_HIGH or
                ph < Config.ALARM_PH_LOW or ph > Config.ALARM_PH_HIGH or
                water_level < Config.ALARM_WATER_LEVEL_LOW or water_level > Config.ALARM_WATER_LEVEL_HIGH):
                status = '报警'
                status_fill = self.alarm_fill
            elif (temperature < Config.NORMAL_TEMP_RANGE[0] or temperature > Config.NORMAL_TEMP_RANGE[1] or
                  ph < Config.NORMAL_PH_RANGE[0] or ph > Config.NORMAL_PH_RANGE[1] or
                  water_level < Config.NORMAL_WATER_LEVEL_RANGE[0] or water_level > Config.NORMAL_WATER_LEVEL_RANGE[1]):
                status = '预警'
                status_fill = self.warning_fill
            
            row_data = [
                timestamp.strftime('%H:%M'),
                temperature,
                ph,
                water_level,
                status,
                '模拟数据' if record['is_simulated'] else ''
            ]
            
            for col_idx, value in enumerate(row_data, 1):
                cell = sheet.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = self.center_alignment
                cell.border = self.thin_border
                cell.fill = status_fill
        
        sheet.column_dimensions['A'].width = 12
        sheet.column_dimensions['B'].width = 12
        sheet.column_dimensions['C'].width = 12
        sheet.column_dimensions['D'].width = 12
        sheet.column_dimensions['E'].width = 10
        sheet.column_dimensions['F'].width = 15
    
    def _fill_chart_sheet(self, sheet, data, date):
        sheet.merge_cells('A1:G1')
        sheet['A1'] = f"数据趋势图 - {date.strftime('%Y年%m月%d日')}"
        sheet['A1'].font = self.title_font
        sheet['A1'].alignment = self.center_alignment
        
        chart_data = [['时间', '水温(°C)', 'pH值', '水量(%)']]
        for record in data:
            chart_data.append([
                record['timestamp'].strftime('%H:%M'),
                float(record['temperature']),
                float(record['ph']),
                float(record['water_level'])
            ])
        
        for row_idx, row_data in enumerate(chart_data, 3):
            for col_idx, value in enumerate(row_data, 1):
                cell = sheet.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = self.center_alignment
        
        data_start_row = 3
        data_end_row = data_start_row + len(chart_data) - 1
        
        temp_chart = LineChart()
        temp_chart.title = "水温变化趋势"
        temp_chart.style = 10
        temp_chart.y_axis.title = "温度 (°C)"
        temp_chart.x_axis.title = "时间"
        
        temp_data = Reference(sheet, min_col=2, min_row=data_start_row, max_row=data_end_row)
        temp_cats = Reference(sheet, min_col=1, min_row=data_start_row+1, max_row=data_end_row)
        temp_chart.add_data(temp_data, titles_from_data=True)
        temp_chart.set_categories(temp_cats)
        temp_chart.width = 15
        temp_chart.height = 10
        sheet.add_chart(temp_chart, 'A15')
        
        ph_chart = LineChart()
        ph_chart.title = "pH值变化趋势"
        ph_chart.style = 10
        ph_chart.y_axis.title = "pH值"
        ph_chart.x_axis.title = "时间"
        
        ph_data = Reference(sheet, min_col=3, min_row=data_start_row, max_row=data_end_row)
        ph_cats = Reference(sheet, min_col=1, min_row=data_start_row+1, max_row=data_end_row)
        ph_chart.add_data(ph_data, titles_from_data=True)
        ph_chart.set_categories(ph_cats)
        ph_chart.width = 15
        ph_chart.height = 10
        sheet.add_chart(ph_chart, 'D15')
        
        level_chart = LineChart()
        level_chart.title = "水量变化趋势"
        level_chart.style = 10
        level_chart.y_axis.title = "水量 (%)"
        level_chart.x_axis.title = "时间"
        
        level_data = Reference(sheet, min_col=4, min_row=data_start_row, max_row=data_end_row)
        level_cats = Reference(sheet, min_col=1, min_row=data_start_row+1, max_row=data_end_row)
        level_chart.add_data(level_data, titles_from_data=True)
        level_chart.set_categories(level_cats)
        level_chart.width = 15
        level_chart.height = 10
        sheet.add_chart(level_chart, 'G15')
        
        combined_chart = LineChart()
        combined_chart.title = "综合趋势图"
        combined_chart.style = 10
        combined_chart.y_axis.title = "数值"
        combined_chart.x_axis.title = "时间"
        
        all_data = Reference(sheet, min_col=2, min_row=data_start_row, max_col=4, max_row=data_end_row)
        all_cats = Reference(sheet, min_col=1, min_row=data_start_row+1, max_row=data_end_row)
        combined_chart.add_data(all_data, titles_from_data=True)
        combined_chart.set_categories(all_cats)
        combined_chart.width = 25
        combined_chart.height = 12
        sheet.add_chart(combined_chart, 'A35')
    
    def _fill_alarm_sheet(self, sheet, alarms, date):
        sheet.merge_cells('A1:F1')
        sheet['A1'] = f"报警记录 - {date.strftime('%Y年%m月%d日')}"
        sheet['A1'].font = self.title_font
        sheet['A1'].alignment = self.center_alignment
        
        headers = ['时间', '报警类型', '报警信息', '当前值', '阈值', '状态']
        for col, header in enumerate(headers, 1):
            cell = sheet.cell(row=3, column=col, value=header)
            cell.font = self.header_font
            cell.alignment = self.center_alignment
            cell.border = self.thin_border
            cell.fill = self.header_fill
        
        if alarms:
            for row_idx, alarm in enumerate(alarms, 4):
                row_data = [
                    alarm['timestamp'].strftime('%Y-%m-%d %H:%M') if alarm['timestamp'] else '',
                    alarm['alarm_type'],
                    alarm['message'],
                    float(alarm['value']),
                    float(alarm['threshold']),
                    '已确认' if alarm['acknowledged'] else '未确认'
                ]
                
                for col_idx, value in enumerate(row_data, 1):
                    cell = sheet.cell(row=row_idx, column=col_idx, value=value)
                    cell.alignment = self.center_alignment
                    cell.border = self.thin_border
                    if not alarm['acknowledged']:
                        cell.fill = self.alarm_fill
        else:
            sheet.cell(row=4, column=1, value='今日无报警记录')
            sheet.merge_cells('A4:F4')
            sheet['A4'].alignment = self.center_alignment
            sheet['A4'].fill = self.normal_fill
        
        sheet.column_dimensions['A'].width = 20
        sheet.column_dimensions['B'].width = 20
        sheet.column_dimensions['C'].width = 40
        sheet.column_dimensions['D'].width = 12
        sheet.column_dimensions['E'].width = 12
        sheet.column_dimensions['F'].width = 12
