#!/usr/bin/env python3
"""
探索葵花卫星云产品目录结构
"""

import os
import s3fs
import numpy as np
from datetime import datetime, timedelta

print("=" * 60)
print("🌏 探索葵花卫星云产品目录结构")
print("=" * 60)

fs = s3fs.S3FileSystem(anon=True)

# 探索云产品目录
cloud_path = "noaa-himawari8/AHI-L2-FLDK-Clouds"
print(f"\n📂 进入: {cloud_path}")
try:
    ls = fs.ls(cloud_path)
    print(f"  找到 {len(ls)} 个项目:")
    for item in ls[:10]:
        print(f"    - {item}")
except Exception as e:
    print(f"❌ 失败: {e}")

# 再深入一层，看看是按日期组织的吗
print(f"\n📂 继续深入: {cloud_path}")
try:
    # 先看看第一层子目录
    dirs = fs.ls(cloud_path)
    for d in dirs[:5]:
        if fs.isdir(d):
            print(f"\n  📂 {d}:")
            sub = fs.ls(d)
            for s in sub[:3]:
                print(f"    - {s}")
except Exception as e:
    print(f"❌ 失败: {e}")

# 尝试找到最近的文件
print(f"\n" + "=" * 60)
print("🔍 查找最近的云顶高度文件")
print("=" * 60)

# 葵花卫星每10分钟一张，按年月日时组织
now = datetime.utcnow()
print(f"  UTC时间: {now}")

# 尝试构造路径：year/month/day/hour/
for hours_back in [0, 1, 2, 3, 12, 24]:
    test_time = now - timedelta(hours=hours_back)
    test_path = f"noaa-himawari8/AHI-L2-FLDK-Clouds/{test_time.year}/{test_time.month:02d}/{test_time.day:02d}/{test_time.hour:02d}/"
    
    try:
        files = fs.ls(test_path)
        if files:
            print(f"\n✅ 找到 {hours_back}小时前的数据:")
            print(f"  路径: {test_path}")
            print(f"  文件数: {len(files)}")
            for f in files[:5]:
                print(f"    - {f.split('/')[-1]}")
            
            # 下载第一个文件测试
            test_file = files[0]
            print(f"\n📥 下载测试文件: {test_file.split('/')[-1]}")
            local_path = f"/tmp/{test_file.split('/')[-1]}"
            
            fs.get(test_file, local_path)
            print(f"✅ 下载完成: {local_path}")
            print(f"📦 文件大小: {os.path.getsize(local_path) / 1024 / 1024:.1f} MB")
            
            # 尝试读取NetCDF
            print(f"\n🔬 解析NetCDF文件...")
            import netCDF4
            ds = netCDF4.Dataset(local_path)
            print(f"  变量列表:")
            for var in ds.variables.keys():
                if 'cth' in var.lower() or 'height' in var.lower() or 'cloud' in var.lower():
                    print(f"    👉 {var}: {ds.variables[var].shape}")
            
            print(f"\n  全部变量（前20个）:")
            for i, var in enumerate(ds.variables.keys()):
                if i < 20:
                    print(f"    - {var}: {ds.variables[var].shape}")
            
            # 看看经纬度范围
            if 'latitude' in ds.variables and 'longitude' in ds.variables:
                lat = ds.variables['latitude'][:]
                lon = ds.variables['longitude'][:]
                print(f"\n  🗺️ 经纬度范围:")
                print(f"    纬度: {lat.min():.2f}° ~ {lat.max():.2f}°")
                print(f"    经度: {lon.min():.2f}° ~ {lon.max():.2f}°")
            
            ds.close()
            break
            
    except Exception as e:
        print(f"  ⏭️ {hours_back}小时前 没有数据: {str(e)[:50]}")

print("\n✅ 探索完成！")
