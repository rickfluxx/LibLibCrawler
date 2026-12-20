# LibLibCrawler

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
| `requests` | 请求作者资料、作品列表和模型详情 |
| `urllib3[brotli,zstd]` | 解码接口返回的 Brotli（`br`）和 Zstandard（`zstd`）压缩数据 |
| `pandas`、`openpyxl` | 读取作者名单和模型列表，生成 Excel 汇总表 |

## 首次运行

在项目根目录打开 PowerShell，使用 Python 3.13 环境安装依赖。

```powershell
python -m pip install -r requirements.txt
python -m pip check
```

1. 准备工作名单。作者采集脚本读取 `Sheet1` 的 `userUuid` 列。真实名单和响应数据不随源码分发。
2. 将所选脚本中的 `D:\Example\LibLibData` 替换为实际数据根目录，核对输入、输出和批次。
3. 在需要认证的脚本中填写 `Token` 和 `Webid`。当前脚本不自动读取 `.env`。
4. 按[月度采集操作指南](docs/月度采集操作指南.md)用少量作者试跑，检查结果后再处理整批。

## 源码与数据

`LibLibCrawler/` 是源码目录。推荐将 `LibLibData/` 放在同级目录，按批次保留输入、原始响应、输出、日志和进度文件。

[.gitignore](.gitignore) 排除本地配置、虚拟环境、缓存、采集数据、日志和进度文件。
