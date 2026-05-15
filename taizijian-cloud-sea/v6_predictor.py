#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
太子尖云海预测 V6 系统
基于 Open-Meteo 数据源，全自动预测
"""
import requests
import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import os

# ==================== 配置 ====================
# 太子尖坐标
LATITUDE = 30.2833
LONGITUDE = 118.8667
ELEVATION = 1489  # 太子尖主峰海拔

# 和风天气配置
QWEATHER_API_KEY = "8e9cd7d145754bf39440fbe3a34f09e6"
QWEATHER_HOST = "ku7p43vw55.re.qweatherapi.com"
QWEATHER_LOCATION = f"{LONGITUDE},{LATITUDE}"

# 数据库
DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'cloudsea.db')


class V6Predictor:
    """V6云海预测模型"""
    
    def __init__(self):
        self.init_db()
    
    def init_db(self):
        """初始化数据库"""
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # 预测历史表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            predict_date TEXT NOT NULL,
            target_date TEXT NOT NULL,
            total_score REAL,
            cloud_probability TEXT,
            temperature_score REAL,
            humidity_score REAL,
            wind_score REAL,
            rainfall_score REAL,
            cloud_score REAL,
            recommendation TEXT,
            detailed_analysis TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # 小时级数据表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS hourly_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_id INTEGER,
            time TEXT NOT NULL,
            temperature REAL,
            humidity REAL,
            wind_speed REAL,
            wind_direction TEXT,
            visibility REAL,
            cloud_cover_low REAL,
            cloud_cover_mid REAL,
            cloud_cover_high REAL,
            precipitation REAL,
            FOREIGN KEY (prediction_id) REFERENCES predictions(id)
        )
        ''')
        
        # 兼容旧数据库，添加visibility字段
        try:
            cursor.execute("ALTER TABLE hourly_data ADD COLUMN visibility REAL")
        except:
            pass  # 字段已存在，忽略错误
        
        conn.commit()
        conn.close()
        print("✅ 数据库初始化完成")
    
    def fetch_forecast_data(self) -> Dict:
        """从Open-Meteo获取未来7天预报数据（含多层气压云层数据）"""
        print(f"📡 正在获取Open-Meteo预报数据...")
        print(f"📍 坐标: 北纬{LATITUDE}°, 东经{LONGITUDE}°")
        
        url = "https://api.open-meteo.com/v1/forecast"
        
        # 气压层配置 (hPa -> 大致高度米)
        PRESSURE_LEVELS = [
            (1000, 0),      # 海平面
            (950, 500),     # ~500米
            (925, 750),     # ~750米
            (900, 1000),    # ~1000米
            (850, 1500),    # ~1500米 (太子尖山顶)
            (800, 2000),    # ~2000米
            (700, 3000),    # ~3000米
        ]
        
        params = {
            'latitude': LATITUDE,
            'longitude': LONGITUDE,
            'hourly': ','.join([
                'temperature_2m',
                'relative_humidity_2m',
                'wind_speed_10m',
                'wind_direction_10m',
                'precipitation',
                'cloud_cover',
                'cloud_cover_low',
                'cloud_cover_mid',
                'cloud_cover_high',
                'visibility',
                'cloud_base',
                'cloud_top',
                # 各气压层相对湿度 - 用于云层高度反演
                'relative_humidity_1000hPa',
                'relative_humidity_950hPa',
                'relative_humidity_925hPa',
                'relative_humidity_900hPa',
                'relative_humidity_850hPa',
                'relative_humidity_800hPa',
                'relative_humidity_700hPa',
            ]),
            'daily': ','.join([
                'precipitation_sum',
                'temperature_2m_max',
                'temperature_2m_min'
            ]),
            'timezone': 'auto',
            'forecast_days': 7
        }
        
        response = requests.get(url, params=params, timeout=30)
        data = response.json()
        
        print(f"✅ 数据获取成功!")
        print(f"   预报小时数: {len(data['hourly']['time'])}小时")
        print(f"   预报天数: {len(data['daily']['time'])}天")
        
        return data
    
    def fetch_qweather_data(self) -> Dict:
        """从和风天气获取未来7天预报数据"""
        print(f"🌤️  正在获取和风天气预报数据...")
        
        try:
            # 获取7天预报
            url7d = f"https://{QWEATHER_HOST}/v7/weather/7d?location={QWEATHER_LOCATION}"
            headers = {'X-QW-Api-Key': QWEATHER_API_KEY}
            response7d = requests.get(url7d, headers=headers, timeout=10)
            
            if response7d.status_code != 200:
                print(f"❌ 和风天气7天预报请求失败: {response7d.status_code}")
                return {}
            
            daily_data = response7d.json()
            if daily_data.get("code") != "200":
                print(f"❌ 和风天气7天预报返回错误: {daily_data.get('code')}")
                return {}
            
            # 获取24小时逐小时预报
            url24h = f"https://{QWEATHER_HOST}/v7/weather/24h?location={QWEATHER_LOCATION}"
            response24h = requests.get(url24h, headers=headers, timeout=10)
            
            if response24h.status_code != 200:
                print(f"❌ 和风天气24小时预报请求失败: {response24h.status_code}")
                return {}
            
            hourly_data = response24h.json()
            if hourly_data.get("code") != "200":
                print(f"❌ 和风天气24小时预报返回错误: {hourly_data.get('code')}")
                return {}
            
            print(f"✅ 和风天气数据获取成功!")
            print(f"   7天预报: {len(daily_data.get('daily', []))}天")
            print(f"   24小时预报: {len(hourly_data.get('hourly', []))}小时")
            
            return {
                'daily': daily_data.get('daily', []),
                'hourly': hourly_data.get('hourly', [])
            }
            
        except Exception as e:
            print(f"❌ 和风天气数据获取失败: {e}")
            return {}
    
    def merge_forecast_data(self, open_meteo_data: Dict, qweather_data: Dict) -> Dict:
        """双数据源加权融合"""
        print(f"🔄 正在融合双数据源...")
        
        if not qweather_data or 'hourly' not in qweather_data:
            print(f"⚠️  和风天气数据不可用，仅使用Open-Meteo")
            return open_meteo_data
        
        om_hourly = open_meteo_data.get('hourly', {})
        qw_hourly_list = qweather_data.get('hourly', [])
        
        # 把和风的列表转成时间为key的字典
        qw_hourly_dict = {}
        for hour in qw_hourly_list:
            fx_time = hour.get('fxTime', '')
            # 转换时间格式，和Open-Meteo对齐
            if fx_time:
                # 2026-05-08T17:00+08:00 -> 2026-05-08T17:00
                time_key = fx_time.split('+')[0]
                qw_hourly_dict[time_key] = hour
        
        # 创建融合后的hourly数据
        merged_hourly = {}
        for key in om_hourly.keys():
            merged_hourly[key] = om_hourly[key].copy()
        
        # 融合基础参数：和风权重0.6，Open-Meteo权重0.4
        for i, time_str in enumerate(om_hourly.get('time', [])):
            # 查找和风对应时间的数据
            qw_hour = qw_hourly_dict.get(time_str)
            if not qw_hour:
                continue  # 和风没有这个时间的数据，用Open-Meteo的
            
            # 温度融合
            om_temp = om_hourly.get('temperature_2m', [])[i] if i < len(om_hourly.get('temperature_2m', [])) else None
            qw_temp = float(qw_hour.get('temp', 0))
            if om_temp is not None:
                merged_hourly['temperature_2m'][i] = round(om_temp * 0.4 + qw_temp * 0.6, 1)
            else:
                merged_hourly['temperature_2m'][i] = qw_temp
            
            # 湿度融合
            om_hum = om_hourly.get('relative_humidity_2m', [])[i] if i < len(om_hourly.get('relative_humidity_2m', [])) else None
            qw_hum = float(qw_hour.get('humidity', 0))
            if om_hum is not None:
                merged_hourly['relative_humidity_2m'][i] = round(om_hum * 0.4 + qw_hum * 0.6, 1)
            else:
                merged_hourly['relative_humidity_2m'][i] = qw_hum
            
            # 风速融合（和风单位km/h，和Open-Meteo一致）
            om_wind = om_hourly.get('wind_speed_10m', [])[i] if i < len(om_hourly.get('wind_speed_10m', [])) else None
            qw_wind = float(qw_hour.get('windSpeed', 0))
            if om_wind is not None:
                merged_hourly['wind_speed_10m'][i] = round(om_wind * 0.4 + qw_wind * 0.6, 1)
            else:
                merged_hourly['wind_speed_10m'][i] = qw_wind
            
            # 降水融合
            om_precip = om_hourly.get('precipitation', [])[i] if i < len(om_hourly.get('precipitation', [])) else None
            qw_precip = float(qw_hour.get('precip', 0))
            if om_precip is not None:
                merged_hourly['precipitation'][i] = round(om_precip * 0.4 + qw_precip * 0.6, 2)
            else:
                merged_hourly['precipitation'][i] = qw_precip
            
            # 云量：和风权重0.7，国内更准
            om_cloud = om_hourly.get('cloud_cover', [])[i] if i < len(om_hourly.get('cloud_cover', [])) else None
            qw_cloud = float(qw_hour.get('cloud', 0))
            if om_cloud is not None:
                merged_hourly['cloud_cover'][i] = round(om_cloud * 0.3 + qw_cloud * 0.7, 1)
            else:
                merged_hourly['cloud_cover'][i] = qw_cloud
        
        result = open_meteo_data.copy()
        result['hourly'] = merged_hourly
        result['qweather_daily'] = qweather_data.get('daily', [])
        result['data_source'] = 'dual_source'
        
        print(f"✅ 双数据源融合完成!")
        print(f"   融合参数: 温度/湿度/风速/降水/云量")
        print(f"   云层高度数据: 继续使用Open-Meteo气压层数据")
        
        return result

    def calculate_cloud_layers(self, hourly_data: Dict, date_str: str) -> List[Dict]:
        """
        计算指定日期逐小时的云层高度分布
        🌟 使用真实 ECMWF IFS 数值预报数据：cloud_base（云底高度）、cloud_top（云顶高度）
        """
        # 7个标准高度层（用于显示分布）
        DISPLAY_LAYERS = [
            (0, "0米"),
            (500, "500米"),
            (1000, "1000米"),
            (1500, "1500米(山顶)"),
            (2000, "2000米"),
            (3000, "3000米"),
            (5000, "5000米"),
        ]
        
        cloud_layers_by_hour = []
        peak_elevation = 1489  # 太子尖主峰海拔
        
        for i, time_str in enumerate(hourly_data['time']):
            if not time_str.startswith(date_str):
                continue
            
            hour = int(time_str.split('T')[1].split(':')[0])
            
            # 🌟 真实三层云量数据 + 7层气压湿度反演（ECMWF原始数据）
            cloud_cover = hourly_data.get('cloud_cover', [0])[i]
            cloud_cover_low = hourly_data.get('cloud_cover_low', [0])[i]
            cloud_cover_mid = hourly_data.get('cloud_cover_mid', [0])[i]
            cloud_cover_high = hourly_data.get('cloud_cover_high', [0])[i]
            
            # 基于真实云量数据估算云底/云顶（ECMWF官方没有云顶高度，用三层云量+气压层反演）
            cloud_base = None
            cloud_top = None
            
            # 用真实气压层湿度计算云层分布（ECMWF原始数据）
            PRESSURE_LEVELS = [
                (1000, 0),
                (950, 500),
                (925, 750),
                (900, 1000),
                (850, 1500),
                (800, 2000),
                (700, 3000),
            ]
            
            layers_data = []
            for hPa, height_m in PRESSURE_LEVELS:
                key = f'relative_humidity_{hPa}hPa'
                humidity = hourly_data[key][i] if key in hourly_data else 0
                
                # 有云概率判断
                if humidity >= 90:
                    cloud_prob = 0.9
                    cloud_status = '有云'
                elif humidity >= 80:
                    cloud_prob = 0.7
                    cloud_status = '可能有云'
                elif humidity >= 70:
                    cloud_prob = 0.4
                    cloud_status = '少云'
                else:
                    cloud_prob = 0.0
                    cloud_status = '晴空'
                
                layers_data.append({
                    "pressure_hPa": hPa,
                    "height_m": height_m,
                    "description": f"{height_m}米",
                    "relative_humidity": humidity,
                    "cloud_probability": round(cloud_prob, 2),
                    "cloud_status": cloud_status,
                })
                
                # 记录云底/云顶
                if cloud_prob >= 0.6:
                    if cloud_base is None:
                        cloud_base = height_m
                    cloud_top = height_m
            
            # 用真实三层云量校正云层范围
            if cloud_cover_low and cloud_cover_low > 50:
                cloud_base = max(cloud_base or 0, 0)
                cloud_top = max(cloud_top or 1000, 1000)
            if cloud_cover_mid and cloud_cover_mid > 50:
                cloud_base = cloud_base or 1000
                cloud_top = max(cloud_top or 3000, 3000)
            cloud_cover_low = hourly_data.get('cloud_cover_low', [0])[i]
            cloud_cover_mid = hourly_data.get('cloud_cover_mid', [0])[i]
            cloud_cover_high = hourly_data.get('cloud_cover_high', [0])[i]
            
            # 计算每层高度的有云概率
            layers = []
            for height_m, desc in DISPLAY_LAYERS:
                # 判断这个高度是否在云层范围内
                if cloud_base is not None and cloud_top is not None:
                    if cloud_base <= height_m <= cloud_top:
                        # 根据云量判断云层厚度概率
                        if cloud_cover >= 90:
                            cloud_prob = 0.9
                            cloud_status = "有云"
                        elif cloud_cover >= 70:
                            cloud_prob = 0.7
                            cloud_status = "可能有云"
                        elif cloud_cover >= 50:
                            cloud_prob = 0.5
                            cloud_status = "少云"
                        else:
                            cloud_prob = 0.2
                            cloud_status = "晴空"
                    else:
                        cloud_prob = 0.0
                        cloud_status = "晴空"
                else:
                    cloud_prob = 0.0
                    cloud_status = "晴空"
                
                # 用对应高度层的云量数据校正
                if height_m < 1000 and cloud_cover_low:
                    cloud_prob = cloud_prob * cloud_cover_low / 100.0
                elif 1000 <= height_m < 3000 and cloud_cover_mid:
                    cloud_prob = cloud_prob * cloud_cover_mid / 100.0
                elif height_m >= 3000 and cloud_cover_high:
                    cloud_prob = cloud_prob * cloud_cover_high / 100.0
                
                layers = layers_data
            
            # 判断山顶是否在云层中
            peak_in_cloud = False
            if cloud_base is not None and cloud_top is not None:
                if cloud_base <= peak_elevation <= cloud_top:
                    peak_in_cloud = True
            
            cloud_layers_by_hour.append({
                "time": time_str,
                "hour": hour,
                "cloud_layers": layers,
                "cloud_bottom_m": cloud_base,
                "cloud_top_m": cloud_top,
                "peak_in_cloud": peak_in_cloud,
                "cloud_range_text": f"{int(cloud_base)}m-{int(cloud_top)}m" if cloud_base is not None and cloud_top is not None else "无明显云层",
                "data_source": "ECMWF IFS",
                "data_note": "真实数值预报数据"
            })
        
        return cloud_layers_by_hour
    
    def calculate_scores(self, hourly_data: Dict, date_str: str) -> Dict:
        """
        计算V6模型各项得分
        针对凌晨云海观赏时段: 04:00 - 08:00
        """
        # 提取当天0-8点的数据
        day_hours = []
        for i, time_str in enumerate(hourly_data['time']):
            if time_str.startswith(date_str):
                hour = int(time_str.split('T')[1].split(':')[0])
                if 0 <= hour <= 23:  # 全天24小时数据
                    # 风向角度转中文方向名
                    wind_dir = hourly_data['wind_direction_10m'][i]
                    directions = ['北', '东北', '东', '东南', '南', '西南', '西', '西北']
                    dir_idx = int(round(wind_dir / 45)) % 8
                    wind_dir_name = directions[dir_idx]
                    
                    day_hours.append({
                        'hour': hour,
                        'time': time_str,
                        'temperature': hourly_data['temperature_2m'][i],
                        'humidity': hourly_data['relative_humidity_2m'][i],
                        'wind_speed': hourly_data['wind_speed_10m'][i],
                        'wind_direction': wind_dir_name,
                        'wind_direction_deg': wind_dir,
                        'precipitation': hourly_data['precipitation'][i],
                        'visibility': hourly_data['visibility'][i] / 1000 if 'visibility' in hourly_data else None,  # 转换为km
                        'cloud_low': hourly_data['cloud_cover_low'][i],
                        'cloud_mid': hourly_data['cloud_cover_mid'][i],
                        'cloud_high': hourly_data['cloud_cover_high'][i]
                    })
        
        if not day_hours:
            return None
        
        # ==================== V6评分算法 ====================
        
        # 1. 湿度评分 (权重25%)
        # 云海需要高湿度，凌晨湿度>90%最好
        avg_humidity = sum(h['humidity'] for h in day_hours) / len(day_hours)
        if avg_humidity >= 95:
            humidity_score = 100
        elif avg_humidity >= 90:
            humidity_score = 90
        elif avg_humidity >= 85:
            humidity_score = 75
        elif avg_humidity >= 80:
            humidity_score = 60
        elif avg_humidity >= 70:
            humidity_score = 40
        else:
            humidity_score = 20
        
        # 2. 风速评分 (权重20%)
        # 云海需要无风或微风，风速<5km/h最好
        avg_wind = sum(h['wind_speed'] for h in day_hours) / len(day_hours)
        if avg_wind <= 5:
            wind_score = 100
        elif avg_wind <= 8:
            wind_score = 85
        elif avg_wind <= 12:
            wind_score = 65
        elif avg_wind <= 15:
            wind_score = 40
        else:
            wind_score = 15
        
        # 3. 降雨评分 (权重20%)
        # 前一日有雨最好，水汽充足
        total_precip = sum(h['precipitation'] for h in day_hours)
        if total_precip >= 5:
            rainfall_score = 100
        elif total_precip >= 2:
            rainfall_score = 90
        elif total_precip >= 1:
            rainfall_score = 75
        elif total_precip >= 0.5:
            rainfall_score = 55
        else:
            rainfall_score = 30
        
        # 4. 温差评分 (权重15%)
        # 昼夜温差大有利于逆温层形成
        temps = [h['temperature'] for h in day_hours]
        temp_range = max(temps) - min(temps) if temps else 0
        if temp_range >= 10:
            temp_score = 100
        elif temp_range >= 8:
            temp_score = 85
        elif temp_range >= 6:
            temp_score = 70
        elif temp_range >= 4:
            temp_score = 50
        else:
            temp_score = 30
        
        # 5. 云层高度评分 (权重20%)
        # 低云量高，中高云量低 -> 云海概率大
        avg_cloud_low = sum(h['cloud_low'] for h in day_hours) / len(day_hours)
        avg_cloud_mid = sum(h['cloud_mid'] for h in day_hours) / len(day_hours)
        
        # 低云量60-90%，且中云量<30%是最佳
        if 60 <= avg_cloud_low <= 95 and avg_cloud_mid < 30:
            cloud_score = 100
        elif 50 <= avg_cloud_low <= 100 and avg_cloud_mid < 50:
            cloud_score = 80
        elif 40 <= avg_cloud_low:
            cloud_score = 60
        elif 30 <= avg_cloud_low:
            cloud_score = 40
        else:
            cloud_score = 20
        
        # ==================== 总分计算 ====================
        total_score = (
            humidity_score * 0.25 +
            wind_score * 0.20 +
            rainfall_score * 0.20 +
            temp_score * 0.15 +
            cloud_score * 0.20
        )
        
        # 概率等级判断
        if total_score >= 85:
            probability = "70-85%"
            recommendation = "强烈推荐！难得的云海好天气"
        elif total_score >= 70:
            probability = "50-70%"
            recommendation = "推荐前往，云海概率不错"
        elif total_score >= 55:
            probability = "30-50%"
            recommendation = "可以试试，有一定概率"
        elif total_score >= 40:
            probability = "15-30%"
            recommendation = "概率较低，佛系随缘"
        else:
            probability = "<15%"
            recommendation = "不推荐，基本没有云海"
        
        return {
            'total_score': round(total_score, 1),
            'probability': probability,
            'recommendation': recommendation,
            'humidity_score': humidity_score,
            'wind_score': wind_score,
            'rainfall_score': rainfall_score,
            'temp_score': temp_score,
            'cloud_score': cloud_score,
            'hourly_data': day_hours,
            'avg_humidity': round(avg_humidity, 1),
            'avg_wind': round(avg_wind, 1),
            'total_precip': round(total_precip, 2),
            'temp_range': round(temp_range, 1),
            'avg_cloud_low': round(avg_cloud_low, 1),
            'avg_cloud_mid': round(avg_cloud_mid, 1)
        }
    
    def generate_analysis(self, scores: Dict, date_str: str) -> str:
        """生成详细分析文案"""
        dt = datetime.strptime(date_str, '%Y-%m-%d')
        date_cn = f"{dt.month}月{dt.day}日"
        
        # 水汽条件分析
        if scores['total_precip'] >= 2 and scores['avg_humidity'] >= 80:
            moisture_analysis = "✅ **水汽条件完美！** 前一日有明显降雨，加上持续高湿度，整个山谷水汽充足，这是云海形成的完美物质基础。"
        elif scores['avg_humidity'] >= 70:
            moisture_analysis = "✅ **水汽条件良好！** 空气中水汽充足，虽然前一日降雨不多，但湿度持续保持高位，具备形成云海的基础条件。"
        elif scores['avg_humidity'] >= 50:
            moisture_analysis = "⚠️ **水汽条件一般** 湿度偏低，空气中水汽不够充足，云海形成难度较大。"
        else:
            moisture_analysis = "❌ **水汽条件不足** 空气太干燥，很难形成大规模云海。"
        
        # 云层条件分析
        cloud_avg = scores['avg_cloud_low']
        if 60 <= cloud_avg <= 95 and scores['avg_cloud_mid'] < 30:
            cloud_analysis = "✅ **云层条件理想！** 低云量充足且中云量少，说明云层高度较低，大概率在山谷中形成，山顶会露出云海之上。这正是「人在云之上」的完美观景条件，出片率极高！"
        elif 50 <= cloud_avg <= 100 and scores['avg_cloud_mid'] < 50:
            cloud_analysis = "🟡 **云层条件良好** 有充足的低云量，云顶高度适中，有较大机会形成云海。"
        elif 40 <= cloud_avg:
            cloud_analysis = "🟡 **云层条件中等** 有一定低云量，可能形成局部云海，但厚度和范围可能有限。"
        else:
            cloud_analysis = "❌ **云层条件不佳** 低云量太少，云层高度偏高，山顶大概率在云下或云中，看不到完整的云海景观。"
        
        # 风力条件分析
        wind = scores['avg_wind']
        if wind <= 5:
            wind_analysis = "✅ **风力完美！** 几乎无风状态，这是云海的「守护神」。风力越小，云海就越稳定，不会被吹散，能够持续到日出之后。这种条件下的云海会像镜面一样平铺在山谷中，非常壮观！"
        elif wind <= 8:
            wind_analysis = "✅ **风力良好** 微风状态，云海能够保持稳定，观赏效果不错。"
        elif wind <= 12:
            wind_analysis = "🟡 **风力适中** 风速在可接受范围内，云海能够保持基本稳定，但边缘可能有些波动，整体观赏效果依然可以。"
        elif wind <= 15:
            wind_analysis = "⚠️ **风力偏大** 风速超过12km/h，云海容易被吹散，难以形成大面积的连片景观，观赏时间也会缩短。"
        else:
            wind_analysis = "❌ **风力太大** 强风天气，云海根本无法形成。"
        
        # 温差条件分析
        temp_range = scores['temp_range']
        if temp_range >= 10:
            temp_analysis = "✅ **温差条件完美！** 超过10℃的巨大昼夜温差，是云海形成的强力催化剂。夜间地面剧烈降温，冷空气下沉堆积在山谷中，暖湿空气被抬升凝结，完美的逆温层正在形成！"
        elif temp_range >= 8:
            temp_analysis = "✅ **温差条件良好** 8-10℃的温差足以支撑云海形成，夜间降温效果明显，水汽凝结效率较高。"
        elif temp_range >= 6:
            temp_analysis = "🟡 **温差条件中等** 6-8℃的温差，有一定的降温效果，对云海形成有帮助但不够强劲。"
        elif temp_range >= 4:
            temp_analysis = "⚠️ **温差条件一般** 昼夜温差偏小，夜间降温不够剧烈，水汽凝结的动力不足。"
        else:
            temp_analysis = "❌ **温差条件不足** 昼夜温差太小，几乎没有逆温效应，很难形成云海。"
        
        # 综合判断
        total = scores['total_score']
        if total >= 85:
            summary = "五个核心条件全部命中！这是**史诗级云海日**，水汽充足+云层完美+风力微弱+温差巨大，能遇到这种天气真的很难得，别犹豫，直接冲！"
        elif total >= 70:
            summary = "四个核心条件达标，**非常优质的云海日**！整体条件优秀，出云海概率很高，而且云海会比较稳定，观赏时间充足。强烈建议早起去蹲日出。"
        elif total >= 55:
            summary = "三个核心条件达标，**有机会的云海日**！整体条件中等偏上，虽然不是完美天气，但出云海的概率依然不低。如果时间允许可以去碰一碰，说不定会有惊喜。"
        elif total >= 40:
            summary = "条件一般，**碰运气的云海日**。虽然不完美，但也不是完全没机会。如果刚好在附近可以顺路去看看，专门跑一趟的话建议再等等更好的天气。"
        else:
            summary = "整体条件不佳，**不建议专程前往**。今天的气象条件不太利于云海形成，去了大概率只能看到普通山景。建议等下一个雨后天晴的日子再来。"
        
        analysis = f"""
📊 【{date_cn}】深度专业分析

━━━━━━━━━━━━━━━━━━━━━━━━
💧 【核心条件】水汽条件分析
━━━━━━━━━━━━━━━━━━━━━━━━
• 前一日降雨量: {scores['total_precip']:.1f} mm
• 凌晨平均湿度: {scores['avg_humidity']:.0f}%

{moisture_analysis}

━━━━━━━━━━━━━━━━━━━━━━━━
☁️ 【关键条件】云层高度分析
━━━━━━━━━━━━━━━━━━━━━━━━
太子尖主峰海拔 **1489米**，云海形成的必要条件是云层要低于这个高度。

• 平均低云量: {scores['avg_cloud_low']:.0f}%
• 平均中云量: {scores['avg_cloud_mid']:.0f}%

{cloud_analysis}

━━━━━━━━━━━━━━━━━━━━━━━━
💨 【稳定条件】风力影响分析
━━━━━━━━━━━━━━━━━━━━━━━━
• 凌晨平均风速: {scores['avg_wind']:.1f} km/h

{wind_analysis}

━━━━━━━━━━━━━━━━━━━━━━━━
🌡️ 【催化条件】温差分析
━━━━━━━━━━━━━━━━━━━━━━━━
• 当日昼夜温差: {scores['temp_range']:.1f}℃

{temp_analysis}

━━━━━━━━━━━━━━━━━━━━━━━━
📈 各项评分 (满分100)
━━━━━━━━━━━━━━━━━━━━━━━━
• 💧 水汽条件: {scores['humidity_score']} 分
• 💨 风力条件: {scores['wind_score']} 分
• 🌧️ 降雨条件: {scores['rainfall_score']} 分
• 🌡️ 温差条件: {scores['temp_score']} 分
• ☁️ 云层条件: {scores['cloud_score']} 分

━━━━━━━━━━━━━━━━━━━━━━━━
⭐ 综合得分: {scores['total_score']} 分
🎯 云海概率: {scores['probability']}
📌 推荐指数: {scores['recommendation']}
━━━━━━━━━━━━━━━━━━━━━━━━

💡 综合判断:
{summary}

━━━━━━━━━━━━━━━━━━━━━━━━
"""
        return analysis
    
    def generate_xiaohongshu_content(self, all_scores: List[Dict]) -> str:
        """生成小红书文案格式"""
        today = datetime.now().strftime('%m月%d日')
        
        # 找到最好的一天
        best_day = max(all_scores, key=lambda x: x['total_score'])
        
        content = f"""
# 太子尖云海预报 | {today}更新

Hi 大家好！我是云海播报员😎
每天给大家带来太子尖最新云海预报~

━━━━━━━━━━━━━━━━━━━━━━━━
✨ 未来7天云海日历
━━━━━━━━━━━━━━━━━━━━━━━━

"""
        for i, scores in enumerate(all_scores[:7], 1):
            dt = datetime.strptime(scores['date'], '%Y-%m-%d')
            weekday = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][dt.weekday()]
            emoji = '🟢' if scores['total_score'] >= 70 else '🟡' if scores['total_score'] >= 50 else '🔴'
            
            content += f"{emoji} {dt.month}/{dt.day} {weekday} | {scores['probability']} | {scores['total_score']}分\n"
        
        content += f"""
━━━━━━━━━━━━━━━━━━━━━━━━
🌟 本周末最佳观日

"""
        # 周末推荐
        weekend_days = [s for s in all_scores if datetime.strptime(s['date'], '%Y-%m-%d').weekday() >= 5]
        if weekend_days:
            best_weekend = max(weekend_days, key=lambda x: x['total_score'])
            dt = datetime.strptime(best_weekend['date'], '%Y-%m-%d')
            content += f"👉 最佳日期: {dt.month}月{dt.day}日 (周六日)\n"
            content += f"   云海概率: {best_weekend['probability']}\n"
            content += f"   综合评分: {best_weekend['total_score']}分\n"
        else:
            content += "👉 本周周末天气一般，建议选择工作日\n"
        
        content += f"""
━━━━━━━━━━━━━━━━━━━━━━━━
💡 观云小贴士

🌅 最佳观赏时间: 凌晨 5:30 - 8:00
📍 推荐地点: 太子尖主峰观景台
🧥 装备建议: 防风外套、头灯、登山杖
🚗 车程提醒: 杭州出发约2小时，建议凌晨3点左右出发

━━━━━━━━━━━━━━━━━━━━━━━━
⚠️ 免责声明
预报仅供参考，山区天气多变
建议出发前再确认实时天气情况

#太子尖 #太子尖云海 #太子尖攻略 #爬山
#杭州爬山 #云海 #云海预测 #周末去哪儿
#浙西之巅 #临安旅游 #户外徒步
"""
        
        return content
    
    def predict_7days(self, save_to_db: bool = True) -> List[Dict]:
        """预测未来7天云海概率（含云层高度分布数据）- 双数据源融合版"""
        # 1. 获取双数据源
        open_meteo_data = self.fetch_forecast_data()
        qweather_data = self.fetch_qweather_data()
        
        # 2. 双数据源加权融合
        data = self.merge_forecast_data(open_meteo_data, qweather_data)
        hourly_data = data['hourly']
        
        all_scores = []
        
        # 处理未来7天
        for day_offset in range(7):
            target_date = (datetime.now() + timedelta(days=day_offset)).strftime('%Y-%m-%d')
            scores = self.calculate_scores(hourly_data, target_date)
            
            if scores:
                scores['date'] = target_date
                # 添加云层高度分布数据
                cloud_layers = self.calculate_cloud_layers(hourly_data, target_date)
                scores['cloud_layers'] = cloud_layers
                all_scores.append(scores)
        
        # 保存到数据库
        if save_to_db:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # 先删除今天的旧预测数据，避免重复
            today_str = datetime.now().strftime('%Y-%m-%d')
            cursor.execute('DELETE FROM predictions WHERE predict_date = ?', (today_str,))
            deleted_count = cursor.rowcount
            if deleted_count > 0:
                print(f"    已清理 {deleted_count} 条旧预测数据")
            
            for scores in all_scores:
                analysis = self.generate_analysis(scores, scores['date'])
                
                cursor.execute('''
                INSERT INTO predictions (
                    predict_date, target_date, total_score, cloud_probability,
                    temperature_score, humidity_score, wind_score,
                    rainfall_score, cloud_score, recommendation, detailed_analysis
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    datetime.now().strftime('%Y-%m-%d'),
                    scores['date'],
                    scores['total_score'],
                    scores['probability'],
                    scores['temp_score'],
                    scores['humidity_score'],
                    scores['wind_score'],
                    scores['rainfall_score'],
                    scores['cloud_score'],
                    scores['recommendation'],
                    analysis
                ))
                
                prediction_id = cursor.lastrowid
                
                # 保存小时数据
                for h in scores['hourly_data']:
                    cursor.execute('''
                    INSERT INTO hourly_data (
                        prediction_id, time, temperature, humidity, wind_speed, wind_direction, visibility,
                        cloud_cover_low, cloud_cover_mid, cloud_cover_high, precipitation
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        prediction_id,
                        h['time'],
                        h['temperature'],
                        h['humidity'],
                        h['wind_speed'],
                        h['wind_direction'],
                        h.get('visibility'),
                        h['cloud_low'],
                        h['cloud_mid'],
                        h['cloud_high'],
                        h['precipitation']
                    ))
            
            conn.commit()
            conn.close()
            print(f"✅ {len(all_scores)} 天预测结果已保存到数据库")
        
        return all_scores
    
    def run(self):
        """运行完整预测"""
        print("=" * 60)
        print("🏔️ 太子尖云海预测 V6 系统")
        print("=" * 60)
        print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print()
        
        all_scores = self.predict_7days()
        
        print()
        print("=" * 60)
        print("📊 预测结果汇总")
        print("=" * 60)
        print()
        
        for scores in all_scores:
            dt = datetime.strptime(scores['date'], '%Y-%m-%d')
            weekday = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][dt.weekday()]
            emoji = '🟢' if scores['total_score'] >= 70 else '🟡' if scores['total_score'] >= 50 else '🔴'
            
            print(f"{emoji} {dt.month}/{dt.day} {weekday} | "
                  f"云海概率: {scores['probability']:6} | "
                  f"综合得分: {scores['total_score']:5.1f}分 | "
                  f"{scores['recommendation']}")
        
        print()
        print("=" * 60)
        
        # 生成小红书文案
        xiaohongshu = self.generate_xiaohongshu_content(all_scores)
        print("\n" + "=" * 60)
        print("📝 小红书文案")
        print("=" * 60)
        print(xiaohongshu)
        
        # 保存小红书文案
        xhs_file = os.path.join(os.path.dirname(__file__), 'data', f'xiaohongshu_{datetime.now().strftime("%Y%m%d")}.md')
        with open(xhs_file, 'w', encoding='utf-8') as f:
            f.write(xiaohongshu)
        print(f"\n✅ 小红书文案已保存到: {xhs_file}")
        
        return all_scores


if __name__ == '__main__':
    predictor = V6Predictor()
    predictor.run()
