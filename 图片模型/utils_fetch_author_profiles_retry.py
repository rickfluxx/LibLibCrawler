"""根据 failures.log 补爬作者资料，保留已存在的有效结果。"""

import json
import random
import re
import sys
import time
from pathlib import Path

import requests

# 支持在仓库根目录或业务目录直接运行脚本。
REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import config

HEADERS = {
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
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36 Edg/147.0.0.0",
}
FAILURE_PATTERN = re.compile(r"^UUID: ([0-9a-fA-F]{32}), Number: (\d+), Status Code: (\d+)$")


def read_failed_tasks(log_file):
    tasks = {}
    if not log_file.exists():
        return []
    for line_number, line in enumerate(log_file.read_text(encoding="utf-8").splitlines(), 1):
        match = FAILURE_PATTERN.fullmatch(line.strip())
        if not match:
            raise ValueError(f"failures.log 第 {line_number} 行格式不符合预期: {line}")
        uuid, number, _ = match.groups()
        number = int(number)
        if number in tasks and tasks[number] != uuid:
            raise ValueError(f"编号 {number} 对应多个 UUID，请先核对失败日志")
        tasks[number] = uuid
    return list(tasks.items())


def has_valid_result(path):
    if not path.is_file():
        return False
    try:
        with path.open("r", encoding="utf-8") as file:
            json.load(file)
        return True
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False


def main(argv=None):
    batch, values = config.existing_batch("图片模型", argv)
    output_dir = batch / "全部模型作者"
    tasks = read_failed_tasks(batch / "failures.log")
    pending = [
        (number, uuid)
        for number, uuid in tasks
        if not has_valid_result(output_dir / f"model_author_{number}.json")
    ]
    print(
        f"失败日志 {len(tasks)} 条去重记录，已有有效结果 {len(tasks) - len(pending)} 条，待补爬 {len(pending)} 条；结果目录：{output_dir}"
    )
    if not pending:
        return 0

    token, webid = config.credentials(values, "LIBLIB")
    headers = {**HEADERS, "Token": token, "Webid": webid}
    config.log_stage(batch, f"图片作者补采，待处理 {len(pending)} 条")
    output_dir.mkdir(parents=True, exist_ok=True)
    succeeded = 0
    failed = 0
    for index, (number, uuid) in enumerate(pending, 1):
        url = f"https://www.liblib.art/api/www/user/getPersonInfo/{uuid}?{int(time.time() * 1000)}"
        try:
            response = requests.post(url, headers=headers, json={}, timeout=(10, 30))
            if response.status_code != 200:
                failed += 1
                print(f"[{index}/{len(pending)}] 编号 {number} 失败：HTTP {response.status_code}")
                if response.status_code == 405:
                    print("遇到 HTTP 405，停止补爬。请先核对接口地址和请求方法。")
                    break
            else:
                data = response.json()
                with (output_dir / f"model_author_{number}.json").open(
                    "w", encoding="utf-8"
                ) as file:
                    json.dump(data, file, ensure_ascii=False, indent=4)
                succeeded += 1
                print(f"[{index}/{len(pending)}] 编号 {number} 成功")
        except Exception as error:
            failed += 1
            print(f"[{index}/{len(pending)}] 编号 {number} 异常：{error}")
        if index < len(pending):
            time.sleep(random.uniform(0.5, 0.9))

    print(
        f"本次成功 {succeeded} 条，失败 {failed} 条，未请求 {len(pending) - succeeded - failed} 条；原 failures.log 未修改。"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(config.run(main))
