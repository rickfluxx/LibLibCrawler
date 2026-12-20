"""每月修改输入输出即可"""

import json
import os

import pandas as pd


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


if __name__ == "__main__":
    directory_path = r"D:\Example\LibLibData\图片模型\20261215\全部模型作者"
    out_file = r"D:\Example\LibLibData\图片模型\20261215\作者\2026.12_作者数据.xlsx"  # 两处日期
    os.makedirs(os.path.dirname(out_file), exist_ok=True)

    process_json_files(directory_path, out_file)
