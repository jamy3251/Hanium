"""공개 프로젝트 목록 크롤러 (로그인 불필요)"""
import json
import requests
from bs4 import BeautifulSoup
from rich.console import Console
from config import PROJECT_LIST_URL, DATA_DIR

console = Console()


def crawl_project_list(max_pages=None):
    """공개 프로젝트 목록을 크롤링하여 반환한다."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    })

    all_projects = []
    page = 1

    while True:
        console.print(f"[cyan]페이지 {page} 크롤링 중...[/]")
        resp = session.post(PROJECT_LIST_URL, data={
            "pageIndex": str(page),
            "searchKeyword": "",
        })
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        projects = _parse_project_list(soup)
        if not projects:
            break

        all_projects.extend(projects)
        console.print(f"  [green]{len(projects)}개 프로젝트 수집[/]")

        # 다음 페이지 존재 여부 확인
        page_nums = set()
        for a in soup.select("div.pagination a[onclick*='fn_egov_link_page']"):
            onclick = a.get("onclick", "")
            try:
                num = int(onclick.split("(")[1].split(")")[0])
                page_nums.add(num)
            except (IndexError, ValueError):
                pass

        if max_pages and page >= max_pages:
            break
        if page + 1 not in page_nums:
            break
        page += 1

    console.print(f"\n[bold green]총 {len(all_projects)}개 프로젝트 수집 완료[/]")
    return all_projects


def _parse_project_list(soup):
    """프로젝트 목록 HTML에서 프로젝트 정보를 파싱한다."""
    projects = []

    cards = soup.select("div.project_card")
    for card in cards:
        project = {}

        # 제목
        title_el = card.select_one("div.title")
        if title_el:
            project["title"] = title_el.get_text(strip=True)

        # 배지 (유형, 상태)
        badges = card.select("span.badge")
        for badge in badges:
            text = badge.get_text(strip=True)
            for keyword in ["창의도전형", "학점연계형(사회공헌)", "학점연계형(여성참여)"]:
                if keyword in text:
                    project["type"] = keyword
            for status in ["모집중", "진행중", "마감"]:
                if status in text:
                    project["status"] = status

        # 메타 (분야, 주제, 참여인원)
        meta_spans = card.select("div.meta span")
        for span in meta_spans:
            text = span.get_text(strip=True)
            if "분야" in text:
                project["field"] = text.split(":")[-1].strip()
            elif "주제" in text:
                project["topic"] = text.split(":")[-1].strip()
            elif "참여" in text or "인원" in text:
                project["members"] = text.split(":")[-1].strip()

        # PDF 파일명
        btn = card.select_one("div.project_btn")
        if btn:
            onclick = btn.get("onclick", "")
            if "fn_pdf_view" in onclick:
                pdf_name = onclick.split("'")[1] if "'" in onclick else ""
                project["pdf_file"] = pdf_name

        project["raw_text"] = card.get_text(separator=" ", strip=True)

        if project.get("title"):
            projects.append(project)

    return projects


def save_projects(projects, filename="public_projects.json"):
    """크롤링 결과를 JSON으로 저장한다."""
    import os
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(projects, f, ensure_ascii=False, indent=2)
    console.print(f"[bold green]저장 완료: {path}[/]")
    return path
