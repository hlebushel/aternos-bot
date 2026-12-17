import asyncio
import time
import os
import socket
import dns.resolver
import vk_api
from flask import Flask
from threading import Thread
from pymax import WebClient, ExtraConfig

# --- ВЕБ-СЕРВЕР ДЛЯ RENDER (НЕ ДАЕТ БОТУ ЗАСНУТЬ) ---
app = Flask('')

@app.route('/')
def home():
    return "Бот ВК + MAX работает"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

Thread(target=run_web, daemon=True).start()
# ----------------------------------------------------

# --- НАСТРОЙКИ ---
VK_TOKEN = os.getenv("VK_TOKEN")
if not VK_TOKEN:
    raise RuntimeError("❌ Переменная VK_TOKEN не задана! Установите её в панели хостинга.")

MAX_USER_TOKEN = os.getenv("MAX_USER_TOKEN")
SERVER_DOMAIN = "hlebushel-omoy.aternos.me"
CHECK_INTERVAL = 30
TCP_TIMEOUT = 5
REAL_PEER_ID = int(os.getenv("PEER_ID", "2000000001"))
MAX_CHAT_ID = int(os.getenv("MAX_CHAT_ID", "-82509484885380"))
# -----------------

vk_session = vk_api.VkApi(token=VK_TOKEN)
vk = vk_session.get_api()

max_client = None
max_ready = False

def send_vk_message(text):
    try:
        vk.messages.send(
            peer_id=REAL_PEER_ID,
            message=text,
            random_id=vk_api.utils.get_random_id(),
            intent="default"
        )
        print("[ВК] Сообщение отправлено!")
    except Exception as e:
        print(f"[Ошибка ВК] {e}")

async def send_all_messages(text: str):
    # 1. Всегда отправляем в ВК
    await asyncio.to_thread(send_vk_message, text)
    
    # 2. Отправляем в MAX только если клиент подключён и активен
    if max_client and max_ready:
        try:
            await max_client.send_message(chat_id=MAX_CHAT_ID, text=text)
            print("[MAX] Сообщение отправлено!")
        except Exception as e:
            print(f"[Ошибка MAX при отправке] {e}")
    else:
        print("[MAX] Пропущено: клиент не подключён")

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
    except Exception:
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

async def run_max_safely():
    global max_client, max_ready
    if not MAX_USER_TOKEN:
        print("[MAX] Токен не указан, работает только ВК.")
        return

    try:
        max_client = WebClient(
            extra_config=ExtraConfig(
                token=MAX_USER_TOKEN,
                persist_session=True
            )
        )

        @max_client.on_start
        async def on_max_start():
            global max_ready
            max_ready = True
            print("[MAX] Успешно подключён!")

        await max_client.start()
    except Exception as e:
        max_ready = False
        print(f"[MAX] Клиент остановлен из-за ошибки (бот продолжает работу для ВК): {e}")

async def monitor_loop():
    # Запускаем MAX в фоне с защитой от падений
    asyncio.create_task(run_max_safely())
    await asyncio.sleep(7)  # Даём 7 секунд на подключение MAX

    print(f"Бот запущен. Чат ВК: {REAL_PEER_ID} | Чат MAX: {MAX_CHAT_ID}")
    await send_all_messages("⚙️ Бот-мониторинг запущен!")

    was_online = False

    while True:
        is_online, port = await asyncio.to_thread(check_server)

        if is_online and not was_online:
            await send_all_messages(
                f"🟢 Сервер ЗАПУЩЕН!\n"
                f"🎮 Заходите играть!\n"
                f"📌 Адрес: {SERVER_DOMAIN}:{port}"
            )
            was_online = True
        elif not is_online and was_online:
            await send_all_messages("🔴 Сервер отключился (OFFLINE).")
            was_online = False

        status = f"Онлайн (порт: {port})" if is_online else "Оффлайн"
        print(f"[{time.strftime('%H:%M:%S')}] {status}")
        await asyncio.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    asyncio.run(monitor_loop())
