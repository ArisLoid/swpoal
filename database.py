import pymysql
from datetime import datetime, timedelta
from config import Config


class Database:
    def __init__(self):
        self.connection = None
        self._connect()
        self._create_tables()
    
    def _connect(self):
        try:
            self.connection = pymysql.connect(
                host=Config.DB_HOST,
                port=Config.DB_PORT,
                user=Config.DB_USER,
                password=Config.DB_PASSWORD,
                database=Config.DB_NAME,
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor
            )
            print(f"成功连接到数据库: {Config.DB_NAME}")
        except pymysql.Error as e:
            print(f"数据库连接失败: {e}")
            raise
    
    def _create_tables(self):
        try:
            with self.connection.cursor() as cursor:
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
                
                self.connection.commit()
                print("数据库表创建成功")
        except pymysql.Error as e:
            print(f"创建表失败: {e}")
            self.connection.rollback()
            raise
    
    def insert_sensor_data(self, data):
        try:
            with self.connection.cursor() as cursor:
                sql = '''
                    INSERT INTO sensor_data (timestamp, temperature, ph, water_level, is_simulated)
                    VALUES (%s, %s, %s, %s, %s)
                '''
                cursor.execute(sql, (
                    data['timestamp'],
                    data['temperature'],
                    data['ph'],
                    data['water_level'],
                    data.get('is_simulated', False)
                ))
                self.connection.commit()
                return cursor.lastrowid
        except pymysql.Error as e:
            print(f"插入传感器数据失败: {e}")
            self.connection.rollback()
            return None
    
    def insert_alarm(self, alarm, timestamp):
        try:
            with self.connection.cursor() as cursor:
                sql = '''
                    INSERT INTO alarms (timestamp, alarm_type, message, value, threshold)
                    VALUES (%s, %s, %s, %s, %s)
                '''
                cursor.execute(sql, (
                    timestamp,
                    alarm['type'],
                    alarm['message'],
                    alarm['value'],
                    alarm['threshold']
                ))
                self.connection.commit()
                return cursor.lastrowid
        except pymysql.Error as e:
            print(f"插入报警数据失败: {e}")
            self.connection.rollback()
            return None
    
    def get_latest_data(self, limit=24):
        try:
            with self.connection.cursor() as cursor:
                sql = '''
                    SELECT * FROM sensor_data
                    ORDER BY timestamp DESC
                    LIMIT %s
                '''
                cursor.execute(sql, (limit,))
                results = cursor.fetchall()
                return list(reversed(results))
        except pymysql.Error as e:
            print(f"获取最新数据失败: {e}")
            return []
    
    def get_data_by_time_range(self, start_time, end_time):
        try:
            with self.connection.cursor() as cursor:
                sql = '''
                    SELECT * FROM sensor_data
                    WHERE timestamp BETWEEN %s AND %s
                    ORDER BY timestamp ASC
                '''
                cursor.execute(sql, (start_time, end_time))
                return cursor.fetchall()
        except pymysql.Error as e:
            print(f"按时间范围获取数据失败: {e}")
            return []
    
    def get_daily_data(self, date):
        start_time = datetime.combine(date, datetime.min.time())
        end_time = start_time + timedelta(days=1)
        return self.get_data_by_time_range(start_time, end_time)
    
    def get_latest_alarms(self, limit=10):
        try:
            with self.connection.cursor() as cursor:
                sql = '''
                    SELECT * FROM alarms
                    ORDER BY timestamp DESC
                    LIMIT %s
                '''
                cursor.execute(sql, (limit,))
                return cursor.fetchall()
        except pymysql.Error as e:
            print(f"获取最新报警失败: {e}")
            return []
    
    def get_unacknowledged_alarms(self):
        try:
            with self.connection.cursor() as cursor:
                sql = '''
                    SELECT * FROM alarms
                    WHERE acknowledged = FALSE
                    ORDER BY timestamp DESC
                '''
                cursor.execute(sql)
                return cursor.fetchall()
        except pymysql.Error as e:
            print(f"获取未确认报警失败: {e}")
            return []
    
    def acknowledge_alarm(self, alarm_id):
        try:
            with self.connection.cursor() as cursor:
                sql = '''
                    UPDATE alarms
                    SET acknowledged = TRUE, acknowledged_at = %s
                    WHERE id = %s
                '''
                cursor.execute(sql, (datetime.now(), alarm_id))
                self.connection.commit()
                return True
        except pymysql.Error as e:
            print(f"确认报警失败: {e}")
            self.connection.rollback()
            return False
    
    def close(self):
        if self.connection:
            self.connection.close()
            print("数据库连接已关闭")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
