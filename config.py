"""共享配置与批次目录。只有新建批次时读取本地时钟。"""

import argparse
import re
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

from dotenv import dotenv_values

REPO = Path(__file__).resolve().parent


def read_config():
    values = dotenv_values(REPO / ".env", interpolate=False, encoding="utf-8-sig")
    root = (values.get("DATA_ROOT") or "").strip()
    if not root:
        raise ValueError("请在源码根目录的 .env 中配置 DATA_ROOT")
    data = (REPO / root).resolve()
    if data.is_relative_to(REPO) or "历史快照" in data.parts:
        raise ValueError("DATA_ROOT 应位于源码和历史快照之外")
    return data, values


def credentials(values, group):
    token = (values.get(f"{group}_TOKEN") or "").strip()
    webid = (values.get(f"{group}_WEBID") or "").strip()
    if not token or not webid:
        raise ValueError(f"{group} 缺少 Token 或 Webid，请检查 .env")
    if not all(v.isascii() and v.isprintable() for v in (token, webid)):
        raise ValueError(f"{group} 认证字段应为可打印的 ASCII 字符")
    return token, webid


def create_batch(module_dir):
    created = datetime.now().astimezone()
    batch = module_dir / created.strftime("%Y%m%d")
    try:
        batch.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        raise FileExistsError(f"批次已存在：{batch}，继续时请指定 --batch {batch.name}") from None
    timestamp = created.isoformat(timespec="seconds")
    with (batch / "run.log").open("x", encoding="utf-8") as log:
        log.write(f"{timestamp} 创建批次 {batch.name}\n")
    print(f"新建批次：{batch}（{timestamp}）")
    return batch, created


def open_batch(module_dir, name):
    if not isinstance(name, str) or not re.fullmatch(r"[0-9]{8}", name):
        raise ValueError("批次应为八位日期 YYYYMMDD")
    try:
        datetime.strptime(name, "%Y%m%d")
    except ValueError:
        raise ValueError(f"无效批次日期：{name}") from None
    batch = module_dir / name
    if not batch.is_dir() or batch.resolve().parent != module_dir.resolve():
        raise FileNotFoundError(f"找不到指定批次目录：{batch}")
    print(f"打开批次：{batch}")
    return batch


def log_stage(batch, stage):
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    with (batch / "run.log").open("a", encoding="utf-8") as log:
        log.write(f"{timestamp} {stage}\n")


def author_progress(batch, *, video=False):
    date = datetime.strptime(batch.name, "%Y%m%d").strftime("%Y.%m.%d")
    prefix = "progress_video_author" if video else "progress_author"
    return batch / f"{prefix}_{date}.txt"


def author_excel(batch, *, video=False):
    month = datetime.strptime(batch.name, "%Y%m%d").strftime("%Y.%m")
    if video:
        return batch / f"{month}_视频作者数据.xlsx"
    return batch / "作者" / f"{month}_作者数据.xlsx"


def input_path(path):
    """命令行输入文件的相对路径也从仓库根目录解析。"""
    source = (REPO / path).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"找不到输入文件：{source}")
    return source


def existing_batch(module, argv=None):
    parser = argparse.ArgumentParser(description="在已有批次中运行当前阶段")
    parser.add_argument("--batch", required=True, help="原批次目录名 YYYYMMDD")
    name = parser.parse_args(argv).batch
    root, values = read_config()
    return open_batch(root / module, name), values


def input_args(argv=None):
    parser = argparse.ArgumentParser(description="指定名单新建批次，或继续已有批次")
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--input", type=Path, help="新建时使用的 Excel，路径相对于仓库根目录")
    choice.add_argument("--batch", help="已有批次目录名 YYYYMMDD，沿用批次中的名单")
    return parser.parse_args(argv)


def author_batch(module_dir, args, read_authors, *, video=False):
    """先检查名单，再建目录。留存校验时读取的同一份文件，保持作者编号。"""

    def list_path(batch):
        name = f"all_video_userUuid_{batch.name[:6]}.xlsx" if video else "all_models_userUuid.xlsx"
        return batch / name

    if args.batch:
        batch = open_batch(module_dir, args.batch)
        authors, count = read_authors(list_path(batch))
        return batch, authors, count

    content = input_path(args.input).read_bytes()
    authors, count = read_authors(BytesIO(content))
    if not count:
        raise ValueError("输入名单没有可采集的作者")
    batch, _ = create_batch(module_dir)
    list_path(batch).write_bytes(content)
    return batch, authors, count


def run(main):
    """脚本入口统一显示可操作的配置和文件错误。"""
    try:
        return main()
    except (OSError, ValueError, KeyError, BadZipFile) as exc:
        raise SystemExit(f"运行失败：{exc}") from None
