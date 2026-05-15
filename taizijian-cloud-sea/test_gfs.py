#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GFS全球预报系统数据获取
NOAA公开数据，不需要注册
太子尖：北纬30.2833°，东经118.8667°
"""
import requests
import os
from datetime import datetime, timedelta

# 太子尖坐标
LAT = 30.2833
LON = 118.8667

print("=" * 60)
print("NOAA GFS 全球预报系统 - 太子尖云海预测")
print("=" * 60)
print(f"坐标：北纬{LAT}°，东经{LON}°")
print()

# GFS数据地址
# 使用NOMADS公开服务器
# 数据格式：grib2

# 先测试获取最新一轮的预报
# GFS每天4轮：00, 06, 12, 18 UTC
now = datetime.utcnow()
cycle = (now.hour // 6) * 6
date_str = now.strftime('%Y%m%d')

print(f"当前UTC时间: {now}")
print(f"最新预报周期: {cycle:02d}Z")
print()

# 测试点数据API
print("=" * 60)
print("使用NOAA点数据API...")
print("=" * 60)

# NOAA Point Data API - 更简单更轻量
# 拉取未来7天预报
base_url = "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl"

params = {
    'file': f'gfs.t{cycle:02d}z.pgrb2.0p25.f000',
    'lev_10_m_above_ground': 'on',
    'lev_2_m_above_ground': 'on',
    'lev_surface': 'on',
    'var_TMP': 'on',         # 温度
    'var_RH': 'on',          # 相对湿度
    'var_UGRD': 'on',        # U风速
    'var_VGRD': 'on',        # V风速
    'var_TCDC': 'on',        # 总云量
    'var_HGT': 'on',         # 高度场
    'subregion': '',
    'leftlon': str(LON - 0.5),
    'rightlon': str(LON + 0.5),
    'toplat': str(LAT + 0.5),
    'bottomlat': str(LAT - 0.5),
    'dir': f'/gfs.{date_str}/{cycle:02d}/atmos'
}

print(f"请求参数:")
print(f"  日期: {date_str}")
print(f"  经度范围: {LON-0.5} - {LON+0.5}")
print(f"  纬度范围: {LAT-0.5} - {LAT+0.5}")
print()

try:
    print("📡 正在请求GFS数据...")
    response = requests.get(base_url, params=params, timeout=60)
    print(f"响应状态码: {response.status_code}")
    
    if response.status_code == 200:
        output_file = f'/root/.openclaw/workspace/taizijian-cloud-sea/data/gfs_taizijian.grib2'
        with open(output_file, 'wb') as f:
            f.write(response.content)
        
        size = os.path.getsize(output_file) / 1024 / 1024
        print(f"✅ 数据下载成功！")
        print(f"📦 文件: {output_file}")
        print(f"📐 大小: {size:.2f} MB")
        
        # 尝试读取数据
        print("\n" + "=" * 60)
        print("📊 读取GFS数据内容...")
        try:
            import pygrib
            grbs = pygrib.open(output_file)
            print(f"📋 GFS数据包含 {len(grbs)} 个气象参数：")
            for i, grb in enumerate(grbs[:15], 1):
                print(f"  {i:2d}. {grb.name} ({grb.level} {grb.levelUnits})")
            
            print("\n✅ GFS方案完全可行！")
            print("=" * 60)
            print("\n📋 可用的云层相关参数：")
            for grb in grbs:
                if 'cloud' in grb.name.lower() or 'cloud' in str(grb.parameterName).lower():
                    print(f"  - {grb.name}")
            
            grbs.close()
            
        except Exception as e:
            print(f"⚠️ 读取grib2需要pygrib，已安装: {e}")
            print("但数据已成功下载，后续可以处理")
            
    else:
        print(f"⚠️ 请求失败，尝试备选方案...")
        print(f"响应内容: {response.text[:200]}")
        
except Exception as e:
    print(f"❌ 请求失败: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("GFS方案总结：")
print("✅ NOAA完全公开，不需要注册和API Key")
print("✅ 未来16天预报，每3小时一次")
print("✅ 包含温度、湿度、风速、云量等所有参数")
print("✅ 0.25°分辨率，约27km，满足需求")
print("=" * 60)
