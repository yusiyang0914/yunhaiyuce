#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试ECMWF正确的参数名称
"""
import cdsapi
import sys
import os

# 太子尖坐标
LAT_NORTH = 30.5
LAT_SOUTH = 30.0
LON_WEST = 118.5
LON_EAST = 119.0

print("=" * 60)
print("ECMWF 正确参数测试")
print("=" * 60)

c = cdsapi.Client()
print("✅ CDS API 客户端初始化成功")

print("\n📊 使用正确的ECMWF参数名称...")
print("参数：2m温度、相对湿度、10米风速、总降水量、云量")

try:
    output_file = "/root/.openclaw/workspace/taizijian-cloud-sea/data/taizijian_test.nc"
    
    c.retrieve(
        'reanalysis-era5-single-levels',
        {
            'product_type': 'reanalysis',
            'variable': [
                '2m_temperature',
                'relative_humidity',
                '10m_wind_speed',
                'total_precipitation',
                'total_cloud_cover',
            ],
            'year': '2026',
            'month': '05',
            'day': '01',
            'time': ['00:00', '03:00', '06:00', '09:00', '12:00', '15:00', '18:00', '21:00'],
            'area': [LAT_NORTH, LON_WEST, LAT_SOUTH, LON_EAST],
            'data_format': 'netcdf',
        },
        output_file
    )
    
    print(f"✅ 数据下载成功！")
    print(f"📦 文件路径：{output_file}")
    print(f"📐 文件大小：{os.path.getsize(output_file) / 1024 / 1024:.2f} MB")
    
    # 读取数据
    import xarray as xr
    ds = xr.open_dataset(output_file)
    print("\n" + "=" * 60)
    print("📊 数据内容：")
    print(ds)
    
    print("\n" + "=" * 60)
    print("☁️  云量数据：")
    if 'tcc' in ds:
        cloud = ds['tcc'].values * 100  # 转百分比
        print(f"   范围：{cloud.min():.1f}% - {cloud.max():.1f}%")
        print(f"   平均值：{cloud.mean():.1f}%")
    
    print("\n🌡️  温度数据：")
    if 't2m' in ds:
        temp = ds['t2m'].values - 273.15
        print(f"   范围：{temp.min():.1f}℃ - {temp.max():.1f}℃")
        print(f"   平均值：{temp.mean():.1f}℃")
    
    print("\n💧 湿度数据：")
    if 'r' in ds:
        rh = ds['r'].values
        print(f"   范围：{rh.min():.1f}% - {rh.max():.1f}%")
        print(f"   平均值：{rh.mean():.1f}%")
    
    print("\n💨 风速数据：")
    if 'si10' in ds:
        wind = ds['si10'].values * 3.6  # 转km/h
        print(f"   范围：{wind.min():.1f} - {wind.max():.1f} km/h")
        print(f"   平均值：{wind.mean():.1f} km/h")
    
    print("\n" + "=" * 60)
    print("✅ ECMWF API工作完全正常！")
    print("=" * 60)
    
except Exception as e:
    print(f"❌ 数据下载失败: {e}")
    import traceback
    traceback.print_exc()
