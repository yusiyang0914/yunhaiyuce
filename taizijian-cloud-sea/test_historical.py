#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试ECMWF历史数据拉取，验证API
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
print("ECMWF 历史数据测试")
print("=" * 60)

try:
    c = cdsapi.Client()
    print("✅ CDS API 客户端初始化成功")
except Exception as e:
    print(f"❌ CDS API 客户端初始化失败: {e}")
    sys.exit(1)

print("\n📊 开始拉取历史数据（5月1日）...")
try:
    output_file = "/root/.openclaw/workspace/taizijian-cloud-sea/data/taizijian_historical.nc"
    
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
            'year': '2026',
            'month': '05',
            'day': '01',
            'time': [f'{h:02d}:00' for h in range(0, 24, 3)],
            'area': [LAT_NORTH, LON_WEST, LAT_SOUTH, LON_EAST],
            'format': 'netcdf',
        },
        output_file
    )
    
    print(f"✅ 历史数据下载成功！")
    print(f"📦 文件路径：{output_file}")
    print(f"📐 文件大小：{os.path.getsize(output_file) / 1024 / 1024:.2f} MB")
    
    # 尝试读取数据
    print("\n" + "=" * 60)
    print("📊 读取数据内容...")
    import xarray as xr
    ds = xr.open_dataset(output_file)
    print(ds)
    
    # 显示云顶高度数据
    print("\n" + "=" * 60)
    print("☁️  云顶高度数据预览：")
    if 'cct' in ds:
        cloud_top = ds['cct'].values
        print(f"   形状：{cloud_top.shape}")
        print(f"   范围：{cloud_top.min():.1f}m - {cloud_top.max():.1f}m")
        print(f"   平均值：{cloud_top.mean():.1f}m")
    else:
        print(f"   可用变量：{list(ds.data_vars.keys())}")
    
    # 显示温度
    print("\n🌡️  温度数据预览：")
    if 't2m' in ds:
        temp = ds['t2m'].values - 273.15  # 转摄氏度
        print(f"   范围：{temp.min():.1f}℃ - {temp.max():.1f}℃")
        print(f"   平均值：{temp.mean():.1f}℃")
    
    print("\n" + "=" * 60)
    print("✅ API工作完全正常！")
    print("=" * 60)
    
except Exception as e:
    print(f"❌ 数据下载失败: {e}")
    import traceback
    traceback.print_exc()
