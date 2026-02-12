import socket
import sys

# 服务器配置 (根据需要修改IP)
HOST = '11.tcp.cpolar.top' 
PORT = 10195 

def main():
    print("正在连接奶酪大盗服务器...")
    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.connect((HOST, PORT))
    except Exception as e:
        print(f"连接失败: {e}")
        return

    print("=== 已连接 (等待游戏开始) ===")
    
    while True:
        try:
            # 持续接收服务器消息
            # 4096 字节通常够用，如果消息很长可能需要分包处理，但此处简化
            data = client.recv(4096).decode('utf-8')
            if not data:
                print("与服务器连接断开")
                break
            
            print(data) # 打印收到的所有文本信息

            # 判定游戏是否结束
            if "游戏结束" in data:
                break

            # === 关键修改 ===
            # 检测是否需要输入。关键字需与 Server 一致
            if "【行动】" in data or "【投票】" in data:
                while True:
                    user_input = input(">>> 请输入: ").strip()
                    # 简单防空
                    if user_input:
                        client.sendall(user_input.encode('utf-8'))
                        break

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"发生错误: {e}")
            break
    
    client.close()
    input("按回车键退出...")

if __name__ == "__main__":
    main()