# Liblib 视频特效全板块爬虫使用说明

对应脚本：`crawl_liblib_video_models_full_section.py`

## 1. 脚本用途

该脚本用于抓取 Liblib 整个“视频特效”板块的数据及其创作者信息。

与原版脚本相比，新版具有以下变化：

- `fixed_tag_ids = []`，不再限定 `530068`“精选”标签。
- 不按 `modelType=19` 过滤，因此会保留接口返回的整个视频特效板块内容，包括 `modelType=20` 的特效模板。
- 删除 `USE_STRICT_STOP_LOGIC` 和“新模型率低于 5%”提前终止逻辑。
- 每批并发请求多个页面，但始终按照页码从小到大的顺序处理结果。
- 每个 `types × periodTime` 策略只会在连续 5 个空页、连续 5 次请求失败或达到 `max_pages_per_strategy` 时停止。
- 继续保存去重后的模型 JSON，并按月份更新作者 Excel 表。

原版 `crawl_liblib_video_models.py` 不会被新版脚本修改。

## 2. 运行环境

建议使用 Python 3.13 独立环境。从 `LibLib初始表获取/` 目录执行以下命令，安装项目共用的 [依赖清单](../requirements.txt)。

```powershell
python -m pip install -r ../requirements.txt
```

本脚本使用以下库。

- `requests`：请求 Liblib 接口。
- `pandas`：整理作者数据。
- `openpyxl`：读写 `.xlsx` 文件。

## 3. 运行前配置

### 3.1 Token 和 WebId

脚本中的 Token 和 WebId 已留空，运行前仅在本地副本填写。

如果接口返回登录失效、鉴权失败或其他身份相关错误，需要从当前有效的 Liblib 浏览器会话中更新 Token 和 WebId。不要把包含真实凭据的脚本公开分享或提交到公共代码仓库。

### 3.2 Excel 保存目录

脚本中的作者 Excel 保存目录由以下变量控制：

```python
AUTHOR_EXCEL_BASE_PATH = r"D:\Example\LibLibData\初始表\视频\update"
```

运行前请确认该目录已经存在且当前用户有写入权限。如需更换目录，修改为实际使用的绝对路径，例如：

```python
AUTHOR_EXCEL_BASE_PATH = r"D:\Example\LibLibData\其他批次\update"
```

### 3.3 抓取参数

脚本默认配置如下：

```python
target_types = [56, 44, 35, 25, 34, 47, 38, 33, 32, 36, 24, 17, 18, 45, 48, 58]
all_periods = ["day", "week", "month", "year", "all"]
fixed_tag_ids = []
fixed_sort_val = 0
concurrency = 5
page_size = 30
max_pages_per_strategy = 1000
```

参数含义：

| 参数 | 含义 |
| --- | --- |
| `target_types` | 要遍历的视频基础类型列表 |
| `all_periods` | 要遍历的时间范围 |
| `fixed_tag_ids` | 标签筛选；空列表表示不限制“精选”等标签 |
| `fixed_sort_val` | 排序方式；当前 `0` 表示推荐排序 |
| `concurrency` | 每批并发请求的页面数量 |
| `page_size` | 每页请求的数据条数 |
| `max_pages_per_strategy` | 每个类型与时间组合允许处理的最大页数 |

不建议把 `fixed_tag_ids` 改回 `[530068]`，否则只能抓取带“精选”标签的子集。

## 4. 运行方法

在脚本所在目录打开 PowerShell，然后执行：

```powershell
python .\crawl_liblib_video_models_full_section.py
```

如果使用 Conda 环境，请先激活已经安装依赖的环境：

```powershell
conda activate yourenv
python .\crawl_liblib_video_models_full_section.py
```

脚本会依次遍历：

```text
所有 target_types × day/week/month/year/all
```

每个策略内会一次并发请求最多 5 页，然后按照页码顺序处理。例如，第 5 页先返回时，脚本仍会先处理第 1、2、3、4 页，再处理第 5 页。

## 5. 停止规则

每个 `type_id + periodTime` 组合只使用以下停止条件：

1. 连续出现 5 个空页。
2. 连续发生 5 次请求失败。
3. 已达到 `max_pages_per_strategy`。

成功获得非空页面后，连续空页计数会清零；成功获得响应后，连续请求失败计数会清零。

模型重复率或新模型率不会导致策略提前停止。即使某一页大部分模型已经抓取过，只要没有满足以上三个条件，脚本仍会继续翻页。

## 6. 输出文件

### 6.1 JSON 模型数据

JSON 文件的示例输出目录如下。

```text
D:\Example\LibLibData\初始表\视频全板块\liblib_video_json
```

文件名示例：

```text
liblib_video_types_58_month_page_1.json
```

JSON 只保存本次运行中首次遇到的模型。同一个模型使用 `(uuid, versionUuid)` 组合进行去重，文件中保留接口返回的完整模型对象，因此不会排除 `modelType=20` 的特效模板。

### 6.2 作者 Excel

作者表按月份保存，文件名格式为：

```text
all_video_userUuid_YYYYMM.xlsx
```

例如在 2026 年 10 月运行时，文件名为：

```text
all_video_userUuid_202610.xlsx
```

同一个月重复运行时，脚本会读取当月已有文件，按 `userUuid` 去重后追加新作者，不会重复写入已经存在的作者。

Excel 默认包含以下字段：

| 字段 | 说明 |
| --- | --- |
| `id` | 首次发现该作者时对应内容的 ID |
| `uuid` | 内容 UUID |
| `name` | 内容名称 |
| `userId` | 作者用户 ID |
| `nickname` | 作者昵称 |
| `userUuid` | 作者 UUID，也是作者去重依据 |
| `tagsLabel` | 内容标签文本 |

## 7. 去重范围

脚本在一次运行期间进行全局去重：

- 模型按 `(uuid, versionUuid)` 去重。
- 作者按 `userUuid` 去重。

这意味着同一个模型或作者即使出现在多个 `types` 或多个时间范围中，也只会作为新增内容处理一次。

## 8. 常见问题

### 出现 HTTP 401、403 或鉴权相关错误

通常说明 Token 或 WebId 已过期。请从当前有效的 Liblib 登录会话更新凭据后重试。

### 出现 `UnicodeEncodeError: latin-1`

通常说明请求头中的 Token 或 WebId 被替换成了含中文的占位文字。请求头值需要使用真实的英文、数字或其他兼容字符内容。

### Excel 保存失败

请检查：

- `AUTHOR_EXCEL_BASE_PATH` 指向的目录是否存在。
- 当前用户是否有写入权限。
- Excel 文件是否正被其他程序占用。
- 是否已经安装 `openpyxl`。

### 请求频繁失败

可以适当降低并发量：

```python
concurrency = 2
```

也可以稍后重新运行。脚本会继续按当月 Excel 中已有的 `userUuid` 去重，但 JSON 的运行内去重集合不会跨进程保存。

### 抓取时间较长

脚本需要遍历 16 个类型和 5 个时间范围，共 80 个策略。每个策略最多可处理 1000 页，因此完整运行可能持续较长时间，实际时长取决于接口响应速度和空页出现位置。

## 9. 安全提示

- 不要在截图、日志或公开文件中展示 Token 和 WebId。
- 不要把包含真实凭据的脚本上传到公共网盘或公共仓库。
- 请遵守 Liblib 的服务条款、接口规则和适用法律。
- 建议先使用较小的 `max_pages_per_strategy` 测试保存路径与运行环境，确认无误后再执行完整抓取。
