#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
太子尖云海预测 - 精简API（测试环境专用）
只读数据库，不做实时拉取
"""
from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timedelta
import sqlite3
import os
from typing import List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, 'frontend')
DB_PATH = os.path.join(BASE_DIR, 'data', 'cloudsea.db')

app = FastAPI(title="太子尖云海预测 API (测试版)", version="6.0.0-staging")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ==================== 页面 ====================
@app.get("/", response_class=HTMLResponse)
async def root():
    p = os.path.join(FRONTEND_DIR, 'index.html')
    if os.path.exists(p):
        with open(p, 'r', encoding='utf-8') as f:
            return f.read()
    return "<h1>太子尖云海预测 API (测试版)</h1><p>index.html not found</p>"

# ==================== 系统 ====================
@app.get("/api/status")
async def status():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM v6_predictions")
    pred_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM raw_hourly")
    hourly_count = cur.fetchone()[0]
    conn.close()
    return {
        "service": "太子尖云海预测 API (测试版)",
        "version": "6.0.0-staging",
        "status": "running",
        "time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "db_records": {"v6_predictions": pred_count, "raw_hourly": hourly_count}
    }

@app.get("/api/health")
async def health():
    return {"status": "healthy", "time": datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

# ==================== 7天预报 ====================
@app.get("/api/forecast/7days")
async def forecast_7days():
    conn = get_conn()
    cur = conn.cursor()
    today = datetime.now().strftime('%Y-%m-%d')
    cur.execute('''
        SELECT target_date, total_score, cloud_probability, recommendation,
               humidity_score, cloud_score, visibility_score, wind_score,
               temp_range_score, avg_humidity, avg_wind, total_precip,
               temp_range, avg_cloud_low
        FROM v6_predictions
        WHERE target_date >= ?
        ORDER BY target_date ASC
        LIMIT 7
    ''', (today,))
    rows = cur.fetchall()
    conn.close()

    if not rows:
        return JSONResponse(status_code=503, content={"error": "暂无预测数据"})

    result = []
    for row in rows:
        dt = datetime.strptime(row['target_date'], '%Y-%m-%d')
        weekday = ['周一','周二','周三','周四','周五','周六','周日'][dt.weekday()]
        result.append({
            'date': row['target_date'],
            'weekday': weekday,
            'total_score': row['total_score'],
            'cloud_probability': row['cloud_probability'],
            'recommendation': row['recommendation'],
            'temperature_score': row['temp_range_score'],
            'humidity_score': row['humidity_score'],
            'wind_score': row['wind_score'],
            'rainfall_score': 10 - min(row['total_precip'] / 3, 10),
            'cloud_score': row['cloud_score'],
            'avg_humidity': row['avg_humidity'],
            'avg_wind': row['avg_wind'],
            'total_precip': row['total_precip'],
            'temp_range': row['temp_range'],
            'avg_cloud_low': row['avg_cloud_low'],
            'visibility_score': row['visibility_score'] or 8,
        })
    return result

# ==================== 详细预报 ====================
@app.get("/api/forecast/{date}")
async def forecast_detail(date: str):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute('''
        SELECT target_date, total_score, cloud_probability, recommendation,
               humidity_score, cloud_score, visibility_score, wind_score,
               temp_range_score, avg_humidity, avg_wind, total_precip,
               temp_range, avg_cloud_low
        FROM v6_predictions
        WHERE target_date = ?
        LIMIT 1
    ''', (date,))
    row = cur.fetchone()

    if not row:
        conn.close()
        return JSONResponse(status_code=404, content={"error": f"暂无 {date} 的预测数据"})

    # 读取小时级数据
    cur.execute('''
        SELECT forecast_time, hour, temperature, humidity, wind_speed,
               wind_direction, precipitation, cloud_cover_low,
               cloud_cover_mid, cloud_cover_high, visibility, pressure
        FROM raw_hourly
        WHERE source = 'merged' AND date(forecast_time) = ?
        GROUP BY forecast_time
        ORDER BY forecast_time ASC
    ''', (date,))
    hourly_rows = cur.fetchall()
    conn.close()

    weekday = ['周一','周二','周三','周四','周五','周六','周日'][datetime.strptime(date,'%Y-%m-%d').weekday()]

    hourly_data = []
    for h in hourly_rows:
        cloud_low = h['cloud_cover_low'] or 0
        cloud_mid = h['cloud_cover_mid'] or 0
        cloud_total = min(cloud_low + cloud_mid, 100)
        precip = h['precipitation'] or 0
        weather = '晴' if cloud_total < 20 else '多云' if cloud_total < 60 else '阴'
        if precip > 0.1: weather = '小雨'
        if precip > 5: weather = '中雨'
        if precip > 15: weather = '大雨'

        hourly_data.append({
            'time': h['forecast_time'],
            'hour': h['hour'],
            'temperature': h['temperature'],
            'humidity': h['humidity'],
            'wind_speed': h['wind_speed'],
            'wind_direction': h['wind_direction'],
            'visibility': h['visibility'],
            'cloud_cover_low': cloud_low,
            'cloud_cover_mid': cloud_mid,
            'cloud_cover_high': h['cloud_cover_high'] or 0,
            'precipitation': precip,
            'cloudTotal': round(cloud_total, 1),
            'cloudLow': cloud_low,
            'cloudMid': cloud_mid,
            'cloudHigh': h['cloud_cover_high'] or 0,
            'windDir': h['wind_direction'],
            'rain': precip,
            'weather': weather,
            'pressure': h['pressure'] or 1013,
        })

    return {
        'date': row['target_date'],
        'weekday': weekday,
        'total_score': row['total_score'],
        'cloud_probability': row['cloud_probability'],
        'recommendation': row['recommendation'],
        'temperature_score': row['temp_range_score'],
        'humidity_score': row['humidity_score'],
        'wind_score': row['wind_score'],
        'rainfall_score': 10 - min(row['total_precip'] / 3, 10),
        'cloud_score': row['cloud_score'],
        'visibility_score': row['visibility_score'] or 8,
        'avg_humidity': row['avg_humidity'],
        'avg_wind': row['avg_wind'],
        'total_precip': row['total_precip'],
        'temp_range': row['temp_range'],
        'avg_cloud_low': row['avg_cloud_low'],
        'hourly_data': hourly_data,
        'cloud_layers': _build_cloud_layers(hourly_data),
        'detailed_analysis': _generate_analysis(row),
    }

def _build_cloud_layers(hourly_data):
    """根据小时数据构建云层分布"""
    layers = []
    PEAK = 1489
    for h in hourly_data:
        cloud_low = h.get('cloudLow', 0)
        cloud_top_m = cloud_low + 500  # 估算云顶
        peak_in_cloud = cloud_top_m > PEAK and cloud_low < PEAK
        layers.append({
            'time': h['time'],
            'hour': h['hour'],
            'cloud_bottom_m': cloud_low,
            'cloud_top_m': cloud_top_m,
            'peak_in_cloud': peak_in_cloud,
            'cloud_range_text': f"云层 {cloud_low:.0f}-{cloud_top_m:.0f}m {'✅在云下' if peak_in_cloud else '❌在云中' if cloud_top_m >= PEAK else '⛰️在云上'}",
        })
    return layers

def _generate_analysis(row):
    score = row['total_score']
    if score >= 80: return "云海概率极高，各项条件都非常理想，建议凌晨出发！"
    elif score >= 60: return "云海概率较高，条件不错，值得期待。"
    elif score >= 40: return "云海概率中等，建议关注当天最新预报。"
    else: return "云海概率较低，建议改日再去或关注天气变化。"

# ==================== 小时级数据 ====================
@app.get("/api/forecast/hourly/{date}")
async def hourly(date: str):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('''
        SELECT forecast_time, hour, temperature, humidity, wind_speed,
               wind_direction, precipitation, cloud_cover_low,
               cloud_cover_mid, cloud_cover_high, visibility, pressure
        FROM raw_hourly
        WHERE source = 'merged' AND date(forecast_time) = ?
        GROUP BY forecast_time
        ORDER BY forecast_time ASC
    ''', (date,))
    rows = cur.fetchall()
    conn.close()

    result = []
    for h in rows:
        cloud_low = h['cloud_cover_low'] or 0
        cloud_mid = h['cloud_cover_mid'] or 0
        cloud_total = min(cloud_low + cloud_mid, 100)
        precip = h['precipitation'] or 0
        weather = '晴' if cloud_total < 20 else '多云' if cloud_total < 60 else '阴'
        if precip > 0.1: weather = '小雨'
        if precip > 5: weather = '中雨'
        result.append({
            'time': h['forecast_time'],
            'hour': h['hour'],
            'temperature': h['temperature'],
            'humidity': h['humidity'],
            'wind_speed': h['wind_speed'],
            'wind_direction': h['wind_direction'],
            'visibility': h['visibility'],
            'cloud_cover_low': cloud_low,
            'cloud_cover_mid': cloud_mid,
            'cloud_cover_high': h['cloud_cover_high'] or 0,
            'precipitation': precip,
            'cloudTotal': round(cloud_total, 1),
            'cloudLow': cloud_low,
            'cloudMid': cloud_mid,
            'cloudHigh': h['cloud_cover_high'] or 0,
            'windDir': h['wind_direction'],
            'rain': precip,
            'weather': weather,
            'pressure': h['pressure'] or 1013,
        })
    return result

# ==================== 小红书文案 ====================
@app.get("/api/xiaohongshu")
async def xiaohongshu():
    conn = get_conn()
    cur = conn.cursor()
    today = datetime.now().strftime('%Y-%m-%d')
    cur.execute('''
        SELECT date, total_score, cloud_probability, recommendation, avg_humidity
        FROM v6_predictions WHERE date >= ? ORDER BY date ASC LIMIT 3
    ''', (today,))
    rows = cur.fetchall()
    conn.close()

    if not rows:
        return {"title": "暂无数据", "content": "数据加载中，请稍后...", "tags": []}

    best = rows[0]
    date_str = best['date']
    month = int(date_str[5:7])
    day = int(date_str[8:10])

    content = f"""🌄 太子尖云海预报 | {month}月{day}日更新

⛰️ 太子尖云海预测：{best['cloud_probability']}！

{best['recommendation']}

📊 今日数据速览：
• 综合评分：{best['total_score']}/100
• 湿度：{best['avg_humidity']:.0f}%
• 推荐指数：{'⭐⭐⭐⭐⭐' if best['total_score'] >= 80 else '⭐⭐⭐⭐' if best['total_score'] >= 60 else '⭐⭐⭐'}

🕐 最佳观赏时间：凌晨5:00-8:00

⚠️ 出发前记得看最新预报！"""

    return {
        "title": f"太子尖云海预报 | {month}月{day}日更新",
        "content": content,
        "tags": ["#太子尖","#太子尖云海","#杭州爬山","#云海","#云海预测","#周末去哪儿","#浙西之巅","#户外徒步"]
    }

if __name__ == '__main__':
    import uvicorn
    print("🚀 启动测试版API (端口 8002)")
    uvicorn.run(app, host="0.0.0.0", port=8002, log_level="info")
