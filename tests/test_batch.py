"""在临时目录中验证配置、批次和各业务入口，不连接平台。"""

import csv
import importlib.util
import io
import json
import unittest
from contextlib import chdir, redirect_stdout
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

import config
from tests.samples import A, B, author, page, response

REPO = Path(__file__).resolve().parents[1]
IMAGE = "图片模型"
VIDEO = "视频特效"
DISCOVERY = "LibLib初始表获取"
BATCH = ["--batch", "20261215"]


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def script(folder, prefix):
    path, = (REPO / folder).glob(f"{prefix}*.py")
    return load(path)


class BatchTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.data = self.root / "runs"
        self.env = self.repo / ".env"
        self.env.write_text(
            "DATA_ROOT=../runs\nLIBLIB_TOKEN=mock\nLIBLIB_WEBID=web\n"
            "LIBTV_TOKEN=tv\nLIBTV_WEBID=tv-web\n", encoding="utf-8"
        )
        self.enterContext(patch.object(config, "REPO", self.repo))
        self.clock = self.enterContext(patch.object(config, "datetime", wraps=datetime))
        self.clock.now.return_value = datetime(2026, 12, 15, 14, 30)
        self.enterContext(patch("time.sleep"))
        self.enterContext(patch("requests.Session.send", side_effect=AssertionError("禁止联网")))
        self.source = self.root / "工作名单.xlsx"
        pd.DataFrame({"userUuid": [A, B]}).to_excel(self.source, index=False)
        self.new = ["--input", "../工作名单.xlsx"]

    def test_all_imports_have_no_io(self):
        scripts = [p for folder in (IMAGE, VIDEO, DISCOVERY) for p in (REPO / folder).rglob("*.py")]
        self.assertEqual(len(scripts), 18)
        with (
            patch("config.read_config") as read,
            patch("os.makedirs") as mkdir,
            patch("pathlib.Path.mkdir") as create,
            patch("pandas.read_excel") as excel,
        ):
            for path in scripts:
                self.assertTrue(callable(load(path).main), path)
            for operation in (read, mkdir, create, excel):
                operation.assert_not_called()

    def test_batch_selection(self):
        for cwd in (REPO, REPO / IMAGE, REPO / DISCOVERY / "update/merge"):
            with chdir(cwd):
                self.assertEqual(config.read_config()[0], self.data)
                self.assertEqual(config.input_path("../工作名单.xlsx"), self.source)
        module = self.data / IMAGE
        batch, created = config.create_batch(module)
        self.assertEqual(batch.name, "20261215")
        self.assertIn(created.isoformat(timespec="seconds"), (batch / "run.log").read_text(encoding="utf-8"))
        with self.assertRaises(FileExistsError):
            config.create_batch(module)
        self.clock.now.return_value = datetime(2027, 1, 16)
        config.create_batch(module)
        self.assertEqual(config.open_batch(module, batch.name), batch)
        for bad in ["latest", "20260229", "../20261215", "2026-12-15"]:
            with self.assertRaises(ValueError):
                config.open_batch(module, bad)
        with self.assertRaises(FileNotFoundError):
            config.open_batch(module, "20261216")
        self.assertFalse((module / "20261216").exists())

    def test_bad_config_or_input_reserves_no_date(self):
        fetch = script(IMAGE, "01")
        with self.assertRaises(FileNotFoundError):
            fetch.main(["--input", "不存在.xlsx"])
        pd.DataFrame({"other": [A]}).to_excel(self.source, index=False)
        with self.assertRaises(KeyError):
            fetch.main(self.new)
        self.env.write_text("DATA_ROOT=../runs\nLIBLIB_TOKEN=mock\nLIBTV_WEBID=tv\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "LIBLIB"):
            fetch.main(self.new)
        self.assertFalse(self.data.exists())
        for root in ("", ".", "../历史快照/v1.0.0"):
            self.env.write_text(f"DATA_ROOT={root}\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                config.read_config()

    def test_image_retry_resume_and_offline_export(self):
        batch = self.data / IMAGE / BATCH[1]
        fetch = script(IMAGE, "01")
        retry = script(IMAGE, "utils")
        with patch("requests.post", side_effect=[author(A), response({}, 503)]) as post:
            fetch.main(self.new)
            self.assertEqual(post.call_count, 2)
            self.assertEqual(post.call_args.kwargs["headers"]["Token"], "mock")
        self.assertEqual((batch / "all_models_userUuid.xlsx").read_bytes(), self.source.read_bytes())
        self.assertEqual((batch / "progress_author_2026.12.15.txt").read_text(), "2")
        failures = batch / "failures.log"
        original = failures.read_bytes()
        with self.assertRaises(FileExistsError):
            fetch.main(self.new)
        self.source.unlink()
        self.clock.now.return_value = datetime(2027, 1, 1)
        with patch("requests.post", return_value=author(B)) as post:
            fetch.main(BATCH)
            post.assert_not_called()
            retry.main(BATCH)
            retry.main(BATCH)
            self.assertEqual(post.call_count, 1)
            self.assertIn(B, post.call_args.args[0])
            self.assertEqual(post.call_args.kwargs["headers"]["Webid"], "web")
        self.assertEqual(original, failures.read_bytes())
        self.assertIn("2027-01-01", (batch / "run.log").read_text(encoding="utf-8"))
        self.assertTrue((batch / "全部模型作者/model_author_2.json").is_file())
        self.env.write_text("DATA_ROOT=../runs\n", encoding="utf-8")
        script(IMAGE, "02").main(BATCH)
        table = pd.read_excel(batch / "作者/2026.12_作者数据.xlsx")
        self.assertEqual(list(table.columns), ["code", "data.userDetail.uuid", "data.userDetail.nickname"])
        self.assertEqual(set(table["data.userDetail.uuid"]), {A, B})
        self.assertFalse((batch.parent / "20270101").exists())

    def test_list_and_detail_contracts(self):
        for module, branch, expected in [
            (IMAGE, "comfy", [1, 1, 2, 3, 1]),  # v1.0.0 的重复首页留到 v1.2.0 修复
            (IMAGE, "webui", [1, 2, 3, 1]),
            (VIDEO, "webui", [1, 2, 3, 1]),
        ]:
            with self.subTest(module=module, branch=branch):
                batch = self.data / module / BATCH[1]
                source = config.author_excel(batch, video=module == VIDEO)
                source.parent.mkdir(parents=True, exist_ok=True)
                pd.DataFrame({"data.userDetail.uuid": [A, B]}).to_excel(source, index=False)
                calls = []

                def fake_list(url, **kwargs):
                    body = kwargs.get("json") or json.loads(kwargs["data"])
                    calls.append(body["pageNo"])
                    return page(body["uuid"], body["pageNo"], body["pageSize"])

                with patch("requests.post", side_effect=fake_list):
                    script(module, "03_fetch_" + branch).main(BATCH)
                self.assertEqual(calls, expected)
                folder = batch / ("视频模型" if module == VIDEO else branch + "模型")
                self.assertEqual(len(list(folder.glob("*.json"))), 4)
                script(module, "04_process_" + branch).main(BATCH)
                table = pd.read_excel(batch / f"model_list_{branch}.xlsx", dtype=str)
                self.assertEqual(list(table.columns), ["uuid", "versionUuid"])
                self.assertEqual(set(table.uuid), {f"{i:032x}" for i in range(21)})
                if module == IMAGE:
                    with patch("requests.post", return_value=response({})) as post:
                        script(module, "05_fetch_" + branch).main(BATCH)
                        self.assertEqual(post.call_count, 21)
                    self.assertTrue((batch / f"{branch}_model/model__21.json").is_file())

    def test_video_and_independent_libtv(self):
        batch = self.data / VIDEO / BATCH[1]
        with patch("requests.post", side_effect=[author(A), author(B)]):
            script(VIDEO, "0获取").main(self.new)
        self.clock.now.return_value = datetime(2026, 12, 17)
        script(VIDEO, "02").main(BATCH)
        source = batch / "2026.12_视频作者数据.xlsx"
        self.assertTrue((batch / "all_video_userUuid_202612.xlsx").is_file())
        tv = script(VIDEO, "05")

        def fake_tv(session, url, **kwargs):
            self.assertEqual(session.headers["Token"], "tv")
            body = kwargs["json"]
            return page(body["uuid"], body["page"])

        with patch("requests.Session.post", fake_tv):
            tv.main(["--input", str(source)])
        target = self.data / "LibTV/20261217"
        results = target / "author_results.csv"
        with results.open(encoding="utf-8-sig", newline="") as f:
            statuses = {r["作者UUID"]: r["状态"] for r in csv.DictReader(f)}
        self.assertEqual(statuses, {A: "完成", B: "无作品"})
        self.assertEqual(len(list((target / "data").glob("*.json"))), 4)
        original = results.read_bytes()
        with self.assertRaises(FileExistsError):
            tv.main(["--batch", "20261217"])
        self.assertEqual(original, results.read_bytes())

    def test_discovery_and_explicit_merge(self):
        root = self.data / "初始表"
        image = script(DISCOVERY, "crawl_liblib_image")
        pd.DataFrame({"userUuid": [A]}).to_excel(self.source, index=False)
        with patch("builtins.input", side_effect=["2", "n"]), patch.object(image, "crawl_image_models") as run:
            image.main(self.new)
            batch, auth, existing, _ = run.call_args.args
        self.assertEqual((auth, existing), (("mock", "web"), {A}))
        self.assertEqual(batch, root / IMAGE / BATCH[1])
        self.assertEqual((batch / "authors_master.xlsx").read_bytes(), self.source.read_bytes())
        rows = [{"userUuid": A, "nickname": "old"}, {"userUuid": B, "nickname": "B"}]
        image.update_author_excel(rows, batch / "added.xlsx", existing)
        self.assertEqual(pd.read_excel(batch / "added.xlsx").userUuid.tolist(), [B])

        first = load(REPO / DISCOVERY / "crawl_liblib_video_models.py")
        full = script(DISCOVERY, "crawl_liblib_video_models_full")
        with patch.object(first, "crawl_video_models") as start:
            first.main([])
            first_batch = start.call_args.args[0]
        with patch.object(full, "crawl_video_models") as reuse:
            full.main(BATCH)
            self.assertEqual(reuse.call_args.args[0], first_batch)
        self.clock.now.return_value = datetime(2027, 1, 16)
        second, _ = config.create_batch(root / VIDEO)
        first.update_author_excel(rows, first_batch)
        full.update_author_excel([{"userUuid": A, "nickname": "new"}], second)
        self.env.write_text("DATA_ROOT=../runs\n", encoding="utf-8")
        merge = load(REPO / DISCOVERY / "update/merge/merall.py")
        merge.main(["--batch", second.name, first_batch.name])
        result = pd.read_excel(second / "merge/all_video_userUuid_20270116.xlsx")
        self.assertEqual(dict(zip(result.userUuid, result.nickname)), {A: "new", B: "B"})

    def test_discovery_files(self):
        image = script(DISCOVERY, "crawl_liblib_image")
        first = load(REPO / DISCOVERY / "crawl_liblib_video_models.py")
        full = script(DISCOVERY, "crawl_liblib_video_models_full")
        strategy = dict(image.STRATEGY_DAILY_UPDATE, dimension_values=[1], max_pages_per_strategy=4,
                        concurrency=1)
        sample = {"userUuid": A, "uuid": B, "versionUuid": "v1"}
        image_dir = self.data / "初始表" / IMAGE / BATCH[1]
        video_dir = self.data / "初始表" / VIDEO / BATCH[1]

        def fake_stream(url, **kwargs):
            return response({"list": [sample] if kwargs["json"]["page"] <= 5 else []})

        with patch("requests.post", fake_stream):
            with patch.object(image, "STRATEGY_DAILY_UPDATE", strategy):
                with patch("builtins.input", side_effect=["2", "n"]):
                    image.main([])
            first.main([])
            full.main(BATCH)

        for folder in [image_dir / "daily/liblib_image_json", video_dir / "featured/liblib_video_json",
                       video_dir / "full_section/liblib_video_json"]:
            entry, = folder.glob("*.json")
            self.assertEqual(json.loads(entry.read_text(encoding="utf-8")), [sample])
        self.assertTrue((image_dir / "daily/all_models_userUuid_202612.xlsx").is_file())
        self.assertTrue((video_dir / "update/all_video_userUuid_202612.xlsx").is_file())

    def test_interrupted_author_uses_original_order(self):
        fetch = script(IMAGE, "01")
        with patch("requests.post", side_effect=[author(A), KeyboardInterrupt()]):
            with self.assertRaises(KeyboardInterrupt):
                fetch.main(self.new)
        batch = self.data / IMAGE / BATCH[1]
        self.assertEqual(config.author_progress(batch).read_text(), "1")
        pd.DataFrame({"userUuid": [B, A]}).to_excel(self.source, index=False)
        self.clock.now.return_value = datetime(2027, 1, 3)
        with patch("requests.post", return_value=author(B)) as post:
            fetch.main(BATCH)
        self.assertEqual(post.call_count, 1)
        self.assertIn(B, post.call_args.args[0])
        self.assertEqual(config.author_progress(batch).read_text(), "2")
        self.assertFalse((batch.parent / "20270103").exists())

    def test_libtv_requires_its_own_credentials_and_valid_input(self):
        tv = script(VIDEO, "05")
        with self.assertRaisesRegex(ValueError, "data.userDetail.uuid"):
            tv.main(self.new)
        self.env.write_text("DATA_ROOT=../runs\nLIBLIB_TOKEN=mock\nLIBLIB_WEBID=web\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "LIBTV"):
            tv.main(self.new)
        self.assertFalse(self.data.exists())
