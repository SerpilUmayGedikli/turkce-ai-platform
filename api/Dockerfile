FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
# belge_ara aracının arama yaptığı politika belgeleri (veritabanı ilk açılışta üretilir)
COPY data/belgeler ./data/belgeler
# FDE vakası: Pusula Lojistik (hayali müşteri) belgeleri ve katalogu
COPY data/fde ./data/fde
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
