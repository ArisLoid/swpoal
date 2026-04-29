import threading
import time
import schedule
from datetime import datetime, timedelta
import pymysql
from config import Config
from data_collector import DataCollector
from database import Database
from excel_reporter import ExcelReporter
from web_server import run_server


class PoolMonitorSystem:
    def __init__(self):
        self.data_collector = DataCollector()
        self.excel_reporter = ExcelReporter()
        self.running = False
        self._ensure_database_exists()
    
    def _ensure_database_exists(self):
        try:
            connection = pymysql.connect(
                host=Config.DB_HOST,
                port=Config.DB_PORT,
                user=Config.DB_USER,
                password=Config.DB_PASSWORD,
                charset='utf8mb4'
            )
            
            with connection.cursor() as cursor:
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS {Config.DB_NAME}")
                connection.commit()
            
            connection.close()
            print(f"数据库 '{Config.DB_NAME}' 已确保存在")
        except pymysql.Error as e:
            print(f"创建数据库失败: {e}")
            raise
    
    def collect_and_store_data(self):
        try:
            db = Database()
            try:
                data = self.data_collector.read_sensor_data()
                
                data_id = db.insert_sensor_data(data)
                if data_id:
                    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
                          f"数据已记录 - 水温: {data['temperature']}°C, "
                          f"pH值: {data['ph']}, 水量: {data['water_level']}%")
                
                alarms = self.data_collector.check_alarm(data)
                for alarm in alarms:
                    alarm_id = db.insert_alarm(alarm, data['timestamp'])
                    if alarm_id:
                        print(f"[报警] {alarm['message']}")
            finally:
                db.close()
        except Exception as e:
            print(f"数据采集失败: {e}")
    
    def generate_daily_report(self):
        try:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 开始生成每日报表...")
            report_path = self.excel_reporter.generate_daily_report()
            if report_path:
                print(f"报表生成成功: {report_path}")
            else:
                print("今日无数据，跳过报表生成")
        except Exception as e:
            print(f"生成报表失败: {e}")
    
    def insert_test_data(self, hours=24):
        print(f"正在插入过去 {hours} 小时的测试数据...")
        
        db = Database()
        try:
            now = datetime.now()
            
            for i in range(hours, 0, -1):
                test_time = now - timedelta(hours=i)
                
                temperature = 26.0 + (i % 5) * 0.5 + (i % 3) * 0.2
                ph = 7.3 + (i % 4) * 0.1 - (i % 2) * 0.05
                water_level = 100.0 + (i % 6) - 3.0
                
                data = {
                    'timestamp': test_time,
                    'temperature': round(temperature, 2),
                    'ph': round(ph, 2),
                    'water_level': round(water_level, 2),
                    'is_simulated': True
                }
                
                db.insert_sensor_data(data)
                
                alarms = self.data_collector.check_alarm(data)
                for alarm in alarms:
                    db.insert_alarm(alarm, data['timestamp'])
                
                print(f"插入数据: {test_time.strftime('%Y-%m-%d %H:%M')} - "
                      f"水温: {data['temperature']}°C, pH值: {data['ph']}, 水量: {data['water_level']}%")
            
            print(f"成功插入 {hours} 条测试数据!")
        finally:
            db.close()
    
    def start(self, insert_test_data=False):
        print("=" * 50)
        print("游泳馆泳池监测系统启动")
        print("=" * 50)
        print(f"数据采集间隔: {Config.DATA_INTERVAL}秒")
        print(f"报表生成时间: 每天 {Config.REPORT_GENERATION_HOUR}:00")
        print(f"数据模式: {'模拟数据' if Config.SIMULATION_MODE else '真实传感器数据'}")
        print(f"Web服务器: http://{Config.WEB_HOST}:{Config.WEB_PORT}")
        print("=" * 50)
        
        if insert_test_data:
            self.insert_test_data(24)
        
        self.collect_and_store_data()
        
        schedule.every(Config.DATA_INTERVAL).seconds.do(self.collect_and_store_data)
        
        report_time = f"{Config.REPORT_GENERATION_HOUR:02d}:00"
        schedule.every().day.at(report_time).do(self.generate_daily_report)
        
        web_thread = threading.Thread(target=run_server, daemon=True)
        web_thread.start()
        
        self.running = True
        print("\n系统运行中...")
        print("按 Ctrl+C 停止系统\n")
        
        try:
            while self.running:
                schedule.run_pending()
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n正在停止系统...")
            self.stop()
    
    def stop(self):
        self.running = False
        print("系统已停止")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='游泳馆泳池监测系统')
    parser.add_argument('--test', action='store_true', help='插入测试数据')
    parser.add_argument('--report', action='store_true', help='立即生成报表')
    
    args = parser.parse_args()
    
    system = PoolMonitorSystem()
    
    if args.report:
        system.generate_daily_report()
    else:
        system.start(insert_test_data=args.test)


if __name__ == '__main__':
    main()
