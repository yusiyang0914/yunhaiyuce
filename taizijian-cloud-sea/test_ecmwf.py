#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试ECMWF CDS API数据拉取
太子尖坐标：北纬30.2833°，东经118.8667°
"""
import cdsapi
import sys
import os
from datetime import datetime, timedelta

# 太子尖坐标
# 北纬30.2833°，东经118.8667°
# ECMWF格式：北/西/南/东
LAT_NORTH = 30.5
LAT_SOUTH = 30.0
LON_WEST = 118.5
LON_EAST = 119.0

print("=" * 60)
print("ECMWF CDS API 测试 - 太子尖云海预测")
print("=" * 60)
print(f"区域：北纬{LAT_SOUTH}-{LAT_NORTH}°, 东经{LON_WEST}-{LON_EAST}°")
print()

try:
    c = cdsapi.Client()
    print("✅ CDS API 客户端初始化成功")
except Exception as e:
    print(f"❌ CDS API 客户端初始化失败: {e}")
    sys.exit(1)

# 测试1：获取未来预报数据
print("\n📊 开始拉取未来预报数据...")
print("参数：云顶高度、温度、湿度、风速、降水")

# 生成未来7天的日期
today = datetime.now()
dates = [(today + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(7)]

try:
    output_file = "/root/.openclaw/workspace/taizijian-cloud-sea/data/taizijian_forecast.nc"
    
    # 使用ERA5预报数据集
    c.retrieve(
        'reanalysis-era5-single-levels',
        {
            'product_type': 'reanalysis',
            'variable': [
                'cloud_base_height',
                'cloud_top_height',
                'temperature_2m',
                'relative_humidity_2m',
                '10m_wind_speed',
                'total_precipitation',
            ],
            'year': today.strftime('%Y'),
            'month': today.strftime('%m'),
            'day': [today.strftime('%d')],
            'time': [f'{h:02d}:00' for h in range(0, 24, 3)],
            'area': [LAT_NORTH, LON_WEST, LAT_SOUTH, LON_EAST],
            'format': 'netcdf',
        },
        output_file
    )
    
    print(f"✅ 数据下载成功：{output_file}")
    print(f"📦 文件大小：{os.path.getsize(output_file) / 1024 / 1024:.2f} MB")
    
except Exception as e:
    print(f"❌ 数据下载失败: {e}")
    print("\n" + "=" * 60)
    print("尝试可用的数据集列表...")
    print("=" * 60)
    
    # 列出所有可用的数据集
    from urllib import request
    import json
    
    try:
        url = "https://cds.climate.copernicus.eu/api/v2/ui/initial"
        print(f"访问: {url}")
    except Exception as e2:
        print(f"获取数据集列表失败: {e2}")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
