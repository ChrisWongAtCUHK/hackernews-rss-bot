import os
import time
import requests
from playwright.sync_api import sync_playwright
from huggingface_hub import InferenceClient


def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID").strip()
    # 修正：必須加上 api. 且 bot 後面直接接 token
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
    try:
        r = requests.post(url, json=payload, timeout=10)
        print(f"Telegram 回應: {r.status_code}")
    except Exception as e:
        print(f"❌ 通訊失敗: {e}")


def run_tech_daily():
    hf_token = os.getenv("HF_TOKEN")
    client = InferenceClient(model="Qwen/Qwen2.5-72B-Instruct", token=hf_token)

    with sync_playwright() as p:
        print("--- [1] 正在開啟 Hacker News (帶有偽裝) ---")
        # 1. 加入 User-Agent，偽裝成一般的 Chrome 瀏覽器
        user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

        browser = p.chromium.launch(
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",  # 解決 Docker 記憶體限制的關鍵
                "--single-process",  # 減少進程數量
            ]
        )

        # 在建立頁面時注入 User-Agent
        context = browser.new_context(user_agent=user_agent)
        page = context.new_page()

        try:
            # 使用更寬鬆的加載等待
            page.goto("https://ycombinator.com", timeout=60000, wait_until="load")

            # 強制等待 3 秒，讓 JavaScript 有時間跑完 (雖然 HN 很輕量)
            page.wait_for_timeout(3000)

            # 嘗試抓取標題
            # 使用更通用的選擇器：抓取所有包含連結的 td.title
            titles = page.evaluate(
                """
                () => Array.from(document.querySelectorAll('.titleline a'))
                           .map(el => el.innerText)
                           .filter(text => text.length > 5)
            """
            )

            if not titles:
                print("⚠️ 第一次抓取失敗，嘗試備用選擇器...")
                titles = page.locator(".titleline").all_inner_texts()

            if not titles or len(titles) == 0:
                print("❌ 失敗：無法在頁面上找到新聞標題")
                # 截圖偵錯 (雖然在 Docker 看不到，但可以確保流程執行)
                browser.close()
                return

            selected_titles = titles[:15]
            news_list = "\n".join([f"- {t}" for t in selected_titles])
            print(f"✅ 成功抓取 {len(selected_titles)} 條新聞")

            # --- AI 篩選與總結 ---
            print("--- [2] AI 正在總結 ---")
            prompt = f"以下是今日 Hacker News 的熱門標題：\n{news_list}\n請挑選 3 條最值得關注的並用繁體中文簡短總結。"
            response = client.chat_completion(
                messages=[{"role": "user", "content": prompt}], max_tokens=500
            )

            summary = response.choices.message.content
            final_msg = f"📰 <b>OpenClaw 科技日報</b>\n\n{summary}"

            send_telegram(final_msg)

        except Exception as e:
            print(f"❌ 執行過程出錯: {e}")
        finally:
            browser.close()
