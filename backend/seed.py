import csv
import os
import firebase_admin
from firebase_admin import credentials, firestore
from dotenv import load_dotenv

load_dotenv()

cred_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH", "serviceAccountKey.json")
if not firebase_admin._apps:
    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)

db = firestore.client()

# 최근 150거래일 데이터를 Firestore 'data' 컬렉션에 일괄 업로드
with open("samsung_2023_2025.csv", "r", encoding="utf-8") as f:
    reader = list(csv.DictReader(f))[-150:]

batch = db.batch()
col_ref = db.collection("data")

for row in reader:
    date_str = row["Date"][:10]
    close_val = round(float(row["Close"]), 0)
    doc_ref = col_ref.document(date_str)
    batch.set(doc_ref, {
        "date": date_str,
        "value": close_val,
        "memo": "삼성전자 일별 종가(원)"
    })

batch.commit()
print(f"총 {len(reader)}건의 삼성전자 시계열 데이터가 Firestore에 저장되었습니다!")