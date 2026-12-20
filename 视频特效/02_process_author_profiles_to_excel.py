"""修改输入输出即可"""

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
    input_dir = r"D:\Example\LibLibData\视频特效\20261115\全部视频作者"  # 每月修改
    out_file = r"D:\Example\LibLibData\视频特效\20261115\2026.11_视频作者数据.xlsx"  # 每月修改
    process_json_files(input_dir, out_file)
