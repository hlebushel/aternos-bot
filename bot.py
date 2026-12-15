import time
import os
import socket
import dns.resolver
import vk_api
from flask import Flask
from threading import Thread

# --- ВЕБ-СЕРВЕР ДЛЯ RENDER (НЕ ДАЕТ БОТУ ЗАСНУТЬ) ---
app = Flask('')

@app.route('/')
def home():
    return "Бот работает"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

Thread(target=run_web, daemon=True).start()
# ----------------------------------------------------

# --- НАСТРОЙКИ ---
# Токен берётся из переменной окружения, НЕ из кода!
VK_TOKEN = os.getenv("VK_TOKEN")
if not VK_TOKEN:
    raise RuntimeError("❌ Переменная VK_TOKEN не задана! Установите её в панели хостинга.")

SERVER_DOMAIN = "hlebushel-omoy.aternos.me"
CHECK_INTERVAL = 30
TCP_TIMEOUT = 5
REAL_PEER_ID = int(os.getenv("PEER_ID", "2000000001"))
# -----------------

vk_session = vk_api.VkApi(token=VK_TOKEN)
vk = vk_session.get_api()


def send_vk_message(text):
    try:
        vk.messages.send(
            peer_id=REAL_PEER_ID,
            message=text,
            random_id=vk_api.utils.get_random_id(),
            intent="default"
        )
        print(f"[ВК] Сообщение отправлено!")
    except Exception as e:
        print(f"[Ошибка ВК] {e}")


def get_srv_port():
    try:
        resolver = dns.resolver.Resolver()
        resolver.nameservers = ['8.8.8.8']
        answers = resolver.resolve(f'_minecraft._tcp.{SERVER_DOMAIN}', 'SRV')
        for rdata in answers:
            port = int(rdata.port)
            if port != 25565:
                return port
        return None
    except Exception as e:
        print(f"[DEBUG] DNS ошибка: {e}")
        return None


def check_tcp_connection(host, port):
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(TCP_TIMEOUT)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception:
        return False


def check_server():
    port = get_srv_port()
    if not port:
        return False, None
    if check_tcp_connection(SERVER_DOMAIN, port):
        return True, port
    try:
        ip = socket.gethostbyname(SERVER_DOMAIN)
        if check_tcp_connection(ip, port):
            return True, port
    except Exception:
        pass
    return False, port


def main():
    print(f"Бот запущен. Чат ВК: {REAL_PEER_ID}")
    send_vk_message("⚙️ Бот-мониторинг запущен!")

    was_online = False

    while True:
        is_online, port = check_server()

        if is_online and not was_online:
            send_vk_message(
                f"🟢 Сервер ЗАПУЩЕН!\n"
                f"🎮 Заходите играть!\n"
                f"📌 Адрес: {SERVER_DOMAIN}:{port}"
            )
            was_online = True
        elif not is_online and was_online:
            send_vk_message("🔴 Сервер отключился (OFFLINE).")
            was_online = False

        status = f"Онлайн (порт: {port})" if is_online else "Оффлайн"
        print(f"[{time.strftime('%H:%M:%S')}] {status}")
        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
