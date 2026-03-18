"""로그인 기반 크롤러 (Selenium - RSA 암호화 로그인 대응)"""
import json
import time
import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from rich.console import Console
from config import (
    BASE_URL, INTRA_PROJECT_LIST_URL,
    HANIUM_ID, HANIUM_PW, DATA_DIR,
)

console = Console()


class HaniumSession:
    """한이음 Selenium 로그인 세션 관리"""

    def __init__(self, headless=True):
        self.headless = headless
        self.driver = None
        self.session = requests.Session()
        self.logged_in = False

    def _init_driver(self):
        opts = Options()
        if self.headless:
            opts.add_argument("--headless=new")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--window-size=1920,1080")
        opts.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        self.driver = webdriver.Chrome(options=opts)

    def login(self):
        if not HANIUM_ID or not HANIUM_PW or "여기에" in (HANIUM_ID or ""):
            console.print("[bold red].env 파일에 HANIUM_ID, HANIUM_PW를 입력해주세요.[/]")
            return False

        console.print("[cyan]한이음 로그인 시도 중 (Selenium)...[/]")

        if not self.driver:
            self._init_driver()

        # 인트라넷 접근 시 자동으로 로그인 페이지가 나옴
        self.driver.get(INTRA_PROJECT_LIST_URL)
        time.sleep(2)

        try:
            # idText/passwordText 필드에 입력
            id_input = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "idText"))
            )
            pw_input = self.driver.find_element(By.ID, "passwordText")

            id_input.clear()
            id_input.send_keys(HANIUM_ID)
            pw_input.clear()
            pw_input.send_keys(HANIUM_PW)

            # actionLogin() JavaScript 함수 호출 (RSA 암호화 처리)
            self.driver.execute_script("actionLogin();")
            time.sleep(3)

            # 로그인 성공 여부 확인 (title이 더 이상 '로그인'이 아닌지)
            if self.driver.title == "로그인":
                console.print("[bold red]로그인 실패. 아이디/비밀번호를 확인해주세요.[/]")
                return False

            # Selenium 쿠키를 requests 세션에 복사
            for cookie in self.driver.get_cookies():
                self.session.cookies.set(cookie["name"], cookie["value"])

            self.logged_in = True
            console.print("[bold green]로그인 성공![/]")
            return True

        except Exception as e:
            console.print(f"[bold red]로그인 오류: {e}[/]")
            return False

    def crawl_intra_projects(self, max_pages=None):
        """인트라넷 프로젝트 신청 목록 크롤링"""
        if not self.logged_in:
            if not self.login():
                return []

        all_projects = []
        page = 1

        # 첫 페이지 로드
        self.driver.get(INTRA_PROJECT_LIST_URL)
        time.sleep(2)

        while True:
            console.print(f"[cyan]인트라넷 페이지 {page} 크롤링 중...[/]")

            if page > 1:
                self.driver.execute_script(f"fn_egov_link_page({page})")
                time.sleep(2)

            html = self.driver.page_source
            soup = BeautifulSoup(html, "lxml")

            if self.driver.title == "로그인":
                console.print("[red]세션 만료. 재로그인 필요.[/]")
                break

            projects = self._parse_intra_projects(soup)

            if not projects:
                break

            all_projects.extend(projects)
            console.print(f"  [green]{len(projects)}개 프로젝트 수집[/]")

            if max_pages and page >= max_pages:
                break

            # 다음 페이지 존재 여부
            page_nums = set()
            for a in soup.select("a[onclick*='fn_egov_link_page']"):
                onclick = a.get("onclick", "")
                try:
                    num = int(onclick.split("(")[1].split(")")[0])
                    page_nums.add(num)
                except (IndexError, ValueError):
                    pass

            if page + 1 not in page_nums:
                break
            page += 1

        console.print(f"\n[bold green]인트라넷 총 {len(all_projects)}개 수집 완료[/]")
        return all_projects

    def _parse_intra_projects(self, soup):
        """인트라넷 프로젝트 목록 파싱 (article.project-card)"""
        projects = []

        cards = soup.select("article.project-card")
        for card in cards:
            project = {}

            # 제목
            title_el = card.select_one("h3.card-title a")
            if title_el:
                project["title"] = title_el.get_text(strip=True)

            # 배지 (상태, 유형)
            for badge in card.select("span.badge"):
                text = badge.get_text(strip=True)
                for st in ["모집중", "진행중", "마감"]:
                    if st in text:
                        project["status"] = st
                if "창의" in text or "학점" in text:
                    project["type"] = text

            # 주제/분야
            info_text = card.select_one("div.info-text")
            if info_text:
                raw = info_text.get_text(separator=" ", strip=True)
                if "주제" in raw:
                    parts = raw.split("|")
                    for part in parts:
                        if "주제" in part:
                            project["topic"] = part.split(":")[-1].strip()
                        if "분야" in part:
                            project["field"] = part.split(":")[-1].strip()

            # 참여 인원
            member = card.select_one("div.member-stat")
            if member:
                project["members"] = member.get_text(separator=" ", strip=True)

            # 소속/작성자
            author = card.select_one("div.author")
            if author:
                project["author"] = author.get_text(strip=True)

            # PDF 파일
            pdf_btn = card.select_one("button[onclick*='fn_synap_viewer_pop']")
            if pdf_btn:
                onclick = pdf_btn.get("onclick", "")
                if "'" in onclick:
                    project["pdf_file"] = onclick.split("'")[1]

            project["raw_text"] = card.get_text(separator=" ", strip=True)

            if project.get("title"):
                projects.append(project)

        return projects

    def close(self):
        if self.driver:
            self.driver.quit()
            self.driver = None


def save_intra_projects(projects, filename="intra_projects.json"):
    import os
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(projects, f, ensure_ascii=False, indent=2)
    console.print(f"[bold green]저장 완료: {path}[/]")
    return path
