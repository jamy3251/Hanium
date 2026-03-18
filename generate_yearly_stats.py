"""연도별 수상작 통계 분석 & 파일 생성"""
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

sys.stdout = open(sys.stdout.fileno(), mode="w", encoding="utf-8", buffering=1)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
STATS_DIR = os.path.join(DATA_DIR, "yearly_stats")
os.makedirs(STATS_DIR, exist_ok=True)

# 한글 폰트
for path in ["C:/Windows/Fonts/malgun.ttf", "C:/Windows/Fonts/NanumGothic.ttf"]:
    if os.path.exists(path):
        fm.fontManager.addfont(path)
        prop = fm.FontProperties(fname=path)
        plt.rcParams["font.family"] = prop.get_name()
        plt.rcParams["axes.unicode_minus"] = False
        break

COLORS = ["#E15759", "#EDC948", "#BAB0AC", "#9C755F", "#76B7B2",
          "#4E79A7", "#F28E2B", "#59A14F", "#B07AA1", "#FF9DA7"]


def load_awards():
    with open(os.path.join(DATA_DIR, "award_projects.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def classify_type(desc):
    """수상작 유형 분류 (한이음/프로보노/이브와/기타)."""
    d = desc.lower()
    types = []
    if "한이음" in d:
        types.append("한이음")
    if "프로보노" in d:
        types.append("프로보노")
    if "이브와" in d:
        types.append("이브와")
    return "/".join(types) if types else "기타"


def extract_topic(desc):
    """주제영역 추출."""
    m = re.search(r"주제\s*(?:영역|:)\s*(생활|업무|공공/교통|금융/핀테크|의료|교육|유통/쇼핑|엔터테인먼트)", desc)
    return m.group(1) if m else ""


def extract_field(desc):
    """기술분야 추출."""
    fields = []
    for f in ["SW·AI", "디바이스", "미래통신·전파", "차세대보안", "방송·콘텐츠"]:
        if f in desc:
            fields.append(f)
    return ", ".join(fields) if fields else ""


def extract_keywords(texts, top_n=20):
    """키워드 빈도 추출."""
    stop = {
        "기반", "위한", "활용한", "시스템", "플랫폼", "개발", "및", "의", "를", "을",
        "서비스", "앱", "프로젝트", "통한", "이용한", "대한", "소개", "작품의",
        "작품", "특장점", "기대효과", "주요", "기능", "활용하여", "통해", "하는",
        "하여", "있는", "수", "된", "한", "에", "로", "기", "위", "해", "등", "것",
        "할", "다양한", "있음", "있으며", "사용", "제공", "사용자", "기술", "있습니다",
        "프로보노", "한이음", "이브와", "입선", "대상", "은상", "동상", "금상", "장려상",
        "MENTEE", "MENTOR", "PROFESSOR", "기술&주제", "주요기능", "영역", "분야",
        "있다", "프로젝트는", "기술을", "기능을", "시스템을", "사용자의",
        "정보를", "SW", "AI", "가능", "활용", "데이터", "SW·AI",
        "ICT멘토링", "엑스포", "공모전", "팀명", "활동분야", "작품소개",
        "특·장점", "주요기능", "프로젝트", "멘토", "멘티",
    }
    kw = Counter()
    for text in texts:
        words = text.replace("(", " ").replace(")", " ").replace(",", " ").replace(":", " ").replace("\n", " ").split()
        for w in words:
            w = w.strip()
            if len(w) >= 2 and w not in stop and not w.isdigit():
                kw[w] += 1
    return kw.most_common(top_n)


def extract_project_titles(awards_year):
    """수상작에서 의미 있는 프로젝트 제목 추출."""
    titles = []
    for a in awards_year:
        desc = a.get("description", "")
        grade = a.get("grade", "")
        title_line = a.get("title_line", "")

        # title 필드가 있으면 우선 사용 (2025)
        if a.get("title"):
            titles.append({"grade": grade, "title": a["title"][:80]})
            continue

        # description에서 제목 추출 시도
        lines = desc.split("\n")
        for line in lines:
            line = line.strip()
            skip = ["대상", "은상", "동상", "장려상", "입선", "한이음", "프로보노",
                    "이브와", "기술&주제", "MENTEE", "MENTOR", "SW·AI", "디바이스",
                    "프로젝트 소개", "작품의", "주요기능", "행사", "팀명", "올해의",
                    "공모전", "ICT멘토링", "성과발표회", "전시관"]
            if (8 < len(line) < 80
                    and not any(s in line for s in skip)
                    and "대학교" not in line
                    and "|" not in line[:5]):
                titles.append({"grade": grade, "title": line[:80]})
                break

    return titles


def generate_year_stats(year, awards_year):
    """한 연도의 통계를 생성한다."""
    year_dir = os.path.join(STATS_DIR, str(year))
    os.makedirs(year_dir, exist_ok=True)

    n = len(awards_year)
    descriptions = [a.get("description", "") for a in awards_year]
    full_text = " ".join(descriptions)

    # ── 1. 기본 통계 ──
    grades = Counter(a.get("grade", "(없음)") for a in awards_year)
    types = Counter(classify_type(a.get("description", "") + " " + a.get("title_line", ""))
                    for a in awards_year)
    topics = Counter(filter(None, (extract_topic(d) for d in descriptions)))
    fields = Counter(filter(None, (extract_field(d) for d in descriptions)))
    keywords = extract_keywords(descriptions)
    titles = extract_project_titles(awards_year)

    # ── 2. 텍스트 통계 파일 ──
    stats_path = os.path.join(year_dir, f"{year}_통계.txt")
    with open(stats_path, "w", encoding="utf-8") as f:
        f.write(f"{'='*60}\n")
        f.write(f"  {year}년 한이음 수상작 통계\n")
        f.write(f"  생성일: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"{'='*60}\n\n")

        f.write(f"■ 총 수상작: {n}건\n\n")

        f.write("■ 등급별 분포:\n")
        for g, c in grades.most_common():
            pct = c / n * 100
            bar = "█" * int(pct / 2)
            f.write(f"  {g:8s} {c:4d}건 ({pct:5.1f}%) {bar}\n")

        f.write(f"\n■ 공모전 유형별:\n")
        for t, c in types.most_common():
            f.write(f"  {t:20s} {c:4d}건\n")

        if topics:
            f.write(f"\n■ 주제영역별 (추출 가능 건수: {sum(topics.values())}건):\n")
            for t, c in topics.most_common():
                f.write(f"  {t:15s} {c:4d}건\n")

        if fields:
            f.write(f"\n■ 기술분야별 (추출 가능 건수: {sum(fields.values())}건):\n")
            for fld, c in fields.most_common():
                f.write(f"  {fld:20s} {c:4d}건\n")

        f.write(f"\n■ 키워드 빈도 TOP 20:\n")
        for kw, c in keywords:
            bar = "█" * min(c, 40)
            f.write(f"  {kw:15s} {c:4d}회 {bar}\n")

        if titles:
            f.write(f"\n■ 주요 수상작 목록 ({len(titles)}건):\n")
            for i, t in enumerate(titles, 1):
                grade = t["grade"]
                title = t["title"]
                f.write(f"  {i:3d}. [{grade:4s}] {title}\n")

    # ── 3. JSON 통계 ──
    json_path = os.path.join(year_dir, f"{year}_통계.json")
    stats_json = {
        "year": year,
        "total": n,
        "grades": dict(grades.most_common()),
        "types": dict(types.most_common()),
        "topics": dict(topics.most_common()),
        "fields": dict(fields.most_common()),
        "keywords_top20": [{"keyword": kw, "count": c} for kw, c in keywords],
        "projects": titles,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(stats_json, f, ensure_ascii=False, indent=2)

    # ── 4. 차트: 등급 분포 ──
    if len(grades) > 1:
        fig, ax = plt.subplots(figsize=(7, 4))
        g_labels = [k for k, _ in grades.most_common()]
        g_values = [v for _, v in grades.most_common()]
        grade_colors = {"대상": "#E15759", "금상": "#EDC948", "은상": "#BAB0AC",
                        "동상": "#9C755F", "입선": "#76B7B2", "장려상": "#59A14F"}
        cs = [grade_colors.get(g, "#BAB0AC") for g in g_labels]
        ax.bar(range(len(g_labels)), g_values, color=cs)
        ax.set_xticks(range(len(g_labels)))
        ax.set_xticklabels(g_labels)
        ax.set_ylabel("수상작 수")
        ax.set_title(f"{year}년 등급별 수상작 분포", fontweight="bold")
        for i, v in enumerate(g_values):
            ax.text(i, v + 0.5, str(v), ha="center", fontweight="bold")
        plt.tight_layout()
        fig.savefig(os.path.join(year_dir, f"{year}_등급분포.png"), dpi=150)
        plt.close(fig)

    # ── 5. 차트: 키워드 빈도 ──
    if keywords:
        top15 = keywords[:15]
        fig, ax = plt.subplots(figsize=(9, 5))
        kw_labels = [k for k, _ in top15][::-1]
        kw_values = [v for _, v in top15][::-1]
        ax.barh(kw_labels, kw_values, color=COLORS[1])
        ax.set_xlabel("출현 횟수")
        ax.set_title(f"{year}년 수상작 키워드 TOP 15", fontweight="bold")
        for bar, val in zip(ax.patches, kw_values):
            ax.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
                    str(val), va="center", fontsize=9)
        plt.tight_layout()
        fig.savefig(os.path.join(year_dir, f"{year}_키워드.png"), dpi=150)
        plt.close(fig)

    # ── 6. 차트: 주제영역 분포 (데이터 있을 때만) ──
    if topics and sum(topics.values()) >= 3:
        fig, ax = plt.subplots(figsize=(7, 4))
        t_labels = [k for k, _ in topics.most_common()]
        t_values = [v for _, v in topics.most_common()]
        ax.bar(range(len(t_labels)), t_values, color=COLORS[:len(t_labels)])
        ax.set_xticks(range(len(t_labels)))
        ax.set_xticklabels(t_labels, rotation=20, ha="right")
        ax.set_ylabel("수상작 수")
        ax.set_title(f"{year}년 주제영역별 수상작", fontweight="bold")
        for i, v in enumerate(t_values):
            ax.text(i, v + 0.3, str(v), ha="center", fontweight="bold")
        plt.tight_layout()
        fig.savefig(os.path.join(year_dir, f"{year}_주제영역.png"), dpi=150)
        plt.close(fig)

    # ── 7. 차트: 유형 분포 ──
    if len(types) > 1:
        fig, ax = plt.subplots(figsize=(7, 4))
        type_labels = [k for k, _ in types.most_common()]
        type_values = [v for _, v in types.most_common()]
        ax.pie(type_values, labels=type_labels, autopct="%1.1f%%",
               colors=COLORS[:len(type_labels)], startangle=90)
        ax.set_title(f"{year}년 공모전 유형별 분포", fontweight="bold")
        plt.tight_layout()
        fig.savefig(os.path.join(year_dir, f"{year}_유형분포.png"), dpi=150)
        plt.close(fig)

    return stats_json


def generate_summary(all_stats):
    """전체 연도 요약 통계."""
    summary_path = os.path.join(STATS_DIR, "전체_연도별_요약.txt")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(f"{'='*70}\n")
        f.write(f"  한이음 수상작 전체 연도별 요약 통계\n")
        f.write(f"  생성일: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"{'='*70}\n\n")

        # 연도별 개요
        f.write("■ 연도별 수상작 수:\n")
        f.write(f"  {'연도':6s} {'총계':>6s} {'대상':>6s} {'금상':>6s} {'은상':>6s} {'동상':>6s} {'장려상':>6s} {'입선':>6s}\n")
        f.write(f"  {'-'*55}\n")
        for s in all_stats:
            yr = s["year"]
            total = s["total"]
            g = s["grades"]
            f.write(f"  {yr:6s} {total:6d} {g.get('대상',0):6d} {g.get('금상',0):6d} "
                    f"{g.get('은상',0):6d} {g.get('동상',0):6d} {g.get('장려상',0):6d} {g.get('입선',0):6d}\n")
        total_all = sum(s["total"] for s in all_stats)
        f.write(f"  {'-'*55}\n")
        f.write(f"  {'합계':6s} {total_all:6d}\n\n")

        # 키워드 트렌드 변화
        f.write("■ 연도별 키워드 TOP 5:\n")
        for s in all_stats:
            yr = s["year"]
            top5 = ", ".join(f"{kw['keyword']}({kw['count']})" for kw in s["keywords_top20"][:5])
            f.write(f"  {yr}: {top5}\n")

        # 주제영역 변화
        f.write(f"\n■ 연도별 주제영역 (추출 가능 건):\n")
        for s in all_stats:
            yr = s["year"]
            if s["topics"]:
                topics_str = ", ".join(f"{t}:{c}" for t, c in s["topics"].items())
                f.write(f"  {yr}: {topics_str}\n")
            else:
                f.write(f"  {yr}: (주제영역 추출 불가)\n")

    # JSON 요약
    json_path = os.path.join(STATS_DIR, "전체_연도별_요약.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_stats, f, ensure_ascii=False, indent=2)

    # ── 전체 연도 비교 차트 ──
    years = [s["year"] for s in all_stats]
    totals = [s["total"] for s in all_stats]

    fig, ax = plt.subplots(figsize=(10, 5))
    grade_order = ["대상", "금상", "은상", "동상", "장려상", "입선"]
    grade_colors = {"대상": "#E15759", "금상": "#EDC948", "은상": "#BAB0AC",
                    "동상": "#9C755F", "장려상": "#59A14F", "입선": "#76B7B2"}
    bottom = [0] * len(years)
    for grade in grade_order:
        counts = [s["grades"].get(grade, 0) for s in all_stats]
        if sum(counts) > 0:
            ax.bar(range(len(years)), counts, bottom=bottom,
                   label=grade, color=grade_colors[grade])
            bottom = [b + c for b, c in zip(bottom, counts)]
    ax.set_xticks(range(len(years)))
    ax.set_xticklabels(years)
    ax.set_ylabel("수상작 수")
    ax.set_title("한이음 수상작 연도별 등급 분포 (전체)", fontsize=14, fontweight="bold")
    ax.legend(loc="upper left")
    for i, t in enumerate(totals):
        ax.text(i, bottom[i] + 1, str(t), ha="center", fontweight="bold")
    plt.tight_layout()
    fig.savefig(os.path.join(STATS_DIR, "전체_연도별_등급분포.png"), dpi=150)
    plt.close(fig)

    return summary_path


def main():
    print("=" * 60)
    print("  한이음 연도별 수상작 통계 생성")
    print("=" * 60)

    awards = load_awards()
    years = sorted(set(a.get("year", "") for a in awards if a.get("year")))

    all_stats = []
    for year in years:
        awards_year = [a for a in awards if a.get("year") == year]
        print(f"\n[{year}년] {len(awards_year)}건 분석 중...")
        stats = generate_year_stats(year, awards_year)
        all_stats.append(stats)

        # 생성된 파일 목록
        year_dir = os.path.join(STATS_DIR, year)
        for f in sorted(os.listdir(year_dir)):
            print(f"  -> {f}")

    print(f"\n[요약] 전체 연도별 요약 생성...")
    summary_path = generate_summary(all_stats)

    print(f"\n{'='*60}")
    print(f"  완료!")
    print(f"{'='*60}")
    print(f"  출력 디렉토리: {STATS_DIR}")
    print(f"  연도별 폴더: {len(years)}개 ({', '.join(years)})")
    print(f"  요약 파일: 전체_연도별_요약.txt / .json / .png")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
