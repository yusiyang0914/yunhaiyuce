#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
读取GFS GRIB2数据
"""
import pygrib
import numpy as np

grbs = pygrib.open('/root/.openclaw/workspace/taizijian-cloud-sea/data/gfs_taizijian.grib2')

print("=" * 60)
print("GFS数据内容")
print("=" * 60)
print(f"总消息数: {len(grbs)}\n")

for i, grb in enumerate(grbs, 1):
    print(f"{i:2d}. {grb.name}")
    print(f"    层级: {grb.level} {grb.levelUnits}")
    
    # 获取太子尖位置的数据
    lat, lon = grb.latlons()
    target_lat = 30.2833
    target_lon = 118.8667
    
    # 找到最近的网格点
    dist = np.sqrt((lat - target_lat)**2 + (lon - target_lon)**2)
    y, x = np.unravel_index(np.argmin(dist), dist.shape)
    
    value = grb.values[y, x]
    print(f"    太子尖数值: {value:.2f}")
    print()

grbs.close()
print("=" * 60)
print("✅ GFS可以正常工作！")
print("=" * 60)
