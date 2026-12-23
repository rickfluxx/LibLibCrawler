"""
LibLib 视频模型爬虫
功能：爬取整个视频特效板块的数据（不限“精选”标签）
API：https://api2.liblib.art/api/www/model/video/stream
分类维度：types（视频模型类型）
"""

import argparse
import json
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

# 支持在仓库根目录或业务目录直接运行脚本。
REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import config


def update_author_excel(collected_authors, batch):
    """
    将本次爬取的作者与本批次上一次运行结果对比，
    按 userUuid 去重后追加到本批次 Excel。

    本批次第一次运行时，没有上一次结果，直接保存。
    """
    print("📝 开始更新视频作者总表...")

    if not collected_authors:
        print("⚠️ 本次没有收集到任何作者信息")
        return

    # 生成本批次文件名
    folder = batch / "update"
    folder.mkdir(exist_ok=True)
    new_excel_path = folder / f"all_video_userUuid_{batch.name[:6]}.xlsx"

    new_authors_df = pd.DataFrame(collected_authors)
    print(f"📊 本次爬取共收集 {len(new_authors_df)} 条作者记录")

    # 本次运行内部先按 userUuid 去重
    new_authors_df = new_authors_df.drop_duplicates(subset=["userUuid"], keep="first")
    print(f"📊 去重后本次收集 {len(new_authors_df)} 个不重复作者")

    # 读取本批次上一次运行结果
    if os.path.exists(new_excel_path):
        try:
            existing_df = pd.read_excel(new_excel_path)
            existing_uuids = set(existing_df["userUuid"].dropna().astype(str).tolist())

            print(
                f"本批次上次结果：{len(existing_df)} 条记录，{len(existing_uuids)} 个不重复 userUuid"
            )

        except Exception as e:
            print(f"❌ 读取上一次运行结果失败: {e}")
            print("⚠️ 为避免覆盖已有数据，本次停止更新 Excel")
            return
    else:
        print("本批次第一次运行，跳过与上一次结果的对比")

        existing_df = pd.DataFrame()
        existing_uuids = set()

    # 筛选新作者
    new_authors_df["userUuid_str"] = new_authors_df["userUuid"].astype(str)
    truly_new = new_authors_df[~new_authors_df["userUuid"].astype(str).isin(existing_uuids)]
    print(f"🆕 本次发现 {len(truly_new)} 个新增作者")

    columns_order = ["id", "uuid", "name", "userId", "nickname", "userUuid", "tagsLabel"]
    truly_new = truly_new.reindex(columns=columns_order)

    if existing_df.empty:
        result_df = truly_new
    elif len(truly_new) > 0:
        existing_df = existing_df.reindex(columns=columns_order)

        result_df = pd.concat([existing_df, truly_new], ignore_index=True)

        # 保险：再次按 userUuid 去重
        result_df = result_df.drop_duplicates(subset=["userUuid"], keep="first")
    else:
        result_df = existing_df

    try:
        result_df.to_excel(new_excel_path, index=False)

        print("✅ 作者数据更新成功！")
        print(f"   - 本次新增: {len(truly_new)}")
        print(f"   - 本批次累计: {len(result_df)}")
        print(f"   - 保存位置: {new_excel_path}")

    except Exception as e:
        print(f"❌ 保存失败: {e}")


def crawl_video_models(batch, auth):
    """
    爬取视频模型广场数据
    """
    # 接口地址（视频模型专用）
    base_url = "https://api2.liblib.art/api/www/model/video/stream"

    # 创建保存数据的文件夹
    save_dir = batch / "full_section" / "liblib_video_json"
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)

    token, webid = auth

    # 生成一个固定的 requestId 用于本次会话
    request_id = str(uuid.uuid4())

    # 构造请求头
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=UTF-8",
        "Token": token,
        "Webid": webid,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
        "Referer": "https://www.liblib.art/",
        "Origin": "https://www.liblib.art",
    }

    session_timestamp = int(time.time() * 1000)
    static_url = f"{base_url}?timestamp={session_timestamp}"

    # 实时去重集合
    seen_models = set()  # (uuid, versionUuid)
    seen_authors = set()  # userUuid

    # 全局统计
    total_new_models = 0
    total_new_authors = 0

    # 收集所有作者信息（用于更新总表）
    collected_authors = []

    # ============ 维度：types × periodTime ============
    # 视频模型类型列表（通过 types 字段）
    target_types = [56, 44, 35, 25, 34, 47, 38, 33, 32, 36, 24, 17, 18, 45, 48, 58]

    # 时间周期（所有类型都遍历全部时间周期）
    all_periods = ["day", "week", "month", "year", "all"]

    # 不限制标签：抓取整个视频特效板块，而不是只抓“精选”标签
    fixed_tag_ids = []

    # 固定排序为"推荐"
    fixed_sort_val = 0  # 0=推荐

    concurrency = 5
    page_size = 30
    # 单策略页数上限
    max_pages_per_strategy = 1000

    def fetch_page(page_no: int, period: str, sort_val: int, type_id: int):
        """请求单页数据"""
        payload = {
            "cid": webid,
            "followed": 0,
            "isHome": True,
            "liked": 0,
            "modelLicense": [],
            "modelUsage": [],
            "models": [],  # 视频接口不使用 models
            "page": page_no,
            "pageSize": page_size,
            "periodTime": [period],
            "requestId": request_id,
            "sort": sort_val,
            "tagIds": fixed_tag_ids,
            "templateType": None,
            "types": [type_id],  # 使用 types 进行分类
            "vipType": [],
        }
        try:
            resp = requests.post(static_url, headers=headers, json=payload, timeout=15)
            if resp.status_code != 200:
                return {"page": page_no, "items": None, "error": f"HTTP {resp.status_code}"}
            data = resp.json()
            if data.get("code") != 0:
                return {"page": page_no, "items": None, "error": data.get("msg") or "接口返回异常"}
            resp_data = data.get("data") or {}
            if isinstance(resp_data, dict):
                items = (
                    resp_data.get("data") or resp_data.get("list") or resp_data.get("records") or []
                )
            elif isinstance(resp_data, list):
                items = resp_data
            else:
                items = []
            return {"page": page_no, "items": items, "error": None}
        except Exception as exc:
            return {"page": page_no, "items": None, "error": str(exc)}

    def process_items(items, page_no, strategy_name):
        """处理并去重数据"""
        nonlocal total_new_models, total_new_authors, collected_authors

        new_models = []
        new_model_count = 0
        new_author_count = 0

        for item in items:
            model_key = (item.get("uuid"), item.get("versionUuid"))
            author_key = item.get("userUuid")

            is_new_model = model_key not in seen_models
            is_new_author = author_key and author_key not in seen_authors

            if is_new_model:
                seen_models.add(model_key)
                new_models.append(item)
                new_model_count += 1

            if is_new_author:
                seen_authors.add(author_key)
                new_author_count += 1

                # 收集作者信息用于更新总表
                author_info = {
                    "id": item.get("id"),
                    "uuid": item.get("uuid"),
                    "name": item.get("name"),
                    "userId": item.get("userId"),
                    "nickname": item.get("nickname"),
                    "userUuid": author_key,
                    "tagsLabel": item.get("tagsLabel"),
                }
                collected_authors.append(author_info)

        total_new_models += new_model_count
        total_new_authors += new_author_count

        # 保存新数据
        if new_models:
            filename = f"liblib_video_{strategy_name}_page_{page_no}.json"
            page_filename = os.path.join(save_dir, filename)
            with open(page_filename, "w", encoding="utf-8") as f:
                json.dump(new_models, f, ensure_ascii=False, indent=4)

        new_rate = new_model_count / len(items) if items else 0
        return new_model_count, new_author_count, new_rate

    def crawl_strategy(period: str, type_id: int):
        """并发批量请求单个 period + type_id 策略，并严格按页码顺序处理结果。"""
        strategy_name = f"types_{type_id}_{period}"
        consecutive_empty_pages = 0
        consecutive_errors = 0
        empty_page_stop_count = 5
        error_stop_count = 5
        next_page = 1
        stop_reason = "达到最大页数"

        print(f"\n▶ 开始策略：{strategy_name}")

        with ThreadPoolExecutor(max_workers=concurrency) as executor:
            while next_page <= max_pages_per_strategy:
                batch_pages = list(
                    range(next_page, min(next_page + concurrency, max_pages_per_strategy + 1))
                )
                futures = {
                    page_no: executor.submit(fetch_page, page_no, period, fixed_sort_val, type_id)
                    for page_no in batch_pages
                }
                should_stop = False

                for page_no in batch_pages:
                    try:
                        result = futures[page_no].result()
                    except Exception as exc:
                        result = {"page": page_no, "items": None, "error": str(exc)}

                    page_no = result["page"]

                    if result["error"]:
                        consecutive_errors += 1
                        consecutive_empty_pages = 0
                        print(
                            f"  ❌ [{strategy_name}] 第{page_no}页请求失败: {result['error']} ({consecutive_errors}/{error_stop_count})"
                        )
                        if consecutive_errors >= error_stop_count:
                            stop_reason = f"连续 {error_stop_count} 次请求失败"
                            should_stop = True
                            break
                        continue

                    consecutive_errors = 0
                    items = result["items"] or []
                    if not items:
                        consecutive_empty_pages += 1
                        print(
                            f"  ⚪ [{strategy_name}] 第{page_no}页：空页 ({consecutive_empty_pages}/{empty_page_stop_count})"
                        )
                        if consecutive_empty_pages >= empty_page_stop_count:
                            stop_reason = f"连续 {empty_page_stop_count} 个空页"
                            should_stop = True
                            break
                        continue

                    consecutive_empty_pages = 0
                    new_models, new_authors, new_rate = process_items(items, page_no, strategy_name)
                    print(
                        f"  [{strategy_name}] 第{page_no}页: 总{len(items)} | 新模型{new_models} | 新作者{new_authors} | 新率{new_rate:.1%}"
                    )

                if should_stop:
                    break

                next_page += len(batch_pages)
                time.sleep(0.2)

        print(f"  📌 [{strategy_name}] 停止原因：{stop_reason}")

    # ============ 主循环：types × periodTime ============
    print(f"\n{'=' * 70}")
    print("🎬 LibLib 视频模型爬虫")
    print("🚀 维度：types × periodTime（排序固定：推荐）")
    print("📌 停止条件：连续5个空页、连续5次请求失败或达到单策略最大页数")
    print(f"{'=' * 70}\n")

    total_strategies = len(target_types) * len(all_periods)

    current_strategy = 0
    for type_id in target_types:
        for period in all_periods:
            current_strategy += 1
            print(
                f"\n[{current_strategy}/{total_strategies}] 类型:{type_id} | 时间:{period} | 已收集: {total_new_models} 模型, {total_new_authors} 作者"
            )
            crawl_strategy(period, type_id)

    print(f"\n{'=' * 70}")
    print(f"🎉 视频模型爬取完成！")
    print(f"📊 总计: {total_new_models} 个不重复模型")
    print(f"👥 总计: {total_new_authors} 个不重复作者")
    print(f"💾 数据保存在: {save_dir}")
    print(f"{'=' * 70}")

    # 更新作者总表
    update_author_excel(collected_authors, batch)


def main(argv=None):
    parser = argparse.ArgumentParser(description="采集视频初始表")
    parser.add_argument("--batch", help="在已有视频初始表批次中运行此策略")
    args = parser.parse_args(argv)
    root, values = config.read_config()
    auth = config.credentials(values, "LIBLIB")
    module = root / "初始表" / "视频特效"
    if args.batch:
        batch = config.open_batch(module, args.batch)
    else:
        batch, _ = config.create_batch(module)
    crawl_video_models(batch, auth)


if __name__ == "__main__":
    raise SystemExit(config.run(main))
