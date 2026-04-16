import os
import sys
import time
import requests
import html

from playwright.sync_api import sync_playwright
from huggingface_hub import InferenceClient


def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    url = f"https://api.telegram.org/bot{token}/sendMessage"

    # 1. 建議先將 AI 輸出的內容進行 HTML 轉義，防止包含 < 或 > 導致解析失敗
    # 但因為你手動加了 <b> 標籤，建議只對 content 變數做處理
    payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}

    try:
        r = requests.post(url, json=payload, timeout=10)
        res_json = r.json()  # 取得詳細回應內容

        if r.status_code == 200 and res_json.get("ok"):
            print(f"✅ Telegram 發送成功")
        else:
            # 如果回應 ok: false，這裡會印出具體錯誤（例如：Bad Request: can't parse entities）
            print(f"❌ Telegram API 報錯: {res_json.get('description')}")

            # 備援方案：如果 HTML 解析失敗，嘗試用純文字再發一次
            if "can't parse entities" in res_json.get("description", "").lower():
                print("⚠️ 格式解析失敗，嘗試發送純文字版本...")
                payload.pop("parse_mode")
                requests.post(url, json=payload, timeout=10)

    except Exception as e:
        print(f"❌ 通訊失敗: {e}")


def run_tech_daily():
    print("--- [階段 1] 準備啟動瀏覽器 ---", flush=True)
    hf_token = os.getenv("HF_TOKEN")
    # 將原本的 72B 改為 7B 或 72B-Instruct-AWQ
    client = InferenceClient(model="Qwen/Qwen2.5-7B-Instruct", token=hf_token)

    with sync_playwright() as p:
        try:
            print("--- [階段 2] 執行 p.chromium.launch ---", flush=True)
            browser = p.chromium.launch(
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                ]
            )
            page = browser.new_page()

            print("--- [階段 4] 導航至網頁 ---", flush=True)
            # 1. 修正網址為 Hacker News
            page.goto("https://news.ycombinator.com", timeout=90000)

            # 2. 等待標題元素出現，避免抓空
            page.wait_for_selector(".titleline", timeout=10000)

            # 3. 同時抓取標題與網址
            news_elements = page.locator(".titleline > a").all()
            titles_with_links = []
            for el in news_elements[:15]:
                text = el.inner_text()
                link = el.get_attribute("href")
                # 處理 Hacker News 內部連結（例如 Ask HN）
                if link and link.startswith("item?id="):
                    link = f"https://ycombinator.com{link}"
                titles_with_links.append(f"- {text} (來源: {link})")

            print(f"✅ 成功抓取 {len(titles_with_links)} 條新聞", flush=True)
            news_list = "\n".join(titles_with_links)

            # 1. 讓 AI 輸出純文字網址，我們在 Python 裡處理
            prompt = f"請挑選 3 條新聞，用繁體中文總結。格式請嚴格遵守：\n1. 標題\n總結內容\n原文連結：(網址)\n\n新聞列表：\n{news_list}"

            # AI 總結
            completion = client.chat_completion(
                messages=[{"role": "user", "content": prompt}], max_tokens=500
            )

            # 使用 completion 避開與 response 模組名衝突
            if isinstance(completion, list):
                content = completion[0].get("message", {}).get("content", "")
            else:
                # 這裡要加 [0]，因為 choices 是一個列表
                content = completion.choices[0].message.content

            # 2. 如果你想保留 Markdown 轉為 HTML (簡單替換)
            import re

            # 把 [文字](網址) 轉成 <a href="網址">文字</a>
            safe_content = re.sub(
                r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', content
            )

            final_msg = f"📰 <b>OpenClaw 科技日報</b>\n\n{safe_content}"
            send_telegram(final_msg)

        except Exception as e:
            print(f"❌ 執行中發生錯誤: {str(e)}", flush=True)
        finally:
            if "browser" in locals():
                browser.close()


# --- 2. 最後才是執行進入點 ---

if __name__ == "__main__":
    print("===== 🚀 程式已進入入口點 =====", flush=True)

    try:
        send_telegram("🚀 OpenClaw AI 機器人已在雲端啟動！")
    except Exception as e:
        print(f"⚠️ Telegram 初始啟動訊息發送失敗: {e}", flush=True)

    while True:
        print(f"--- 📅 任務開始執行時間: {time.ctime()} ---", flush=True)
        try:
            run_tech_daily()
        except Exception as e:
            print(f"❌ 執行異常: {str(e)}", flush=True)
            send_telegram(f"⚠️ 任務執行異常: {str(e)}")

        print("😴 任務完成，進入等待（8 小時）...", flush=True)
        time.sleep(28800)
