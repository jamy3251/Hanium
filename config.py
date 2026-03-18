import os
from dotenv import load_dotenv

load_dotenv()

HANIUM_ID = os.getenv("HANIUM_ID")
HANIUM_PW = os.getenv("HANIUM_PW")

BASE_URL = "https://www.hanium.or.kr"
LOGIN_URL = f"{BASE_URL}/intranet/login/loginProc.do"
PROJECT_LIST_URL = f"{BASE_URL}/portal/project/projectList.do"
PDF_VIEW_URL = f"{BASE_URL}/portal/synap.do"
NEWS_LIST_URL = f"{BASE_URL}/comm/newsList.do"

# 인트라넷 (로그인 필요)
INTRA_PROJECT_LIST_URL = f"{BASE_URL}/intranet/pjtAply/pjtAplyList.do"

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
PDF_DIR = os.path.join(DATA_DIR, "pdfs")

FIELDS = {
    "전체": "",
    "방송·콘텐츠": "1",
    "디지털융합": "2",
    "스마트디바이스": "3",
    "사이버보안": "4",
    "차세대통신": "5",
    "소프트웨어": "6",
    "인공지능(AI)": "7",
}

TOPICS_1 = {
    "생활": "1", "업무": "2", "공공/교통": "3", "금융/핀테크": "4",
    "의료": "5", "교육": "6", "유통/쇼핑": "7", "엔터테인먼트": "8",
}
