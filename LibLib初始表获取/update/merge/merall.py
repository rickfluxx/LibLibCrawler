"""合并明确选定的视频初始表批次。"""

import argparse
import sys
from pathlib import Path

import pandas as pd

# 支持在仓库根目录或业务目录直接运行脚本。
REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import config


def main(argv=None):
    parser = argparse.ArgumentParser(description="按批次日期从早到晚合并视频月表")
    parser.add_argument("--batch", nargs="+", required=True, help="一个或多个已有日期目录名")
    args = parser.parse_args(argv)
    root, _ = config.read_config()
    module = root / "初始表" / "视频特效"
    batches = [config.open_batch(module, name) for name in sorted(set(args.batch))]
    files = [batch / "update" / f"all_video_userUuid_{batch.name[:6]}.xlsx" for batch in batches]
    latest = batches[-1]
    output = latest / "merge" / f"all_video_userUuid_{latest.name}.xlsx"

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

    # 按作者去重，保留较晚批次的记录
    result = result.drop_duplicates(subset=["userUuid"], keep="last", ignore_index=True)

    # 保存结果
    output.parent.mkdir(exist_ok=True)
    result.to_excel(output, index=False)

    # 输出统计信息
    print("\n========== 合并完成 ==========")
    print(f"文件数量：{len(files)}")
    print(f"合并前记录数：{original_count}")
    print(f"重复记录数：{original_count - len(result)}")
    print(f"合并后记录数：{len(result)}")
    print(f"保存路径：{output}")


if __name__ == "__main__":
    raise SystemExit(config.run(main))
