# 海拓 CRM

面向小型外贸团队的客户、询价和报价管理系统。后端使用 Flask 和 SQLite，前端使用原生 JavaScript 和本地 Lucide 图标。推荐 Python 3.12，无需安装 Node.js 或单独启动前端。

[本地启动](#本地启动) · [正式账套](#正式账套) · [测试与打包](#测试与打包) · [生产部署](#生产部署) · [备份与恢复](#备份与恢复) · [业务流程](#业务流程)

## 本地启动

首次使用请安装 Python 3.12 和 Git。已有源码时直接进入含有 `app.py` 的目录，跳过克隆步骤。

```sh
git clone https://github.com/weiqu19930901-png/manager-contract.git
cd manager-contract
```

### macOS 或 Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

若 PowerShell 禁止运行激活脚本，可跳过激活，将后续命令中的 `python` 换为 `.\.venv\Scripts\python.exe`。

打开 <http://127.0.0.1:8000>。新演示空间只有一条虚构客户 Nordic Living，已有空间保留原记录。演示模式允许匿名写入，仅用于本机体验。退出、清除 Cookie 或超过七天未访问可能丢失数据，请勿录入真实资料。

| 操作 | 命令或按键 |
| --- | --- |
| 停止前台服务 | 在运行服务的终端按 `Ctrl+C` |
| 再次启动 | 进入项目目录，激活虚拟环境后执行 `python app.py` |
| 改用 18765 端口 | `python -m flask --app app run --port 18765` |
| 本地开发热重载 | `python -m flask --app app run --debug --port 8000` |
| 退出虚拟环境 | `deactivate` |

以下命令均在项目根目录执行，Python 命令默认使用已激活的虚拟环境。

## 正式账套

先停止演示服务。首次建号时运行下列命令，为 `admin` 设置至少 10 位的密码。**重复执行会重置密码并注销现有管理员会话。**

```sh
python -m flask --app app admin
```

在本机以正式模式启动，按平台选择一组命令。

```sh
# macOS / Linux
DEMO=0 python app.py
```

```powershell
# Windows PowerShell
$env:DEMO = "0"
python app.py
# 停服后若要恢复默认演示模式，再执行下一行
Remove-Item Env:DEMO
```

正式账套初始为空。管理员可在系统设置中备份和创建成员。编辑可读写、导入导出，只读成员可查看业务数据并下载附件和客户报价。成员共享内部成本等资料，请仅授权可信同事。

| 环境变量 | 默认值 | 用途 |
| --- | --- | --- |
| `DEMO` | `1` | 设为 `0` 关闭匿名演示 |
| `CRM_DIR` | `instance/` | 持久化目录，存放含附件的 `trade.db` 和会话签名密钥 `secret` |
| `HTTPS_ONLY` | 未设置 | 设为 `1` 后浏览器只通过 HTTPS 发送会话 Cookie，仍需配置 TLS |

自定义数据目录时，**建号和启动必须使用同一路径**。在运行建号命令前，Linux 或 macOS 执行 `export CRM_DIR="$HOME/haituo-data"`，PowerShell 执行 `$env:CRM_DIR = "$HOME\haituo-data"`。新终端需重新设置。

## 测试与打包

先运行使用临时数据库的单元测试，再检查当前版本。

```sh
python -m unittest -v
git status --short
git log -1 --oneline
```

在 Git 仓库中执行以下命令，生成并检查源码包。只打包当前提交中列出的文件和静态资源，未提交的修改不会进入 ZIP。发布前确认列表中没有数据库、密钥或其他私密文件。

```sh
git archive --format=zip --prefix=manager-contract/ -o ../manager-contract.zip HEAD app.py model.py requirements.txt static test_app.py README.md
python -m zipfile -t ../manager-contract.zip
python -m zipfile -l ../manager-contract.zip
```

产物位于项目的上一级目录。ZIP 不含虚拟环境、运行数据或 Python 解释器。目标机器需安装 Python 并能下载依赖。在存放 ZIP 的目录执行以下命令，选择空的解压目录。

```sh
python -m zipfile -e manager-contract.zip release
cd release/manager-contract
```

若系统只有 `python3` 或 `py -3.12`，解压时使用相应命令。随后按[本地启动](#本地启动)创建虚拟环境、安装依赖并启动，或按下节部署。

## 生产部署

以下示例适用于 Linux。先在持久化目录创建管理员，再启动 Gunicorn。已有账套请指定原数据目录并跳过建号。Gunicorn 是额外的部署依赖。

```sh
export CRM_DIR="$HOME/haituo-data"
export DEMO=0
export HTTPS_ONLY=1
python -m pip install gunicorn
# 仅首次建号时执行
python -m flask --app app admin
python -m gunicorn --bind 127.0.0.1:8000 --workers 1 app:app
```

在反向代理上配置 HTTPS、访问控制和登录限流，将请求转发至本机 8000 端口。用进程管理器保持服务运行，并配置同一组环境变量。不要将 Flask 开发服务器或演示模式暴露到公网。

从 Git 更新时，先备份并停止服务，在干净的部署仓库中执行以下命令，再按原方式启动并核对登录、客户列表和附件。

```sh
git switch main
git pull --ff-only origin main
python -m pip install -r requirements.txt
python -m unittest -v
```

## 备份与恢复

1. 管理员在系统设置中下载数据库备份。备份含密码散列、正式业务记录、回收站和附件，请加密保存并定期验证。源码 ZIP 无法恢复业务数据。
2. 恢复前停止所有服务进程，另存整个数据目录，保留回退副本。
3. 将备份数据库复制到数据目录并命名为 `trade.db`。将原 `secret` 移到安全位置，应用重启时会生成新密钥，原会话随之失效。
4. 按原配置启动，核对管理员登录、客户数量及附件下载。若看到空账套，优先检查 `CRM_DIR` 和 `DEMO`。

## 业务流程

1. 新建客户、供应商和产品。支持从对应列表下载 Excel 模板，每次最多 2000 行，建议将电话和型号设为文本，日期按 YYYY-MM-DD 填写。公司、电话、邮箱在同类档案内查重，产品按型号查重，批量导入遇错整批回滚。
2. 点击档案详情添加多位联系人、跟进或附件。单次请求上限 9 MiB，支持 JPEG、PNG 预览。首页显示到期跟进，可勾选完成。日期按北京时间计算。
3. 新建客户询价，进入详情添加各家供货价。在采购比价按产品筛选，查看按人民币单价排序的记录。比较时还需核对含税、起订量、有效期和交期。
4. 从供货价生成单品报价。汇率为一单位报价币种对应的人民币金额。采购价按件，其余费用和退税按整单。毛利率模式用成本除以一减毛利率，加价率模式用成本乘以一加加价率。先将外币单价四舍五入至两位，再乘数量计算总价。利润按实际报价折回人民币计算。
5. 已保存报价保留买方、商品和金额快照。调整时复制为新版。对外请用详情内的客户版 Excel 或打印另存为 PDF。列表导出为内部数据，含成本，关联字段为记录 ID。
6. 有关联的档案需先移除引用才能删除。回收站恢复时先恢复被引用的档案。

## 适用范围

当前实现一期核心流程，适合小数据量，列表在浏览器内搜索。未实现单张多产品报价、按业务员隔离、后台推送、订单合同、收付款、物流或 AI 模块。
