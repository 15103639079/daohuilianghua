# 道量化 - API文档

## 基础信息

- **Base URL**: `http://localhost:8000/api/v1`
- **认证方式**: JWT Bearer Token
- **数据格式**: JSON

## API 端点

### 1. 用户相关 `/user`

#### 1.1 登录

```
POST /user/login
```

请求体:
```json
{
  "username": "string",
  "password": "string"
}
```

响应:
```json
{
  "access_token": "string",
  "token_type": "bearer"
}
```

#### 1.2 注册

```
POST /user/register
```

请求体:
```json
{
  "username": "string",
  "password": "string",
  "email": "string"
}
```

### 2. 交易相关 `/trading`

#### 2.1 下单

```
POST /trading/order
```

请求体:
```json
{
  "symbol": "BTCUSDT",
  "side": "buy",
  "type": "limit",
  "quantity": 0.01,
  "price": 65000
}
```

响应:
```json
{
  "order_id": "string",
  "symbol": "string",
  "side": "string",
  "type": "string",
  "quantity": float,
  "price": float,
  "status": "string",
  "created_at": "ISO-8601 timestamp"
}
```

#### 2.2 查询订单

```
GET /trading/orders?symbol=BTCUSDT&limit=50
```

#### 2.3 撤单

```
DELETE /trading/order/{order_id}
```

#### 2.4 查询持仓

```
GET /trading/positions
```

### 3. 策略相关 `/strategy`

#### 3.1 创建策略

```
POST /strategy/create
```

请求体:
```json
{
  "name": "BTC网格策略",
  "type": "grid",
  "symbol": "BTCUSDT",
  "params": {
    "grid_size": 10,
    "grid_spacing": 0.01,
    "quantity_per_grid": 0.01
  }
}
```

#### 3.2 查询策略列表

```
GET /strategy/list
```

#### 3.3 启动策略

```
POST /strategy/{strategy_id}/start
```

#### 3.4 停止策略

```
POST /strategy/{strategy_id}/stop
```

#### 3.5 更新策略配置

```
PUT /strategy/{strategy_id}/config
```

#### 3.6 删除策略

```
DELETE /strategy/{strategy_id}
```

### 4. 账户相关 `/account`

#### 4.1 查询余额

```
GET /account/balance
```

响应:
```json
{
  "total_balance": float,
  "available_balance": float,
  "frozen_balance": float,
  "currency": "USDT",
  "assets": [
    {
      "symbol": "string",
      "quantity": float,
      "value": float
    }
  ]
}
```

#### 4.2 查询交易历史

```
GET /account/history?limit=50
```

#### 4.3 查询每日盈亏

```
GET /account/pnl/daily
```

## 错误响应

```json
{
  "detail": "错误信息"
}
```

常见错误码:
- 400: 请求参数错误
- 401: 未授权
- 404: 资源不存在
- 500:服务器错误