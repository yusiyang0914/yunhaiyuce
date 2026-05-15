#!/usr/bin/env python3
"""
葵花卫星 Himawari-8 云顶高度数据获取测试
太子尖坐标：北纬30.2833°, 东经118.8667°
"""

import os
import sys
from datetime import datetime, timedelta

print("=" * 60)
print("🌏 葵花卫星 Himawari-8 云顶高度数据测试")
print("=" * 60)

# 尝试导入需要的库
print("\n📦 检查依赖库...")
try:
    import s3fs
    print("  ✅ s3fs 已安装")
except ImportError:
    print("  ❌ s3fs 未安装，尝试安装...")
    os.system("pip install s3fs -q")
    import s3fs

try:
    import netCDF4
    print("  ✅ netCDF4 已安装")
except ImportError:
    print("  ❌ netCDF4 未安装，尝试安装...")
    os.system("pip install netCDF4 -q")
    import netCDF4

try:
    import numpy as np
    print("  ✅ numpy 已安装")
except ImportError:
    print("  ❌ numpy 未安装，尝试安装...")
    os.system("pip install numpy -q")
    import numpy as np

print("\n" + "=" * 60)
print("🔍 测试AWS公开数据集访问 (匿名模式)")
print("=" * 60)

# 尝试匿名访问S3
try:
    fs = s3fs.S3FileSystem(anon=True)
    print("✅ S3匿名连接成功")
    
    # 查看葵花卫星目录结构
    bucket_path = "s3://noaa-himawari8/"
    print(f"\n📂 列出根目录: {bucket_path}")
    try:
        ls = fs.ls(bucket_path)
        for item in ls[:10]:
            print(f"  - {item}")
    except Exception as e:
        print(f"❌ 列出目录失败: {e}")
    
    # 尝试找云顶高度产品目录
    print(f"\n🔍 查找云顶高度产品目录...")
    try:
        ls = fs.ls("s3://noaa-himawari8/")
        for item in ls:
            if "L2" in item or "cloud" in item.lower() or "CTH" in item:
                print(f"  👉 可能相关: {item}")
    except Exception as e:
        print(f"❌ 查找失败: {e}")
        
except Exception as e:
    print(f"❌ S3连接失败: {e}")
    print("\n💡 可能需要配置AWS凭证，但公开数据集通常支持匿名访问")


print("\n" + "=" * 60)
print("📋 下一步计划")
print("=" * 60)
print("1. 确认S3目录结构，找到云顶高度CTH产品")
print("2. 下载最近时次的NetCDF文件")
print("3. 解析文件，提取太子尖坐标点的云顶高度")
print("4. 接入预测系统")
