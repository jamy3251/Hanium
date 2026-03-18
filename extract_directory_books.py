"""디렉토리북 PDF에서 수상작 데이터 추출 (2024, 2022)"""
import json
import os
import re
import sys
import pdfplumber
from collections import Counter

sys.stdout = open(sys.stdout.fileno(), mode="w", encoding="utf-8", buffering=1)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

GRADES_KR = ["대상", "금상", "은상", "동상", "장려상", "입선"]
CONTEST_TYPES = ["한이음", "프로보노", "이브와"]
FIELDS_KR = ["SW·AI", "디바이스", "방송·콘텐츠", "블록체인·융합",
             "미래통신·전파", "차세대보안"]
TOPICS_KR = ["생활", "업무", "공공/교통", "금융/핀테크", "의료",
             "교육", "유통/쇼핑", "엔터테인먼트"]


def detect_grade(text):
    """텍스트에서 수상 등급 판별."""
    # 입선 페이지 패턴
    if text.count("입선") >= 3:
        return "입선"
    # 본상 페이지: '대상 은상 동상' 패턴에서 실제 등급 판별
    # 2024 PDF에서 등급은 페이지 상단에 강조 표시됨
    first_200 = text[:200]
    # 기술&주제 앞에 등급이 나오는 패턴
    for grade in GRADES_KR:
        # '대상\n한이음' 또는 페이지 시작 근처에 등급만 단독
        if grade in first_200:
            return grade
    return ""


def detect_contest_type(text):
    """공모전 유형 판별."""
    types = []
    for t in CONTEST_TYPES:
        if t in text:
            types.append(t)
    return "/".join(types) if types else "기타"


def detect_field(text):
    """기술분야 추출."""
    found = []
    for f in FIELDS_KR:
        if f in text:
            found.append(f)
    return ", ".join(found) if found else ""


def detect_topic(text):
    """주제영역 추출."""
    m = re.search(r"주제\s*(?:영역|:)\s*(" + "|".join(TOPICS_KR) + ")", text)
    if m:
        return m.group(1)
    # 기술&주제 라인에서 추출
    m2 = re.search(r"기술&주제\s+[\w·]+\s+(" + "|".join(TOPICS_KR) + ")", text)
    return m2.group(1) if m2 else ""


def extract_title_from_page(text):
    """페이지에서 프로젝트 제목 추출."""
    lines = text.split("\n")
    # 기술&주제 이후, 프로젝트 소개 이전의 의미 있는 텍스트
    skip_patterns = [
        "기술&주제", "대상", "은상", "동상", "장려상", "입선",
        "한이음", "프로보노", "이브와", "프로젝트 소개",
        "작품의", "주요기능", "MENTEE", "MENTOR", "PROFESSOR",
        "SW·AI", "디바이스", "방송·콘텐츠", "블록체인",
        "미래통신", "차세대보안", "ICT멘토링", "ICT MENTORING",
        "2024", "2022",
    ]

    for line in lines:
        line = line.strip()
        if (len(line) > 5 and len(line) < 100
                and not any(s in line for s in skip_patterns)
                and "대학교" not in line
                and "|" not in line[:3]
                and not line.startswith("•")
                and not line.startswith("-")
                and not re.match(r"^[0-9]+$", line)
                and not re.match(r"^[가-힣]{2,3}\s+[가-힣]+대학", line)):
            return line
    return ""


def extract_2024_awards():
    """2024 디렉토리북에서 수상작 추출."""
    pdf_path = "2024년도 디렉토리북.pdf"
    if not os.path.exists(pdf_path):
        print(f"  [오류] {pdf_path} 없음")
        return []

    awards = []

    # 1단계: 페이지 7-10의 수상작 목록표에서 팀명/작품명/등급 추출
    award_list = []
    with pdfplumber.open(pdf_path) as pdf:
        print(f"  2024 디렉토리북 ({len(pdf.pages)}페이지)")

        # 목록표 추출 (7-10페이지)
        for i in range(6, 11):
            if i >= len(pdf.pages):
                break
            text = pdf.pages[i].extract_text() or ""
            lines = text.split("\n")

            current_contest = ""
            current_grade = ""

            for line in lines:
                line = line.strip()
                if not line or "올해의 수상작" in line or "행사" in line:
                    continue

                # 공모전 유형 판별
                if "한이음 ICT멘토링 공모전" in line:
                    current_contest = "한이음"
                    continue
                if "프로보노 ICT멘토링 공모전" in line:
                    current_contest = "프로보노"
                    continue
                if "이브와 ICT멘토링 공모전" in line:
                    current_contest = "이브와"
                    continue

                # 등급
                for g in GRADES_KR:
                    if line.strip() == g or line.startswith(g + " "):
                        current_grade = g
                        # 같은 줄에 팀명+작품명이 있을 수 있음
                        rest = line.replace(g, "", 1).strip()
                        if rest:
                            parts = rest.split(None, 1)
                            if len(parts) == 2:
                                award_list.append({
                                    "contest": current_contest,
                                    "grade": current_grade,
                                    "team": parts[0],
                                    "title": parts[1],
                                })
                        break
                else:
                    # 등급이 아닌 줄 -> 팀명 + 작품명
                    parts = line.split(None, 1)
                    if len(parts) == 2 and current_grade:
                        award_list.append({
                            "contest": current_contest,
                            "grade": current_grade,
                            "team": parts[0],
                            "title": parts[1],
                        })

        print(f"  목록표에서 {len(award_list)}개 수상작 추출")

        # 2단계: 개별 상세 페이지 (11~196)
        for i in range(10, min(len(pdf.pages) - 1, 197)):
            text = pdf.pages[i].extract_text() or ""
            if len(text) < 50:
                continue

            # 기술&주제가 있는 페이지 = 수상작 상세 페이지
            if "기술&주제" not in text and "프로젝트 소개" not in text:
                continue

            grade = detect_grade(text)
            contest = detect_contest_type(text)
            field = detect_field(text)
            topic = detect_topic(text)
            title = extract_title_from_page(text)

            # 목록표에서 매칭 시도
            matched_grade = grade
            matched_team = ""
            for al in award_list:
                if al["title"] and title and al["title"][:10] in title:
                    matched_grade = al["grade"]
                    matched_team = al["team"]
                    break

            if not matched_grade:
                matched_grade = grade

            awards.append({
                "grade": matched_grade,
                "title": title,
                "title_line": title,
                "type": contest,
                "field": field,
                "topic": topic,
                "team": matched_team,
                "description": text[:500],
                "page": i + 1,
                "year": "2024",
                "source_file": "2024년도 디렉토리북.pdf",
            })

    print(f"  상세 페이지에서 {len(awards)}개 수상작 추출")
    return awards, award_list


def extract_2022_ocr_fallback():
    """2022 디렉토리북 - 이미지 PDF이므로 제한적 추출."""
    pdf_path = "2022년도 디렉토리북.pdf"
    if not os.path.exists(pdf_path):
        print(f"  [오류] {pdf_path} 없음")
        return []

    awards = []
    with pdfplumber.open(pdf_path) as pdf:
        print(f"  2022 디렉토리북 ({len(pdf.pages)}페이지)")
        text_pages = 0

        for i in range(len(pdf.pages)):
            text = pdf.pages[i].extract_text() or ""
            if len(text) < 30:
                continue

            text_pages += 1
            grade = detect_grade(text)
            contest = detect_contest_type(text)
            field = detect_field(text)
            title = extract_title_from_page(text)

            if title or grade:
                awards.append({
                    "grade": grade,
                    "title": title,
                    "title_line": text.split("\n")[0][:100] if text else "",
                    "type": contest,
                    "field": field,
                    "topic": "",
                    "description": text[:500],
                    "page": i + 1,
                    "year": "2022",
                    "source_file": "2022년도 디렉토리북.pdf",
                })

        print(f"  텍스트 추출 가능 페이지: {text_pages}개")
        print(f"  추출된 수상작: {len(awards)}건 (이미지PDF라 제한적)")

    return awards


def main():
    print("=" * 60)
    print("  디렉토리북 PDF 수상작 추출")
    print("=" * 60)

    # 기존 데이터 로드
    awards_path = os.path.join(DATA_DIR, "award_projects.json")
    with open(awards_path, "r", encoding="utf-8") as f:
        all_awards = json.load(f)

    # 2024 추출
    print("\n[1] 2024년도 디렉토리북 처리")
    awards_2024, award_list_2024 = extract_2024_awards()

    # 기존 2024 데이터 제거 후 교체
    all_awards = [a for a in all_awards if a.get("year") != "2024"]
    all_awards.extend(awards_2024)

    grades_2024 = Counter(a["grade"] for a in awards_2024)
    print(f"\n  2024 등급별: {dict(grades_2024.most_common())}")

    # 2024 목록표도 별도 저장
    list_path = os.path.join(DATA_DIR, "2024_수상작_목록.json")
    with open(list_path, "w", encoding="utf-8") as f:
        json.dump(award_list_2024, f, ensure_ascii=False, indent=2)
    print(f"  2024 수상작 목록표 저장: {list_path} ({len(award_list_2024)}건)")

    # 2022 추출
    print("\n[2] 2022년도 디렉토리북 처리")
    awards_2022 = extract_2022_ocr_fallback()

    all_awards = [a for a in all_awards if a.get("year") != "2022"]
    all_awards.extend(awards_2022)

    if awards_2022:
        grades_2022 = Counter(a["grade"] for a in awards_2022)
        print(f"  2022 등급별: {dict(grades_2022.most_common())}")

    # 저장
    with open(awards_path, "w", encoding="utf-8") as f:
        json.dump(all_awards, f, ensure_ascii=False, indent=2)

    # 요약
    print(f"\n{'='*60}")
    print(f"  완료!")
    print(f"{'='*60}")
    years = Counter(a.get("year", "") for a in all_awards)
    print(f"  전체 수상작: {len(all_awards)}건")
    for y, c in sorted(years.items()):
        print(f"    {y}: {c}건")
    print(f"\n  다음 단계: python generate_yearly_stats.py 로 통계 재생성")


if __name__ == "__main__":
    main()
