import random
import time
from datetime import datetime
from config import Config


class DataCollector:
    def __init__(self):
        self.simulation_mode = Config.SIMULATION_MODE
        self.last_values = {
            'temperature': sum(Config.NORMAL_TEMP_RANGE) / 2,
            'ph': sum(Config.NORMAL_PH_RANGE) / 2,
            'water_level': sum(Config.NORMAL_WATER_LEVEL_RANGE) / 2
        }
        
    def read_sensor_data(self):
        if self.simulation_mode:
            return self._generate_simulated_data()
        else:
            return self._read_real_sensors()
    
    def _generate_simulated_data(self):
        now = datetime.now()
        hour = now.hour
        
        temp_base = sum(Config.NORMAL_TEMP_RANGE) / 2
        temp_variation = random.uniform(-0.5, 0.5)
        if 0 <= hour < 6:
            temp_variation -= 0.3
        elif 12 <= hour < 18:
            temp_variation += 0.2
        temperature = self._bound_value(
            self.last_values['temperature'] + temp_variation,
            Config.NORMAL_TEMP_RANGE[0] - 2,
            Config.NORMAL_TEMP_RANGE[1] + 2
        )
        
        ph_base = sum(Config.NORMAL_PH_RANGE) / 2
        ph_variation = random.uniform(-0.1, 0.1)
        ph = self._bound_value(
            self.last_values['ph'] + ph_variation,
            Config.NORMAL_PH_RANGE[0] - 0.5,
            Config.NORMAL_PH_RANGE[1] + 0.5
        )
        
        water_level_base = sum(Config.NORMAL_WATER_LEVEL_RANGE) / 2
        water_level_variation = random.uniform(-1, 1)
        water_level = self._bound_value(
            self.last_values['water_level'] + water_level_variation,
            Config.NORMAL_WATER_LEVEL_RANGE[0] - 5,
            Config.NORMAL_WATER_LEVEL_RANGE[1] + 5
        )
        
        self.last_values = {
            'temperature': temperature,
            'ph': ph,
            'water_level': water_level
        }
        
        return {
            'timestamp': now,
            'temperature': round(temperature, 2),
            'ph': round(ph, 2),
            'water_level': round(water_level, 2),
            'is_simulated': True
        }
    
    def _read_real_sensors(self):
        now = datetime.now()
        return {
            'timestamp': now,
            'temperature': self._read_temperature_sensor(),
            'ph': self._read_ph_sensor(),
            'water_level': self._read_water_level_sensor(),
            'is_simulated': False
        }
    
    def _read_temperature_sensor(self):
        return 26.5
    
    def _read_ph_sensor(self):
        return 7.4
    
    def _read_water_level_sensor(self):
        return 100.0
    
    def _bound_value(self, value, min_val, max_val):
        return max(min_val, min(max_val, value))
    
    def check_alarm(self, data):
        alarms = []
        
        if data['temperature'] < Config.ALARM_TEMP_LOW:
            alarms.append({
                'type': 'temperature_low',
                'message': f'水温过低: {data["temperature"]}°C (阈值: {Config.ALARM_TEMP_LOW}°C)',
                'value': data['temperature'],
                'threshold': Config.ALARM_TEMP_LOW
            })
        elif data['temperature'] > Config.ALARM_TEMP_HIGH:
            alarms.append({
                'type': 'temperature_high',
                'message': f'水温过高: {data["temperature"]}°C (阈值: {Config.ALARM_TEMP_HIGH}°C)',
                'value': data['temperature'],
                'threshold': Config.ALARM_TEMP_HIGH
            })
        
        if data['ph'] < Config.ALARM_PH_LOW:
            alarms.append({
                'type': 'ph_low',
                'message': f'pH值过低: {data["ph"]} (阈值: {Config.ALARM_PH_LOW})',
                'value': data['ph'],
                'threshold': Config.ALARM_PH_LOW
            })
        elif data['ph'] > Config.ALARM_PH_HIGH:
            alarms.append({
                'type': 'ph_high',
                'message': f'pH值过高: {data["ph"]} (阈值: {Config.ALARM_PH_HIGH})',
                'value': data['ph'],
                'threshold': Config.ALARM_PH_HIGH
            })
        
        if data['water_level'] < Config.ALARM_WATER_LEVEL_LOW:
            alarms.append({
                'type': 'water_level_low',
                'message': f'水量过低: {data["water_level"]}% (阈值: {Config.ALARM_WATER_LEVEL_LOW}%)',
                'value': data['water_level'],
                'threshold': Config.ALARM_WATER_LEVEL_LOW
            })
        elif data['water_level'] > Config.ALARM_WATER_LEVEL_HIGH:
            alarms.append({
                'type': 'water_level_high',
                'message': f'水量过高: {data["water_level"]}% (阈值: {Config.ALARM_WATER_LEVEL_HIGH}%)',
                'value': data['water_level'],
                'threshold': Config.ALARM_WATER_LEVEL_HIGH
            })
        
        return alarms
