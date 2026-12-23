"""采集指定批次的作者模型列表。"""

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


def get_one(userUuid, num, pageNo, output_dir, auth):
    # 转换为Unix时间戳（毫秒）
    timestamp_milliseconds = int(time.time() * 1000)

    url = f"https://api2.liblib.art/api/www/model/list?timestamp={timestamp_milliseconds}"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.liblib.art",
        "Referer": f"https://www.liblib.art/userpage/{userUuid}/publish/model",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
        "Sec-Ch-Ua": '"Not.A/Brand";v="8", "Chromium";v="156", "Microsoft Edge";v="156"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site",
        "Token": auth[0],
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36 Edg/156.0.0.0",
        "Webid": auth[1],
    }

    # 请求体
    data_ = {
        "pageNo": pageNo,
        "pageSize": 10,
        "uuid": userUuid,
        "status": -2,
        "type": 0,
        "modelType4Search": "all",
    }

    # 发送POST请求
    response = requests.post(url, headers=headers, json=data_, timeout=(20, 30))

    # 检查响应状态码
    if response.status_code == 200:
        # 获取JSON响应内容
        response_data = response.json()
        total_ = response_data["data"]["total"]
        realGet = len(response_data["data"]["list"])
        # 将响应数据写入JSON文件
        file_path = os.path.join(output_dir, f"creator_{num}_page_{pageNo}.json")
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


def task_read(excel_name):
    # 读取 Excel 文件
    file_path = excel_name
    sheet_name = "Sheet1"
    df = pd.read_excel(file_path, sheet_name=sheet_name)

    # 选择一列数据
    column_gig_url = "data.userDetail.uuid"
    df1 = df[column_gig_url]

    return df1, df1.count()


def main(argv=None):
    batch, values = config.existing_batch("图片模型", argv)
    auth = config.credentials(values, "LIBLIB")
    df1, df1_num = task_read(config.author_excel(batch))
    output_dir = batch / "webui模型"
    output_dir.mkdir(exist_ok=True)
    fail_list_1 = []
    fail_list_2 = []
    t1 = time.time()

    for i in range(df1_num):
        try:
            print(f"第{i + 1}个任务开始")
            rs, msg, res = get_one(df1[i], i + 1, 1, output_dir, auth)
            if rs == 1:
                print("第1个页面获取成功")
                if res == 1:
                    print(f"第{i + 1}个任务结束")
                else:
                    total_, realGet = res[0], res[1]
                    realTotalGet = (total_ + 9) // 10
                    for b in range(2, realTotalGet + 1):
                        try:
                            rs, msg, res = get_one(df1[i], i + 1, b, output_dir, auth)
                            if rs == 1:
                                print(f"第{i + 1}个任务，第{b}页获取成功！")
                            else:
                                print(f"第{i + 1}个任务，第{b}页获取失败,原因：{msg}")
                        except:
                            print("重新获取中")
                            r1, m1, res1 = get_one(df1[i], i + 1, b, output_dir, auth)
                            if r1 == 1:
                                print(f"第{i + 1}个任务，第{b}页重新获取成功！")
                            else:
                                print(f"第{i + 1}个任务，第{b}页重新获取失败,原因：{msg}")
                                fail_list_2.append([i, b])
                                print(fail_list_2)

            else:
                print(f"第{i + 1}个任务失败,原因：{msg}")
                fail_list_1.append(i)
        except Exception as e:
            print(f"第{i + 1}个任务失败：", str(e)[:200])
            fail_list_1.append(i)
            print(fail_list_1)
        finally:
            time.sleep(random.uniform(0.3, 0.8))

            if time.time() - t1 > 180:
                time.sleep(25)
                t1 = time.time()


if __name__ == "__main__":
    raise SystemExit(config.run(main))
