#!/usr/bin/env python3
"""
测试葵花卫星数据下载和解析 - 提取太子尖云顶高度
"""

import os
import s3fs
import numpy as np
import netCDF4

fs = s3fs.S3FileSystem(anon=True)

# 太子尖坐标
target_lat = 30.2833
target_lon = 118.8667

print("=" * 60)
print("🌏 葵花卫星云顶高度数据解析测试")
print("=" * 60)

# 下载一个测试文件
test_path = "noaa-himawari8/AHI-L2-FLDK-Clouds/2025/11/01/0000/"
print(f"\n📂 测试路径: {test_path}")

files = fs.ls(test_path)
print(f"✅ 找到 {len(files)} 个文件")
for f in files[:10]:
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
for i, var in enumerate(ds.variables.keys()):
    if i < 50:
        v = ds.variables[var]
        shape_str = f"shape={v.shape}" if hasattr(v, 'shape') else ""
        print(f"  {var}: {shape_str}")

# 找经纬度
print(f"\n📍 寻找经纬度变量...")
lat_var = None
lon_var = None
for var in ds.variables.keys():
    if 'lat' in var.lower():
        print(f"  找到纬度: {var}")
        lat_var = var
    if 'lon' in var.lower():
        print(f"  找到经度: {var}")
        lon_var = var

if lat_var and lon_var:
    lat = ds.variables[lat_var][:]
    lon = ds.variables[lon_var][:]
    print(f"\n  纬度范围: {lat.min():.2f}° ~ {lat.max():.2f}°")
    print(f"  经度范围: {lon.min():.2f}° ~ {lon.max():.2f}°")
    
    # 检查太子尖是否在范围内
    if lat.min() <= target_lat <= lat.max() and lon.min() <= target_lon <= lon.max():
        print(f"\n  ✅ 太子尖在观测范围内！")
    else:
        print(f"\n  ⚠️  太子尖可能不在这个观测范围内")

# 找云顶高度变量
print(f"\n☁️  寻找云顶高度变量...")
cth_vars = []
for var in ds.variables.keys():
    lower = var.lower()
    if 'cth' in lower or 'height' in lower or 'top' in lower:
        cth_vars.append(var)
        v = ds.variables[var]
        units = getattr(v, 'units', '')
        shape = getattr(v, 'shape', '')
        print(f"  👉 {var}: shape={shape}, units={units}")

ds.close()
print("\n✅ 测试完成！")
