"""CSV/Excel 내보내기"""
import csv
import json
import os
from rich.console import Console
from config import DATA_DIR

console = Console()


def export_all_to_csv():
    """모든 수집 데이터를 CSV 파일로 내보낸다."""
    exported = []

    # 1. 공개 프로젝트
    pub_path = os.path.join(DATA_DIR, "public_projects.json")
    if os.path.exists(pub_path):
        with open(pub_path, "r", encoding="utf-8") as f:
            projects = json.load(f)
        out = os.path.join(DATA_DIR, "공개_프로젝트.csv")
        _write_csv(out, projects, ["title", "type", "status", "field", "topic", "members"])
        exported.append(out)

    # 2. 인트라넷 프로젝트
    intra_path = os.path.join(DATA_DIR, "intra_projects.json")
    if os.path.exists(intra_path):
        with open(intra_path, "r", encoding="utf-8") as f:
            intra = json.load(f)
        out = os.path.join(DATA_DIR, "인트라넷_프로젝트.csv")
        _write_csv(out, intra, ["title", "type", "status", "field", "topic", "members", "author"])
        exported.append(out)

    # 3. Sheets 신청팀
    sheets_path = os.path.join(DATA_DIR, "sheets_teams.json")
    if os.path.exists(sheets_path):
        with open(sheets_path, "r", encoding="utf-8") as f:
            teams = json.load(f)
        out = os.path.join(DATA_DIR, "Sheets_신청팀.csv")
        if teams:
            _write_csv(out, teams, list(teams[0].keys()))
            exported.append(out)

    # 4. 수상작
    award_path = os.path.join(DATA_DIR, "award_projects.json")
    if os.path.exists(award_path):
        with open(award_path, "r", encoding="utf-8") as f:
            awards = json.load(f)
        out = os.path.join(DATA_DIR, "역대_수상작.csv")
        _write_csv(out, awards, ["year", "grade", "title_line", "description"])
        exported.append(out)

    # 5. 통합 CSV (모든 프로젝트 제목/분야 한눈에)
    all_projects = []
    pub_path = os.path.join(DATA_DIR, "public_projects.json")
    if os.path.exists(pub_path):
        with open(pub_path, "r", encoding="utf-8") as f:
            for p in json.load(f):
                all_projects.append({
                    "source": "공개",
                    "title": p.get("title", ""),
                    "field": p.get("field", ""),
                    "topic": p.get("topic", ""),
                    "type": p.get("type", ""),
                    "status": p.get("status", ""),
                })

    intra_path = os.path.join(DATA_DIR, "intra_projects.json")
    if os.path.exists(intra_path):
        with open(intra_path, "r", encoding="utf-8") as f:
            for p in json.load(f):
                all_projects.append({
                    "source": "인트라넷",
                    "title": p.get("title", ""),
                    "field": p.get("field", ""),
                    "topic": p.get("topic", ""),
                    "type": p.get("type", ""),
                    "status": p.get("status", ""),
                })

    sheets_path = os.path.join(DATA_DIR, "sheets_teams.json")
    if os.path.exists(sheets_path):
        with open(sheets_path, "r", encoding="utf-8") as f:
            for p in json.load(f):
                all_projects.append({
                    "source": "Sheets",
                    "title": p.get("프로젝트명", ""),
                    "field": p.get("기술분야", ""),
                    "topic": p.get("주제영역", ""),
                    "type": "",
                    "status": "",
                })

    if all_projects:
        out = os.path.join(DATA_DIR, "전체_프로젝트_통합.csv")
        _write_csv(out, all_projects, ["source", "title", "field", "topic", "type", "status"])
        exported.append(out)

    for path in exported:
        console.print(f"  [green]-> {os.path.basename(path)}[/]")

    console.print(f"\n[bold green]총 {len(exported)}개 CSV 파일 내보내기 완료[/]")
    console.print(f"[dim]위치: {DATA_DIR}[/]")
    return exported


def _write_csv(filepath, data, columns):
    """데이터를 CSV로 저장한다."""
    with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in data:
            writer.writerow(row)
