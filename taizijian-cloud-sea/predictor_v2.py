#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
太子尖云海预测 V6 生产级架构
分层设计：拉取层 -> 原始数据表 -> 融合层 -> 计算层 -> 结果表
"""
import requests
import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import os

# ==================== 配置 ====================
LATITUDE = 30.2833
LONGITUDE = 118.8667
ELEVATION = 1489

QWEATHER_API_KEY = "8e9cd7d145754bf39440fbe3a34f09e6"
QWEATHER_HOST = "ku7p43vw55.re.qweatherapi.com"
QWEATHER_LOCATION = f"{LONGITUDE},{LATITUDE}"

DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'cloudsea.db')

# V6权重配置
V6_WEIGHTS = {
    'humidity': 0.45,      # 水汽条件 45分
    'cloud': 0.25,         # 云层高度 25分
    'visibility': 0.08,    # 能见度 8分
    'wind': 0.12,          # 风力条件 12分
    'temp_range': 0.10,    # 温差条件 10分
}


class DataFetcher:
    """拉取层：只负责从外部API拉取数据，存到raw_forecast和raw_hourly"""
    
    def __init__(self):
        self.db_path = DB_PATH
    
    def fetch_openmeteo(self) -> Optional[int]:
        """拉取Open-Meteo数据，存入raw_forecast和raw_hourly"""
        print("📡 拉取Open-Meteo数据...")
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
            "elevation": ELEVATION,
            "hourly": [
                "temperature_2m", "relative_humidity_2m", "wind_speed_10m",
                "wind_direction_10m", "precipitation", "cloud_cover_low",
                "cloud_cover_mid", "cloud_cover_high", "visibility",
                "pressure_msl"
            ],
            "daily": ["temperature_2m_max", "temperature_2m_min"],
            "timezone": "Asia/Shanghai",
            "forecast_days": 7
        }
        
        try:
            resp = requests.get(url, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            
            # 存入raw_forecast
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO raw_forecast (source, fetch_time, raw_json)
                VALUES (?, ?, ?)
            ''', ('openmeteo', datetime.now().isoformat(), json.dumps(data)))
            raw_id = cursor.lastrowid
            
            # 拆分成raw_hourly
            hourly = data.get('hourly', {})
            times = hourly.get('time', [])
            
            for i, t in enumerate(times):
                cursor.execute('''
                    INSERT INTO raw_hourly 
                    (forecast_time, hour, temperature, humidity, wind_speed,
                     wind_direction, precipitation, cloud_cover_low,
                     cloud_cover_mid, cloud_cover_high, visibility, pressure,
                     source, raw_forecast_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    t, int(t.split('T')[1].split(':')[0]),
                    hourly.get('temperature_2m', [])[i] if i < len(hourly.get('temperature_2m', [])) else None,
                    hourly.get('relative_humidity_2m', [])[i] if i < len(hourly.get('relative_humidity_2m', [])) else None,
                    hourly.get('wind_speed_10m', [])[i] if i < len(hourly.get('wind_speed_10m', [])) else None,
                    hourly.get('wind_direction_10m', [])[i] if i < len(hourly.get('wind_direction_10m', [])) else None,
                    hourly.get('precipitation', [])[i] if i < len(hourly.get('precipitation', [])) else None,
                    hourly.get('cloud_cover_low', [])[i] if i < len(hourly.get('cloud_cover_low', [])) else None,
                    hourly.get('cloud_cover_mid', [])[i] if i < len(hourly.get('cloud_cover_mid', [])) else None,
                    hourly.get('cloud_cover_high', [])[i] if i < len(hourly.get('cloud_cover_high', [])) else None,
                    hourly.get('visibility', [])[i] if i < len(hourly.get('visibility', [])) else None,
                    hourly.get('pressure_msl', [])[i] if i < len(hourly.get('pressure_msl', [])) else None,
                    'openmeteo', raw_id
                ))
            
            conn.commit()
            conn.close()
            print(f"✅ Open-Meteo数据已存入，raw_id={raw_id}")
            return raw_id
            
        except Exception as e:
            print(f"❌ Open-Meteo拉取失败: {e}")
            return None
    
    def fetch_qweather(self) -> Optional[int]:
        """拉取和风天气数据，存入raw_forecast和raw_hourly"""
        print("📡 拉取和风天气数据...")
        url = f"https://{QWEATHER_HOST}/v7/weather/24h"
        params = {"location": QWEATHER_LOCATION, "key": QWEATHER_API_KEY}
        
        try:
            resp = requests.get(url, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            
            if data.get('code') != '200':
                print(f"❌ 和风天气API错误: {data.get('code')}")
                return None
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO raw_forecast (source, fetch_time, raw_json)
                VALUES (?, ?, ?)
            ''', ('qweather', datetime.now().isoformat(), json.dumps(data)))
            raw_id = cursor.lastrowid
            
            hourly_list = data.get('hourly', [])
            for hour_data in hourly_list:
                fx_time = hour_data.get('fxTime', '')
                if not fx_time:
                    continue
                
                cursor.execute('''
                    INSERT INTO raw_hourly 
                    (forecast_time, hour, temperature, humidity, wind_speed,
                     wind_direction, precipitation, cloud_cover_low,
                     cloud_cover_mid, cloud_cover_high, visibility, pressure,
                     source, raw_forecast_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    fx_time, int(fx_time.split('T')[1].split(':')[0]) if 'T' in fx_time else 0,
                    hour_data.get('temp'),
                    hour_data.get('humidity'),
                    hour_data.get('windSpeed'),
                    hour_data.get('wind360'),
                    hour_data.get('precip'),
                    None,  # 和风没有多层云量
                    None,
                    None,
                    hour_data.get('vis'),
                    hour_data.get('pressure'),
                    'qweather', raw_id
                ))
            
            conn.commit()
            conn.close()
            print(f"✅ 和风天气数据已存入，raw_id={raw_id}")
            return raw_id
            
        except Exception as e:
            print(f"❌ 和风天气拉取失败: {e}")
            return None


class DataMerger:
    """融合层：从raw_hourly读取双源数据，加权融合，存回raw_hourly(source='merged')"""
    
    def __init__(self):
        self.db_path = DB_PATH
    
    def merge(self) -> bool:
        """双源数据加权融合，结果存入raw_hourly(source='merged')"""
        print("🔄 开始双源数据融合...")
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 获取最新的Open-Meteo数据
        cursor.execute('''
            SELECT MAX(id) FROM raw_forecast WHERE source = 'openmeteo'
        ''')
        om_raw_id = cursor.fetchone()[0]
        
        # 获取最新的和风数据
        cursor.execute('''
            SELECT MAX(id) FROM raw_forecast WHERE source = 'qweather'
        ''')
        qw_raw_id = cursor.fetchone()[0]
        
        if not om_raw_id:
            print("❌ 没有Open-Meteo数据，无法融合")
            conn.close()
            return False
        
        # 读取Open-Meteo逐小时数据
        cursor.execute('''
            SELECT forecast_time, hour, temperature, humidity, wind_speed,
                   wind_direction, precipitation, cloud_cover_low,
                   cloud_cover_mid, cloud_cover_high, visibility, pressure
            FROM raw_hourly WHERE source = 'openmeteo' AND raw_forecast_id = ?
            ORDER BY forecast_time
        ''', (om_raw_id,))
        om_data = cursor.fetchall()
        
        # 读取和风逐小时数据，转成字典方便查找
        qw_dict = {}
        if qw_raw_id:
            cursor.execute('''
                SELECT forecast_time, hour, temperature, humidity, wind_speed,
                       wind_direction, precipitation, visibility, pressure
                FROM raw_hourly WHERE source = 'qweather' AND raw_forecast_id = ?
                ORDER BY forecast_time
            ''', (qw_raw_id,))
            for row in cursor.fetchall():
                qw_dict[row[0]] = row
        
        # 加权融合
        merged_count = 0
        for om_row in om_data:
            forecast_time = om_row[0]
            hour = om_row[1]
            
            # Open-Meteo数据
            om_temp = om_row[2] or 0
            om_hum = om_row[3] or 0
            om_wind = om_row[4] or 0
            om_precip = om_row[6] or 0
            om_cloud_low = om_row[7] or 0
            
            # 和风数据（如果存在）
            qw_row = qw_dict.get(forecast_time)
            if qw_row:
                qw_temp = qw_row[2] or om_temp
                qw_hum = qw_row[3] or om_hum
                qw_wind = qw_row[4] or om_wind
                qw_precip = qw_row[6] or om_precip
                
                # 加权融合：和风60% + Open-Meteo 40%
                merged_temp = round(qw_temp * 0.6 + om_temp * 0.4, 1)
                merged_hum = round(qw_hum * 0.6 + om_hum * 0.4, 1)
                merged_wind = round(qw_wind * 0.6 + om_wind * 0.4, 1)
                merged_precip = round(qw_precip * 0.6 + om_precip * 0.4, 2)
                # 云量：和风权重更高
                merged_cloud_low = round(om_cloud_low * 0.3 + 70 * 0.7, 1) if qw_row[3] and qw_row[3] > 80 else om_cloud_low
            else:
                # 没有和风数据，只用Open-Meteo
                merged_temp = om_temp
                merged_hum = om_hum
                merged_wind = om_wind
                merged_precip = om_precip
                merged_cloud_low = om_cloud_low
            
            # 云层高度：只用Open-Meteo多层气压数据
            cloud_cover_mid = om_row[8] or 0
            cloud_cover_high = om_row[9] or 0
            visibility = om_row[10]
            pressure = om_row[11]
            wind_direction = om_row[5]
            
            # 存入融合数据
            cursor.execute('''
                INSERT INTO raw_hourly 
                (forecast_time, hour, temperature, humidity, wind_speed,
                 wind_direction, precipitation, cloud_cover_low,
                 cloud_cover_mid, cloud_cover_high, visibility, pressure,
                 source, raw_forecast_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'merged', ?)
                ON CONFLICT DO NOTHING
            ''', (forecast_time, hour, merged_temp, merged_hum, merged_wind,
                  wind_direction, merged_precip, merged_cloud_low,
                  cloud_cover_mid, cloud_cover_high, visibility, pressure,
                  om_raw_id))
            merged_count += 1
        
        conn.commit()
        conn.close()
        print(f"✅ 融合完成，共 {merged_count} 条记录")
        return True


class V6Calculator:
    """计算层：从raw_hourly读取融合数据，V6模型打分，存到v6_predictions"""
    
    def __init__(self):
        self.db_path = DB_PATH
        self.weights = V6_WEIGHTS
    
    def calculate(self) -> bool:
        """V6模型计算未来7天打分"""
        print("🧮 V6模型计算中...")
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 获取最新的融合数据
        cursor.execute('''
            SELECT MAX(raw_forecast_id) FROM raw_hourly WHERE source = 'merged'
        ''')
        merged_raw_id = cursor.fetchone()[0]
        
        if not merged_raw_id:
            print("❌ 没有融合数据")
            conn.close()
            return False
        
        # 获取未来7天每天的逐小时数据
        today = datetime.now().date()
        for day_offset in range(7):
            target_date = (today + timedelta(days=day_offset)).strftime('%Y-%m-%d')
            
            cursor.execute('''
                SELECT hour, temperature, humidity, wind_speed,
                       precipitation, cloud_cover_low, cloud_cover_mid,
                       cloud_cover_high, visibility
                FROM raw_hourly
                WHERE source = 'merged' AND raw_forecast_id = ?
                AND date(forecast_time) = ?
                ORDER BY hour
            ''', (merged_raw_id, target_date))
            
            rows = cursor.fetchall()
            if not rows:
                continue
            
            # 计算各项指标
            scores = self._calculate_day_scores(rows, target_date)
            
            # 存入v6_predictions
            cursor.execute('''
                INSERT OR REPLACE INTO v6_predictions
                (target_date, total_score, humidity_score, cloud_score,
                 visibility_score, wind_score, temp_range_score,
                 cloud_probability, recommendation,
                 avg_humidity, avg_wind, total_precip, temp_range,
                 avg_cloud_low, predict_time, model_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                target_date,
                scores['total'],
                scores['humidity'],
                scores['cloud'],
                scores['visibility'],
                scores['wind'],
                scores['temp_range'],
                scores['cloud_probability'],
                scores['recommendation'],
                scores['avg_humidity'],
                scores['avg_wind'],
                scores['total_precip'],
                scores['temp_range'],
                scores['avg_cloud_low'],
                datetime.now().isoformat(),
                'v6.0'
            ))
            
            print(f"  📊 {target_date}: {scores['total']:.1f}分 - {scores['recommendation']}")
        
        conn.commit()
        conn.close()
        print("✅ V6计算完成")
        return True
    
    def _calculate_day_scores(self, rows, date_str) -> Dict:
        """计算单天的V6打分"""
        temps = [r[1] for r in rows if r[1] is not None]
        hums = [r[2] for r in rows if r[2] is not None]
        winds = [r[3] for r in rows if r[3] is not None]
        precips = [r[4] for r in rows if r[4] is not None]
        cloud_lows = [r[5] for r in rows if r[5] is not None]
        
        avg_temp = sum(temps) / len(temps) if temps else 0
        avg_hum = sum(hums) / len(hums) if hums else 0
        avg_wind = sum(winds) / len(winds) if winds else 0
        total_precip = sum(precips) if precips else 0
        temp_range = max(temps) - min(temps) if temps else 0
        avg_cloud_low = sum(cloud_lows) / len(cloud_lows) if cloud_lows else 0
        
        # 1. 水汽条件 (45分) - 基于湿度
        humidity_score = min(45, avg_hum * 0.55)
        
        # 2. 云层高度 (25分) - 基于低云量和云顶高度估算
        # 云顶高度估算: 1000hPa≈0m, 850hPa≈1500m
        # 低云量越高，云顶越低
        cloud_score = min(25, avg_cloud_low * 0.35)
        
        # 3. 能见度 (8分)
        visibility_score = 8 if avg_hum < 85 else (4 if avg_hum < 95 else 0)
        
        # 4. 风力条件 (12分) - 风速越低得分越高
        wind_score = max(0, 12 - avg_wind * 2.5)
        
        # 5. 温差条件 (10分)
        temp_range_score = min(10, temp_range * 1.5)
        
        total = humidity_score + cloud_score + visibility_score + wind_score + temp_range_score
        
        # 降水修正
        if total_precip > 5:
            total *= 0.7
        elif total_precip > 0:
            total *= 0.85
        
        # 推荐等级
        if total >= 70:
            recommendation = '强烈推荐'
        elif total >= 55:
            recommendation = '可以冲'
        elif total >= 40:
            recommendation = '一般'
        else:
            recommendation = '不推荐'
        
        # 云海概率
        if total >= 70:
            cloud_probability = '80%+'
        elif total >= 55:
            cloud_probability = '60-80%'
        elif total >= 40:
            cloud_probability = '40-60%'
        else:
            cloud_probability = '<40%'
        
        return {
            'total': round(total, 1),
            'humidity': round(humidity_score, 1),
            'cloud': round(cloud_score, 1),
            'visibility': round(visibility_score, 1),
            'wind': round(wind_score, 1),
            'temp_range': round(temp_range_score, 1),
            'cloud_probability': cloud_probability,
            'recommendation': recommendation,
            'avg_humidity': round(avg_hum, 1),
            'avg_wind': round(avg_wind, 1),
            'total_precip': round(total_precip, 2),
            'temp_range': round(temp_range, 1),
            'avg_cloud_low': round(avg_cloud_low, 1)
        }


def run_full_pipeline():
    """运行完整流程：拉取 -> 融合 -> 计算"""
    print("=" * 50)
    print("🚀 太子尖V6预测全流程")
    print("=" * 50)
    
    fetcher = DataFetcher()
    merger = DataMerger()
    calculator = V6Calculator()
    
    # 步骤1：拉取双源数据
    om_id = fetcher.fetch_openmeteo()
    qw_id = fetcher.fetch_qweather()
    
    if not om_id:
        print("❌ Open-Meteo数据获取失败，终止流程")
        return False
    
    # 步骤2：融合
    if not merger.merge():
        print("❌ 数据融合失败")
        return False
    
    # 步骤3：V6计算
    if not calculator.calculate():
        print("❌ V6计算失败")
        return False
    
    print("=" * 50)
    print("✅ 全流程完成！")
    print("=" * 50)
    return True


if __name__ == '__main__':
    run_full_pipeline()
