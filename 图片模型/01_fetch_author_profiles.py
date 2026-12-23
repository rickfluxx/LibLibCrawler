"""采集图片模型作者资料，按原名单行序记录进度。"""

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


def lib_request(url, data, auth):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.liblib.art",
        "Referer": "https://www.liblib.art/",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "zh,en-US;q=0.9,en;q=0.8,en-GB;q=0.7,zh-CN;q=0.6",
        "Sec-Ch-Ua": '"Microsoft Edge";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site",
        "Token": auth[0],
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36 Edg/147.0.0.0",
        "Webid": auth[1],
    }
    response = requests.post(url, headers=headers, json=data, timeout=(20, 30))
    return response


def get_author(uuid, num, batch, auth):
    # 转换为Unix时间戳（毫秒）
    timestamp_milliseconds = int(time.time() * 1000)

    data = {}
    url = f"https://www.liblib.art/api/www/user/getPersonInfo/{uuid}?{timestamp_milliseconds}"
    response = lib_request(url, data, auth)
    if response.status_code == 200:
        file_path = batch / "全部模型作者" / f"model_author_{num}.json"
        with open(file_path, "w", encoding="utf-8") as json_file:
            json.dump(response.json(), json_file, ensure_ascii=False, indent=4)
        return 1
    else:
        log_failure(batch, uuid, num, response.status_code)
        return 0


def log_failure(batch, uuid, num, status_code):
    with open(batch / "failures.log", "a", encoding="utf-8") as f:
        f.write(f"UUID: {uuid}, Number: {num}, Status Code: {status_code}\n")


def task_read(excel_name):
    df = pd.read_excel(excel_name, sheet_name="Sheet1")
    df1 = df["userUuid"].dropna().reset_index(drop=True)
    return df1, df1.count()


def save_progress(progress_file, index):
    with open(progress_file, "w") as f:
        f.write(str(index))


def load_progress(progress_file):
    if os.path.exists(progress_file):
        with open(progress_file, "r") as f:
            return int(f.read().strip())
    return 0


def main(argv=None):
    args = config.input_args(argv)
    root, values = config.read_config()
    auth = config.credentials(values, "LIBLIB")
    batch, df_uuid, num = config.author_batch(root / "图片模型", args, task_read)
    (batch / "全部模型作者").mkdir(exist_ok=True)
    progress_file = config.author_progress(batch)
    start_index = load_progress(progress_file)

    if not 0 <= start_index <= num:
        raise ValueError(f"进度超出名单范围：{progress_file}")

    # 统计变量
    success_count = 0
    fail_count = 0
    total_start_time = time.time()

    start_time = time.time()
    for i in range(start_index, num):
        success = get_author(df_uuid[i], i + 1, batch, auth)

        if success:
            success_count += 1
            save_progress(progress_file, i + 1)
            print(f"Progress: {i + 1}/{num},成功")
        else:
            fail_count += 1
            save_progress(progress_file, i + 1)
            print(f"Progress: {i + 1}/{num}，失败")

        time.sleep(random.uniform(0.7, 1.3))

        if time.time() - start_time >= 20:
            print("Sleeping a little time...")
            time.sleep(10)
            start_time = time.time()

    # ========== 新增：结束统计 ==========
    total_time = time.time() - total_start_time
    processed = success_count + fail_count

    print("\n========== 全部任务完成 ==========")
    print(f"任务总数：{num}")
    print(f"本次处理数量：{processed}")
    print(f"成功数量：{success_count}")
    print(f"失败数量：{fail_count}")

    if processed > 0:
        print(f"成功率：{success_count / processed * 100:.2f}%")
        print(f"失败率：{fail_count / processed * 100:.2f}%")
        print(f"平均每条耗时：{total_time / processed:.2f} 秒")

    print(f"总耗时：{total_time / 60:.2f} 分钟")
    print("==================================")


if __name__ == "__main__":
    raise SystemExit(config.run(main))
