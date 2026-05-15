#!/usr/bin/env python3
"""
测试葵花卫星历史数据下载和解析
"""

import os
import s3fs
import numpy as np
import netCDF4
from datetime import datetime

print("=" * 60)
print("🌏 测试葵花卫星历史数据下载和解析")
print("=" * 60)

fs = s3fs.S3FileSystem(anon=True)

# 太子尖坐标
target_lat = 30.2833
target_lon = 118.8667

print(f"\n🗺️  目标点: 太子尖")
print(f"   纬度: {target_lat}°N")
print(f"   经度: {target_lon}°E")

# 测试2025年11月的数据
test_path = "noaa-himawari8/AHI-L2-FLDK-Clouds/2025/11/01/00/"
print(f"\n📂 测试路径: {test_path}")

try:
    files = fs.ls(test_path)
    print(f"✅ 找到 {len(files)} 个文件")
    for f in files[:5]:
        print(f"  - {f.split('/')[-1]}")
    
    # 下载第一个文件
    test_file = files[0]
    print(f"\n📥 下载: {test_file.split('/')[-1]}")
    local_path = f"/tmp/{test_file.split('/')[-1]}"
    fs.get(test_file, local_path)
    print(f"✅ 大小: {os.path.getsize(local_path) / 1024 / 1024:.1f} MB")
    
    # 解析NetCDF
    print(f"\n🔬 解析NetCDF文件...")
    ds = netCDF4.Dataset(local_path)
    
    print(f"\n📋 所有变量:")
    for var in ds.variables.keys():
        if 'cth' in var.lower() or 'height' in var.lower() or 'cloud' in var.lower() or 'lat' in var.lower() or 'lon' in var.lower():
            v = ds.variables[var]
            print(f"  👉 {var}: shape={v.shape}, units={getattr(v, 'units', 'N/A')}")
    
    # 找经纬度
    if 'latitude' in ds.variables:
        lat = ds.variables['latitude'][:]
        lon = ds.variables['longitude'][:]
        print(f"\n  纬度范围: {lat.min():.2f}° ~ {lat.max():.2f}°")
        print(f"  经度范围: {lon.min():.2f}° ~ {lon.max():.2f}°")
        
        # 找到离太子尖最近的网格点
        lat_idx = np.argmin(np.abs(lat - target_lat))
        lon_idx = np.argmin(np.abs(lon - target_lon))
        print(f"\n  🎯 最近网格点索引: lat[{lat_idx}], lon[{lon_idx}]")
        print(f"     实际位置: {lat[lat_idx]:.4f}°N, {lon[lon_idx]:.4f}°E")
        
        # 提取所有云相关参数
        print(f"\n☁️  云参数提取:")
        for var in ds.variables.keys():
            if 'cth' in var.lower() or 'height' in var.lower() or 'cloud' in var.lower():
                try:
                    data = ds.variables[var]
                    val = data[lat_idx, lon_idx] if len(data.shape) == 2 else data[:]
                    units = getattr(data, 'units', '')
                    print(f"  {var}: {val} {units}")
                except Exception as e:
                    print(f"  {var}: 读取失败 {e}")
    
    ds.close()
    
except Exception as e:
    print(f"❌ 失败: {e}")
    import traceback
    traceback.print_exc()

print("\n✅ 测试完成！")
