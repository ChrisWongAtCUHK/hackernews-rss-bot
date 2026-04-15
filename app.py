import os
import sys
import time
import traceback
from playwright.sync_api import sync_playwright
from huggingface_hub import InferenceClient


def test_logic():
    print("--- [Step 1] 檢查環境變數 ---")
    token = os.getenv("HF_TOKEN")
    if not token:
        print("❌ 錯誤: 找不到 HF_TOKEN，請檢查 Space Settings > Secrets")
    else:
        print(f"✅ 成功找到 Token (長度: {len(token)})")

    print("\n--- [Step 2] 嘗試啟動瀏覽器 ---")
    try:
        with sync_playwright() as p:
            print("正在呼叫 p.chromium.launch...")
            # 加上 headless=True 和熟悉的 sandbox 參數
            browser = p.chromium.launch(
                headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"]
            )
            print("✅ 瀏覽器啟動成功！")

            page = browser.new_page()
            print("正在導航至 Wikipedia...")
            page.goto("https://wikipedia.org", timeout=60000)
            print(f"✅ 成功開啟網頁，標題為: {page.title()}")

            content = page.inner_text("body")[:200]
            browser.close()

            print("\n--- [Step 3] 嘗試呼叫 AI ---")
            client = InferenceClient(
                model="mistralai/Mistral-7B-Instruct-v0.2", token=token
            )
            response = client.chat_completion(
                messages=[
                    {
                        "role": "user",
                        "content": f"這是網頁內容：{content}，請回傳『測試成功』。",
                    }
                ],
                max_tokens=20,
            )
            print(f"✅ AI 回應: {response.choices.message.content}")

    except Exception:
        print("\n❌ 執行過程中發生錯誤！詳細資訊如下：")
        print(traceback.format_exc())


if __name__ == "__main__":
    print("===== 正在嘗試啟動 OpenClaw 偵錯模式 =====", flush=True)
    sys.stdout.flush()

    print("===== OpenClaw 偵錯模式啟動 =====")
    test_logic()

    # 防止容器退出
    print("\n===== 測試流程結束，進入待命循環 =====")
    while True:
        time.sleep(3600)
