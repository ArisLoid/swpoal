import pymysql
from pymysql.cursors import DictCursor
from dbutils.pooled_db import PooledDB
from datetime import datetime, timedelta
from config import Config
import threading


class DatabasePool:
    _instance = None
    _lock = threading.Lock()
    _pool = None
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init_pool()
        return cls._instance
    
    def _init_pool(self):
        try:
            self._pool = PooledDB(
                creator=pymysql,
                maxconnections=20,
                mincached=5,
                maxcached=10,
                maxshared=5,
                blocking=True,
                maxusage=None,
                setsession=[],
                reset=True,
                host=Config.DB_HOST,
                port=Config.DB_PORT,
                user=Config.DB_USER,
                password=Config.DB_PASSWORD,
                database=Config.DB_NAME,
                charset='utf8mb4',
                cursorclass=DictCursor
            )
            print(f"数据库连接池初始化成功: {Config.DB_NAME}")
        except pymysql.Error as e:
            print(f"数据库连接池初始化失败: {e}")
            raise
    
    def get_connection(self):
        if self._pool is None:
            self._init_pool()
        return self._pool.connection()
    
    def close_all(self):
        if self._pool:
            self._pool.close()
            print("数据库连接池已关闭")


class Database:
    def __init__(self):
        self._pool = DatabasePool()
        self._connection = None
        self._cursor = None
    
    def __enter__(self):
        self._connection = self._pool.get_connection()
        self._cursor = self._connection.cursor()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._cursor:
            self._cursor.close()
        if self._connection:
            self._connection.close()
    
    @staticmethod
    def ensure_database_exists():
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
    
    @staticmethod
    def create_tables():
        pool = DatabasePool()
        conn = pool.get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS sensor_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        timestamp DATETIME NOT NULL,
                        temperature DECIMAL(5,2) NOT NULL,
                        ph DECIMAL(4,2) NOT NULL,
                        water_level DECIMAL(5,2) NOT NULL,
                        is_simulated BOOLEAN DEFAULT FALSE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_timestamp (timestamp)
                    )
                ''')
                
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS alarms (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        timestamp DATETIME NOT NULL,
                        alarm_type VARCHAR(50) NOT NULL,
                        message TEXT NOT NULL,
                        value DECIMAL(10,2) NOT NULL,
                        threshold DECIMAL(10,2) NOT NULL,
                        acknowledged BOOLEAN DEFAULT FALSE,
                        acknowledged_at DATETIME NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_alarm_type (alarm_type),
                        INDEX idx_timestamp (timestamp)
                    )
                ''')
                
                conn.commit()
                print("数据库表创建成功")
        except pymysql.Error as e:
            print(f"创建表失败: {e}")
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def insert_sensor_data(self, data):
        try:
            sql = '''
                INSERT INTO sensor_data (timestamp, temperature, ph, water_level, is_simulated)
                VALUES (%s, %s, %s, %s, %s)
            '''
            self._cursor.execute(sql, (
                data['timestamp'],
                data['temperature'],
                data['ph'],
                data['water_level'],
                data.get('is_simulated', False)
            ))
            self._connection.commit()
            return self._cursor.lastrowid
        except pymysql.Error as e:
            print(f"插入传感器数据失败: {e}")
            self._connection.rollback()
            return None
    
    def insert_alarm(self, alarm, timestamp):
        try:
            sql = '''
                INSERT INTO alarms (timestamp, alarm_type, message, value, threshold)
                VALUES (%s, %s, %s, %s, %s)
            '''
            self._cursor.execute(sql, (
                timestamp,
                alarm['type'],
                alarm['message'],
                alarm['value'],
                alarm['threshold']
            ))
            self._connection.commit()
            return self._cursor.lastrowid
        except pymysql.Error as e:
            print(f"插入报警数据失败: {e}")
            self._connection.rollback()
            return None
    
    def get_latest_data(self, limit=24):
        try:
            sql = '''
                SELECT * FROM sensor_data
                ORDER BY timestamp DESC
                LIMIT %s
            '''
            self._cursor.execute(sql, (limit,))
            results = self._cursor.fetchall()
            return list(reversed(results))
        except pymysql.Error as e:
            print(f"获取最新数据失败: {e}")
            return []
    
    def get_data_by_time_range(self, start_time, end_time):
        try:
            sql = '''
                SELECT * FROM sensor_data
                WHERE timestamp BETWEEN %s AND %s
                ORDER BY timestamp ASC
            '''
            self._cursor.execute(sql, (start_time, end_time))
            return self._cursor.fetchall()
        except pymysql.Error as e:
            print(f"按时间范围获取数据失败: {e}")
            return []
    
    def get_daily_data(self, date):
        start_time = datetime.combine(date, datetime.min.time())
        end_time = start_time + timedelta(days=1)
        return self.get_data_by_time_range(start_time, end_time)
    
    def get_latest_alarms(self, limit=10):
        try:
            sql = '''
                SELECT * FROM alarms
                ORDER BY timestamp DESC
                LIMIT %s
            '''
            self._cursor.execute(sql, (limit,))
            return self._cursor.fetchall()
        except pymysql.Error as e:
            print(f"获取最新报警失败: {e}")
            return []
    
    def get_unacknowledged_alarms(self):
        try:
            sql = '''
                SELECT * FROM alarms
                WHERE acknowledged = FALSE
                ORDER BY timestamp DESC
            '''
            self._cursor.execute(sql)
            return self._cursor.fetchall()
        except pymysql.Error as e:
            print(f"获取未确认报警失败: {e}")
            return []
    
    def acknowledge_alarm(self, alarm_id):
        try:
            sql = '''
                UPDATE alarms
                SET acknowledged = TRUE, acknowledged_at = %s
                WHERE id = %s
            '''
            self._cursor.execute(sql, (datetime.now(), alarm_id))
            self._connection.commit()
            return True
        except pymysql.Error as e:
            print(f"确认报警失败: {e}")
            self._connection.rollback()
            return False


def get_db():
    return Database()
