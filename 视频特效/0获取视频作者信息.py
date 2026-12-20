"""
每月修改
输出路径， log文件， Token， Webid
"""

import json
import os
import random
import time

import pandas as pd
import requests

USER_UUID_COLUMN = "userUuid"
EXCEL_PATH = r"D:\Example\LibLibData\视频特效\20261115\all_video_userUuid_202611.xlsx"  # 待修改
OUTPUT_DIR = r"D:\Example\LibLibData\视频特效\20261115\全部视频作者"  # 每月修改
PROGRESS_FILE = (
    r"D:\Example\LibLibData\视频特效\20261115\progress_video_author_2026.11.15.txt"  # 每月修改
)


def lib_request(url, data):
    headers = {
        "Connection": "keep-alive",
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
        "Token": "",  # 每月修改
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36 Edg/147.0.0.0",
        "Webid": "",  # 每月修改
    }
    return requests.post(url, headers=headers, json=data, timeout=(20, 30))


def get_video_author(uuid, num):
    timestamp_milliseconds = int(time.time() * 1000)
    response = lib_request(
        f"https://www.liblib.art/api/www/user/getPersonInfo/{uuid}?{timestamp_milliseconds}", {}
    )
    if response.status_code == 200:
        with open(
            os.path.join(OUTPUT_DIR, f"video_author_{num}.json"), "w", encoding="utf-8"
        ) as json_file:
            json.dump(response.json(), json_file, ensure_ascii=False, indent=4)
        return True
    log_failure(uuid, num, response.status_code, response.text.strip())
    return False


def log_failure(uuid, num, status_code, message):
    with open(
        r"D:\Example\LibLibData\视频特效\20261115\failures_video.log", "a", encoding="utf-8"
    ) as f:
        f.write(
            f"UUID: {uuid}, Number: {num}, Status Code: {status_code}, Message: {message[:200]}\n"
        )


def task_read(excel_name, column_name):
    df = pd.read_excel(excel_name, sheet_name="Sheet1")
    if column_name not in df.columns:
        raise ValueError(f"Excel 列 {column_name} 不存在，请核对视频作者总表结构")
    uuids = df[column_name].dropna().astype(str).str.strip()
    return uuids.reset_index(drop=True), uuids.count()


def save_progress(index):
    with open(PROGRESS_FILE, "w") as f:
        f.write(str(index))


def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r") as f:
            return int(f.read().strip() or 0)
    return 0


def main():
    df_uuid, total = task_read(EXCEL_PATH, USER_UUID_COLUMN)
    start_index = load_progress()

    # 统计变量
    total_start_time = time.time()
    success_count = 0
    fail_count = 0

    start_time = time.time()
    for idx in range(start_index, total):
        if get_video_author(df_uuid[idx], idx + 1):
            success_count += 1
            save_progress(idx + 1)
            print(f"Progress: {idx + 1}/{total}, 成功")
        else:
            fail_count += 1
            save_progress(idx + 1)
            print(f"Progress: {idx + 1}/{total}, 失败")

        time.sleep(random.uniform(0.5, 0.8))

        if time.time() - start_time >= 60:
            print("Sleeping for 5 minutes...")
            time.sleep(10)
            start_time = time.time()

    # 结束统计
    total_time = time.time() - total_start_time
    processed = success_count + fail_count

    print("\n========== 全部任务完成 ==========")
    print(f"任务总数：{total}")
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
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    main()
