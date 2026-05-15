#!/usr/bin/env python3
"""
探索葵花卫星目录结构
"""

import s3fs

fs = s3fs.S3FileSystem(anon=True)

path = "noaa-himawari8/AHI-L2-FLDK-Clouds/2025/11/"
print(f"探索: {path}")
print(fs.ls(path))

print("\n继续深入:")
for p in fs.ls(path):
    if fs.isdir(p):
        print(f"\n📂 {p}:")
        sub = fs.ls(p)
        for s in sub[:5]:
            print(f"  - {s}")
