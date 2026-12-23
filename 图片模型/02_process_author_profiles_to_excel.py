"""汇总指定批次的作者资料。"""

import json
import os
import sys
from pathlib import Path

import pandas as pd

# 支持在仓库根目录或业务目录直接运行脚本。
REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import config


def extract_json_data(json_data, prefix=""):
    rows = []
    for key, value in json_data.items():
        if isinstance(value, dict):
            rows.extend(extract_json_data(value, prefix + key + "."))
        else:
            rows.append((prefix + key, value))
    return rows


def process_json_files(directory, out_file):
    all_data = []

    # List all JSON files in the directory
    for filename in os.listdir(directory):
        if filename.endswith(".json"):
            filepath = os.path.join(directory, filename)
            with open(filepath, "r", encoding="utf-8") as file:
                json_data = json.load(file)
                row_data = dict(extract_json_data(json_data))
                all_data.append(row_data)

    # Create a DataFrame from the collected data
    df = pd.DataFrame(all_data)
    df.to_excel(out_file, index=False)


def main(argv=None):
    batch, _ = config.existing_batch("图片模型", argv)
    source = batch / "全部模型作者"
    out_file = config.author_excel(batch)
    if not source.is_dir():
        raise FileNotFoundError(source)
    out_file.parent.mkdir(exist_ok=True)
    process_json_files(source, out_file)


if __name__ == "__main__":
    raise SystemExit(config.run(main))
