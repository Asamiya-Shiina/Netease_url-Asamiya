# 网易云音乐无损解析（Fork）

> **Fork 说明（请先阅读）**
>
> 本仓库是上游仓库 [Suxiaoqinx/Netease_url](https://github.com/Suxiaoqinx/Netease_url) 的 **fork**，当前仓库地址为 [Asamiya-Shiina/Netease_url-Asamiya](https://github.com/Asamiya-Shiina/Netease_url-Asamiya)。
>
> - 本仓库**不是上游官方仓库**，不代表上游作者的发布版本。
> - 本仓库中的新增功能、修改与文档由 fork 维护者（Asamiya-Shiina）负责维护；上游原始代码版权归上游作者所有。
> - 上游代码基于 MIT License 开源，原始版权声明为 `Copyright (c) 2024 Suxiaoqinx`，完整条款见 [LICENSE](LICENSE)。本 fork 继续沿用 MIT License。
> - 本仓库的问题反馈请提交到 [本仓库 Issues](https://github.com/Asamiya-Shiina/Netease_url-Asamiya/issues)，上游仓库问题请到上游仓库反馈。

基于 Flask 的网易云音乐搜索、解析与下载 Web 工具，支持歌曲搜索、单曲解析、歌单解析、专辑解析、多音质音乐下载，以及网页扫码登录、服务器/浏览器本地下载和外挂歌词/封面文件。

---

## 功能特性

- **歌曲搜索**：按关键词搜索歌曲，结果可直接用于解析或下载。
- **单曲解析**：输入歌曲 ID 或网易云音乐链接，选择音质后查看歌曲信息、歌词（含翻译展示）、封面大图，并使用页面内置 APlayer 播放。
- **歌单解析 / 专辑解析**：解析歌单或专辑并展示曲目列表。列表中的“解析”和“下载”按钮只会切换到对应功能区并填入歌曲 ID，需再点击功能区的“解析”或“下载音乐”按钮才会发起请求。
- **音乐下载**：支持 9 种音质参数，下载结果可只保存在服务器 `data/downloads/` 目录，或由浏览器下载到本地。
- **设置面板**：
  - 下载位置：服务器（`data/downloads/`）或本地（浏览器下载），选择会保存在浏览器 `localStorage`。
  - 外挂歌词和封面：开启后额外生成与音频同名的 `.lrc` 歌词和封面图；本地模式下会分别触发音频、歌词、封面三个文件的浏览器下载。
  - 账号登录：扫码登录网易云音乐，登录成功后自动更新 `data/cookie.txt`。
- **元数据写入与缓存**：
  - 下载完成后，如果系统可用，会使用 `ffmpeg` 写入音频元数据并尽可能写入内嵌封面；MP3 另通过 `mutagen` 写入标准 ID3v2 `USLT` 歌词帧。未检测到 `ffmpeg` 时跳过元数据写入，不影响下载。
  - 已存在同一音质文件时直接复用缓存，不重复下载；文件名包含 `[音质]` 标签以避免不同音质串用缓存。
  - 外挂歌词/封面文件已存在时直接复用，不重复生成。
- **本地下载临时文件清理**：本地模式下新生成的文件通过一次性 token 经 `/download/file` 下载，下载后删除；未被领取的文件按 TTL 后台清理；已有缓存文件不登记 token，下载后不删除。
- **交互与页面**：解析、歌单解析、专辑解析、音乐下载请求期间按钮禁用并显示进度条，完成后恢复；Bootstrap、jQuery、APlayer 及样式脚本均位于 `static/`，不依赖外部 CDN。

---

## 快速开始

### 环境要求

- Python 3（使用 `requirements.txt` 中锁定的依赖版本安装）。
- `ffmpeg`（可选）：用于下载后写入音频元数据和内嵌封面；未安装时下载仍可完成，但会跳过元数据写入。
- 网易云音乐账号 Cookie（可选）：`data/cookie.txt` 为空或失效时基础功能仍可使用，但部分接口（VIP 音质等）将不可用。

### 安装依赖与启动

```bash
# 1. 克隆本 fork 仓库
git clone https://github.com/Asamiya-Shiina/Netease_url-Asamiya.git
cd Netease_url-Asamiya

# 2. 安装 Python 依赖（建议先创建并激活虚拟环境）
pip install -r requirements.txt

# 3. 启动服务
python main.py
```

启动后默认监听 `0.0.0.0:5000`，在浏览器访问 `http://127.0.0.1:5000`。首次启动会自动创建 `data/` 和 `data/downloads/` 目录；服务默认从 `data/cookie.txt` 读取 Cookie，下载文件保存到 `data/downloads/`，日志写入 `data/music_api.log`（数据目录可通过 `DATA_DIR` 环境变量覆盖）。

如需修改监听地址、端口或调试模式，请调整 `main.py` 中 `APIConfig` 的 `host`、`port`、`debug` 字段（当前版本未通过环境变量读取这些配置）。

### 使用 Docker Compose 运行

```bash
mkdir -p data/downloads
docker compose up -d --build
```

- 镜像内设置 `DATA_DIR=/data`，容器工作目录为 `/data`，Compose 将项目下的 `./data` 挂载到 `/data`：
  - 下载文件：`./data/downloads/`
  - Cookie 文件：`./data/cookie.txt`
  - 日志：`./data/music_api.log`
- 镜像构建不会包含 `data/`、`cookie.txt`、`cookie.*.txt`、`downloads/`、`.env` 或日志文件；首次启动后可在网页扫码登录生成 `./data/cookie.txt`，也可手动放入自己的 Cookie 文件。
- 容器默认以 UID/GID 1000 运行；如宿主机 `./data` 所有者不是 1000，请调整目录权限或修改 `Dockerfile` 中的用户 UID/GID。
- 构建默认使用吉林大学开源镜像站的 Debian 源与 PyPI 源（`mirrors.jlu.edu.cn`）。注意该站的 `/pypi/` 只是 302 跳转到 `mirrors.bfsu.edu.cn`；主源解析不到包或安装失败时，pip 会依次尝试 `PIP_FALLBACK_INDEX_URLS` 中的备用源（默认清华、阿里云、官方 PyPI，空格分隔）；如需改用其他主源，可在构建时覆盖（`APT_MIRROR` 填写完整源地址）：

```bash
APT_MIRROR=https://mirrors.tuna.tsinghua.edu.cn PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple docker compose build
```

- 基础镜像默认 `python:3.12-slim`，可通过 `BASE_IMAGE` 构建参数覆盖；基础镜像从 Docker Hub 拉取的加速由宿主机 Docker 的 `registry-mirrors` 配置决定。

- 如主机 `5000` 端口被占用，可调整 `docker-compose.yml` 的端口映射（例如 `5001:5000`）。
- 停止服务：

```bash
docker compose down
```

### 配置 Cookie

方式一：网页扫码登录

1. 打开首页，点击右上角“⚙ 设置”；
2. 在“账号登录”中点击“扫码登录”；
3. 使用网易云音乐 App 扫码并在手机上确认登录；
4. 登录成功后 Cookie 会自动保存到 `data/cookie.txt`。如果已有旧 Cookie，会先备份为 `data/cookie.backup.<时间戳>.txt`。

方式二：手动填写 `data/cookie.txt`

在项目根目录的 `data/` 下创建 `cookie.txt`（默认 `data/cookie.txt`），写入浏览器登录后的 Cookie 字符串，例如：

```text
MUSIC_U=...; __csrf=...; os=pc; appver=8.9.70;
```

支持 `;` 或换行分隔的 `key=value` 形式。`data/` 目录内容（包括 `cookie.txt`、`cookie.*.txt`、`downloads/` 和日志）已被 `.gitignore` 排除，请勿提交或分享 Cookie。

> 高音质/VIP 音质的解析结果取决于账号权限、歌曲版权及接口返回；没有有效 Cookie 时，部分音质或接口不可用。

---

## Web 界面使用说明

### 支持的输入方式

- 单曲解析：歌曲 ID 或网易云音乐歌曲链接；服务端会从 `music.163.com` 链接提取 `id=`，并支持 `163cn.tv` 短链接跳转解析。
- 歌单解析：歌单 ID 或标准歌单链接（前端从 `playlist?id=数字` 中提取 ID）。
- 专辑解析：专辑 ID 或标准专辑链接（前端从 `album?id=数字` 中提取 ID）。
- 音乐下载：歌曲 ID 或网易云音乐歌曲链接。

### 功能选择

- **歌曲搜索**：输入关键词和返回数量（页面允许 1–50，API 上限为 100），点击“搜索”后列出歌曲。点击列表中的“解析”会切换到单曲解析并填入 ID；点击“下载”会切换到音乐下载并填入 ID。
- **单曲解析**：选择音质后点击“解析”，页面展示歌曲信息、音质、文件大小、歌词、下载链接、大图预览按钮和 APlayer 播放器。
- **歌单解析**：解析成功后展示封面、名称、创建者、描述、歌曲数量和曲目列表。
- **专辑解析**：解析成功后展示封面、名称、歌手、描述、歌曲数量和曲目列表。
- **音乐下载**：选择音质后点击“下载音乐”，实际流程取决于“设置”中的下载位置。

### 下载位置说明

- **服务器（`data/downloads/`）**：请求 `/Download` 并以 JSON 返回结果，只把音频（以及开启的外挂歌词/封面）保存在服务器 `data/downloads/` 目录，浏览器不再二次下载；页面会提示保存的文件名。
- **本地（浏览器下载）**：先通过 JSON 请求让服务端准备文件，再触发浏览器下载 `/download/file`：
  - 本次新生成的文件使用一次性 token，下载完成后服务端删除该文件；
  - 命中已有缓存的文件不登记 token，浏览器按文件名下载，服务端不删除缓存；
  - 开启“同时下载外挂歌词和封面文件”时，浏览器会依次下载音频、`.lrc` 歌词、封面图三个文件（浏览器可能提示是否允许多文件下载）；
  - 未被浏览器领取的新文件会在 TTL 到期后由后台线程清理。

---

## API 接口文档

### 通用约定

- 默认 Base URL：`http://127.0.0.1:5000`（默认监听端口 `5000`）。
- 请求方法：除特别说明外，`/song`、`/search`、`/playlist`、`/album`、`/download`、`/download/file` 均同时支持 `GET` 和 `POST`。
- 参数传递：
  - `GET` 从查询字符串读取参数；
  - `POST` 支持表单和 JSON 对象，若同名字段同时存在，JSON 数据优先。
- 通用 JSON 响应格式：

```json
{
  "status": 200,
  "success": true,
  "message": "success",
  "data": {}
}
```

失败时 `success` 为 `false`；HTTP 状态码与 `status` 一致。

- 兼容别名：`/song`、`/search`、`/playlist`、`/album`、`/download` 分别兼容旧路径 `/Song_V1`、`/Search`、`/Playlist`、`/Album`、`/Download`。

### 接口列表

| 方法 | 路径 | 说明 | 主要参数 |
| --- | --- | --- | --- |
| GET | `/` | Web 页面首页 | 无 |
| GET | `/health` | 健康检查 | 无 |
| GET/POST | `/song`、`/Song_V1` | 获取歌曲信息/解析 | `id` 或 `ids` 或 `url`；`level`；`type` |
| GET/POST | `/search`、`/Search` | 搜索歌曲 | `keyword`（也支持 `keywords`、`q`）；`limit` |
| GET/POST | `/playlist`、`/Playlist` | 获取歌单详情 | `id` |
| GET/POST | `/album`、`/Album` | 获取专辑详情 | `id` |
| GET/POST | `/download`、`/Download` | 下载音乐 | `id`；`quality`；`format`；`keep`；`sidecar`；`local` |
| GET/POST | `/download/file` | 下载 `data/downloads/`（默认下载目录）中已有文件或一次性 token 文件 | `token` 或 `name` |
| POST | `/qr/generate` | 生成登录二维码 | 无 |
| GET | `/qr/status` | 查询扫码登录状态 | `key` |
| GET | `/api/info` | 服务与接口信息 | 无 |

### 1. `/health`

`GET /health`，返回服务状态、时间戳、Cookie 状态、Cookie 数量、下载目录和版本号：

- `data.service`：固定为 `running`
- `data.timestamp`：当前 Unix 时间戳
- `data.cookie_status`：`valid` 或 `invalid`
- `data.cookie_count`：解析到的 Cookie 数量
- `data.downloads_dir`：下载目录绝对路径
- `data.version`：服务版本字符串

### 2. `/song`（兼容 `/Song_V1`）

获取歌曲信息或解析结果，`id`、`ids`、`url` 至少提供一个（`ids`/`id` 优先于 `url`）。支持从 `music.163.com` 链接中提取 `id=`，以及 `163cn.tv` 短链接跳转解析。

| 参数 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `id` / `ids` / `url` | 三选一 | — | 歌曲 ID 或网易云音乐歌曲链接 |
| `level` | 否 | `lossless` | 音质参数，取值见“音质参数”章节 |
| `type` | 否 | `url` | `url`、`name`、`lyric`、`json` |

不同 `type` 的返回内容：

- `url`：返回 `id`、`url`、`level`、`quality_name`、`size`、`size_formatted`、`type`、`bitrate`。
- `name`：返回歌曲详情接口原始结果（包含 `songs` 等字段）。
- `lyric`：返回歌词接口原始结果（包含 `lrc`、`tlyric` 等字段）。
- `json`：返回前端解析使用的聚合字段：`id`、`name`、`ar_name`、`al_name`、`pic`、`level`、`lyric`、`tlyric`、`url`、`size`。

示例：

```bash
curl -X POST http://127.0.0.1:5000/Song_V1 -H "Content-Type: application/json" -d '{"url":"https://music.163.com/song?id=185668","level":"lossless","type":"json"}'
```

### 3. `/search`（兼容 `/Search`）

| 参数 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `keyword` | 是 | — | 搜索关键词；也可用 `keywords` 或 `q` 传入 |
| `limit` | 否 | `30` | 返回数量，最大 `100`（超过按 `100` 处理） |

`data` 为歌曲列表，前端使用其中的 `id`、`name`、`artists`、`album`、`picUrl` 等字段渲染结果。

示例：

```bash
curl -G http://127.0.0.1:5000/Search --data-urlencode "keyword=周杰伦" --data-urlencode "limit=10"
```

### 4. `/playlist`（兼容 `/Playlist`）

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `id` | 是 | 歌单 ID |

成功时 `data.playlist` 为歌单详情（前端使用 `coverImgUrl`、`name`、`creator`、`description`、`trackCount`、`tracks` 等字段）。

### 5. `/album`（兼容 `/Album`）

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `id` | 是 | 专辑 ID |

成功时 `data.album` 为专辑详情（前端使用 `coverImgUrl`、`name`、`artist`、`description`、`songs` 等字段）。

### 6. `/download`（兼容 `/Download`）

| 参数 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `id` | 是 | — | 歌曲 ID 或网易云音乐歌曲链接 |
| `quality` | 否 | `lossless` | 音质参数，取值见“音质参数”章节 |
| `format` | 否 | `file` | `file` 返回音频文件流；`json` 返回 JSON 元数据 |
| `keep` | 否 | `true` | 仅对 `format=file` 生效；设为 `false`/`0`/`no`/`off` 时，响应完成后删除本次新生成的音频及新生成的外挂文件（缓存文件和复用的外挂文件不删除） |
| `sidecar` | 否 | `false` | 设为 `1`/`true`/`yes`/`on` 时生成（或复用）与音频同名的 `.lrc` 歌词和封面图 |
| `local` | 否 | `false` | 设为 `1`/`true`/`yes`/`on` 且 `format=json` 时，为本次新生成的文件登记一次性 `download_token`；缓存文件不登记 |

`format=file`：直接返回音频附件流（`Content-Disposition: attachment`，`Content-Type` 为 `audio/<文件类型>`），并附带 `X-Download-Message` 和 `X-Download-Filename` 响应头。

`format=json`：返回的 `data` 包含 `music_id`、`name`、`artist`、`album`、`quality`、`quality_name`、`file_type`、`file_size`、`file_size_formatted`、`file_path`、`filename`、`duration`（毫秒）、`from_cache`；在 `local` 模式下新生成音频还会返回 `download_token`。开启 `sidecar` 时还会返回 `sidecars`，结构示意：

```json
{
  "lyrics": {"filename": "歌手 - 歌曲名 [lossless].lrc", "created": true, "token": "..."},
  "cover": {"filename": "歌手 - 歌曲名 [lossless].jpg", "created": true, "token": "..."}
}
```

其中 `token` 仅在 `local` 模式且文件为本次新生成时返回；生成失败时对应项为 `{"error": "..."}`。

示例（保存到服务器并生成外挂文件）：

```bash
curl -X POST http://127.0.0.1:5000/Download -H "Content-Type: application/json" -d '{"id":"185668","quality":"lossless","format":"json","sidecar":"1"}'
```

示例（直接获取音频文件流且不保留新文件）：

```bash
curl -OJ -X POST http://127.0.0.1:5000/Download -H "Content-Type: application/json" -d '{"id":"185668","quality":"standard","format":"file","keep":"false"}'
```

示例（本地模式获取一次性 token，由浏览器后续下载）：

```bash
curl -X POST http://127.0.0.1:5000/Download -H "Content-Type: application/json" -d '{"id":"185668","quality":"lossless","format":"json","local":"1"}'
```

### 7. `/download/file`

下载 `data/downloads/` 目录下的文件，仅允许该目录下的普通文件，不接受路径分隔符。

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `token` | 二选一 | 一次性下载令牌。成功领取后文件在响应完成后删除；令牌无效、已过期或文件不存在时返回 `404` |
| `name` | 二选一 | `data/downloads/` 下已有文件名。仅当 `token` 未提供时生效；下载后不删除文件 |

返回文件附件流，并按扩展名设置常见 MIME 类型（音频、`.lrc`、图片等）。

示例：

```bash
curl -OJ "http://127.0.0.1:5000/download/file?token=<一次性令牌>"
curl -OJ "http://127.0.0.1:5000/download/file?name=<已存在的文件名>"
```

### 8. `/qr/generate`

`POST /qr/generate`，无需参数。返回的 `data` 包含：

- `key`：二维码 unikey；
- `qr_data_uri`：SVG 格式二维码 Data URI（不依赖 Pillow）；
- `expires_in`：有效期，固定为 `180` 秒。

### 9. `/qr/status`

`GET /qr/status?key=<unikey>`，`key` 必填。返回的 `data.state` 对应扫码状态：

| `state` | `code` | 说明 |
| --- | --- | --- |
| `waiting` | 801 | 等待扫码 |
| `scanned` | 802 | 已扫码，等待手机确认 |
| `success` | 803 | 登录成功，Cookie 已写入 `data/cookie.txt` |
| `expired` | 800 | 二维码已过期 |

登录成功时服务端会保存包含 `MUSIC_U`、`__csrf`（若返回）、`os=pc`、`appver=8.9.70` 的 Cookie 字符串，并备份已有 `data/cookie.txt`。

### 10. `/api/info`

`GET /api/info`，返回服务名称、版本、接口端点列表、支持的音质列表和部分配置展示信息。

---

## 音质参数

`/song` 的 `level` 与 `/download` 的 `quality` 接受以下取值：

| 参数值 | 页面显示名称 |
| --- | --- |
| `standard` | 标准音质 |
| `exhigh` | 极高音质 |
| `lossless` | 无损音质 |
| `hires` | Hi-Res音质 |
| `sky` | 沉浸环绕声 |
| `jyeffect` | 高清环绕声 |
| `jymaster` | 超清母带 |
| `vivid` | 臻音全景声 |
| `dolby` | 杜比全景声 |

实际可用音质及下载结果取决于账号 Cookie 权限、歌曲版权和网易云接口返回；传入列表外的值会返回参数错误。

---

## 配置与运行说明

- **监听地址**：默认 `0.0.0.0:5000`（`main.py` 中 `APIConfig` 的默认值），`debug=False`。
- **数据目录**：默认项目根目录下的 `data/`（与启动时工作目录无关），可通过 `DATA_DIR` 环境变量覆盖；Docker 镜像内设置为 `/data`，对应 Compose 挂载的 `./data:/data`。
- **下载目录**：默认 `data/downloads/`（启动时自动创建；Docker 中为 `/data/downloads/`）。
- **日志**：输出到控制台及 `data/music_api.log`（Docker 中为 `/data/music_api.log`）。
- **Cookie 文件**：默认 `data/cookie.txt`；扫码登录保存前会备份旧文件为 `data/cookie.backup.<时间戳>.txt`。`data/` 内容默认被 `.gitignore` 排除（保留 `data/.gitkeep`）。
- **环境变量**：
  - `DATA_DIR`：数据根目录；默认项目根目录下的 `data/`，Docker 镜像中为 `/data`。
  - `LOCAL_DOWNLOAD_TTL`：本地下载一次性 token 及新生成临时文件的有效期（秒），默认 `300`。
  - `LOCAL_DOWNLOAD_CLEANUP_INTERVAL`：后台清理线程的运行间隔（秒），默认 `30`，最小为 `1`。
- 当前版本不读取 `.env` 文件；上述环境变量直接通过进程环境设置，例如：

```bash
DATA_DIR=/srv/netease-data LOCAL_DOWNLOAD_TTL=600 LOCAL_DOWNLOAD_CLEANUP_INTERVAL=60 python main.py
```

---

## 目录结构

```text
.
├── main.py                           # Flask 入口、路由、本地下载 token 与清理
├── requirements.txt                  # Python 依赖
├── LICENSE                           # MIT License
├── Dockerfile                        # Docker 镜像构建文件
├── docker-compose.yml                # Docker Compose 配置（挂载 ./data:/data）
├── .dockerignore                     # 构建上下文忽略列表（排除 Cookie、下载、日志等）
├── .gitignore
├── data/                             # 默认数据目录（downloads、cookie.txt、music_api.log；内容不入库）
│   └── .gitkeep
├── templates/
│   └── index.html                    # 页面模板
├── static/
│   ├── css/                          # bootstrap.min.css、APlayer.min.css、style.css
│   ├── js/                           # jquery.min.js、APlayer.min.js、bootstrap.bundle.min.js、app.js
│   └── img/backgroud.jpeg            # 页面背景图
└── src/
    ├── config.py                     # 数据目录与默认文件路径（支持 DATA_DIR 覆盖）
    ├── api/music_api.py              # 网易云 API 封装（搜索、歌曲、歌词、歌单、专辑、扫码）
    ├── auth/qr_login.py              # 二维码登录、cookie.txt 读写与备份
    └── downloader/music_downloader.py # 下载、缓存、元数据写入、外挂歌词/封面
```

---

## 注意事项

- 请遵守相关法律法规及网易云音乐服务条款，仅将本项目用于个人学习与合法用途，不要将下载内容用于商业传播。
- `data/cookie.txt`、`data/cookie.*.txt` 属于敏感登录凭据，请勿提交到 Git 或分享给他人。
- 高音质/VIP 音质需要有效账号 Cookie，且受歌曲版权与接口限制；Cookie 失效后请重新扫码登录。
- 删除 `data/downloads/` 中对应文件可强制重新下载；同一音质已存在的文件会直接复用缓存。
- 本地下载模式下，新生成的文件会在被浏览器领取后删除，未领取的文件在 TTL 到期后清理；已有缓存文件不会被删除。
- 未安装 `ffmpeg` 时仍可正常下载，但不会写入音频元数据与内嵌封面；MP3 标准歌词帧写入依赖 `mutagen`（已包含在 `requirements.txt` 中）。

---

## 上游仓库与 License

- **上游仓库**：[Suxiaoqinx/Netease_url](https://github.com/Suxiaoqinx/Netease_url)
- **本 fork 仓库**：[Asamiya-Shiina/Netease_url-Asamiya](https://github.com/Asamiya-Shiina/Netease_url-Asamiya)
- **License**：[MIT License](LICENSE)，原始版权声明 `Copyright (c) 2024 Suxiaoqinx`。本 fork 的新增与修改同样遵循 MIT License。
- **维护说明**：本仓库基于上游代码修改，新增功能与修改由 fork 维护者（Asamiya-Shiina）维护，并非上游官方发布；上游项目相关的在线演示、文档、博客等外部链接不属于本 fork 的维护范围。
- **上游致谢**：上游 README 中致谢 [Ravizhan](https://github.com/ravizhan)。
- **问题反馈**：请在本仓库提交 [Issue](https://github.com/Asamiya-Shiina/Netease_url-Asamiya/issues)。

欢迎 Star、Fork 和 PR。
