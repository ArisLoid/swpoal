import threading
import time
import signal
import sys
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import argparse

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.executors.pool import ThreadPoolExecutor as SchedulerThreadPoolExecutor

from config import Config
from data_collector import DataCollector
from database import Database, DatabasePool
from excel_reporter import ExcelReporter
from web_server import run_server


class PoolMonitorSystem:
    def __init__(self):
        self.data_collector = DataCollector()
        self.excel_reporter = ExcelReporter()
        self.scheduler = None
        self.running = False
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='TaskWorker')
        
        self._data_lock = threading.Lock()
        self._report_lock = threading.Lock()
        
        self._init_database()
    
    def _init_database(self):
        try:
            Database.ensure_database_exists()
            DatabasePool()
            Database.create_tables()
        except Exception as e:
            print(f"数据库初始化失败: {e}")
            raise
    
    def _collect_data_task(self):
        with self._data_lock:
            try:
                data = self.data_collector.read_sensor_data()
                
                with Database() as db:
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
                            
            except Exception as e:
                print(f"数据采集任务执行失败: {e}")
                import traceback
                traceback.print_exc()
    
    def _generate_report_task(self):
        with self._report_lock:
            try:
                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 开始生成每日报表...")
                report_path = self.excel_reporter.generate_daily_report()
                if report_path:
                    print(f"报表生成成功: {report_path}")
                else:
                    print("今日无数据，跳过报表生成")
            except Exception as e:
                print(f"报表生成任务执行失败: {e}")
                import traceback
                traceback.print_exc()
    
    def _submit_task(self, task_func):
        def wrapper():
            try:
                task_func()
            except Exception as e:
                print(f"任务执行异常: {e}")
        
        self._executor.submit(wrapper)
    
    def insert_test_data(self, hours=24):
        print(f"正在插入过去 {hours} 小时的测试数据...")
        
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
            
            with Database() as db:
                db.insert_sensor_data(data)
                
                alarms = self.data_collector.check_alarm(data)
                for alarm in alarms:
                    db.insert_alarm(alarm, data['timestamp'])
            
            print(f"插入数据: {test_time.strftime('%Y-%m-%d %H:%M')} - "
                  f"水温: {data['temperature']}°C, pH值: {data['ph']}, 水量: {data['water_level']}%")
        
        print(f"成功插入 {hours} 条测试数据!")
    
    def _setup_scheduler(self):
        executors = {
            'default': SchedulerThreadPoolExecutor(max_workers=5)
        }
        
        job_defaults = {
            'coalesce': True,
            'max_instances': 1,
            'misfire_grace_time': 60
        }
        
        self.scheduler = BackgroundScheduler(
            executors=executors,
            job_defaults=job_defaults
        )
        
        self.scheduler.add_job(
            self._submit_task,
            args=[self._collect_data_task],
            trigger=IntervalTrigger(seconds=Config.DATA_INTERVAL),
            id='data_collection',
            name='数据采集任务',
            replace_existing=True
        )
        
        report_time = f"{Config.REPORT_GENERATION_HOUR:02d}:00"
        self.scheduler.add_job(
            self._submit_task,
            args=[self._generate_report_task],
            trigger=CronTrigger(hour=Config.REPORT_GENERATION_HOUR, minute=0),
            id='report_generation',
            name='报表生成任务',
            replace_existing=True
        )
    
    def _signal_handler(self, signum, frame):
        print("\n收到停止信号，正在优雅关闭系统...")
        self.stop()
    
    def start(self, insert_test_data=False):
        print("=" * 60)
        print("游泳馆泳池监测系统启动 (优化版)")
        print("=" * 60)
        print(f"数据采集间隔: {Config.DATA_INTERVAL}秒")
        print(f"报表生成时间: 每天 {Config.REPORT_GENERATION_HOUR:02d}:00")
        print(f"数据模式: {'模拟数据' if Config.SIMULATION_MODE else '真实传感器数据'}")
        print(f"调度方式: APScheduler 异步多线程调度")
        print(f"数据库: 连接池模式 (最大20连接)")
        print(f"Web服务器: http://{Config.WEB_HOST}:{Config.WEB_PORT}")
        print("=" * 60)
        
        if insert_test_data:
            self.insert_test_data(24)
        
        print("\n立即执行一次数据采集...")
        self._collect_data_task()
        
        self._setup_scheduler()
        self.scheduler.start()
        print(f"调度器已启动，下次采集时间: {Config.DATA_INTERVAL}秒后")
        
        web_thread = threading.Thread(target=run_server, daemon=True)
        web_thread.start()
        
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        self.running = True
        print("\n系统运行中...")
        print("按 Ctrl+C 停止系统\n")
        
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    
    def stop(self):
        self.running = False
        
        print("正在停止调度器...")
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=True)
            print("调度器已停止")
        
        print("正在关闭线程池...")
        self._executor.shutdown(wait=True)
        print("线程池已关闭")
        
        print("正在关闭数据库连接池...")
        try:
            pool = DatabasePool()
            pool.close_all()
        except Exception as e:
            print(f"关闭数据库连接池时出错: {e}")
        
        print("\n" + "=" * 60)
        print("系统已优雅关闭")
        print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description='游泳馆泳池监测系统 (优化版)')
    parser.add_argument('--test', action='store_true', help='插入测试数据')
    parser.add_argument('--report', action='store_true', help='立即生成报表')
    
    args = parser.parse_args()
    
    system = PoolMonitorSystem()
    
    if args.report:
        system._generate_report_task()
    else:
        system.start(insert_test_data=args.test)


if __name__ == '__main__':
    main()
