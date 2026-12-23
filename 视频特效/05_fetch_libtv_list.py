"""从指定视频作者汇总表创建独立的 LibTV 批次。"""

import csv
import json
import random
import sys
import time
from collections import Counter
from io import BytesIO
from pathlib import Path

import pandas as pd
import requests

# 支持在仓库根目录或业务目录直接运行脚本。
REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import config

USER_UUID_COLUMN = "data.userDetail.uuid"
RESULT_FIELDS = [
    "Excel行号",
    "作者UUID",
    "状态",
    "作品总数",
    "应采页数",
    "成功页数",
    "保存条数",
    "失败页码",
    "失败原因",
]


def read_authors(excel_file):
    df = pd.read_excel(excel_file, sheet_name=0, dtype=str, keep_default_na=False)
    if USER_UUID_COLUMN not in df.columns:
        raise ValueError(f"Excel 缺少列：{USER_UUID_COLUMN}")
    return df[USER_UUID_COLUMN].tolist()


def create_session(auth):
    session = requests.Session()
    session.headers.update(
        {
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "Origin": "https://www.liblib.art",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36 Edg/156.0.0.0",
            "Token": auth[0],
            "Webid": auth[1],
        }
    )
    return session


def validate_response(payload, page, expected_total=None):
    if not isinstance(payload, dict):
        raise ValueError("响应不是 JSON 对象")
    if payload.get("code") != 0:
        raise ValueError(
            f"业务错误：code={payload.get('code')}，msg={str(payload.get('msg', ''))[:200]}，trace_id={payload.get('trace_id', '')}"
        )
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError("响应缺少有效的 data")
    total = data.get("total")
    items = data.get("list")
    if type(total) is not int or total < 0 or not isinstance(items, list):
        raise ValueError("响应的 total 或 list 格式异常")
    if not all(isinstance(item, dict) for item in items):
        raise ValueError("作品列表包含非对象数据")
    if expected_total is not None and total != expected_total:
        raise ValueError(
            f"采集期间作品总数发生变化：{expected_total} -> {total}，需重新完整采集该作者"
        )
    expected_count = min(10, max(total - (page - 1) * 10, 0))
    if len(items) != expected_count:
        raise ValueError(
            f"第 {page} 页数量异常：total={total}，应有 {expected_count} 条，实际 {len(items)} 条"
        )
    return total, items


def fetch_page(session, uuid, page, expected_total=None):
    error = ""
    for attempt in range(1, 4):  # 最多尝试 3 次，包含首次请求
        time.sleep(random.uniform(0.5, 0.8))
        try:
            url = f"https://api.liblib.tv/api/canvas/project/template/list?timestamp={int(time.time() * 1000)}"
            headers = {"Referer": f"https://www.liblib.art/userpage/{uuid}/publish/libtv"}
            body = {"page": page, "pageSize": 10, "uuid": uuid, "status": None, "type": 0}
            with session.post(url, headers=headers, json=body, timeout=(20, 30)) as response:
                if response.status_code in (401, 403):
                    raise PermissionError(
                        f"HTTP {response.status_code}，请检查 Token 或访问权限，已停止本批次采集"
                    )
                if response.status_code != 200:
                    raise ValueError(f"HTTP {response.status_code}")
                payload = response.json()
            validate_response(payload, page, expected_total)
            return payload, ""
        except (requests.RequestException, ValueError) as exc:
            error = str(exc)
            print(f"作者 {uuid}，第 {page} 页，第 {attempt}/3 次请求失败：{error}")
            if attempt < 3:
                time.sleep(3 * attempt)
    return None, error


def save_page(data_dir, uuid, page, payload):
    file_path = data_dir / f"creator_{uuid}_page_{page}.json"
    temporary_path = file_path.with_suffix(".json.tmp")
    with temporary_path.open("w", encoding="utf-8") as json_file:
        json.dump(payload, json_file, ensure_ascii=False, indent=4)
    temporary_path.replace(file_path)


def collect_author(session, uuid, data_dir, result):
    result["失败页码"] = "1"
    payload, error = fetch_page(session, uuid, 1)
    if payload is None:
        result.update({"状态": "失败", "失败页码": "1", "失败原因": error})
        return

    total = payload["data"]["total"]
    pages = max(1, (total + 9) // 10)
    result.update({"作品总数": total, "应采页数": pages})
    save_page(data_dir, uuid, 1, payload)
    result.update({"成功页数": 1, "保存条数": len(payload["data"]["list"]), "失败页码": ""})
    print(f"作者 {uuid}，第 1/{pages} 页已保存，共 {total} 条作品")
    if total == 0:
        result["状态"] = "无作品"
        return

    failed_pages = []
    errors = []
    for page in range(2, pages + 1):
        result["失败页码"] = ";".join(failed_pages + [str(page)])
        payload, error = fetch_page(session, uuid, page, total)
        if payload is None:
            failed_pages.append(str(page))
            errors.append(f"第 {page} 页：{error}")
            result.update(
                {
                    "状态": "部分失败",
                    "失败页码": ";".join(failed_pages),
                    "失败原因": "；".join(errors),
                }
            )
            continue
        save_page(data_dir, uuid, page, payload)
        result["成功页数"] += 1
        result["保存条数"] += len(payload["data"]["list"])
        result["失败页码"] = ";".join(failed_pages)
        print(f"作者 {uuid}，第 {page}/{pages} 页已保存")
    result["状态"] = "部分失败" if failed_pages else "完成"


def main(argv=None):
    args = config.input_args(argv)
    root, values = config.read_config()
    auth = config.credentials(values, "LIBTV")
    if args.batch:
        batch = config.open_batch(root / "LibTV", args.batch)
        if (batch / "author_results.csv").exists():
            raise FileExistsError(f"已有采集记录，不能覆盖：{batch}")
        authors = read_authors(batch / "author_profiles.xlsx")
    else:
        content = config.input_path(args.input).read_bytes()
        authors = read_authors(BytesIO(content))
        if not authors:
            raise ValueError("视频作者表为空")
        batch, _ = config.create_batch(root / "LibTV")
        (batch / "author_profiles.xlsx").write_bytes(content)

    data_dir = batch / "data"
    data_dir.mkdir(exist_ok=False)
    results_path = batch / "author_results.csv"
    counts = Counter()
    start_time = time.monotonic()
    print(f"输入共 {len(authors)} 行，输出目录：{batch}")

    try:
        with (
            create_session(auth) as session,
            results_path.open("w", encoding="utf-8-sig", newline="") as record_file,
        ):
            writer = csv.DictWriter(record_file, fieldnames=RESULT_FIELDS)
            writer.writeheader()
            record_file.flush()
            for index, value in enumerate(authors, start=2):
                uuid = "" if pd.isna(value) else str(value).strip()
                result = dict.fromkeys(RESULT_FIELDS, "")
                result.update({"Excel行号": index, "作者UUID": uuid, "成功页数": 0, "保存条数": 0})
                stop_batch = False
                try:
                    if not uuid:
                        result["状态"] = "UUID为空"
                    elif len(uuid) != 32 or any(
                        char not in "0123456789abcdefABCDEF" for char in uuid
                    ):
                        result.update(
                            {
                                "状态": "失败",
                                "失败原因": "作者 UUID 应为 32 位十六进制字符串，已跳过请求",
                            }
                        )
                    else:
                        print(f"第 {index - 1}/{len(authors)} 个作者：{uuid}")
                        collect_author(session, uuid, data_dir, result)
                except KeyboardInterrupt:
                    result["状态"] = "部分失败" if result["成功页数"] else "失败"
                    result["失败原因"] = "；".join(
                        filter(None, [result["失败原因"], "用户中断，采集未完成"])
                    )
                    raise
                except (PermissionError, OSError) as exc:
                    result["状态"] = "部分失败" if result["成功页数"] else "失败"
                    result["失败原因"] = "；".join(filter(None, [result["失败原因"], str(exc)]))
                    stop_batch = True
                finally:
                    writer.writerow(result)
                    record_file.flush()
                    counts[result["状态"]] += 1
                    print(f"作者结果：{result['状态']} {result['失败原因']}")
                if stop_batch:
                    print("本批次提前停止，剩余输入行尚未处理。")
                    break
    except KeyboardInterrupt:
        print("采集已中断，已保存的数据和记录保留。")
    finally:
        processed = sum(counts.values())
        print("\n========== LibTV 采集结束 ==========")
        print(f"输入行数：{len(authors)}，已处理：{processed}，未处理：{len(authors) - processed}")
        print(f"有作品且采集完成的作者数量：{counts['完成']}")
        print(f"无 LibTV 作品的作者数量：{counts['无作品']}")
        print(f"UUID 为空的行数：{counts['UUID为空']}")
        print(f"部分失败作者数量：{counts['部分失败']}，失败作者数量：{counts['失败']}")
        print(f"耗时：{(time.monotonic() - start_time) / 60:.2f} 分钟")
        print(f"采集记录：{results_path}")


if __name__ == "__main__":
    raise SystemExit(config.run(main))
