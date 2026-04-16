import os
import sys
import time
import requests
from playwright.sync_api import sync_playwright
from huggingface_hub import InferenceClient


def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("❌ 錯誤: 找不到 Telegram 設定，請檢查 Secrets")
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message}
    try:
        r = requests.post(url, json=payload)
        if r.status_code == 200:
            print("✅ Telegram 通知發送成功！")
        else:
            print(f"❌ Telegram 發送失敗: {r.text}")
    except Exception as e:
        print(f"❌ 發送過程出錯: {e}")


def run_ai_mission():
    hf_token = os.getenv("HF_TOKEN")
    client = InferenceClient(model="Qwen/Qwen2.5-72B-Instruct", token=hf_token)

    with sync_playwright() as p:
        print("--- [1] 啟動瀏覽器 ---")
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-setuid-sandbox"])
        page = browser.new_page()

        print("--- [2] 前往 Wikipedia 抓取資料 ---")
        page.goto("https://wikipedia.org")  # 隨機抓一個維基頁面
        title = page.title()
        content = page.inner_text("body")[:300]

        print("--- [3] AI 分析中 ---")
        prompt = f"這是一個網頁的內容：{content}\n請用一句話總結這個頁面，並在結尾加上一個隨機表情符號。"
        response = client.chat_completion(
            messages=[{"role": "user", "content": prompt}], max_tokens=100
        )

        summary = response.choices[0].message.content
        msg = f"🤖 OpenClaw 報告：\n\n📍 標題：{title}\n📝 摘要：{summary}"

        print(f"發送結果到 Telegram: {msg}")
        send_telegram(msg)
        browser.close()


if __name__ == "__main__":
    # 啟動時先發一個啟動訊息
    send_telegram("🚀 OpenClaw AI 機器人已在雲端啟動！")

    while True:
        try:
            run_ai_mission()
        except Exception as e:
            error_msg = f"⚠️ 機器人執行發生錯誤：{str(e)}"
            print(error_msg)
            send_telegram(error_msg)

        print("任務完成，1 小時後再次執行...")
        time.sleep(3600)
