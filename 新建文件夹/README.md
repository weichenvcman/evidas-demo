# Evidas 本地 HTTP 版 · 云端部署包

这是一个纯 HTML + Python 标准库 `http.server` 部署包，直接提供页面和 API。运行时不依赖 Flask、Django 或 pandas。

## 包内文件

```text
app.py                      HTTP 服务、页面路由、数据 API、计费/账户 API
templates/                  财务数据、股价行情、个人中心、联系我们页面
static/                     CSS、JS、Evidas logo
vistry_demo.db              当前演示数据库（含财务、行情、账户、任务、解锁记录）
data/                       原始 Excel 数据
seed.py                     从 Excel 重建数据库
import_ftse100_prices.py    重新导入 FTSE100 100 家公司周线价格（YHSTD，雅虎财经，Open/Close）
requirements.txt            仅 seed/导入脚本需要 openpyxl
Dockerfile                  Docker 部署
Procfile                     Render/Heroku 类平台启动命令
start.sh                    Linux 启动脚本
render.yaml                 Render 示例配置
README_LOCAL.md             本地版功能、账户、计费、数据说明
```

## 本地/服务器直接运行

要求 Python 3.10+，推荐 Python 3.12。

```bash
pip install -r requirements.txt
python app.py
```

默认只监听本机：

```text
http://127.0.0.1:8765/
```

用环境变量打开局域网/云端访问：

```powershell
$env:DEMO_HOST="0.0.0.0"
$env:DEMO_PORT="8765"
python app.py
```

Linux/macOS：

```bash
DEMO_HOST=0.0.0.0 DEMO_PORT=8765 python app.py
```

## 云端环境变量

| 变量 | 说明 | 默认值 |
|---|---|---|
| `DEMO_HOST` | 监听地址；云端必须为 `0.0.0.0` | 本机 `127.0.0.1`；检测到 `PORT` 时为 `0.0.0.0` |
| `DEMO_PORT` | 监听端口 | `PORT` 或 `8765` |
| `PORT` | 云平台自动注入的端口，`DEMO_PORT` 未设置时使用 | 无 |
| `EV_DB_PATH` | SQLite 数据库路径，可指向持久化磁盘 | 包内 `vistry_demo.db` |
| `EV_ADMIN_KEY` | 隐藏管理员面板密钥 | `evidas-admin`（仅建议 Demo 使用） |
| `EV_UNLOCK_PRICE` | 数据解锁价格（人民币） | `50` |

健康检查：

```text
GET /healthz
```

返回：

```json
{"ok": true}
```

## Docker 部署

```bash
docker build -t evidas-demo .
docker run -d \
  --name evidas-demo \
  -p 8765:8765 \
  -e EV_ADMIN_KEY="请替换为你的管理员密钥" \
  -e EV_UNLOCK_PRICE="50" \
  evidas-demo
```

访问：

```text
http://服务器地址:8765/
```

> 容器内 SQLite 默认写在容器文件系统，重新部署/重建容器会丢失余额、解锁和任务记录。生产部署请把数据库放到持久化磁盘，并设置 `EV_DB_PATH`。

持久化磁盘示例：

```bash
docker run -d \
  --name evidas-demo \
  -p 8765:8765 \
  -v /srv/evidas-data:/data \
  -e EV_DB_PATH="/data/vistry_demo.db" \
  -e EV_ADMIN_KEY="请替换" \
  evidas-demo
```

首次使用持久化磁盘时，把包里的 `vistry_demo.db` 复制到对应目录，或先运行一次初始化流程。

## Render / Railway / Heroku 类平台

### Docker 方式

直接使用 `Dockerfile`，平台会按文件构建；容器端口使用平台注入的 `PORT` 或默认 `8765`。

### 原生 Python 方式

- Build Command：`pip install -r requirements.txt`
- Start Command：`python app.py`
- 环境变量：
  - `DEMO_HOST=0.0.0.0`
  - `EV_ADMIN_KEY=你的密钥`
  - `EV_UNLOCK_PRICE=50`
  - 如平台要求端口，设置平台提供的 `PORT`

`render.yaml` 是 Render 的示例配置，可按实际项目修改。

更多关于 Python 版本的信息见 `runtime.txt`。

## 账号与链接

数据库内置：

```text
user_id=1 赵三
user_id=2 管理员
user_id=3 客户A，余额 2000
user_id=4 客户B，余额 2000
```

云端链接示例（把域名替换成实际域名）：

```text
https://你的域名/?user_id=3
https://你的域名/account?user_id=3
https://你的域名/?user_id=4
https://你的域名/account?user_id=4
```

隐藏管理员入口：

```text
https://你的域名/account?user_id=3&admin_key=你的EV_ADMIN_KEY
```

> 当前 `user_id` 链接不是真实登录，只是 Demo 账号上下文。公开云端部署前应接入真实登录、权限和密码体系，并修改默认 `EV_ADMIN_KEY`。

## 数据重建

```bash
python seed.py
```

注意：`seed.py` 会重建财务、行情和公司表；已有账号、解锁、下载任务记录可能受影响。生产环境请先备份数据库。

重新导入两家 FTSE 100 公司股价：

```bash
python import_ftse100_prices.py
```

## 部署前检查清单

- [ ] 设置强随机 `EV_ADMIN_KEY`
- [ ] 设置 `DEMO_HOST=0.0.0.0`
- [ ] 确认平台监听端口与 `PORT`/`DEMO_PORT` 一致
- [ ] 把数据库放到持久化磁盘（如需要保留账户/任务）
- [ ] 配置 HTTPS（平台通常自动提供）
- [ ] 生产环境接入真实登录与支付
- [ ] 不要把数据库和默认管理员密钥公开在代码仓库

更多业务功能说明见 `README_LOCAL.md`。
