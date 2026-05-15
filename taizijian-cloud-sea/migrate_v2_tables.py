#!/usr/bin/env python3
"""
数据库迁移脚本：创建生产级架构所需的3张新表
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'cloudsea.db')

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 1. 原始API拉取数据表 - 100%原样保存API返回的JSON
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS raw_forecast (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,           -- 'openmeteo' 或 'qweather'
        fetch_time TEXT NOT NULL,       -- 拉取时间 ISO格式
        raw_json TEXT NOT NULL,         -- API返回的完整JSON
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # 2. 逐小时原始数据表 - 拆分解析后的逐小时数据，所有字段都存
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS raw_hourly (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        forecast_time TEXT NOT NULL,    -- 预报时间点 ISO格式
        hour INTEGER NOT NULL,          -- 小时 0-23
        temperature REAL,               -- 温度 °C
        humidity REAL,                  -- 湿度 %
        wind_speed REAL,                -- 风速 m/s
        wind_direction REAL,            -- 风向 °
        precipitation REAL,             -- 降水量 mm
        cloud_cover_low REAL,           -- 低云量 %
        cloud_cover_mid REAL,           -- 中云量 %
        cloud_cover_high REAL,          -- 高云量 %
        visibility REAL,                -- 能见度 km
        pressure REAL,                  -- 气压 hPa
        source TEXT NOT NULL,           -- 'openmeteo' / 'qweather' / 'merged'
        raw_forecast_id INTEGER,        -- 关联raw_forecast
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # 3. V6模型计算结果表 - 前端需要的所有字段都预计算好
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS v6_predictions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_date TEXT NOT NULL UNIQUE,   -- 预报日期 YYYY-MM-DD
        total_score REAL NOT NULL,          -- V6总分 0-100
        
        -- 5维度打分明细
        humidity_score REAL NOT NULL,       -- 水汽条件得分 0-45
        cloud_score REAL NOT NULL,          -- 云层高度得分 0-25
        visibility_score REAL NOT NULL,     -- 能见度得分 0-8
        wind_score REAL NOT NULL,           -- 风力条件得分 0-12
        temp_range_score REAL NOT NULL,     -- 温差条件得分 0-10
        
        -- 关键指标
        cloud_probability TEXT NOT NULL,    -- 云海概率文字描述
        recommendation TEXT NOT NULL,       -- 推荐等级
        
        -- 统计数据
        avg_humidity REAL,                  -- 日均湿度
        avg_wind REAL,                      -- 日均风速
        total_precip REAL,                  -- 总降水量
        temp_range REAL,                    -- 昼夜温差
        avg_cloud_low REAL,                 -- 平均低云量
        
        -- 云层高度分布JSON
        cloud_layers_json TEXT,
        
        -- 模型版本和计算时间
        model_version TEXT DEFAULT 'v6.0',
        predict_time TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ 数据库迁移完成！3张新表已创建：")
    print("   - raw_forecast (原始API数据)")
    print("   - raw_hourly (逐小时原始数据)")
    print("   - v6_predictions (V6计算结果)")

if __name__ == '__main__':
    migrate()
