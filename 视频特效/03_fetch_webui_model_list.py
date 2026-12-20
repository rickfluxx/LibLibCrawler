"""
每月修改
Token, Webid, 输入输出
"""

import json
import os
import random
import time

import pandas as pd
import requests

INPUT_FILE = r"D:\Example\LibLibData\视频特效\20261115\2026.11_视频作者数据.xlsx"  # 每月修改
OUT_DIR = r"D:\Example\LibLibData\视频特效\20261115\视频模型"  # 每月修改
os.makedirs(OUT_DIR, exist_ok=True)


def get_one(userUuid, num, pageNo):
    timestamp_milliseconds = int(time.time() * 1000)

    # 请求的URL
    url1 = "https://www.liblib.art/api/www/model/list?timestamp=" + str(timestamp_milliseconds)
    url2 = "https://www.liblib.art/api/www/comfy/list?timestamp=" + str(timestamp_milliseconds)

    headers = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "zh,en-US;q=0.9,en;q=0.8,en-GB;q=0.7,zh-CN;q=0.6",
        "Content-Type": "application/json",
        "Origin": "https://www.liblib.art",
        "Referer": "https://www.liblib.art/",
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
    data_ = {"pageNo": pageNo, "pageSize": 10, "uuid": userUuid, "status": -2, "type": 0}

    response = requests.post(url1, headers=headers, data=json.dumps(data_))

    if response.status_code == 200:
        response_data = response.json()
        total_ = response_data["data"]["total"]
        realGet = len(response_data["data"]["list"])
        # 将响应数据写入JSON文件
        file_path = os.path.join(OUT_DIR, f"creator_{num}_page_{pageNo}.json")
        with open(file_path, "w", encoding="utf-8") as json_file:
            json.dump(response_data, json_file, ensure_ascii=False, indent=4)

        print(f"数据已成功写入creator_{num}_page_{pageNo}.json文件")
        if total_ > realGet:
            return 1, 0, [total_, realGet]
        else:
            return 1, 0, 1
    else:
        print(f"请求失败，状态码: {response.status_code}")
        return 0, response.status_code, 0


def task_read(excel_file):
    df = pd.read_excel(excel_file, sheet_name=0)

    column_gig_url = "data.userDetail.uuid"
    df1 = df[column_gig_url].dropna().reset_index(drop=True)

    return df1, len(df1)


if __name__ == "__main__":
    df1, df1_num = task_read(INPUT_FILE)
    fail_list_1 = []
    fail_list_2 = []

    t1 = time.time()
    for i in range(df1_num):
        try:
            print(f"第{i + 1}个任务开始")
            rs, msg, res = get_one(df1[i], i + 1, 1)
            if rs == 1:
                print("第1个页面获取成功")
                if res == 1:
                    print(f"第{i + 1}个任务结束")
                else:
                    total_, realGet = res[0], res[1]
                    realTotalGet = (total_ + 9) // 10
                    for b in range(2, realTotalGet + 1):
                        try:
                            rs, msg, res = get_one(df1[i], i + 1, b)
                            if rs == 1:
                                print(f"第{i + 1}个任务，第{b}页获取成功！")
                            else:
                                print(f"第{i + 1}个任务，第{b}页获取失败,原因：{msg}")
                        except:
                            print("重新获取中")
                            r1, m1, res1 = get_one(df1[i], i + 1, b)
                            if r1 == 1:
                                print(f"第{i + 1}个任务，第{b}页重新获取成功！")
                            else:
                                print(f"第{i + 1}个任务，第{b}页重新获取失败,原因：{msg}")
                                fail_list_2.append([i, b])
                                print(fail_list_2)

            else:
                print(f"第{i + 1}个任务失败,原因：{msg}")
                fail_list_1.append(i)
        except:
            print(f"第{i + 1}个任务失败")
            fail_list_1.append(i)
            print(fail_list_1)

        finally:
            time.sleep(random.uniform(0.4, 0.7))

            if time.time() - t1 > 60:
                time.sleep(10)
