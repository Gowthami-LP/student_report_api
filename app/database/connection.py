import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017/")

client = MongoClient(MONGODB_URL, serverSelectionTimeoutMS=5000)
database = client["student_report_db"]
report_collection = database["reports"]