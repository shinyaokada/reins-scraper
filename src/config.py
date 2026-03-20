import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

REINS_URL = os.getenv("REINS_URL", "https://system.reins.jp/")
LOGIN_ID = os.getenv("REINS_LOGIN_ID")
PASSWORD = os.getenv("REINS_PASSWORD")

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
KU_LIST_CSV = DATA_DIR / "tokyo_23ku.csv"
OUTPUT_CSV = DATA_DIR / "output.csv"

OUTPUT_COLUMNS = [
    "会社名",
    "物件名",
    "担当者名",
    "担当者電話番号",
    "担当者メールアドレス",
    "区名",
    "取得日時",
]
