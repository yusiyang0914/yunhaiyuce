#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简单测试，先找正确的参数名
"""
import cdsapi

c = cdsapi.Client()

# 先测试最简单的温度数据
print("测试温度数据...")
try:
    c.retrieve(
        'reanalysis-era5-single-levels',
        {
            'product_type': 'reanalysis',
            'variable': '2m_temperature',
            'year': '2026',
            'month': '05',
            'day': '01',
            'time': '12:00',
            'area': [30.5, 118.5, 30.0, 119.0],
            'data_format': 'netcdf',
        },
        '/root/.openclaw/workspace/taizijian-cloud-sea/data/test_temp.nc'
    )
    print("✅ 温度数据下载成功！")
except Exception as e:
    print(f"❌ 失败: {e}")

# 列出可用的预报数据集
print("\n" + "=" * 60)
print("查找预报数据集...")
print("=" * 60)
print("ECMWF预报数据集通常包括：")
print("- seasonal-original-monthly-single-levels: 季节预报")
print("- seasonal-postprocessed-single-levels: 后处理季节预报")
print("- cams-global-forecasts: 空气质量预报")
print("- ecmwf-ifs: 集成预报系统")
