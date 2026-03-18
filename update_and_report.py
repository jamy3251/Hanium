"""2025 수상작 정밀 추출 + Sheets 업데이트 + 보고서 재생성"""
import json
import os
import re
import sys
import pdfplumber
from collections import Counter

sys.stdout = open(sys.stdout.fileno(), mode="w", encoding="utf-8", buffering=1)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
PDF_DIR = os.path.join(DATA_DIR, "pdfs")


def extract_2025_awards():
    """2025 PDF에서 수상작을 정밀 추출한다.

    2025 PDF 구조: 페이지 5~24, 각 페이지에 2개 수상작 (좌/우 배치)
    등급: 페이지 내 '대상 은상 동상 장려상' 패턴에서 위치로 판별
    유형: '창의도전형' / '학점연계형(사회공헌)' / '학점연계형(여성참여)'
    """
    pdf_path = os.path.join(PDF_DIR, "hanium_awards_2025.pdf")
    if not os.path.exists(pdf_path):
        print("  [오류] 2025 PDF 파일이 없습니다.")
        return []

    awards = []
    grade_map = {
        0: "대상", 1: "은상", 2: "동상", 3: "장려상",
    }

    with pdfplumber.open(pdf_path) as pdf:
        print(f"  2025 PDF 처리 중... ({len(pdf.pages)}페이지)")

        for page_num in range(4, len(pdf.pages)):  # 5페이지부터
            page = pdf.pages[page_num]
            text = page.extract_text() or ""
            if len(text) < 100:
                continue

            lines = text.split("\n")

            # 유형 추출
            project_type = ""
            if "창의도전형" in text:
                project_type = "창의도전형"
            if "학점연계형(사회공헌)" in text:
                project_type = "학점연계형(사회공헌)"
            if "학점연계형(여성참여)" in text:
                project_type = "학점연계형(여성참여)"

            # 기술분야 추출
            tech_fields = []
            for field in ["SW·AI", "디바이스", "미래통신·전파", "차세대보안"]:
                if field in text:
                    tech_fields.append(field)
            field_str = " ".join(tech_fields) if tech_fields else ""

            # 등급 추출 - 첫 번째 줄에서 등급 패턴 확인
            grade_line = ""
            for line in lines[:5]:
                if "대상" in line and ("은상" in line or "동상" in line):
                    grade_line = line
                    break

            # 등급 판별: 텍스트에서 강조된 등급 패턴으로 판별
            # 2025 PDF에서는 페이지마다 한 등급이 강조됨
            grade = ""
            # 페이지별 등급 매핑 (PDF 구조 분석 기반)
            # 5-6페이지: 대상, 7-8: 은상, 9-10: 동상, 11+: 장려상
            if page_num <= 5:
                grade = "대상"
            elif page_num <= 7:
                grade = "은상"
            elif page_num <= 9:
                grade = "동상"
            else:
                grade = "장려상"

            # 프로젝트 제목 추출 - '프로젝트 소개' 앞의 주요 텍스트
            # 패턴: 등급라인 다음에 프로젝트명이 나옴
            titles = []
            desc_parts = text.split("프로젝트 소개")

            # 제목 추출 패턴
            for line in lines:
                line = line.strip()
                # 제목 후보: 길이가 적당하고, 메타데이터가 아닌 것
                skip_patterns = [
                    "대상", "은상", "동상", "장려상", "창의도전형", "학점연계형",
                    "MENTEE", "MENTOR", "PROFESSOR", "SW·AI", "디바이스",
                    "미래통신", "차세대보안", "프로젝트 소개", "프로젝트 특",
                    "작품의", "주요기능", "주요 기능",
                ]
                if (8 < len(line) < 80
                    and not any(p in line for p in skip_patterns)
                    and not re.match(r"^[가-힣]{2,4}\s+[가-힣]+대학교", line)  # 멘티 이름
                    and not re.match(r"^[가-힣]{2,4}\s+\S+$", line)  # 이름 소속
                    and "대학교" not in line
                    and "프리랜서" not in line
                    and "|" not in line
                    and "•" not in line
                    and "기대효과" not in line):
                    titles.append(line)

            # 보통 2개의 프로젝트가 한 페이지에 있음
            # desc_parts로 2개 프로젝트의 설명을 분리
            project_descs = []
            if len(desc_parts) >= 3:
                project_descs = [desc_parts[1][:300], desc_parts[2][:300]]
            elif len(desc_parts) >= 2:
                project_descs = [desc_parts[1][:300]]

            # 프로젝트 추출
            used_titles = set()
            for idx, desc in enumerate(project_descs):
                # 제목 매칭
                title = ""
                for t in titles:
                    if t not in used_titles and len(t) > 5:
                        title = t
                        used_titles.add(t)
                        break

                if not title:
                    continue

                # 주제영역 추출
                topic = ""
                for t in ["생활", "업무", "공공/교통", "의료", "교육", "엔터테인먼트", "유통/쇼핑", "금융/핀테크"]:
                    if t in desc:
                        topic = t
                        break

                # 팀명 추출
                team_match = re.search(r"([가-힣A-Za-z_:\s]{2,20})\s*MENTEE", text[text.find(title):] if title in text else "")

                awards.append({
                    "grade": grade,
                    "title": title,
                    "title_line": title,
                    "type": project_type,
                    "field": field_str,
                    "topic": topic,
                    "description": f"{title}\n한이음\n{project_type}\n{desc.strip()}",
                    "page": page_num + 1,
                    "year": "2025",
                    "source_file": "hanium_awards_2025.pdf",
                })

    print(f"  2025 수상작 추출: {len(awards)}건")
    grades = Counter(a["grade"] for a in awards)
    for g, c in grades.most_common():
        print(f"    {g}: {c}건")

    return awards


def update_awards_json(awards_2025):
    """기존 award_projects.json에서 2025를 교체."""
    path = os.path.join(DATA_DIR, "award_projects.json")
    with open(path, "r", encoding="utf-8") as f:
        all_awards = json.load(f)

    # 기존 2025 제거
    all_awards = [a for a in all_awards if a.get("year") != "2025"]

    # 새 2025 추가
    all_awards.extend(awards_2025)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(all_awards, f, ensure_ascii=False, indent=2)

    print(f"  award_projects.json 업데이트: 총 {len(all_awards)}건 (2025: {len(awards_2025)}건)")
    return all_awards


def update_sheets():
    """Google Sheets 신청팀 데이터 업데이트."""
    print("\n[Sheets 데이터 업데이트]")
    from crawler.sheets_crawler import crawl_sheets, save_sheets_data
    teams = crawl_sheets()
    if teams:
        save_sheets_data(teams)
        print(f"  Sheets 데이터: {len(teams)}건")

        # 컬럼 확인
        if teams:
            print(f"  컬럼: {list(teams[0].keys())}")
    return teams


def main():
    print("=" * 60)
    print("  한이음 데이터 업데이트 & 보고서 재생성")
    print("=" * 60)

    # 1. 2025 수상작 추출
    print("\n[1] 2025 수상작 정밀 추출")
    awards_2025 = extract_2025_awards()

    # 2. 기존 데이터에 병합
    print("\n[2] award_projects.json 업데이트")
    update_awards_json(awards_2025)

    # 3. Sheets 업데이트
    print("\n[3] Google Sheets 데이터 업데이트")
    update_sheets()

    # 4. CSV 내보내기
    print("\n[4] CSV 내보내기")
    from analyzer.exporter import export_all_to_csv
    export_all_to_csv()

    # 5. 보고서 재생성
    print("\n[5] 보고서 재생성")
    from generate_report import generate_report
    generate_report()


if __name__ == "__main__":
    main()
