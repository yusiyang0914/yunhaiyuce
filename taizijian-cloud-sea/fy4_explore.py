#!/usr/bin/env python3
"""
深入探索风云卫星FY-4数据服务
"""

import requests

print("=" * 60)
print("🛰️  风云卫星FY-4数据服务深入探索")
print("=" * 60)

# 探索FY4数据网站的各个路径
paths = [
    "/",
    "/fy4/",
    "/data/",
    "/product/",
    "/cth/",  # 云顶高度
    "/api/",
    "/download/",
    "/public/",
]

base_url = "http://fy4.nsmc.org.cn"

for path in paths:
    url = f"{base_url}{path}"
    print(f"\n🔍 尝试: {url}")
    try:
        r = requests.get(url, timeout=15, allow_redirects=True)
        print(f"  ✅ 状态码: {r.status_code}")
        if r.status_code == 200:
            if "href" in r.text.lower():
                print(f"  📄 包含链接，可能是目录页")
            if "云顶" in r.text or "CTH" in r.text or "Cloud" in r.text:
                    print(f"  ☁️ 找到云顶高度相关内容！")
            print(f"  📝 前300字符: {r.text[:300]}")
    except Exception as e:
        print(f"  ❌ 失败: {e}")

# 搜索风云卫星的文件命名规则
print("\n" + "=" * 60)
print("📋 风云卫星产品命名规则调研")
print("=" * 60)
print("""
风云四号FY-4A卫星产品命名格式通常是:
FY4A-_AGRI--_N_REGC_1047E_L2-_CT-_GLL-_YYYYMMDDhhmmss_xxxx.HDF
    ↓
    CTH = Cloud Top Height 云顶高度
""")

print("\n" + "=" * 60)
print("🔍 检查风云卫星有没有公开的AWS/S3存储桶")
print("=" * 60)
buckets = [
    "fy4a", "fy-4", "fengyun4", "nsmc", "nsmc-fy4"
]

for bucket in buckets:
    url = f"https://{bucket}.s3.amazonaws.com"
    try:
        r = requests.get(url, timeout=10)
        print(f"{url}: {r.status_code}")
    except:
        pass

# 尝试Himawari的镜像或者其他公开卫星数据源
print("\n" + "=" * 60)
print("🌍 其他可用的卫星数据源探索")
print("=" * 60)
print("""
其他可能的卫星数据源:

1. 🌐 NOAA GOES系列卫星 (GOES-16/18)
   - AWS公开数据集
   - 云顶高度产品
   - 实时更新

2. 🌍 ESA Sentinel系列

3. 🌍 ECMWF ERA5再分析数据
   - 有云顶高度参数
   - 需要注册申请CDS API
   - https://cds.climate.copernicus.eu/

4. 🌍 莉景天气的数据源其实就是基于上述卫星+算法融合
""")

print("""
🎯 结论:
1. 风云卫星FY-4有官方数据服务（fy4.nsmc.org.cn）
2. 但需要注册申请，不是完全匿名公开
3. 葵花卫星Himawari-8的AWS公开数据只有到2025.11
4. ECMWF ERA5再分析数据有云顶高度，但有5天延迟
""")
