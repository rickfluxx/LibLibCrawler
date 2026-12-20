"""每月修改
输入输出
"""

import json
import os
import re

import pandas as pd


# 定义一个函数来过滤非法字符
def clean_string(value):
    if isinstance(value, str):
        # 过滤掉不可见字符或Excel不支持的字符
        return re.sub(r"[\x00-\x1F\x7F]", "", value)
    return value


def json_to_excel(json_folder, output_excel):
    # 存储所有提取的数据
    all_data = []

    # 遍历文件夹中的所有JSON文件
    for file_name in os.listdir(json_folder):
        if file_name.endswith(".json"):
            file_path = os.path.join(json_folder, file_name)
            with open(file_path, "r", encoding="utf-8") as f:
                try:
                    data = json.load(f)
                    # 提取list键对应的值
                    list_data = data.get("data", {}).get("list", [])
                    # 清理数据中的非法字符
                    for item in list_data:
                        cleaned_item = {key: clean_string(value) for key, value in item.items()}
                        all_data.append(cleaned_item)
                except json.JSONDecodeError as e:
                    print(f"无法解析文件 {file_name}: {e}")

    # 将所有的数据转换为DataFrame
    df = pd.DataFrame(all_data)
    # 将DataFrame写入Excel文件
    df.to_excel(output_excel, index=False)


if __name__ == "__main__":
    json_folder = r"D:\Example\LibLibData\图片模型\20261215\webui模型"  # 每月修改
    output_excel = r"D:\Example\LibLibData\图片模型\20261215\model_list_webui.xlsx"  # 每月修改
    json_to_excel(json_folder, output_excel)
