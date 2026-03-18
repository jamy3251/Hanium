"""연도별 우수작품 PDF 다운로드 및 텍스트 추출"""
import os
import json
import requests
import pdfplumber
from bs4 import BeautifulSoup
from rich.console import Console
from config import BASE_URL, NEWS_LIST_URL, DATA_DIR, PDF_DIR

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

console = Console()


def crawl_award_list():
    """연도별 우수작품 목록 페이지에서 PDF 다운로드 링크를 수집한다."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    })

    resp = session.get(NEWS_LIST_URL, params={"newsType": "2"})
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    awards = []
    cards = soup.select("div.card_item")
    for card in cards:
        title_el = card.select_one("div.card_title")
        title = title_el.get_text(strip=True) if title_el else ""

        # 연도 추출
        year = None
        for y in range(2016, 2027):
            if str(y) in title:
                year = y
                break

        # PDF 다운로드 링크 (직접 PDF URL)
        dl_link = card.select_one("a[href$='.pdf']")
        download_url = dl_link.get("href", "") if dl_link else ""

        awards.append({
            "year": year,
            "title": title,
            "download": download_url,
        })

    console.print(f"[bold green]{len(awards)}개 우수작품 항목 발견[/]")
    return awards


def download_pdfs(awards):
    """우수작품 PDF 파일들을 다운로드한다."""
    os.makedirs(PDF_DIR, exist_ok=True)
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    })

    downloaded = []
    for award in awards:
        dl = award.get("download", "")
        year = award.get("year", "unknown")

        if not dl or dl == "#":
            console.print(f"[yellow]{year}년 - 다운로드 링크 없음, 스킵[/]")
            continue

        # URL 조합
        url = dl if dl.startswith("http") else f"{BASE_URL}{dl}"

        console.print(f"[cyan]{year}년 우수작품 다운로드 중...[/]")
        try:
            resp = session.get(url, timeout=60)
            resp.raise_for_status()

            filename = f"hanium_awards_{year}.pdf"
            filepath = os.path.join(PDF_DIR, filename)
            with open(filepath, "wb") as f:
                f.write(resp.content)

            console.print(f"  [green]저장: {filename} ({len(resp.content) // 1024}KB)[/]")
            downloaded.append({"year": year, "path": filepath})
        except Exception as e:
            console.print(f"  [red]다운로드 실패: {e}[/]")

    return downloaded


def extract_text_from_pdf(pdf_path):
    """PDF에서 텍스트를 추출한다."""
    texts = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            console.print(f"[cyan]PDF 처리 중: {os.path.basename(pdf_path)} ({len(pdf.pages)}페이지)[/]")
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    texts.append(text)
    except Exception as e:
        console.print(f"[red]PDF 추출 실패: {e}[/]")
    return "\n".join(texts)


def extract_award_projects_from_pdf(pdf_path):
    """PDF에서 수상작 프로젝트를 추출한다.

    PDF가 표/비주얼 레이아웃이므로, 페이지별 텍스트를 추출한 뒤
    의미 있는 청크로 분리하여 반환한다.
    """
    GRADES = ["대상", "최우수상", "우수상", "장려상", "금상", "은상", "동상", "특별상", "입선"]
    projects = []

    try:
        with pdfplumber.open(pdf_path) as pdf:
            console.print(f"[cyan]PDF 처리 중: {os.path.basename(pdf_path)} ({len(pdf.pages)}페이지)[/]")
            empty_pages = 0

            for page_num, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                text = text.strip()

                # 텍스트 없으면 OCR 시도
                if (not text or len(text) < 30) and OCR_AVAILABLE:
                    try:
                        img = page.to_image(resolution=200).original
                        text = pytesseract.image_to_string(img, lang="kor+eng")
                        text = text.strip()
                    except Exception:
                        pass

                if not text or len(text) < 30:
                    empty_pages += 1
                    continue

                # 수상 등급 찾기
                grade = ""
                for g in GRADES:
                    if g in text:
                        grade = g
                        break

                # 의미 있는 텍스트만 (소개 페이지, 목차 등 제외)
                skip_keywords = ["행사일시", "행사장소", "목차", "CONTENTS", "프로그램 일정"]
                if any(kw in text for kw in skip_keywords) and page_num < 10:
                    continue

                projects.append({
                    "grade": grade,
                    "title_line": text.split("\n")[0][:100],
                    "description": text[:500],
                    "page": page_num + 1,
                })

    except Exception as e:
        console.print(f"[red]PDF 처리 실패: {e}[/]")

    if empty_pages > 0:
        total = empty_pages + len(projects)
        if empty_pages > total * 0.5 and not OCR_AVAILABLE:
            console.print(f"  [yellow]이미지 PDF 감지 ({empty_pages}페이지 텍스트 없음). "
                          f"OCR 사용하려면 Tesseract를 설치하세요.[/]")

    return projects


def process_all_pdfs():
    """data/pdfs 폴더의 모든 PDF를 처리하여 수상작 데이터를 추출한다."""
    all_awards = []

    if not os.path.exists(PDF_DIR):
        console.print("[red]PDF 폴더가 없습니다. 먼저 PDF를 다운로드하세요.[/]")
        return []

    for filename in sorted(os.listdir(PDF_DIR)):
        if not filename.endswith(".pdf"):
            continue

        filepath = os.path.join(PDF_DIR, filename)
        year = filename.replace("hanium_awards_", "").replace(".pdf", "")

        projects = extract_award_projects_from_pdf(filepath)
        for p in projects:
            p["year"] = year
            p["source_file"] = filename

        all_awards.extend(projects)
        console.print(f"  [green]{filename}: {len(projects)}개 수상작 추출[/]")

    # 저장
    path = os.path.join(DATA_DIR, "award_projects.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(all_awards, f, ensure_ascii=False, indent=2)

    console.print(f"\n[bold green]총 {len(all_awards)}개 수상작 추출 완료 -> {path}[/]")
    return all_awards
