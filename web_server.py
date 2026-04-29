from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from datetime import datetime, timedelta
import json
from config import Config
from database import Database

app = Flask(__name__)
CORS(app)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/latest')
def get_latest_data():
    db = Database()
    try:
        data = db.get_latest_data(24)
        alarms = db.get_unacknowledged_alarms()
        
        result = {
            'data': [],
            'alarms': [],
            'current': None
        }
        
        for record in data:
            result['data'].append({
                'timestamp': record['timestamp'].isoformat(),
                'temperature': float(record['temperature']),
                'ph': float(record['ph']),
                'water_level': float(record['water_level']),
                'is_simulated': record['is_simulated']
            })
        
        if data:
            latest = data[-1]
            result['current'] = {
                'timestamp': latest['timestamp'].isoformat(),
                'temperature': float(latest['temperature']),
                'ph': float(latest['ph']),
                'water_level': float(latest['water_level']),
                'temperature_status': _get_status(
                    float(latest['temperature']),
                    Config.NORMAL_TEMP_RANGE,
                    (Config.ALARM_TEMP_LOW, Config.ALARM_TEMP_HIGH)
                ),
                'ph_status': _get_status(
                    float(latest['ph']),
                    Config.NORMAL_PH_RANGE,
                    (Config.ALARM_PH_LOW, Config.ALARM_PH_HIGH)
                ),
                'water_level_status': _get_status(
                    float(latest['water_level']),
                    Config.NORMAL_WATER_LEVEL_RANGE,
                    (Config.ALARM_WATER_LEVEL_LOW, Config.ALARM_WATER_LEVEL_HIGH)
                )
            }
        
        for alarm in alarms:
            result['alarms'].append({
                'id': alarm['id'],
                'timestamp': alarm['timestamp'].isoformat() if alarm['timestamp'] else None,
                'alarm_type': alarm['alarm_type'],
                'message': alarm['message'],
                'value': float(alarm['value']),
                'threshold': float(alarm['threshold']),
                'acknowledged': alarm['acknowledged']
            })
        
        return jsonify(result)
    finally:
        db.close()

@app.route('/api/range')
def get_data_by_range():
    start_str = request.args.get('start')
    end_str = request.args.get('end')
    
    db = Database()
    try:
        if start_str and end_str:
            start_time = datetime.fromisoformat(start_str)
            end_time = datetime.fromisoformat(end_str)
        else:
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=24)
        
        data = db.get_data_by_time_range(start_time, end_time)
        
        result = {
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat(),
            'data': []
        }
        
        for record in data:
            result['data'].append({
                'timestamp': record['timestamp'].isoformat(),
                'temperature': float(record['temperature']),
                'ph': float(record['ph']),
                'water_level': float(record['water_level'])
            })
        
        return jsonify(result)
    finally:
        db.close()

@app.route('/api/alarms')
def get_alarms():
    db = Database()
    try:
        alarms = db.get_latest_alarms(50)
        
        result = []
        for alarm in alarms:
            result.append({
                'id': alarm['id'],
                'timestamp': alarm['timestamp'].isoformat() if alarm['timestamp'] else None,
                'alarm_type': alarm['alarm_type'],
                'message': alarm['message'],
                'value': float(alarm['value']),
                'threshold': float(alarm['threshold']),
                'acknowledged': alarm['acknowledged']
            })
        
        return jsonify(result)
    finally:
        db.close()

@app.route('/api/alarm/acknowledge/<int:alarm_id>', methods=['POST'])
def acknowledge_alarm(alarm_id):
    db = Database()
    try:
        success = db.acknowledge_alarm(alarm_id)
        if success:
            return jsonify({'success': True, 'message': '报警已确认'})
        else:
            return jsonify({'success': False, 'message': '确认失败'}), 500
    finally:
        db.close()

@app.route('/api/config')
def get_config():
    return jsonify({
        'normal_temp_range': Config.NORMAL_TEMP_RANGE,
        'normal_ph_range': Config.NORMAL_PH_RANGE,
        'normal_water_level_range': Config.NORMAL_WATER_LEVEL_RANGE,
        'alarm_temp_low': Config.ALARM_TEMP_LOW,
        'alarm_temp_high': Config.ALARM_TEMP_HIGH,
        'alarm_ph_low': Config.ALARM_PH_LOW,
        'alarm_ph_high': Config.ALARM_PH_HIGH,
        'alarm_water_level_low': Config.ALARM_WATER_LEVEL_LOW,
        'alarm_water_level_high': Config.ALARM_WATER_LEVEL_HIGH,
        'data_interval': Config.DATA_INTERVAL,
        'simulation_mode': Config.SIMULATION_MODE
    })

def _get_status(value, normal_range, alarm_range):
    if value < alarm_range[0] or value > alarm_range[1]:
        return 'alarm'
    elif value < normal_range[0] or value > normal_range[1]:
        return 'warning'
    else:
        return 'normal'

def run_server():
    print(f"启动Web服务器: http://{Config.WEB_HOST}:{Config.WEB_PORT}")
    app.run(
        host=Config.WEB_HOST,
        port=Config.WEB_PORT,
        debug=False,
        threaded=True
    )

if __name__ == '__main__':
    run_server()
