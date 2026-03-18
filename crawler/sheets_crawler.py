"""Google Sheets 실시간 팀 신청 데이터 크롤러"""
import csv
import io
import json
import os
import requests
from rich.console import Console
from config import DATA_DIR

console = Console()

SHEET_ID = "1A9PqSEKFrjglo5lThIVtvy1g3HMyZv1a4R9HIW1TskA"
GID = "318979033"
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}"


def crawl_sheets():
    """Google Sheets에서 실제 신청 팀 데이터를 가져온다."""
    console.print("[cyan]Google Sheets 데이터 수집 중...[/]")

    resp = requests.get(CSV_URL, timeout=30)
    resp.raise_for_status()
    text = resp.content.decode("utf-8")

    reader = csv.reader(io.StringIO(text))
    rows = list(reader)

    # 헤더 행 찾기 (순번, 프로젝트명 등이 있는 행)
    header_idx = None
    for i, row in enumerate(rows):
        if any("프로젝트명" in cell for cell in row):
            header_idx = i
            break

    if header_idx is None:
        console.print("[red]헤더를 찾을 수 없습니다.[/]")
        return []

    headers = [h.strip() for h in rows[header_idx]]
    projects = []

    for row in rows[header_idx + 1:]:
        if len(row) < len(headers):
            row += [""] * (len(headers) - len(row))

        entry = {}
        for j, h in enumerate(headers):
            if h and j < len(row):
                entry[h] = row[j].strip()

        # 빈 행 건너뛰기
        title = entry.get("프로젝트명", "").strip()
        if not title:
            continue

        projects.append(entry)

    console.print(f"[bold green]{len(projects)}개 신청 팀 데이터 수집 완료[/]")
    return projects


def save_sheets_data(projects, filename="sheets_teams.json"):
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(projects, f, ensure_ascii=False, indent=2)
    console.print(f"[bold green]저장 완료: {path}[/]")
    return path
