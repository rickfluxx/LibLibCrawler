"""采集指定批次的模型详情。"""

import json
import os
import random
import sys
import time
from pathlib import Path

import pandas as pd
import requests

# 支持在仓库根目录或业务目录直接运行脚本。
REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import config


def lib_request(url, data):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36 Edg/155.0.0.0",
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "sec-ch-ua-platform": '"Windows"',
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site",
        "Origin": "https://www.liblib.art",
        "Referer": "https://www.liblib.art",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "zh,en-US;q=0.9,en;q=0.8,en-GB;q=0.7,zh-CN;q=0.6",
    }
    response = requests.post(url, headers=headers, json=data, timeout=(20, 30))
    return response


def task_read(excel_name):
    df = pd.read_excel(excel_name, sheet_name="Sheet1")

    df1 = df["uuid"].dropna().reset_index(drop=True)

    return df1, len(df1)


def model_get(Uuid, num, output_dir):
    timestamp_milliseconds = int(time.time() * 1000)

    data = {}
    model_url = f"https://www.liblib.art/api/www/model/getByUuid/{Uuid}?timestamp=" + str(
        timestamp_milliseconds
    )

    response = lib_request(model_url, data)
    if response.status_code == 200:
        response_data = response.json()
        # Save the response to a JSON file
        file_path = os.path.join(output_dir, f"model__{num}.json")
        with open(file_path, "w", encoding="utf-8") as json_file:
            json.dump(response_data, json_file, ensure_ascii=False, indent=4)
        return 1, "成功"
    else:
        response_data = response.json()
        return 0, response_data["msg"]


def main(argv=None):
    batch, _ = config.existing_batch("图片模型", argv)
    df1, df1_num = task_read(batch / "model_list_webui.xlsx")
    output_dir = batch / "webui_model"
    output_dir.mkdir(exist_ok=True)
    fail_list = []

    t1 = time.time()
    for i in range(df1_num):
        try:
            rs, msg = model_get(df1[i], i + 1, output_dir)
            if rs != 1:
                fail_list.append(i)
        except:
            fail_list.append(i)

        finally:
            if (i + 1) % 100 == 0 or i + 1 == df1_num:
                print("\n========== 任务统计 ==========")
                print(f"当前进度：{i + 1}/{df1_num}")
                print(f"累计成功：{i + 1 - len(fail_list)}")
                print(f"累计失败：{len(fail_list)}")
                print(f"累计失败率：{len(fail_list) / (i + 1) * 100:.2f}%")

            time.sleep(random.uniform(0.3, 0.8))
            if time.time() - t1 >= 60:
                print("运行满60秒，休眠10秒...")
                time.sleep(10)
                t1 = time.time()
    print("\n========== 全部任务完成 ==========")
    print(f"任务总数：{df1_num}")
    print(f"成功数量：{df1_num - len(fail_list)}")
    print(f"失败数量：{len(fail_list)}")
    print(f"失败索引：{fail_list}")


if __name__ == "__main__":
    raise SystemExit(config.run(main))
