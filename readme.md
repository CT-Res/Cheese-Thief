# 奶酪大盗模拟器（网页版/多端）

本项目是“奶酪大盗”桌游的在线模拟器，支持多玩家通过网页浏览器或 WebSocket 客户端参与游戏。服务端基于 Python `websockets` 实现，支持内网穿透（如 cpolar），客户端为 HTML 网页，无需 Python 环境。

---

## 目录结构

```
algo/cheese/
├── server.py         # WebSocket服务端，负责游戏逻辑
├── client.html       # 网页客户端，浏览器直接打开即可游玩
```

---

## 一、运行环境准备

### 1. Python 依赖

服务端需 Python 3.7+，并安装 websockets：

```bash
pip install websockets
```

### 2. 内网穿透（可选）

如需让外网玩家访问，推荐使用 [cpolar](https://www.cpolar.com/) 或 [ngrok](https://ngrok.com/)。

---

## 二、服务端启动

1. **运行服务端**

```bash
python server.py
```

2. **输入玩家人数**（如 4~8）

3. **等待所有玩家连接**  
   服务端会显示 WebSocket 地址（如 `ws://0.0.0.0:8765`），此时客户端可连接。

---

## 三、客户端使用

### 1. 网页客户端

- 直接用浏览器打开 `client.html`。
- 在页面顶部的 WebSocket 地址处，填写服务器公网 ws 地址（如 `ws://xxx.cpolar.top`）。
- 按提示操作即可参与游戏。

### 2. WebSocket 地址填写说明

- **本地测试**：`ws://localhost:8765`
- **cpolar/内网穿透**：`ws://xxx.cpolar.top`（cpolar 控制台会显示公网 ws 地址）

---

## 四、cpolar 内网穿透配置

1. **启动 cpolar**（假设端口为 8765）

```bash
cpolar http 8765
```

2. **获取公网 ws 地址**  
   控制台会显示类似 `ws://6f1e5d33.r19.vip.cpolar.cn`，将此地址填入 `client.html` 的 WebSocket 连接栏。

---

## 五、游戏流程说明

- 服务端等待所有玩家连接，自动分配身份、点数。
- 大盗指定帮凶（如有），帮凶身份自动通知。
- 睡神按规则查验，系统自动结算查验结果。
- 全员投票选出大盗，系统公布投票与真实身份。
- 游戏结束，所有玩家断开连接。

---

## 六、常见问题

- **网页无法连接？**  
  检查服务端是否运行、cpolar 隧道是否开启、WebSocket 地址是否正确。
- **浏览器安全限制？**  
  需使用 ws:// 或 wss:// 协议，不能用原生 TCP。
- **连接人数不足？**  
  服务端会等待设定人数全部连接后才开始游戏。

---

## 七、鸣谢

- 游戏规则参考自桌游《奶酪大盗》
- 技术栈：Python websockets、HTML5

---

如有问题欢迎反馈