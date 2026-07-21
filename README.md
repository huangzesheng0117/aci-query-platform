# ACI Query Platform

ACI Query Platform 是一个面向 Cisco ACI 运维场景的内部查询与策略关系分析平台。

平台通过后端 API 统一调用 APIC，只做只读查询，不直接修改 ACI 配置。前端提供业务查询页面和系统维护页面，用于辅助网络运维人员快速查询 Endpoint、Contract、Filter、网段映射及策略可达性关系。

## 1. 项目背景

在 Cisco ACI 日常运维中，Endpoint、EPG、BD、Contract、Filter 等对象之间存在较多层级关系。

如果完全依赖 APIC GUI 手工查询，通常需要在多个页面之间反复跳转，效率较低，也不利于快速判断业务网段之间的策略关系。

本平台的目标是把 APIC 中分散的对象信息，通过统一查询入口整理成更适合运维人员使用的页面和接口。

## 2. 项目目标

本项目主要目标包括：

- 快速查询服务器 IP 或 MAC 所属的 Endpoint 信息
- 根据设备名称和物理接口、Port-Channel 或 vPC Policy Group 查询接入路径下的全部 Endpoint
- 快速定位 Endpoint 所在的 Tenant、AP、EPG、Leaf 和物理接口
- 快速查询 Contract 列表、属性和使用关系
- 快速查看 Filter 中定义的协议和端口
- 快速判断两个网段之间是否存在双向访问策略
- 提供审计日志、缓存状态、APIC 查询源状态和 Debug Raw 原始对象查询能力
- 通过统一后端封装，避免前端直接访问 APIC

## 3. 总体架构

平台采用 Web/API 层与 DB/Cache 层分离的方式部署。

```text
用户浏览器
   |
   v
Nginx
   |
   v
FastAPI Web/API 服务
   |
   +--> Cisco APIC 只读 API 查询
   |
   +--> PostgreSQL 审计日志
   |
   +--> Redis 查询缓存与 APIC 源状态
```

### 3.1 Web/API 层

Web/API 层负责：

- 提供前端页面
- 提供后端 REST API
- 统一调用 APIC 查询接口
- 整理 APIC 返回结果
- 实现双机房 APIC 查询源选择
- 写入审计日志
- 读取和写入 Redis 缓存

### 3.2 DB/Cache 层

DB/Cache 层负责：

- PostgreSQL：保存查询审计日志
- Redis：保存 APIC 查询缓存、缓存命中统计、APIC 查询源状态

## 4. 页面功能

平台前端分为两个页面：

- 业务查询页
- 系统维护页

### 4.1 业务查询页

业务查询页主要面向日常运维排障和策略核查。

当前包含以下功能：

| 功能 | 说明 |
| --- | --- |
| 网段明细 | 查询某个网段或主机 IP 匹配到的 EPG、BD 和子网 |
| 网段双向可达性分析 | 判断两个网段之间是否存在双向 Contract 关系 |
| Contract列表 | 查询指定 Tenant 下的 Contract 清单 |
| Contract属性 | 查询指定 Contract 的 Scope、Subject、Filter 等属性 |
| Contract明细 | 查询指定 Contract 的 Consumer、Provider 使用情况 |
| Filter明细 | 查询 Filter 内的协议、源端口、目的端口和服务提示 |
| 按设备接口查询Endpoint | 根据 Leaf 设备名称和物理接口、Port-Channel 或 vPC Policy Group 查询全部 Endpoint |
| 按IP查询Endpoint | 根据 IP 查询 Endpoint 所属 EPG、Leaf 和接口 |
| 按MAC查询Endpoint | 根据 MAC 查询 Endpoint 所属 EPG、Leaf 和接口 |

### 4.2 系统维护页

系统维护页主要面向平台维护和问题排查。

当前包含以下功能：

| 功能 | 说明 |
| --- | --- |
| APIC查询源状态 | 查看不同机房当前使用的 APIC 节点和失败计数 |
| 审计日志查询 | 查看平台 API 查询记录 |
| 缓存状态与清理 | 查看 Redis 缓存状态、命中率，并支持清理缓存 |
| Debug Raw原始对象查询 | 查询 APIC 原始 JSON，用于排障和对象核对 |

## 5. APIC 查询源策略

平台支持多机房 APIC 查询源。

每个机房可配置一组 APIC 地址。平台默认使用每组中的第一台 APIC，当当前 APIC 连续查询失败达到阈值后，自动切换到下一台 APIC。

不同机房的 APIC 数据互不混合，前端通过“查询机房”选择器决定本次查询使用哪一组 APIC 数据源。

设计原则：

- 同一机房内 APIC 作为同一数据源池
- 不同机房 APIC 数据独立
- 查询时必须明确选择机房
- 故障切换只在同一机房内部进行
- 不将不同机房的查询结果混合分析

## 6. 安全设计

> 公开仓库说明：README和仓库文件不应包含真实密码、Token、私钥、内部部署地址或内部项目现状文档。


本平台的核心原则是：

```text
只读查询，不做配置变更。
```

### 6.1 不修改 ACI 配置

平台只调用 APIC 的登录接口和 GET 查询接口。

平台不提供以下能力：

- 不创建 ACI 对象
- 不删除 ACI 对象
- 不修改 Contract
- 不修改 Filter
- 不修改 EPG
- 不修改 BD
- 不修改接口配置
- 不下发任何配置变更

### 6.2 前端不保存 APIC 账号

APIC 登录信息只由后端服务读取环境变量或本地配置文件。

前端页面不保存：

- APIC 用户名
- APIC 密码
- APIC Token
- 数据库密码
- Redis 密码

### 6.3 敏感配置不进入 Git

项目通过 `.gitignore` 排除以下内容：

- 环境变量文件
- 密码文件
- Token 文件
- 私钥文件
- 日志文件
- 运行时数据
- Python 缓存文件
- 临时备份文件

### 6.4 Redis 缓存降低 APIC 压力

平台对部分 APIC 查询结果进行 Redis 缓存，避免每次页面刷新都重复访问 APIC。

适合缓存的内容包括：

- Contract 列表
- Contract 属性
- Contract 使用关系
- Filter 明细
- EPG 与 BD 映射
- 网段可达性分析中间结果

### 6.5 Debug Raw 接口有限制

Debug Raw 仅用于排障和对象核对。

该接口不开放任意 APIC URL，只允许查询白名单 class 和受限制 DN。

### 6.6 审计日志

平台会记录 API 查询行为，便于后续追踪和排查。

审计内容包括：

- 查询时间
- 来源 IP
- 请求路径
- 查询参数
- 返回状态码
- 查询耗时
- User-Agent

## 7. 后端模块结构

当前后端已完成模块化重构。

```text
app.py
aciquery/
  main.py
  core/
    config.py
    db.py
    cache.py
  clients/
    apic.py
    apic_pool.py
  services/
    contract_service.py
    debug_service.py
    endpoint_service.py
    filter_service.py
    parsers.py
    policy_service.py
  routers/
    ai.py
    apic_sites.py
    audit.py
    business.py
    cache.py
    debug.py
    health.py
    web.py
  middleware/
    audit.py
templates/
  index.html
  query.html
  system.html
```

### 7.1 core

负责基础配置、数据库连接和缓存工具。

### 7.2 clients

负责 APIC 登录、APIC 查询、APIC 源池和故障切换。

### 7.3 services

负责具体业务逻辑，例如 Endpoint 查询、Contract 查询、Filter 查询、网段可达性分析。

### 7.4 routers

负责 FastAPI 路由分组。

### 7.5 middleware

负责审计日志等中间件能力。

## 8. 主要 API

### 8.1 健康检查

```text
GET /health
GET /health/postgres
GET /health/redis
GET /health/apic?site=<SITE>
```

### 8.2 业务查询 API

```text
GET /api/contracts
GET /api/contracts/{tenant}/{contract}
GET /api/contracts/{tenant}/{contract}/usage
GET /api/endpoint/by-ip
GET /api/endpoint/by-mac
GET /api/endpoint/by-interface
GET /api/mapping/subnet
GET /api/reachability/subnets
GET /api/filters/{tenant}/{filter_name}
```

### 8.3 系统维护 API

```text
GET  /api/audit/recent
GET  /api/audit/stats
GET  /api/cache/status
POST /api/cache/clear
GET  /api/debug/classes
GET  /api/debug/raw/class
GET  /api/debug/raw/mo
GET  /api/apic/sites/status
POST /api/apic/sites/reset
```

### 8.4 AI 预留 API

当前平台已预留统一查询入口，后续可供 AI Agent 或其他系统调用。

```text
GET /api/ai/capabilities
GET /api/ai/query
```

该能力当前仅作为后续扩展预留，不影响现有业务查询功能。

## 9. 运行方式

生产环境通过 systemd 托管服务。

```bash
systemctl status aci-query
systemctl restart aci-query
journalctl -u aci-query -n 100 --no-pager
```

## 10. 常用检查命令

### 10.1 编译检查

```bash
cd /opt/aci-query/app
/opt/aci-query/venv/bin/python -m py_compile app.py
/opt/aci-query/venv/bin/python -m compileall -q aciquery
```

### 10.2 健康检查

```bash
curl http://127.0.0.1/health
curl http://127.0.0.1/health/postgres
curl http://127.0.0.1/health/redis
curl "http://127.0.0.1/health/apic?site=SH8"
curl "http://127.0.0.1/health/apic?site=SH16"
```

### 10.3 页面访问

```text
/query
/system
```

## 11. 环境变量说明

实际环境变量文件不应提交到 Git 仓库。

常用配置项包括：

```text
APP_NAME
APP_ENV

APIC_USERNAME
APIC_PASSWORD
APIC_VERIFY_SSL
APIC_DEFAULT_SITE
APIC_FAIL_THRESHOLD
APIC_SH8_URLS
APIC_SH16_URLS

POSTGRES_HOST
POSTGRES_PORT
POSTGRES_DB
POSTGRES_USER
POSTGRES_PASSWORD

REDIS_HOST
REDIS_PORT
REDIS_DB
REDIS_PASSWORD

CACHE_ENABLED
CACHE_TTL_ENDPOINT
CACHE_TTL_POLICY
CACHE_TTL_DEFAULT
CACHE_VERSION
```

## 12. 当前状态

当前版本已完成：

- 后端模块化重构
- 业务查询页面
- 系统维护页面
- 双机房 APIC 查询源
- Redis 缓存
- PostgreSQL 审计日志
- Debug Raw 原始对象查询
- 按设备接口查询 Endpoint，支持物理接口、Port-Channel 和 vPC
- 新增功能完成31项自动化回归，失败0项
- GitHub 首次提交

## 13. 后续规划

后续可以继续补充：

- `.env.example`
- `requirements.txt`
- API 文档
- 架构说明文档
- 版本变更记录
- 更细粒度的权限控制
- 更完善的查询结果导出能力
- 更规范的前端组件化重构
