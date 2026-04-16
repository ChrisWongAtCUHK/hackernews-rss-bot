# 換回官方穩定鏡像，這已經內建所有所需的 Linux 庫
FROM ://microsoft.com

WORKDIR /app

# 確保 Python 輸出不會被緩衝，日誌能即時顯示
ENV PYTHONUNBUFFERED=1

# 複製並安裝
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN playwright install chromium

COPY . .

# 暴露端口
EXPOSE 7860

CMD ["python", "app.py"]
