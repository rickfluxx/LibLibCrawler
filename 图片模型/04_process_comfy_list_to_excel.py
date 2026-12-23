"""汇总指定批次的分页列表。"""

import json
import os
import re
import sys
from pathlib import Path

import pandas as pd

# 支持在仓库根目录或业务目录直接运行脚本。
REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import config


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


def main(argv=None):
    batch, _ = config.existing_batch("图片模型", argv)
    json_to_excel(batch / "comfy模型", batch / "model_list_comfy.xlsx")


if __name__ == "__main__":
    raise SystemExit(config.run(main))
