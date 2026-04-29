class Config:
    # 数据库配置
    DB_HOST = 'localhost'
    DB_PORT = 3306
    DB_USER = 'root'
    DB_PASSWORD = 'password'
    DB_NAME = 'pool_monitor'
    
    # 数据采集间隔（秒）
    DATA_INTERVAL = 3600  # 每小时采集一次
    
    # Excel报表生成时间（每天的小时数，0-23）
    REPORT_GENERATION_HOUR = 0  # 每天0点生成前一天的报表
    
    # 报表保存路径
    REPORT_PATH = './reports/'
    
    # Web服务器配置
    WEB_HOST = '0.0.0.0'
    WEB_PORT = 5000
    
    # 模拟数据配置
    SIMULATION_MODE = True  # 是否使用模拟数据
    # 正常范围
    NORMAL_TEMP_RANGE = (25.0, 28.0)  # 水温正常范围
    NORMAL_PH_RANGE = (7.2, 7.6)  # pH值正常范围
    NORMAL_WATER_LEVEL_RANGE = (95.0, 105.0)  # 水量正常范围（百分比）
    
    # 报警阈值
    ALARM_TEMP_LOW = 24.0
    ALARM_TEMP_HIGH = 29.0
    ALARM_PH_LOW = 7.0
    ALARM_PH_HIGH = 7.8
    ALARM_WATER_LEVEL_LOW = 90.0
    ALARM_WATER_LEVEL_HIGH = 110.0
