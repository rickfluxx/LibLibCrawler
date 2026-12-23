import argparse
import json
import os
import sys
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from io import BytesIO
from pathlib import Path

import pandas as pd
import requests

# 支持在仓库根目录或业务目录直接运行脚本。
REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import config

# ============ 测试开关 ============
# True: 使用修复后的终止逻辑（严格终止）
# False: 使用原有终止逻辑（可能存在漏洞但数据量大）
USE_STRICT_STOP_LOGIC = False  # 修改这里切换逻辑

# ============ 策略配置 ============
STRATEGY_DEEP_COVERAGE = {
    "name": "深度覆盖策略",
    "description": "最热排序 + 全时间 + 逐个遍历图片类型，最大化作者覆盖",
    "sort": 2,  # 最热
    "periods": ["day", "week", "month", "year", "all"],
    "dimension": "types",  # 使用 types 维度
    "dimension_values": [
        30,
        37,
        39,
        40,
        19,
        50,
        51,
        53,
        52,
        31,
        3,
        11,
        12,
        23,
        8,
        10,
        22,
        41,
        1,
        26,
        42,
        2,
        7,
        20,
        16,
        15,
        14,
        21,
    ],
    "max_pages_per_strategy": 1000,
    "concurrency": 5,
}

STRATEGY_DAILY_UPDATE = {
    "name": "日常增量策略",
    "description": "最新排序 + 月度 + 逐个遍历模型类型，快速获取新内容",
    "sort": 1,  # 最新
    "periods": ["month"],
    "dimension": "models",  # 使用 models 维度
    "dimension_values": [1, 2, 3, 6, 5, 21, 4, 7, 8, 9, 10],
    "max_pages_per_strategy": 500,
    "concurrency": 5,
}


def update_author_excel(collected_authors, new_excel_path, existing_uuids):
    """
    将本次爬取的作者与总表对比，追加新作者到新的Excel文件
    通过 userUuid 进行去重判断
    新文件以批次月份命名，如：all_models_userUuid_202501.xlsx
    """
    print(f"\n{'=' * 70}")
    print("📝 开始更新作者总表...")

    if not collected_authors:
        print("⚠️ 本次没有收集到任何作者信息")
        return

    # 将收集的作者转为 DataFrame
    new_authors_df = pd.DataFrame(collected_authors)
    print(f"📊 本次爬取共收集 {len(new_authors_df)} 条作者记录")

    # 先对本次收集的作者按 userUuid 去重
    new_authors_df = new_authors_df.drop_duplicates(subset=["userUuid"], keep="first")
    print(f"📊 去重后本次收集 {len(new_authors_df)} 个不重复作者")

    # 筛选出不在总表中的新作者
    new_authors_df["userUuid_str"] = new_authors_df["userUuid"].astype(str)
    truly_new = new_authors_df[~new_authors_df["userUuid_str"].isin(existing_uuids)]
    truly_new = truly_new.drop(columns=["userUuid_str"])

    print(f"🆕 发现 {len(truly_new)} 个新作者（不在总表中）")

    if len(truly_new) > 0:
        # 确保列顺序一致
        columns_order = ["id", "uuid", "name", "userId", "nickname", "userUuid", "tagsLabel"]
        truly_new = truly_new.reindex(columns=columns_order)

        # 保存到新的月份文件
        try:
            truly_new.to_excel(new_excel_path, index=False)
            print(f"✅ 新作者数据保存成功！")
            print(f"   - 新增记录: {len(truly_new)}")
            print(f"   - 保存位置: {new_excel_path}")
        except Exception as e:
            print(f"❌ 保存失败: {e}")
    else:
        print("ℹ️ 没有新作者需要保存")

    print(f"{'=' * 70}\n")


def crawl_image_models(batch, auth, existing_uuids, strategy_config=None):
    """
    主爬虫函数，支持策略配置
    :param strategy_config: 策略配置字典，如果为None则使用默认策略
    """
    global USE_STRICT_STOP_LOGIC

    # 如果没有指定策略，使用日常增量策略作为默认
    if strategy_config is None:
        strategy_config = STRATEGY_DAILY_UPDATE

    # 接口地址 (更新为模型广场的信息流接口)
    base_url = "https://api2.liblib.art/api/www/model/feed/stream"

    # 创建保存数据的文件夹
    strategy = "deep" if strategy_config["dimension"] == "types" else "daily"
    save_dir = batch / strategy / "liblib_image_json"
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)
        print(f"已创建文件夹: {save_dir}")

    token, webid = auth
    request_id = str(uuid.uuid4())

    # 构造请求头（注意：Token 可能需要更新）
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=UTF-8",
        # 使用 Bearer 授权头，如果接口使用其他形式请相应调整
        "Authorization": f"Bearer {token}",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://liblib.art/",
        "Origin": "https://liblib.art",
    }

    session_timestamp = int(time.time() * 1000)
    static_url = f"{base_url}?timestamp={session_timestamp}"
    headers["path"] = f"/api/www/model/feed/stream?timestamp={session_timestamp}"

    # 实时去重集合
    seen_models = set()  # (uuid, versionUuid)
    seen_authors = set()  # userUuid

    # 全局统计
    total_new_models = 0
    total_new_authors = 0

    # 收集所有作者信息（用于更新总表）
    collected_authors = []

    # 从策略中读取配置
    sort_val = strategy_config["sort"]
    periods = strategy_config["periods"]
    dimension = strategy_config["dimension"]
    dimension_values = strategy_config["dimension_values"]
    max_pages_per_strategy = strategy_config["max_pages_per_strategy"]
    concurrency = strategy_config["concurrency"]

    page_size = 30

    # 自适应参数
    new_data_rate_threshold_low = 0.05

    def fetch_page(page_no: int, period: str, sort_val: int, models_list: list, types_list: list):
        """
        获取单页数据
        :param models_list: 模型类型列表（可以是多个）
        :param types_list: 图片类型列表（可以是多个）
        """
        payload = {
            "cid": webid,
            "followed": 0,
            "isHome": True,
            "liked": 0,
            "modelLicense": [],
            "modelUsage": [],
            "models": models_list,
            "page": page_no,
            "pageSize": page_size,
            "periodTime": [period],
            "requestId": request_id,
            "sort": sort_val,
            "tagIds": [],
            "templateType": None,
            "types": types_list,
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
            filename = f"liblib_{strategy_name}_page_{page_no}.json"
            page_filename = os.path.join(save_dir, filename)
            with open(page_filename, "w", encoding="utf-8") as f:
                json.dump(new_models, f, ensure_ascii=False, indent=4)

        new_rate = new_model_count / len(items) if items else 0
        return new_model_count, new_author_count, new_rate

    def crawl_strategy(period: str, models_list: list, types_list: list, strategy_label: str):
        """
        爬取单个策略组合
        :param models_list: 模型类型列表
        :param types_list: 图片类型列表
        :param strategy_label: 策略标签（用于文件名）
        """
        strategy_name = f"{strategy_label}_{period}_sort{sort_val}"
        executor = ThreadPoolExecutor(max_workers=concurrency)
        pending = {}
        next_page = 1
        consecutive_low_rate = 0
        should_stop = False

        try:
            while next_page <= max_pages_per_strategy:
                if USE_STRICT_STOP_LOGIC and should_stop:
                    break

                while len(pending) < concurrency and next_page <= max_pages_per_strategy:
                    if USE_STRICT_STOP_LOGIC and should_stop:
                        break
                    future = executor.submit(
                        fetch_page, next_page, period, sort_val, models_list, types_list
                    )
                    pending[future] = next_page
                    next_page += 1

                if not pending:
                    break

                done, _ = wait(pending.keys(), return_when=FIRST_COMPLETED)

                for future in list(done):
                    result = future.result()
                    pending.pop(future, None)
                    page_no = result["page"]

                    if result["error"]:
                        consecutive_low_rate += 1
                        if consecutive_low_rate >= 5:
                            print(f"  [{strategy_name}] 连续失败过多，提前终止")
                            if USE_STRICT_STOP_LOGIC:
                                should_stop = True
                            else:
                                pending.clear()
                            break
                        continue

                    items = result["items"] or []
                    if not items:
                        consecutive_low_rate += 1
                        if consecutive_low_rate >= 3:
                            print(f"  [{strategy_name}] 连续空页，提前终止")
                            if USE_STRICT_STOP_LOGIC:
                                should_stop = True
                            else:
                                pending.clear()
                            break
                        continue

                    new_models, new_authors, new_rate = process_items(items, page_no, strategy_name)
                    print(
                        f"  [{strategy_name}] 第{page_no}页: 总{len(items)} | 新模型{new_models} | 新作者{new_authors} | 新率{new_rate:.1%}"
                    )

                    # 自适应提前终止
                    if new_rate < new_data_rate_threshold_low:
                        consecutive_low_rate += 1
                        if consecutive_low_rate >= 2:
                            print(f"  [{strategy_name}] 新数据率过低({new_rate:.1%})，提前终止")
                            if USE_STRICT_STOP_LOGIC:
                                should_stop = True
                            else:
                                pending.clear()
                            break
                    else:
                        consecutive_low_rate = 0

                # 严格模式下：终止时清空待处理任务
                if USE_STRICT_STOP_LOGIC and should_stop:
                    for f in pending:
                        f.cancel()
                    pending.clear()
                    break

                time.sleep(0.2)

        finally:
            executor.shutdown(wait=False)

    # ============ 主循环 ============
    print(f"\n{'=' * 70}")
    print(f"🚀 执行策略: {strategy_config['name']}")
    print(f"📝 策略说明: {strategy_config['description']}")
    print(f"📌 排序方式: {'最新' if sort_val == 1 else '最热' if sort_val == 2 else '推荐'}")
    print(f"📌 时间周期: {', '.join(periods)}")
    print(f"📌 遍历维度: {dimension} ({len(dimension_values)} 个值)")
    print(f"📌 终止逻辑: {'严格模式' if USE_STRICT_STOP_LOGIC else '宽松模式'}")
    print(f"{'=' * 70}\n")

    # 逐个遍历模式
    total_strategies = len(dimension_values) * len(periods)
    current_strategy = 0

    for dim_val in dimension_values:
        for period in periods:
            current_strategy += 1

            if dimension == "types":
                models_list = []
                types_list = [dim_val]
                label = f"type_{dim_val}"
            else:  # dimension == "models"
                models_list = [dim_val]
                types_list = []
                label = f"model_{dim_val}"

            print(
                f"\n[{current_strategy}/{total_strategies}] {label} | 时间:{period} | 已收集: {total_new_models} 模型, {total_new_authors} 作者"
            )
            crawl_strategy(period, models_list, types_list, label)

    print(f"\n{'=' * 70}")
    print(f"🎉 爬取完成！")
    print(f"📊 总计: {total_new_models} 个不重复模型")
    print(f"👥 总计: {total_new_authors} 个不重复作者")
    print(f"💾 数据保存在: {save_dir}")
    print(f"{'=' * 70}")

    # 更新作者总表
    output = batch / strategy / f"all_models_userUuid_{batch.name[:6]}.xlsx"
    update_author_excel(collected_authors, output, existing_uuids)


def main(argv=None):
    parser = argparse.ArgumentParser(description="发现图片作者，可使用历史主表排除已有作者")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--input", type=Path, help="可选的历史作者主表")
    source.add_argument("--batch", help="打开原批次并沿用其历史主表")
    args = parser.parse_args(argv)
    root, values = config.read_config()
    auth = config.credentials(values, "LIBLIB")
    module = root / "初始表" / "图片模型"
    batch = config.open_batch(module, args.batch) if args.batch else None

    content = None
    if args.input:
        content = config.input_path(args.input).read_bytes()
    elif batch and (batch / "authors_master.xlsx").is_file():
        content = (batch / "authors_master.xlsx").read_bytes()

    existing = set()
    if content is not None:
        existing = set(pd.read_excel(BytesIO(content))["userUuid"].dropna().astype(str))

    print("=" * 70)
    print("🤖 LibLib AI 爬虫系统")
    print("=" * 70)
    print("\n请选择爬虫策略：")
    print("1. 深度覆盖策略 - 最热排序 + 全时间 + 全类型 (最大化作者覆盖)")
    print("2. 日常增量策略 - 最新排序 + 月度 + 主要模型 (快速获取新内容)")
    print("=" * 70)

    choice = input("\n请输入策略编号 (1/2，默认为2): ").strip()

    if choice == "1":
        selected_strategy = STRATEGY_DEEP_COVERAGE
    else:
        selected_strategy = STRATEGY_DAILY_UPDATE

    if batch is None:
        batch, _ = config.create_batch(module)
        if content is not None:
            (batch / "authors_master.xlsx").write_bytes(content)
    crawl_image_models(batch, auth, existing, selected_strategy)

    # 询问是否启动深度挖掘
    print("\n" + "=" * 70)
    response = input("是否启动深度挖虫？这将通过作者和标签网络发现更多隐藏模型 (y/n): ")

    if response.lower() == "y":
        try:
            from crawl_liblib_deep_mining import DeepMiningCrawler

            crawler = DeepMiningCrawler()
            crawler.start_mining(seed_limit=200, max_authors=1000, max_tags=300)
        except Exception as e:
            print(f"深度挖掘启动失败: {e}")


if __name__ == "__main__":
    raise SystemExit(config.run(main))
