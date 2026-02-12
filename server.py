import asyncio
import websockets
import random

# 游戏配置
HOST = '0.0.0.0'
PORT = 8765

# 全局状态
connected_players = []
game_started = False
player_count_needed = 4 

async def send_msg(ws, msg):
    """发送消息的辅助函数"""
    try:
        await ws.send(msg)
    except Exception as e:
        print(f"Send error: {e}")

async def recv_msg(ws):
    """接收消息的辅助函数"""
    try:
        return await ws.recv()
    except Exception as e:
        print(f"Recv error: {e}")
        return ""

async def run_game(n, player_sockets):
    print(f"所有 {n} 名玩家已连接，游戏开始！")

    # === 0. 规则配置 ===
    num_accomplices = 0
    if 5 <= n <= 6: num_accomplices = 1
    elif n >= 7: num_accomplices = 2
    is_mutual_recognition = (n == 6 or n == 8)

    # === 1. 初始化分配 ===
    roles = ['睡神'] * n
    thief_idx = random.randint(0, n - 1)
    roles[thief_idx] = '大盗'
    thief_id = thief_idx + 1
    dice = [random.randint(1, 6) for _ in range(n)]
    
    # 预计算时间表
    time_schedule = {t: [] for t in range(1, 7)}
    for idx, d in enumerate(dice):
        time_schedule[d].append(idx + 1)

    # === 2. 发送基础信息 (Phase 1) ===
    sim_cheese_holder = 0 
    player_init_info = {}

    for t in range(1, 7):
        current_wakers = time_schedule[t]
        if not current_wakers: continue
        
        thief_waking = (thief_id in current_wakers)
        if thief_waking: sim_cheese_holder = thief_id
        
        for pid in current_wakers:
            wake_mates = [p for p in current_wakers if p != pid]
            wake_mates_str = str(wake_mates) if wake_mates else "无"
            
            status_msg = ""
            if pid == thief_id:
                status_msg = "在 (你是大盗)"
            else:
                if thief_waking:
                    status_msg = f"被玩家{thief_id}偷走"
                else:
                    status_msg = "在" if (sim_cheese_holder == 0 or sim_cheese_holder == pid) else "不在"
            
            player_init_info[pid] = {
                "status": status_msg,
                "mates": wake_mates_str,
                "can_check": (not thief_waking) and (len(current_wakers) == 1)
            }

    # 发送基础面板
    init_tasks = []
    for i in range(n):
        pid = i + 1
        info = player_init_info.get(pid, {"status": "未知", "mates": "无", "can_check": False})
        msg = (f"\n=== 你的信息 (玩家{pid}) ===\n"
               f"身份: {roles[i]}\n"
               f"点数: {dice[i]}点\n"
               f"醒来时奶酪状态: {info['status']}\n"
               f"同醒玩家: {info['mates']}\n"
               f"------------------------\n")
        init_tasks.append(send_msg(player_sockets[i], msg))
    await asyncio.gather(*init_tasks)

    # === 3. 大盗行动阶段 (Phase 2) ===
    accomplice_ids = []
    
    if num_accomplices > 0:
        print("进入大盗指定帮凶阶段...")
        
        # 通知其他人等待
        wait_tasks = []
        for i in range(n):
            if i != thief_idx:
                wait_tasks.append(send_msg(player_sockets[i], "等待大盗行动中...\n"))
        if wait_tasks:
            await asyncio.gather(*wait_tasks)

        # 询问大盗
        ws_thief = player_sockets[thief_idx]
        prompt = f"【行动】请输入 {num_accomplices} 个玩家号码作为帮凶 (空格分隔):"
        await send_msg(ws_thief, prompt)
        
        resp = await recv_msg(ws_thief)
        try:
            parts = resp.split()
            acc_list = [int(x) for x in parts[:num_accomplices] if int(x) != thief_id]
            accomplice_ids = acc_list
        except:
            print("大盗输入无效，无帮凶。")
            await send_msg(ws_thief, "输入格式错误，本次无帮凶。\n")
        else:
            await asyncio.sleep(2)
            await send_msg(ws_thief, "帮凶确认。\n")
        
        # 更新帮凶角色
        for acc_id in accomplice_ids:
            if 1 <= acc_id <= n:
                roles[acc_id-1] = "帮凶"
                
        # 分发帮凶通知
        notify_tasks = []
        for i in range(n):
            pid = i + 1
            if pid in accomplice_ids:
                partners = [str(x) for x in accomplice_ids if x != pid]
                p_str = ",".join(partners) if partners else "无"
                
                secret = f"\n[系统通知] 你已被选中为 <帮凶>！\n你的同伙: {p_str}\n"
                if is_mutual_recognition:
                    secret += f"大盗是: 玩家{thief_id}\n"
                else:
                    secret += "你 <不知道> 大盗是谁。\n"
                notify_tasks.append(send_msg(player_sockets[i], secret))
                
            elif pid == thief_id and accomplice_ids:
                 notify_tasks.append(send_msg(player_sockets[i], f"\n[系统通知] 你的帮凶是: {accomplice_ids}\n"))
        if notify_tasks:
            await asyncio.gather(*notify_tasks)

    # === 4. 查验行动阶段 (Phase 3) ===
    print("进入玩家查验阶段...")
    targets = [0] * n 
    
    async def handle_checker_async(idx, ws, can_check):
        t_val = 0
        if can_check:
            await send_msg(ws, "【行动】请输入你想查验的对象号码 (0代表桌面):")
            resp = await recv_msg(ws)
            try:
                t_val = int(resp)
                await send_msg(ws, "查验请求已提交，等待结算...\n")
            except:
                t_val = 0
                await send_msg(ws, "输入错误，默认查桌面。\n")
        else:
            await send_msg(ws, "本轮你无法查验 (大盗身份 或 多人同时醒来)，等待其他玩家...\n")
        return idx, t_val

    check_tasks = []
    for i in range(n):
        pid = i + 1
        info = player_init_info.get(pid, {})
        can_check = info.get('can_check', False)
        check_tasks.append(handle_checker_async(i, player_sockets[i], can_check))
        
    results = await asyncio.gather(*check_tasks)
    for idx_res, val_res in results:
        targets[idx_res] = val_res

    # === 5. 结算与结果发送 (Phase 4) ===
    await asyncio.sleep(5)
    print("计算结果并发送...")
    current_cheese_holder = 0
    results_str_map = [""] * n
    
    for t in range(1, 7):
        current_wakers = time_schedule[t]
        if not current_wakers: continue
        
        simultaneous = len(current_wakers) > 1
        thief_waking = (thief_id in current_wakers)
        
        for pid in current_wakers:
            idx = pid - 1
            target = targets[idx]
            
            # 只有可以查验的人才有结果文本，其他人不显示"错误"
            if not simultaneous and not (pid == thief_id):
                has_cheese = "有" if target == current_cheese_holder else "无"
                t_name = "桌面" if target == 0 else f"玩家{target}"
                target_dice = dice[target-1] if target > 0 else "桌面"
                results_str_map[idx] += f"[时间{t}] 查验 {t_name} -> 结果: {has_cheese, target_dice}\n"

        # 物理更新
        if thief_waking:
            current_cheese_holder = thief_id

    # 发送查验结果
    report_tasks = []
    for i in range(n):
        res = results_str_map[i]
        if not res:
            res = "(本局你没有进行有效查验)\n"
        report_tasks.append(send_msg(player_sockets[i], f"\n=== 天亮了 (查验报告) ===\n{res}\n----------------\n"))
    await asyncio.gather(*report_tasks)

    # === 6. 投票阶段 (Phase 5) ===
    print("进入投票阶段...")
    votes = [0] * n

    async def handle_vote_async(idx, ws):
        await send_msg(ws, "【投票】请讨论并投票，输入你认为是大盗的玩家号码:")
        resp = await recv_msg(ws)
        v_val = 0
        try:
            v_val = int(resp)
            await send_msg(ws, f"已投给: {v_val}号\n")
        except:
            await send_msg(ws, "无效票 (视为弃权)\n")
        return idx, v_val

    vote_tasks = [handle_vote_async(i, player_sockets[i]) for i in range(n)]
    vote_results = await asyncio.gather(*vote_tasks)
    
    for idx_res, val_res in vote_results:
        votes[idx_res] = val_res

    # 统计投票
    vote_count = {}
    for v in votes:
        if v > 0:
            vote_count[v] = vote_count.get(v, 0) + 1
    
    vote_result_str = ", ".join([f"玩家{k}({v}票)" for k,v in vote_count.items()])
    if not vote_result_str: vote_result_str = "无有效投票"

    # === 7. 最终结算发送 ===
    final_loc = "桌面" if current_cheese_holder == 0 else f"玩家{current_cheese_holder}"
    
    end_tasks = []
    for i in range(n):
        ws = player_sockets[i]
        full_msg = (f"\n=== 最终结局 ===\n"
                    f"大家投票结果: {vote_result_str}\n"
                    f"----------------\n"
                    f"真实奶酪位置: {final_loc}\n"
                    f"大盗是: 玩家{thief_id}\n"
                    f"帮凶是: {accomplice_ids}\n"
                    f"游戏结束！")
        
        # 发送并关闭
        async def send_and_close(websocket, message):
            await send_msg(websocket, message)
            await asyncio.sleep(1)
            await websocket.close()
            
        end_tasks.append(send_and_close(ws, full_msg))
    
    await asyncio.gather(*end_tasks)
    print("游戏正常结束，连接已关闭。")

async def server_handler(websocket):
    global game_started
    if game_started:
        await websocket.send("游戏已开始，无法加入。")
        await websocket.close()
        return

    connected_players.append(websocket)
    p_id = len(connected_players)
    await websocket.send(f"欢迎 P{p_id}. 等待其他人...\n")
    print(f"P{p_id} 已连接: {websocket.remote_address}")

    # 保持连接直到游戏结束
    try:
        await websocket.wait_closed()
    except:
        pass

async def main():
    global player_count_needed, game_started
    
    try:
        player_count_needed = int(input("请输入通过网络游玩的人数: "))
    except:
        player_count_needed = 4
    
    print(f"WebSocket 服务器运行在 ws://{HOST}:{PORT}")
    print(f"等待 {player_count_needed} 人连接...")

    # 启动 WebSocket 服务器
    async with websockets.serve(server_handler, HOST, PORT):
        # 等待玩家凑齐
        while len(connected_players) < player_count_needed:
            await asyncio.sleep(0.5)
        
        game_started = True
        # 给最后一名连接者一点时间
        await asyncio.sleep(1)
        
        # 运行游戏逻辑
        await run_game(player_count_needed, connected_players)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n服务器已停止")