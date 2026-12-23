# Liblib 月度爬虫流程说明

本目录存放针对 Liblib 平台的月度数据抓取脚本。

## 环境准备

建议使用 Python 3.13 独立环境。在 `图片模型/` 目录执行以下命令，安装根目录 [requirements.txt](../requirements.txt) 中的依赖。

```powershell
python -m pip install -r ../requirements.txt
```

在根目录按 [.env.example](../.env.example) 准备 `.env`，配置 `DATA_ROOT`、`LIBLIB_TOKEN` 和 `LIBLIB_WEBID`。以下命令在图片模型目录运行。输入的相对路径从仓库根目录解析。

```powershell
python .\01_fetch_author_profiles.py --input "../LibLibData/名单/图片作者.xlsx"
python .\utils_fetch_author_profiles_retry.py --batch 20261215
python .\02_process_author_profiles_to_excel.py --batch 20261215
```

首次运行创建本地日期目录。将后续示例的 `20261215` 换成实际批次名。作者采集中断后，使用 `01_fetch_author_profiles.py --batch 20261215` 继续。列表、列表汇总和详情也都使用 `--batch`。完整示例见[月度采集操作指南](../docs/月度采集操作指南.md)。

## 数据流概览（核心四步走）

1.  **获取作者概况**：根据提供的 `userUuid` 列表，抓取每位作者的基础概况信息。
2.  **汇总作者信息**：处理上一步生成的 JSON 文件，生成一份包含所有作者信息的汇总 Excel 表。
3.  **获取模型列表**：以作者为单位，分别爬取 **WebUI** 和 **Comfy** 两类模型的列表，并整理成两个独立的 Excel 列表文件。
4.  **获取模型详情**：根据上一步生成的两个模型列表，分别爬取每一条模型的详细信息。

## 详细运行顺序与脚本说明

下表列出了所有脚本的功能及执行顺序，请按序运行：

|  步骤   | 脚本文件名                               | 核心作用                                                     | 主要输入                          | 主要输出                                 |
| :-----: | :--------------------------------------- | :----------------------------------------------------------- | :-------------------------------- | :--------------------------------------- |
|  **1**  | `01_fetch_author_profiles.py`            | **获取作者概况**。读取作者 UUID，调用接口保存作者 JSON。     | Excel: `all_models_userUuid.xlsx` | JSON: `全部模型作者\model_author_*.json` |
| 1（补） | `utils_fetch_author_profiles_retry.py`   | 按同批次失败日志补采作者                                     | failures.log                      | 全部模型作者下对应的 JSON                |
|  **2**  | `02_process_author_profiles_to_excel.py` | **处理作者信息**。将分散的 JSON 汇总为 Excel，作为后续爬虫的基础。 | 目录: `全部模型作者`              | Excel: `2026.12_作者数据.xlsx`           |
|  **3**  | `03_fetch_webui_model_list.py`           | **爬取 WebUI 列表**。读取作者 Excel，抓取 WebUI 模型列表 JSON。 | Excel: `2026.12_作者数据.xlsx`    | JSON: `webui模型\*.json`                 |
|  **3**  | `03_fetch_comfy_model_list.py`           | **爬取 Comfy 列表**。读取作者 Excel，抓取 Comfy 模型列表 JSON。 | Excel: `2026.12_作者数据.xlsx`    | JSON: `comfy模型\*.json`                 |
|  **3**  | `04_process_webui_list_to_excel.py`      | **整理 WebUI 列表**。清洗 JSON 数据，生成 WebUI 模型列表 Excel。 | 目录: `webui模型`                 | Excel: `model_list_webui.xlsx`           |
|  **3**  | `04_process_comfy_list_to_excel.py`      | **整理 Comfy 列表**。清洗 JSON 数据，生成 Comfy 模型列表 Excel。 | 目录: `comfy模型`                 | Excel: `model_list_comfy.xlsx`           |
|  **4**  | `05_fetch_webui_model_details.py`        | **爬取 WebUI 详情**。根据 WebUI 列表 Excel，抓取模型详情 JSON。 | Excel: `model_list_webui.xlsx`    | JSON: `webui_model\*.json`               |
|  **4**  | `05_fetch_comfy_model_details.py`        | **爬取 Comfy 详情**。根据 Comfy 列表 Excel，抓取模型详情 JSON。 | Excel: `model_list_comfy.xlsx`    | JSON: `comfy_model\*.json`               |

## 操作指南与注意事项

1.  **运行策略**：
    *   **限流保护**：脚本内置了定时休眠逻辑（如每运行一段时间休眠几分钟），请勿随意移除，以免触发平台反爬机制。
    *   **断点续传**：作者采集入口按批次读取 `progress_*.txt`，列表及详情没有自动续采机制。
    *   **异常处理**：检查 `failures.log` 或控制台输出的 `fail_list`。对于失败的任务，可使用 `utils_fetch_author_profiles_retry.py` 或手动调整脚本范围进行补抓。

2.  **数据清洗**：
    *   在执行步骤 3 的整理阶段（`04` 开头的脚本）时，脚本会自动过滤掉 JSON 中的非法字符，防止写入 Excel 时报错。

3.  **交付清单**：
    *   最终应产出：作者汇总 Excel、WebUI 模型列表 Excel、Comfy 模型列表 Excel，以及对应的所有详情 JSON 文件。
