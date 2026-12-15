# xianyu-auto-publish

**一条命令把闲置挂上闲鱼网页版。** 复用你本机 Chrome/Edge 里已登录的闲鱼，不走第三方服务，不碰账号密码。

> Publish a Goofish (闲鱼) listing from the command line, through your own browser over CDP.

---

## 为什么做这个

闲鱼网页版发布要点的东西很多，而且有几个坑：描述框是 `contenteditable` 不是 `textarea`；分类在传完图、写完描述之后才出现，还是 ant-design 的下拉（按坐标点经常点不动）；价格框是 `placeholder="0.00"` 的输入框；卖虚拟物品/服务要选「无需邮寄」。

这个工具把这些已知的坑都封装掉了，一条命令走完：传图 → 描述 → 分类 → 价格 → 无需邮寄 → 发布，并把结果读回来。

## 需要什么

- Python 3.9+
- Chrome / Edge，带 `--remote-debugging-port` 启动（**你自己的账号登录态就在这个浏览器里**）
- `pip install websockets`（或用 `pip install -e .` 装成本包）

启动调试浏览器（任选其一，端口 9222）：

```bash
# macOS
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --remote-debugging-port=9222 --user-data-dir="$HOME/.chrome-debug"

# Windows (Edge)
"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="C:\edge-debug"

# Linux
google-chrome --remote-debugging-port=9222 --user-data-dir="$HOME/.chrome-debug"
```

用它打开一次 <https://www.goofish.com> 登录（扫码），之后这个 profile 里就带着登录态。

## 用法

1. 写一个 `item.json`：

```json
{
  "images": ["cover.png"],
  "description": "整理好的电子资料一份，付款后发链接。",
  "category": "电子资料",
  "price": "19",
  "no_shipping": true
}
```

2. 先空跑（填完所有字段，**不点发布**，看回读结果对不对）：

```bash
xianyu-publish publish --spec item.json --dry-run --pretty
```

3. 没问题再真发：

```bash
xianyu-publish publish --spec item.json --pretty
```

回读的 JSON 长这样：

```json
{
  "status": "dry_run",
  "upload": "ok",
  "desc_len": 23,
  "category_ok": true,
  "price": "19",
  "no_shipping_ok": true,
  "fields": {"desc_len": 23, "price": "19", "category_text": "分类：电子资料"}
}
```

`status` 的取值：`ok`（已离开发布页 / 拿到 item 链接）、`dry_run`、`need_auth`、`no_publish_button`、`unknown`。

看当前浏览器开着哪些页：

```bash
xianyu-publish pages
```

## 字段说明

| 字段 | 必填 | 说明 |
|---|---|---|
| `images` | 是 | 本地图片路径数组 |
| `description` | 是 | 闲置描述（≤1500 字） |
| `category` | 否 | 类目名，如「电子资料」「其他服务」 |
| `price` | 否 | 价格，字符串或数字 |
| `no_shipping` | 否 | 默认 `true`（虚拟物品/服务） |
| `country` | 否 | 「出版国家/地区」，个别类目要 |
| `port` | 否 | 调试端口，默认 9222 |
| `url_match` | 否 | 要接管的标签页 URL 匹配串，默认 `goofish.com` |

## 已知边界（先看这里，省掉踩坑）

- **类目识别可能跑偏**：图传了、描述还没写进去时，闲鱼的自动识别会落到奇怪的类目。本工具的顺序是先描述后分类。
- **实名/发布认证弹窗**：点发布后若弹「完成认证才可继续发布，请使用手机扫码」，只能本人在手机上扫。工具会返回 `need_auth`，**这表示没有发布成功**，别当成功。
- **不是所有类目都能网页发**：部分类目会提示"网页版暂不支持发布此分类，请使用闲鱼 APP 扫码继续"。脚本改不了这个，换类目或走 App。
- 只适配**网页版发布页**；不处理消息、不做客服、不碰登录。
- 闲鱼页面改版可能让选择器失效——工具里所有定位都是"先等页面、再回读验证"，失效时返回 `unknown` 而不是假成功。

## 测试

不需要真账号：`tests/mock_publish.html` 是一个模仿发布页的本地页面（contenteditable、ant-select 类目、0.00 价格框、无需邮寄、发布按钮）。

```bash
# 需要一个开着 remote debugging 的 Chromium (端口 9222)
python tests/smoke_mock.py --port 9222
```

## 许可

MIT
