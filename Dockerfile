# 使用微軟官方提供的 Playwright Python 映像檔 (已內建瀏覽器環境)
FROM ://microsoft.com

# 設定工作目錄
WORKDIR /app

# 複製依賴清單並安裝
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 複製其餘程式碼
COPY . .

# 暴露端口 (Hugging Face 必要設定)
EXPOSE 7860

# 啟動腳本
CMD ["python", "app.py"]
