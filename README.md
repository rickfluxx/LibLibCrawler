# LibLibCrawler

**v1.1.0**　各模块首次采集时按本地日期建立批次。后续阶段通过 `--batch YYYYMMDD` 打开已有目录，跨天和跨年仍使用原名单及文件名。

按作者追踪 LiblibAI 上的图片模型、Comfy 工作流、视频特效模型和 LibTV 作品。各阶段通过 Excel 和 JSON 传递数据，最终保留作者资料、作品列表和相应的详情或采集记录。

[月度采集操作指南](docs/月度采集操作指南.md)

## 从哪里开始

| 手头已有的数据 | 目标 | 入口与顺序 |
|---|---|---|
| 还没有作者名单，或需要扩充样本 | 从图片或视频模型流发现作者 | [初始表获取](LibLib初始表获取/)，按 `userUuid` 去重。图片新增表需与历史主表合并 |
| 图片作者名单 | 获取作者资料、模型和工作流详情 | [图片模型](图片模型/) 中先运行 01、02，再按需要选择 WebUI 或 Comfy 分支，各自依次运行 03、04、05 |
| 视频作者名单 | 获取作者资料和发布的模型 | [视频特效](视频特效/) 中先运行作者采集和 02，再运行 03、04。分析视频模型前需核对实际分类 |
| 含 `data.userDetail.uuid` 的视频作者汇总表 | 仅获取 LibTV 作品 | 直接运行 [05_fetch_libtv_list.py](视频特效/05_fetch_libtv_list.py)，无需先运行视频 03、04 |

## 运行依赖

[requirements.txt](requirements.txt) 列出了项目依赖及版本范围。

| 依赖 | 用途 |
|---|---|
| `python-dotenv` | 从源码根目录的本地配置文件读取数据根目录与认证信息 |
| `requests` | 请求作者资料、作品列表和模型详情 |
| `urllib3[brotli,zstd]` | 解码接口返回的 Brotli（`br`）和 Zstandard（`zstd`）压缩数据 |
| `pandas`、`openpyxl` | 读取作者名单和模型列表，生成 Excel 汇总表 |

## 首次运行

在项目根目录打开 PowerShell，使用 Python 3.13 环境安装依赖。

```powershell
python -m pip install -r requirements.txt
python -m pip check
```

将 [.env.example](.env.example) 复制为项目根目录的 `.env`，已有配置时直接编辑。`DATA_ROOT` 指向外部数据目录，`LIBLIB_TOKEN` 和 `LIBLIB_WEBID` 用于需要登录的 LibLib 脚本，`LIBTV_TOKEN` 和 `LIBTV_WEBID` 仅用于 LibTV。离线汇总和合并只需 `DATA_ROOT`。

作者名单使用 Excel 的 `Sheet1` 和 `userUuid` 列。以下示例先从指定名单开始图片采集，假定程序打印的新批次名是 `20261215`。

```powershell
python .\图片模型\01_fetch_author_profiles.py --input "../LibLibData/名单/图片作者.xlsx"
python .\图片模型\02_process_author_profiles_to_excel.py --batch 20261215
```

`--input` 和 `DATA_ROOT` 的相对路径均从 `LibLibCrawler/` 解析。`--batch` 只选择已有目录，不用于指定新建日期。同模块同日重复新建会停止。图片和视频作者入口再次指定 `--batch` 时沿用原名单与进度文件。各模块独立建批，LibTV 可读取其他日期的视频作者表。

## 源码与数据

源码位于 `LibLibCrawler/`。开发数据可使用 `../LibLibDev/runs`，正式数据可使用 `../LibLibData`。名单、原始 JSON、Excel 汇总、进度和日志都保存在对应模块的批次目录中。目录结构和全部入口见[月度采集操作指南](docs/月度采集操作指南.md)。

## 离线测试

在项目根目录执行以下命令。测试使用临时目录、虚构名单和模拟响应。

```powershell
python -B -m unittest discover -s tests -v
```
