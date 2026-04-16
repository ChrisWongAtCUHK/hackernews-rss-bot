import os
import time
import requests
from playwright.sync_api import sync_playwright
from huggingface_hub import InferenceClient


def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID").strip()
    url = f"https://telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"❌ 通訊失敗: {e}")


def run_tech_daily():
    hf_token = os.getenv("HF_TOKEN")
    client = InferenceClient(model="Qwen/Qwen2.5-72B-Instruct", token=hf_token)

    with sync_playwright() as p:
        print("--- 正在開啟 Hacker News ---")
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-setuid-sandbox"])
        page = browser.new_page()
        page.goto("https://ycombinator.com", timeout=60000)

        # 抓取前 15 條新聞標題 (Hacker News 的標題在 .titleline 類別中)
        titles = page.locator(".titleline > a").all_inner_texts()[:15]
        news_list = "\n".join([f"- {t}" for t in titles])

        print(f"成功抓取 {len(titles)} 條新聞")

        # --- AI 篩選與總結 ---
        print("AI 正在篩選今日頭條...")
        prompt = f"""你是一位資深科技編輯。以下是 Hacker News 剛才的熱門新聞標題：
{news_list}

請從中選出「最值得關注」的 3 條，並根據標題預測其內容，用繁體中文分別進行簡短總結。
格式要求：
<b>1. [標題翻譯]</b>
總結內容...

<b>2. ...</b>
"""

        response = client.chat_completion(
            messages=[{"role": "user", "content": prompt}], max_tokens=500
        )

        summary = response.choices.message.content
        final_msg = f"📰 <b>OpenClaw 科技日報</b>\n\n{summary}\n\n<i>自動監控中...下次更新於 3 小時後</i>"

        send_telegram(final_msg)
        browser.close()


if __name__ == "__main__":
    send_telegram(
        "📡 <b>科技日報任務已部署</b>\n我將每 8 小時為您掃描一次 Hacker News。"
    )

    while True:
        try:
            run_tech_daily()
        except Exception as e:
            send_telegram(f"⚠️ 任務執行異常: {str(e)}")

        # 8 小時 = 8 * 60 * 60 = 28800 秒
        print("任務完成，進入等待（8 小時）...")
        time.sleep(28800)
