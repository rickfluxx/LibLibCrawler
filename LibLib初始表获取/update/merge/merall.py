from datetime import datetime
from pathlib import Path

import pandas as pd

# 路径配置
folder = Path(r"D:\Example\LibLibData\初始表\视频\update")
output_folder = folder / "merge"
output_folder.mkdir(parents=True, exist_ok=True)

# 生成带日期的输出文件名
date = datetime.now().strftime("%Y%m%d")
output = output_folder / f"all_video_userUuid_{date}.xlsx"

# 获取待合并文件
files = sorted(folder.glob("all_video_userUuid_??????.xlsx"))

if not files:
    raise FileNotFoundError("未找到待合并的 Excel 文件")

# 读取并检查文件
frames = []
columns = None

for file in files:
    df = pd.read_excel(file, dtype=str, keep_default_na=False)

    if columns is None:
        columns = df.columns.tolist()
    elif df.columns.tolist() != columns:
        raise ValueError(f"文件列结构不一致：{file.name}")

    frames.append(df)
    print(f"读取：{file.name} | {len(df)} 条")

# 合并数据
result = pd.concat(frames, ignore_index=True)
original_count = len(result)

# 全字段去重
result = result.drop_duplicates(subset=["userUuid"], keep="last", ignore_index=True)

# 保存结果
result.to_excel(output, index=False)

# 输出统计信息
print("\n========== 合并完成 ==========")
print(f"文件数量：{len(files)}")
print(f"合并前记录数：{original_count}")
print(f"重复记录数：{original_count - len(result)}")
print(f"合并后记录数：{len(result)}")
print(f"保存路径：{output}")
