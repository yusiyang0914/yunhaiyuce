#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
太子尖云海预测 V6 API服务
微信小程序后端接口

新增功能：
- 内存缓存：天气API数据缓存1小时，避免重复请求
- 接口限流：单IP每分钟最多30次请求
- 反爬机制：User-Agent检查，异常请求拦截
- 数据预取：后台定时更新数据，用户请求直接返回
"""
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime, timedelta
import sqlite3
import os
from typing import List, Optional
import time
from collections import defaultdict
import asyncio

# 导入V6预测引擎
from v6_predictor import V6Predictor
from predictor_v2 import run_full_pipeline

# ==================== 缓存与限流配置 ====================
# 内存缓存
CACHE = {}
CACHE_TTL = 3600  # 缓存有效期1小时

# IP限流
RATE_LIMIT = {}
MAX_REQUESTS_PER_MINUTE = 30  # 单IP每分钟最多30次请求

# 云层层数据缓存（按日期）
CLOUD_LAYERS_CACHE = {}

# ==================== 路径配置 ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, 'frontend')

# ==================== 应用初始化 ====================
app = FastAPI(
    title="太子尖云海预测 API",
    description="V6云海预测系统 - 微信小程序后端接口",
    version="6.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# 挂载静态文件
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# CORS配置，支持小程序跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 根路径返回前端HTML
@app.get("/", response_class=HTMLResponse)
async def root():
    """返回前端页面"""
    index_path = os.path.join(FRONTEND_DIR, 'index.html')
    if os.path.exists(index_path):
        with open(index_path, 'r', encoding='utf-8') as f:
            return f.read()
    return "<h1>太子尖云海预测 V6 API</h1><p>前端页面未找到</p>"

DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'cloudsea.db')

predictor = V6Predictor()

# ==================== 定时任务与后台数据更新 ====================
# 后台任务标记
BACKGROUND_TASK_RUNNING = False

async def update_forecast_data():
    """后台定时更新预测数据（每4小时执行一次）"""
    global BACKGROUND_TASK_RUNNING
    
    while BACKGROUND_TASK_RUNNING:
        try:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} 🕐 定时任务：开始更新预测数据")
            
            # 1. 拉取最新数据并保存到数据库（生产级架构：拉取->融合->计算）
            success = run_full_pipeline()
            
            # 2. 清理超过7天的过期数据
            conn = get_db_connection()
            cursor = conn.cursor()
            
            expire_date = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
            cursor.execute('DELETE FROM v6_predictions WHERE target_date < ?', (expire_date,))
            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()
            
            status = "✅ 成功" if success else "❌ 失败"
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {status} 定时任务：数据更新完成，清理 {deleted_count} 条过期数据")
            
        except Exception as e:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ❌ 定时任务：更新失败 - {str(e)}")
        
        # 每4小时执行一次
        await asyncio.sleep(4 * 60 * 60)


@app.on_event("startup")
async def startup_event():
    """服务启动事件"""
    global BACKGROUND_TASK_RUNNING
    
    print(f"\n{'=' * 60}")
    print("🚀 服务启动，开始初始化数据...")
    
    # 1. 启动时立即预加载一次数据（生产级架构）
    try:
        print("📊 预加载未来7天预测数据...")
        run_full_pipeline()
        print("✅ 数据预加载完成！")
    except Exception as e:
        print(f"⚠️  数据预加载失败: {str(e)}")
    
    # 2. 启动后台定时任务
    BACKGROUND_TASK_RUNNING = True
    asyncio.create_task(update_forecast_data())
    print("⏰ 后台定时任务已启动（每4小时更新一次数据）")
    print(f"{'=' * 60}\n")


@app.on_event("shutdown")
async def shutdown_event():
    """服务关闭事件"""
    global BACKGROUND_TASK_RUNNING
    BACKGROUND_TASK_RUNNING = False
    print("\n🛑 服务关闭，停止后台任务")


# ==================== 缓存与限流工具函数 ====================
def get_cache(key: str):
    """获取缓存"""
    if key in CACHE:
        data, expire_time = CACHE[key]
        if time.time() < expire_time:
            return data
        else:
            del CACHE[key]
    return None


def set_cache(key: str, data, ttl: int = CACHE_TTL):
    """设置缓存"""
    CACHE[key] = (data, time.time() + ttl)


def check_rate_limit(client_ip: str) -> bool:
    """检查限流，返回True表示允许通过"""
    now = time.time()
    minute_key = f"{client_ip}:{int(now // 60)}"
    
    if minute_key not in RATE_LIMIT:
        RATE_LIMIT[minute_key] = 0
    
    RATE_LIMIT[minute_key] += 1
    
    # 清理过期的统计
    expired_keys = [k for k in RATE_LIMIT.keys() if k != minute_key]
    for k in expired_keys:
        del RATE_LIMIT[k]
    
    return RATE_LIMIT[minute_key] <= MAX_REQUESTS_PER_MINUTE


def get_client_ip(request: Request) -> str:
    """获取客户端真实IP，处理CDN/代理的情况"""
    x_forwarded_for = request.headers.get('x-forwarded-for')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    
    x_real_ip = request.headers.get('x-real-ip')
    if x_real_ip:
        return x_real_ip
    
    return request.client.host if request.client else 'unknown'


def is_suspicious_request(request: Request) -> bool:
    """简单的反爬检测，返回True表示可疑"""
    # 本地IP跳过反爬检查
    client_ip = get_client_ip(request)
    if client_ip in ['127.0.0.1', 'localhost', '::1']:
        return False
    
    user_agent = request.headers.get('user-agent', '')
    
    # 空User-Agent直接拦截
    if not user_agent:
        return True
    
    # 常见爬虫User-Agent关键词
    crawler_keywords = ['bot', 'spider', 'crawler', 'curl', 'wget', 'python', 'postman', 'scrapy']
    for kw in crawler_keywords:
        if kw.lower() in user_agent.lower():
            return True
    
    return False


def get_cached_weather_data():
    """获取缓存的天气数据，没有则请求并缓存"""
    cache_key = 'weather_data'
    cached = get_cache(cache_key)
    if cached:
        return cached
    
    # 双数据源获取
    om_data = predictor.fetch_forecast_data()
    qw_data = predictor.fetch_qweather_data()
    merged_data = predictor.merge_forecast_data(om_data, qw_data)
    
    set_cache(cache_key, merged_data)
    return merged_data


def get_cached_cloud_layers(date: str, weather_data):
    """获取缓存的云层数据"""
    cache_key = f'cloud_layers_{date}'
    cached = get_cache(cache_key)
    if cached:
        return cached
    
    cloud_layers = predictor.calculate_cloud_layers(weather_data['hourly'], date)
    set_cache(cache_key, cloud_layers, ttl=1800)  # 云层缓存30分钟
    return cloud_layers


# ==================== 数据模型 ====================
class CloudLayer(BaseModel):
    """单层云层数据"""
    pressure_hPa: Optional[int] = None
    height_m: int
    description: str
    relative_humidity: Optional[float] = 0
    cloud_probability: float
    cloud_status: str


class HourlyCloudData(BaseModel):
    """逐小时云层数据"""
    time: str
    hour: int
    cloud_layers: list[CloudLayer]
    cloud_bottom_m: float | None
    cloud_top_m: float | None
    peak_in_cloud: bool
    cloud_range_text: str


class HourlyData(BaseModel):
    time: str
    hour: int
    temperature: float
    humidity: float
    wind_speed: float
    wind_direction: Optional[str] = None
    visibility: Optional[float] = None
    cloud_cover_low: float
    cloud_cover_mid: float
    cloud_cover_high: Optional[float] = None
    precipitation: float
    # 兼容前端驼峰命名字段
    cloudTotal: Optional[float] = None
    cloudLow: Optional[float] = None
    cloudMid: Optional[float] = None
    cloudHigh: Optional[float] = None
    windDir: Optional[str] = None
    rain: Optional[float] = None
    weather: Optional[str] = None
    pressure: Optional[int] = None


class ForecastItem(BaseModel):
    date: str
    weekday: str
    total_score: float
    cloud_probability: str
    recommendation: str
    temperature_score: float
    humidity_score: float
    wind_score: float
    rainfall_score: float
    cloud_score: float
    avg_humidity: float
    avg_wind: float
    total_precip: float
    temp_range: float
    avg_cloud_low: float


class ForecastDetail(ForecastItem):
    hourly_data: List[HourlyData]
    cloud_layers: List[HourlyCloudData]
    detailed_analysis: str


# ==================== 工具函数 ====================
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ==================== API接口 ====================

@app.get("/", tags=["系统"], response_class=HTMLResponse)
async def root():
    """根路径，返回前端页面"""
    index_path = os.path.join(FRONTEND_DIR, 'index.html')
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {
        "service": "太子尖云海预测 V6 API",
        "version": "6.0.0",
        "status": "running",
        "time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "endpoints": {
            "/api/forecast/7days": "获取未来7天云海预报",
            "/api/forecast/{date}": "获取指定日期详细预报",
            "/api/forecast/hourly/{date}": "获取小时级数据",
            "/api/xiaohongshu": "获取小红书格式文案",
            "/api/predict/refresh": "刷新最新预测数据",
            "/api/status": "系统状态"
        }
    }


@app.get("/api/status", tags=["系统"])
async def api_status(request: Request):
    """API系统状态"""
    # 限流检查
    client_ip = get_client_ip(request)
    if not check_rate_limit(client_ip):
        return JSONResponse(
            status_code=429,
            content={"error": "请求过于频繁，请稍后再试", "code": "RATE_LIMITED"}
        )
    
    return {
        "service": "太子尖云海预测 V6 API",
        "version": "6.1.0",
        "status": "running",
        "time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "cache_info": {
            "weather_cache": "weather_data" in CACHE,
            "cloud_layers_cache_count": len([k for k in CACHE.keys() if 'cloud_layers' in k]),
            "forecast_cache_count": len([k for k in CACHE.keys() if 'forecast' in k]),
            "total_cache_items": len(CACHE)
        },
        "rate_limit": {
            "max_per_minute": MAX_REQUESTS_PER_MINUTE,
            "current_minute_count": RATE_LIMIT.get(f"{client_ip}:{int(time.time() // 60)}", 0)
        }
    }


@app.get("/api/forecast/7days", tags=["预报接口"], response_model=List[ForecastItem])
async def get_7days_forecast(request: Request):
    """获取未来7天云海预报"""
    # 限流检查
    client_ip = get_client_ip(request)
    if not check_rate_limit(client_ip):
        return JSONResponse(
            status_code=429,
            content={"error": "请求过于频繁，请稍后再试", "code": "RATE_LIMITED"}
        )
    
    # 缓存检查
    cache_key = 'forecast_7days'
    cached_result = get_cache(cache_key)
    if cached_result:
        return cached_result
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    today = datetime.now().strftime('%Y-%m-%d')
    
    # 获取每个 target_date 的最新预测
    # 生产级架构：纯读v6_predictions结果表，不做任何计算
    cursor.execute('''
    SELECT target_date, total_score, cloud_probability, recommendation,
           humidity_score, cloud_score, visibility_score, wind_score, temp_range_score,
           avg_humidity, avg_wind, total_precip, temp_range, avg_cloud_low
    FROM v6_predictions
    WHERE target_date >= ?
    ORDER BY target_date ASC
    LIMIT 7
    ''', (today,))
    
    rows = cursor.fetchall()
    
    if not rows:
        conn.close()
        return JSONResponse(
            status_code=503,
            content={"error": "预测数据尚未生成，请稍后再试", "code": "DATA_NOT_READY"}
        )
    
    result = []
    for row in rows:
        dt = datetime.strptime(row['target_date'], '%Y-%m-%d')
        weekday = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][dt.weekday()]
        
        result.append({
            'date': row['target_date'],
            'weekday': weekday,
            'total_score': row['total_score'],
            'cloud_probability': row['cloud_probability'],
            'recommendation': row['recommendation'],
            'temperature_score': row['temp_range_score'],
            'humidity_score': row['humidity_score'],
            'wind_score': row['wind_score'],
            'rainfall_score': row['total_precip'],
            'cloud_score': row['cloud_score'],
            'avg_humidity': row['avg_humidity'] or 0,
            'avg_wind': row['avg_wind'] or 0,
            'total_precip': row['total_precip'] or 0,
            'temp_range': row['temp_range'] or 0,
            'avg_cloud_low': row['avg_cloud_low'] or 0
        })
    
    # 缓存5分钟
    set_cache(cache_key, result, ttl=300)
    
    return result


@app.get("/api/forecast/{date}", tags=["预报接口"], response_model=ForecastDetail)
async def get_forecast_detail(request: Request, date: str):
    """获取指定日期的详细预报（含云层高度分布数据）
    date格式: YYYY-MM-DD
    """
    # 1. 限流检查
    client_ip = get_client_ip(request)
    if not check_rate_limit(client_ip):
        return JSONResponse(
            status_code=429,
            content={"error": "请求过于频繁，请稍后再试", "code": "RATE_LIMITED"}
        )
    
    # 2. 简单反爬检查
    if is_suspicious_request(request):
        return JSONResponse(
            status_code=403,
            content={"error": "请求异常，请使用正常浏览器访问", "code": "SUSPICIOUS_REQUEST"}
        )
    
    # 3. 先检查缓存
    cache_key = f'forecast_detail_{date}'
    cached_result = get_cache(cache_key)
    if cached_result:
        return cached_result
    
    # 4. 查询数据库
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 生产级架构：从v6_predictions读取预计算结果
    cursor.execute('''
    SELECT target_date, total_score, cloud_probability, recommendation,
           humidity_score, cloud_score, visibility_score, wind_score, temp_range_score,
           avg_humidity, avg_wind, total_precip, temp_range, avg_cloud_low
    FROM v6_predictions 
    WHERE target_date = ?
    ORDER BY predict_time DESC
    LIMIT 1
    ''', (date,))
    
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail=f"没有找到 {date} 的预报数据")
    
    # 获取融合后的逐小时数据（从raw_hourly读取，去重）
    cursor.execute('''
    SELECT forecast_time, hour, temperature, humidity, wind_speed,
           wind_direction, precipitation, cloud_cover_low,
           cloud_cover_mid, cloud_cover_high, visibility, pressure
    FROM raw_hourly 
    WHERE source = 'merged' AND date(forecast_time) = ?
    GROUP BY forecast_time
    ORDER BY forecast_time ASC
    ''', (date,))
    
    hourly_rows = cursor.fetchall()
    conn.close()
    
    dt = datetime.strptime(date, '%Y-%m-%d')
    weekday = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][dt.weekday()]
    
    # 使用缓存的天气数据和云层层数据（核心优化！！！）
    weather_data = get_cached_weather_data()
    cloud_layers = get_cached_cloud_layers(date, weather_data)
    
    hourly_data = []
    for h in hourly_rows:
        hour = h['hour']
        # 计算总云量（低+中+高云量，但不超过100%
        cloud_low = h['cloud_cover_low'] or 0
        cloud_mid = h['cloud_cover_mid'] or 0
        cloud_high = h['cloud_cover_high'] or 0
        cloud_total = min(cloud_low + cloud_mid + cloud_high, 100)
        
        # 根据湿度和云量判断天气
        if h['precipitation'] and h['precipitation'] > 0:
            weather = '小雨'
        elif cloud_total > 80:
            weather = '阴'
        elif cloud_total > 40:
            weather = '多云'
        else:
            weather = '晴'
        
        # 风向转字符串
        wind_dir = str(int(h['wind_direction'])) if h['wind_direction'] is not None else '--'
        # 气压转整数
        pressure = int(round(h['pressure'])) if h['pressure'] is not None else 1013
        
        hourly_data.append({
            'time': h['forecast_time'],
            'hour': hour,
            'temperature': h['temperature'],
            'humidity': h['humidity'],
            'wind_speed': h['wind_speed'],
            'wind_direction': wind_dir,
            'visibility': h['visibility'],
            'cloud_cover_low': cloud_low,
            'cloud_cover_mid': cloud_mid,
            'cloud_cover_high': cloud_high,
            'precipitation': h['precipitation'],
            # 兼容前端驼峰命名字段
            'cloudTotal': round(cloud_total, 1),
            'cloudLow': cloud_low,
            'cloudMid': cloud_mid,
            'cloudHigh': cloud_high,
            'windDir': wind_dir,
            'rain': h['precipitation'],
            'weather': weather,
            'pressure': pressure,
        })
    
    # 计算统计数据
    hourly_temps = [h['temperature'] for h in hourly_rows if h['temperature'] is not None]
    hourly_humidity = [h['humidity'] for h in hourly_rows if h['humidity'] is not None]
    hourly_wind = [h['wind_speed'] for h in hourly_rows if h['wind_speed'] is not None]
    hourly_precip = [h['precipitation'] for h in hourly_rows if h['precipitation'] is not None]
    hourly_cloud_low = [h['cloud_cover_low'] for h in hourly_rows if h['cloud_cover_low'] is not None]
    
    avg_humidity = sum(hourly_humidity) / len(hourly_humidity) if hourly_humidity else 0
    avg_wind = sum(hourly_wind) / len(hourly_wind) if hourly_wind else 0
    total_precip = sum(hourly_precip) if hourly_precip else 0
    temp_range = (max(hourly_temps) - min(hourly_temps)) if hourly_temps else 0
    avg_cloud_low = sum(hourly_cloud_low) / len(hourly_cloud_low) if hourly_cloud_low else 0
    
    # 生成详细分析文本
    detailed_analysis = f"""
【{date} 云海预测分析】
总分：{row['total_score']}分 - {row['recommendation']}
水汽条件：{row['humidity_score']}/45分
云层高度：{row['cloud_score']}/25分
能见度：{row['visibility_score']}/8分
风力条件：{row['wind_score']}/12分
温差条件：{row['temp_range_score']}/10分
平均湿度：{round(avg_humidity, 1)}%
平均风速：{round(avg_wind, 1)}m/s
总降水量：{round(total_precip, 2)}mm
"""
    
    result = {
        'date': date,
        'weekday': weekday,
        'total_score': row['total_score'],
        'cloud_probability': row['cloud_probability'],
        'recommendation': row['recommendation'],
        'temperature_score': row['temp_range_score'],
        'humidity_score': row['humidity_score'],
        'wind_score': row['wind_score'],
        'rainfall_score': row['total_precip'],
        'cloud_score': row['cloud_score'],
        'avg_humidity': round(avg_humidity, 1),
        'avg_wind': round(avg_wind, 1),
        'total_precip': round(total_precip, 2),
        'temp_range': round(temp_range, 1),
        'avg_cloud_low': round(avg_cloud_low, 1),
        'hourly_data': hourly_data,
        'cloud_layers': cloud_layers,
        'detailed_analysis': detailed_analysis
    }
    
    # 缓存结果，15分钟
    set_cache(cache_key, result, ttl=900)
    
    return result


@app.get("/api/forecast/hourly/{date}", tags=["预报接口"])
async def get_hourly_forecast(date: str):
    """获取指定日期的小时级预报数据"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 从raw_hourly读取融合后的逐小时数据（去重）
    cursor.execute('''
    SELECT forecast_time, hour, temperature, humidity, wind_speed,
           wind_direction, precipitation, cloud_cover_low,
           cloud_cover_mid, cloud_cover_high, visibility, pressure
    FROM raw_hourly 
    WHERE source = 'merged' AND date(forecast_time) = ?
    GROUP BY forecast_time
    ORDER BY forecast_time ASC
    ''', (date,))
    
    hourly_rows = cursor.fetchall()
    conn.close()
    
    result = []
    for h in hourly_rows:
        hour = h['hour']
        cloud_low = h['cloud_cover_low'] or 0
        cloud_mid = h['cloud_cover_mid'] or 0
        cloud_high = h['cloud_cover_high'] or 0
        cloud_total = min(cloud_low + cloud_mid + cloud_high, 100)
        
        if h['precipitation'] and h['precipitation'] > 0:
            weather = '小雨'
        elif cloud_total > 80:
            weather = '阴'
        elif cloud_total > 40:
            weather = '多云'
        else:
            weather = '晴'
        
        result.append({
            'time': h['forecast_time'],
            'hour': hour,
            'temperature': h['temperature'],
            'humidity': h['humidity'],
            'wind_speed': h['wind_speed'],
            'wind_direction': h['wind_direction'],
            'visibility': h['visibility'],
            'cloud_cover_low': cloud_low,
            'cloud_cover_mid': cloud_mid,
            'cloud_cover_high': cloud_high,
            'precipitation': h['precipitation'],
            'cloudTotal': round(cloud_total, 1),
            'cloudLow': cloud_low,
            'cloudMid': cloud_mid,
            'cloudHigh': cloud_high,
            'windDir': h['wind_direction'],
            'rain': h['precipitation'],
            'weather': weather,
            'pressure': h['pressure'] or 1013,
        })
    
    return result


@app.get("/api/xiaohongshu", tags=["内容生成"])
async def get_xiaohongshu_content(request: Request):
    """生成小红书格式文案"""
    # 限流检查
    client_ip = get_client_ip(request)
    if not check_rate_limit(client_ip):
        return JSONResponse(
            status_code=429,
            content={"error": "请求过于频繁，请稍后再试", "code": "RATE_LIMITED"}
        )
    
    # 缓存检查
    cache_key = 'xiaohongshu_content'
    cached_result = get_cache(cache_key)
    if cached_result:
        return cached_result
    
    all_scores = predictor.predict_7days(save_to_db=False)
    content = predictor.generate_xiaohongshu_content(all_scores)
    
    result = {
        "title": f"太子尖云海预报 | {datetime.now().strftime('%m月%d日')}更新",
        "content": content,
        "tags": [
            "#太子尖", "#太子尖云海", "#太子尖攻略", "#爬山",
            "#杭州爬山", "#云海", "#云海预测", "#周末去哪儿",
            "#浙西之巅", "#临安旅游", "#户外徒步"
        ]
    }
    
    # 缓存1小时
    set_cache(cache_key, result, ttl=3600)
    
    return result


@app.post("/api/predict/refresh", tags=["系统管理"])
async def refresh_predictions():
    """强制刷新预测数据"""
    try:
        all_scores = predictor.predict_7days(save_to_db=True)
        return {
            "status": "success",
            "message": "预测数据已更新",
            "forecast_days": len(all_scores),
            "updated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/health", tags=["系统管理"])
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "service": "太子尖云海预测 V6 API",
        "time": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }


# ==================== 启动服务 ====================
if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="info")
