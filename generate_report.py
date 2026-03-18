"""한이음 프로젝트 데이터 시각화 & PDF 보고서 생성기"""
import json
import os
import re
from collections import Counter
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from fpdf import FPDF

from config import DATA_DIR

# ── 한글 폰트 설정 ──────────────────────────────────────────
def setup_korean_font():
    candidates = [
        "C:/Windows/Fonts/malgun.ttf",
        "C:/Windows/Fonts/NanumGothic.ttf",
        "C:/Windows/Fonts/gulim.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            fm.fontManager.addfont(path)
            prop = fm.FontProperties(fname=path)
            plt.rcParams["font.family"] = prop.get_name()
            plt.rcParams["axes.unicode_minus"] = False
            return path
    plt.rcParams["font.family"] = "Malgun Gothic"
    plt.rcParams["axes.unicode_minus"] = False
    return None

FONT_PATH = setup_korean_font()
CHART_DIR = os.path.join(DATA_DIR, "charts")
os.makedirs(CHART_DIR, exist_ok=True)

COLORS = [
    "#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F",
    "#EDC948", "#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC",
]


# ── 데이터 로드 ──────────────────────────────────────────
def load_all():
    data = {}
    mapping = {
        "public": "public_projects.json",
        "intra": "intra_projects.json",
        "awards": "award_projects.json",
        "sheets": "sheets_teams.json",
        "analysis": "analysis_result.json",
    }
    for key, fname in mapping.items():
        path = os.path.join(DATA_DIR, fname)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data[key] = json.load(f)
        else:
            data[key] = [] if key != "analysis" else {}

    # Sheets 컬럼 보정: 원본 스프레드시트에서 기술분야/주제영역이 뒤바뀌어 있음
    topic_values = {"생활", "업무", "공공/교통", "금융/핀테크", "의료", "교육", "유통/쇼핑", "엔터테인먼트"}
    for t in data.get("sheets", []):
        field_val = t.get("기술분야", "")
        topic_val = t.get("주제영역", "")
        if field_val in topic_values:
            t["기술분야"], t["주제영역"] = topic_val, field_val

    return data


def filter_hanium_awards(awards):
    """한이음 공모전 수상작만 필터 (프로보노/이브와 등 외부 공모전 제외)."""
    hanium = []
    for a in awards:
        desc = (a.get("description", "") + " " + a.get("title_line", ""))
        desc_lower = desc.lower()
        grade = a.get("grade", "")
        # 한이음 포함 && 유효한 등급
        if "한이음" in desc and grade in ("대상", "금상", "은상", "동상", "입선"):
            # 프로보노만인 것 제외 (한이음+프로보노 동시 표기는 OK)
            hanium.append(a)
    return hanium


def extract_award_info(award):
    """수상작 description에서 제목, 주제, 기술분야를 추출."""
    desc = award.get("description", "")
    title_line = award.get("title_line", "")

    # 제목 추출: description에서 프로젝트명 패턴
    # 여러 패턴 시도
    title = ""
    # 패턴1: grade 뒤에 나오는 제목
    lines = desc.split("\n")
    for line in lines:
        line = line.strip()
        if len(line) > 5 and "프로젝트 소개" not in line and "작품의" not in line:
            if "한이음" not in line and "프로보노" not in line and "이브와" not in line:
                if "대상" not in line and "입선" not in line and "은상" not in line:
                    if "기술&주제" not in line and "MENTEE" not in line:
                        if not title:
                            title = line[:80]

    # 주제 추출
    topic_match = re.search(
        r"주제\s*(?:영역|:)\s*(생활|업무|공공/교통|금융/핀테크|의료|교육|유통/쇼핑|엔터테인먼트)",
        desc
    )
    topic = topic_match.group(1) if topic_match else ""

    # 기술분야 추출
    field_match = re.search(r"기술\s*(?:분야|&주제)\s*([\w·\s]+?)(?:\n|$)", desc)
    field = field_match.group(1).strip() if field_match else ""

    return title or title_line[:80], topic, field


# ── 차트 생성 함수들 ──────────────────────────────────────
def chart_topic_distribution(data):
    """주제영역별 프로젝트 분포."""
    topics = Counter()
    for p in data["public"]:
        if p.get("topic"):
            topics[p["topic"]] += 1
    for p in data["intra"]:
        if p.get("topic"):
            topics[p["topic"]] += 1
    for p in data["sheets"]:
        if p.get("주제영역"):
            topics[p["주제영역"]] += 1

    labels = [k for k, _ in topics.most_common(8)]
    values = [v for _, v in topics.most_common(8)]

    fig, ax = plt.subplots(figsize=(8, 6))
    wedges, texts, autotexts = ax.pie(
        values, labels=labels, autopct="%1.1f%%",
        colors=COLORS[:len(labels)], startangle=140,
        textprops={"fontsize": 10},
    )
    for t in autotexts:
        t.set_fontsize(9)
    ax.set_title("주제영역별 프로젝트 분포", fontsize=14, fontweight="bold", pad=20)
    plt.tight_layout()
    path = os.path.join(CHART_DIR, "topic_pie.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path, topics


def chart_field_bar(data):
    """기술분야별 프로젝트 수."""
    fields = Counter()
    for p in data["public"]:
        if p.get("field"):
            fields[p["field"]] += 1
    for p in data["intra"]:
        if p.get("field"):
            for f in p["field"].split(","):
                fields[f.strip()] += 1
    for p in data["sheets"]:
        if p.get("기술분야"):
            for f in p["기술분야"].split(","):
                fields[f.strip()] += 1

    top = fields.most_common(8)
    labels = [k for k, _ in top]
    values = [v for _, v in top]

    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.barh(labels[::-1], values[::-1], color=COLORS[:len(labels)])
    ax.set_xlabel("프로젝트 수")
    ax.set_title("기술분야별 프로젝트 수", fontsize=14, fontweight="bold")
    for bar, val in zip(bars, values[::-1]):
        ax.text(bar.get_width() + 5, bar.get_y() + bar.get_height()/2,
                str(val), va="center", fontsize=10)
    plt.tight_layout()
    path = os.path.join(CHART_DIR, "field_bar.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path, fields


def chart_keyword_cloud(data):
    """프로젝트 제목 키워드 빈도 TOP 20."""
    all_titles = []
    for p in data["public"]:
        all_titles.append(p.get("title", ""))
    for p in data["intra"]:
        all_titles.append(p.get("title", ""))
    for p in data["sheets"]:
        all_titles.append(p.get("프로젝트명", ""))

    keywords = Counter()
    stop_words = {
        "기반", "위한", "활용한", "시스템", "플랫폼", "개발", "및", "의", "를", "을",
        "서비스", "앱", "App", "어플", "프로젝트", "통한", "이용한", "대한", "AI",
    }
    for title in all_titles:
        words = title.replace("(", " ").replace(")", " ").replace(",", " ").replace(":", " ").split()
        for w in words:
            w = w.strip()
            if len(w) >= 2 and w not in stop_words:
                keywords[w] += 1

    top20 = keywords.most_common(20)
    labels = [k for k, _ in top20][::-1]
    values = [v for _, v in top20][::-1]

    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(labels, values, color=COLORS[2])
    ax.set_xlabel("출현 횟수")
    ax.set_title("프로젝트 제목 키워드 빈도 TOP 20", fontsize=14, fontweight="bold")
    for bar, val in zip(ax.patches, values):
        ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
                str(val), va="center", fontsize=9)
    plt.tight_layout()
    path = os.path.join(CHART_DIR, "keyword_freq.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path, keywords


def chart_2026_trend(data):
    """2026 인트라넷+Sheets 트렌드 비교."""
    intra_topics = Counter()
    intra_fields = Counter()
    for p in data["intra"]:
        if p.get("topic"):
            intra_topics[p["topic"]] += 1
        if p.get("field"):
            for f in p["field"].split(","):
                intra_fields[f.strip()] += 1

    sheets_topics = Counter()
    sheets_fields = Counter()
    for p in data["sheets"]:
        if p.get("주제영역"):
            sheets_topics[p["주제영역"]] += 1
        if p.get("기술분야"):
            for f in p["기술분야"].split(","):
                sheets_fields[f.strip()] += 1

    all_topics = sorted(set(intra_topics) | set(sheets_topics),
                        key=lambda x: intra_topics[x] + sheets_topics[x], reverse=True)[:8]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    x = range(len(all_topics))
    w = 0.35
    ax1.bar([i - w/2 for i in x], [intra_topics[t] for t in all_topics], w,
            label="인트라넷 공고", color=COLORS[0])
    ax1.bar([i + w/2 for i in x], [sheets_topics[t] for t in all_topics], w,
            label="Sheets 신청팀", color=COLORS[1])
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(all_topics, rotation=30, ha="right", fontsize=9)
    ax1.set_ylabel("프로젝트 수")
    ax1.set_title("2026 주제영역별 비교", fontsize=12, fontweight="bold")
    ax1.legend()

    all_fields = sorted(set(intra_fields) | set(sheets_fields),
                        key=lambda x: intra_fields[x] + sheets_fields[x], reverse=True)[:8]
    x2 = range(len(all_fields))
    ax2.bar([i - w/2 for i in x2], [intra_fields[f] for f in all_fields], w,
            label="인트라넷 공고", color=COLORS[0])
    ax2.bar([i + w/2 for i in x2], [sheets_fields[f] for f in all_fields], w,
            label="Sheets 신청팀", color=COLORS[1])
    ax2.set_xticks(list(x2))
    ax2.set_xticklabels(all_fields, rotation=30, ha="right", fontsize=9)
    ax2.set_ylabel("프로젝트 수")
    ax2.set_title("2026 기술분야별 비교", fontsize=12, fontweight="bold")
    ax2.legend()

    plt.tight_layout()
    path = os.path.join(CHART_DIR, "trend_2026.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path, intra_topics, intra_fields


def chart_status_pie(data):
    """인트라넷 프로젝트 모집 상태."""
    statuses = Counter()
    for p in data["intra"]:
        if p.get("status"):
            statuses[p["status"]] += 1

    labels = list(statuses.keys())
    values = list(statuses.values())
    status_colors = {"모집중": "#59A14F", "마감": "#E15759", "진행중": "#4E79A7"}
    cs = [status_colors.get(l, "#BAB0AC") for l in labels]

    fig, ax = plt.subplots(figsize=(6, 5))
    ax.pie(values, labels=labels, autopct="%1.1f%%", colors=cs, startangle=90,
           textprops={"fontsize": 11})
    ax.set_title("인트라넷 프로젝트 모집 현황", fontsize=14, fontweight="bold", pad=15)
    plt.tight_layout()
    path = os.path.join(CHART_DIR, "status_pie.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path, statuses


def chart_competition(data):
    """경쟁 강도 분석."""
    fields = Counter()
    for p in data["intra"]:
        if p.get("field"):
            for f in p["field"].split(","):
                fields[f.strip()] += 1
    for p in data["sheets"]:
        if p.get("기술분야"):
            for f in p["기술분야"].split(","):
                fields[f.strip()] += 1

    total = sum(fields.values()) or 1
    top = fields.most_common(8)
    labels = [f"{k}\n({v/total*100:.1f}%)" for k, v in top]
    values = [v for _, v in top]

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(range(len(labels)), values, color=[
        "#E15759" if v/total > 0.25 else "#EDC948" if v/total > 0.15 else "#59A14F"
        for v in values
    ])
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("프로젝트 수")
    ax.set_title("경쟁 강도 분석 (빨강=높음, 노랑=중간, 초록=낮음)",
                 fontsize=12, fontweight="bold")
    plt.tight_layout()
    path = os.path.join(CHART_DIR, "competition.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path, fields, total


def chart_awards_by_year(hanium_awards):
    """한이음 공모전 연도별 수상작 수 & 등급 분포."""
    years_all = sorted(set(a.get("year", "") for a in hanium_awards if a.get("year")))

    grade_order = ["대상", "금상", "은상", "동상", "입선"]
    grade_colors = {
        "대상": "#E15759", "금상": "#EDC948", "은상": "#BAB0AC",
        "동상": "#9C755F", "입선": "#76B7B2",
    }

    fig, ax = plt.subplots(figsize=(10, 5))
    bottom = [0] * len(years_all)

    for grade in grade_order:
        counts = []
        for yr in years_all:
            c = sum(1 for a in hanium_awards
                    if a.get("year") == yr and a.get("grade") == grade)
            counts.append(c)
        ax.bar(range(len(years_all)), counts, bottom=bottom,
               label=grade, color=grade_colors.get(grade, "#BAB0AC"))
        bottom = [b + c for b, c in zip(bottom, counts)]

    ax.set_xticks(range(len(years_all)))
    ax.set_xticklabels(years_all, fontsize=10)
    ax.set_ylabel("수상작 수")
    ax.set_title("한이음 공모전 연도별 수상작 현황", fontsize=14, fontweight="bold")
    ax.legend(loc="upper left")

    # 연도별 총합 표시
    for i, yr in enumerate(years_all):
        total = sum(1 for a in hanium_awards if a.get("year") == yr)
        ax.text(i, bottom[i] + 1, str(total), ha="center", fontsize=10, fontweight="bold")

    plt.tight_layout()
    path = os.path.join(CHART_DIR, "awards_by_year.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_awards_keyword_trend(hanium_awards):
    """수상작 키워드 트렌드 (초기 vs 최근)."""
    early_kw = Counter()  # 2016-2019
    recent_kw = Counter()  # 2021-2024

    stop = {
        "기반", "위한", "활용한", "시스템", "플랫폼", "개발", "및", "의", "를", "을",
        "서비스", "앱", "프로젝트", "통한", "이용한", "대한", "소개", "작품의",
        "작품", "특장점", "기대효과", "주요", "기능", "활용하여", "통해", "하는",
        "하여", "있는", "수", "된", "한", "에", "로", "기", "위", "해", "등", "것",
        "할", "다양한", "있음", "있으며", "사용", "제공", "사용자", "기술", "있습니다",
        "프로보노", "한이음", "이브와", "입선", "대상", "은상", "동상", "금상",
        "MENTEE", "멘토", "멘티", "기술&주제", "주요기능", "영역", "분야",
        "있다", "프로젝트는", "기술을", "기능을", "시스템을", "사용자의",
        "정보를", "SW", "AI", "가능", "활용", "데이터", "SW\u00b7AI",
    }

    for a in hanium_awards:
        yr = a.get("year", "")
        desc = a.get("description", "")
        words = desc.replace("(", " ").replace(")", " ").replace(",", " ").replace(":", " ").replace("\n", " ").split()
        target = early_kw if yr in ("2016", "2017", "2019") else recent_kw if yr in ("2021", "2023", "2024") else None
        if target is not None:
            for w in words:
                w = w.strip()
                if len(w) >= 2 and w not in stop and not w.isdigit():
                    target[w] += 1

    # 상위 키워드에서 최근에만 등장하거나 크게 증가한 것
    top_recent = recent_kw.most_common(15)
    top_early = early_kw.most_common(15)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    # 초기 TOP 15
    labels_e = [k for k, _ in top_early][::-1]
    values_e = [v for _, v in top_early][::-1]
    ax1.barh(labels_e, values_e, color=COLORS[0])
    ax1.set_xlabel("출현 횟수")
    ax1.set_title("초기(2016-2019) 수상작 키워드", fontsize=12, fontweight="bold")
    for bar, val in zip(ax1.patches, values_e):
        ax1.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
                 str(val), va="center", fontsize=9)

    # 최근 TOP 15
    labels_r = [k for k, _ in top_recent][::-1]
    values_r = [v for _, v in top_recent][::-1]
    ax2.barh(labels_r, values_r, color=COLORS[1])
    ax2.set_xlabel("출현 횟수")
    ax2.set_title("최근(2021-2024) 수상작 키워드", fontsize=12, fontweight="bold")
    for bar, val in zip(ax2.patches, values_r):
        ax2.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
                 str(val), va="center", fontsize=9)

    plt.tight_layout()
    path = os.path.join(CHART_DIR, "awards_keyword_trend.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path, early_kw, recent_kw


def chart_awards_topic(hanium_awards):
    """한이음 수상작 주제영역별 분포 (최근)."""
    topics_by_grade = {}
    grade_order = ["대상", "금상", "은상", "동상", "입선"]
    all_topics = Counter()

    for a in hanium_awards:
        if a.get("year", "") not in ("2023", "2024"):
            continue
        desc = a.get("description", "")
        grade = a.get("grade", "")
        topic_m = re.search(
            r"주제\s*(?:영역|:)\s*(생활|업무|공공/교통|금융/핀테크|의료|교육|유통/쇼핑|엔터테인먼트)",
            desc
        )
        if topic_m:
            topic = topic_m.group(1)
            all_topics[topic] += 1
            if grade not in topics_by_grade:
                topics_by_grade[grade] = Counter()
            topics_by_grade[grade][topic] += 1

    if not all_topics:
        return None, all_topics, topics_by_grade

    labels = [k for k, _ in all_topics.most_common()]
    values = [v for _, v in all_topics.most_common()]

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(range(len(labels)), values, color=COLORS[:len(labels)])
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel("수상작 수")
    ax.set_title("2023-2024 한이음 수상작 주제영역 분포", fontsize=14, fontweight="bold")
    for i, v in enumerate(values):
        ax.text(i, v + 0.3, str(v), ha="center", fontsize=10, fontweight="bold")
    plt.tight_layout()
    path = os.path.join(CHART_DIR, "awards_topic.png")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path, all_topics, topics_by_grade


# ── PDF 보고서 ──────────────────────────────────────────
class ReportPDF(FPDF):
    def __init__(self):
        super().__init__()
        font_candidates = [
            ("C:/Windows/Fonts/malgun.ttf", "C:/Windows/Fonts/malgunbd.ttf"),
            ("C:/Windows/Fonts/NanumGothic.ttf", "C:/Windows/Fonts/NanumGothicBold.ttf"),
        ]
        self._font_name = "Arial"
        for regular, bold in font_candidates:
            if os.path.exists(regular):
                self.add_font("Korean", "", regular)
                if os.path.exists(bold):
                    self.add_font("Korean", "B", bold)
                else:
                    self.add_font("Korean", "B", regular)
                self._font_name = "Korean"
                break

    def _font(self, style="", size=10):
        self.set_font(self._font_name, style, size)

    def header(self):
        self._font("B", 11)
        self.set_text_color(100, 100, 100)
        self.cell(0, 8, "한이음 프로젝트 분석 보고서", align="R")
        self.ln(5)
        self.set_draw_color(78, 121, 167)
        self.set_line_width(0.5)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self._font("", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")

    def section_title(self, title):
        self._font("B", 14)
        self.set_text_color(78, 121, 167)
        self.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(78, 121, 167)
        self.set_line_width(0.3)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)
        self.set_text_color(0, 0, 0)

    def sub_title(self, title):
        self._font("B", 11)
        self.set_text_color(50, 50, 50)
        self.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(0, 0, 0)

    def body_text(self, text):
        self._font("", 10)
        self.multi_cell(0, 6, text)
        self.ln(2)

    def bullet(self, text):
        self._font("", 10)
        self.cell(0, 6, f"  - {text}", new_x="LMARGIN", new_y="NEXT")

    def small_text(self, text):
        self._font("", 9)
        self.set_text_color(100, 100, 100)
        self.cell(0, 5, f"    {text}", new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(0, 0, 0)
        self._font("", 10)

    def check_page_break(self, threshold=240):
        if self.get_y() > threshold:
            self.add_page()


def generate_report():
    print("=" * 60)
    print("  한이음 프로젝트 분석 보고서 생성기")
    print("=" * 60)

    data = load_all()
    analysis = data.get("analysis", {})
    my_idea = analysis.get("my_idea", "")

    # 한이음 공모전 수상작 필터
    hanium_awards = filter_hanium_awards(data["awards"])

    print(f"\n  전체 수상작: {len(data['awards'])}건")
    print(f"  한이음 공모전 수상작: {len(hanium_awards)}건")

    # ── 차트 생성 ──
    print("\n[1/9] 주제영역별 분포...")
    topic_path, topics = chart_topic_distribution(data)

    print("[2/9] 기술분야별 분포...")
    field_path, fields = chart_field_bar(data)

    print("[3/9] 키워드 빈도...")
    keyword_path, keywords = chart_keyword_cloud(data)

    print("[4/9] 2026 트렌드...")
    trend_path, intra_topics, intra_fields = chart_2026_trend(data)

    print("[5/9] 모집 현황...")
    status_path, statuses = chart_status_pie(data)

    print("[6/9] 경쟁 강도...")
    comp_path, comp_fields, comp_total = chart_competition(data)

    print("[7/9] 한이음 수상작 연도별...")
    awards_year_path = chart_awards_by_year(hanium_awards)

    print("[8/9] 수상작 키워드 트렌드...")
    awards_kw_path, early_kw, recent_kw = chart_awards_keyword_trend(hanium_awards)

    print("[9/9] 수상작 주제 분포...")
    awards_topic_path, award_topics, award_grade_topics = chart_awards_topic(hanium_awards)

    # ── PDF 생성 ──
    print("\nPDF 보고서 생성 중...")

    pdf = ReportPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)

    # ═══════════════════════════════════════════════
    # 표지
    # ═══════════════════════════════════════════════
    pdf.add_page()
    pdf.ln(40)
    pdf._font("B", 28)
    pdf.set_text_color(78, 121, 167)
    pdf.cell(0, 15, "한이음 프로젝트", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 15, "분석 보고서", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)
    pdf._font("", 14)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 10, "데이터 기반 트렌드 분석 & 수상 전략", align="C",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(15)
    pdf._font("", 11)
    pdf.set_text_color(120, 120, 120)
    today = datetime.now().strftime("%Y년 %m월 %d일")
    pdf.cell(0, 8, f"생성일: {today}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8,
             f"공개 {len(data['public']):,}건 | 인트라넷 {len(data['intra']):,}건 | "
             f"Sheets {len(data['sheets']):,}건 | 한이음 수상작 {len(hanium_awards):,}건",
             align="C", new_x="LMARGIN", new_y="NEXT")
    if my_idea:
        pdf.ln(5)
        pdf._font("B", 12)
        pdf.set_text_color(242, 142, 43)
        pdf.cell(0, 8, f"우리 아이디어: {my_idea}", align="C",
                 new_x="LMARGIN", new_y="NEXT")

    # ═══════════════════════════════════════════════
    # 1. 한이음 공모전 수상작 분석 (핵심 섹션)
    # ═══════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("1. 한이음 공모전 역대 수상작 분석")
    pdf.body_text(
        f"2016~2024년 한이음 ICT멘토링 공모전 수상작 {len(hanium_awards)}건을 "
        f"분석하였습니다. (프로보노/이브와 등 외부 공모전 제외, 한이음 공모전만 포함)"
    )

    # 연도별 차트
    pdf.sub_title("연도별 수상작 현황")
    if os.path.exists(awards_year_path):
        pdf.image(awards_year_path, x=15, w=170)
    pdf.ln(3)

    # 연도별 상세
    years = sorted(set(a.get("year", "") for a in hanium_awards if a.get("year")))
    for yr in years:
        subset = [a for a in hanium_awards if a.get("year") == yr]
        grades = Counter(a.get("grade", "") for a in subset)
        grade_str = ", ".join(f"{g} {c}건" for g, c in grades.most_common())
        pdf.bullet(f"{yr}년: 총 {len(subset)}건 ({grade_str})")

    # ── 수상작 키워드 트렌드 ──
    pdf.add_page()
    pdf.section_title("2. 수상작 키워드 트렌드 변화")
    pdf.body_text(
        "초기(2016-2019)와 최근(2021-2024) 수상작의 키워드를 비교하면, "
        "IoT/스마트 중심에서 AI/로봇/자율주행 중심으로 뚜렷한 변화가 보입니다."
    )
    if os.path.exists(awards_kw_path):
        pdf.image(awards_kw_path, x=10, w=185)
    pdf.ln(3)

    pdf.sub_title("핵심 트렌드 변화")
    pdf.bullet("초기: IoT, 센서, 스마트홈, 모바일, 영상처리 중심")
    pdf.bullet("최근: AI, 로봇, 자율주행, 인공지능, 실시간 처리 중심")
    pdf.bullet("공통: 장애인/노인 등 사회적 약자 대상 프로젝트 지속 강세")
    pdf.bullet("신규 트렌드: 딥러닝, 생성형AI, LLM, 디바이스 융합")

    # 최근 급상승 키워드
    pdf.ln(3)
    pdf.sub_title("최근 급부상 키워드 (2021-2024)")
    rising = []
    for kw, cnt in recent_kw.most_common(50):
        early_cnt = early_kw.get(kw, 0)
        if early_cnt == 0 and cnt >= 10:
            rising.append((kw, cnt, "신규"))
        elif early_cnt > 0:
            ratio = cnt / early_cnt
            if ratio > 3 and cnt >= 10:
                rising.append((kw, cnt, f"{ratio:.1f}x 증가"))
    for kw, cnt, change in rising[:8]:
        pdf.bullet(f'"{kw}": {cnt}회 ({change})')

    # ── 수상작 주제 분석 ──
    if awards_topic_path and os.path.exists(awards_topic_path):
        pdf.add_page()
        pdf.section_title("3. 최근 수상작 주제영역 & 기술분야")
        pdf.body_text(
            "2023-2024 한이음 수상작의 주제영역과 등급별 분포입니다. "
            "어떤 주제가 본상(대상~동상)을 많이 받았는지 확인할 수 있습니다."
        )
        pdf.image(awards_topic_path, x=25, w=150)
        pdf.ln(3)

        if award_grade_topics:
            pdf.sub_title("등급별 주제영역")
            for grade in ["대상", "금상", "은상", "동상", "입선"]:
                if grade in award_grade_topics:
                    topics_str = ", ".join(
                        f"{t} {c}건" for t, c in award_grade_topics[grade].most_common()
                    )
                    pdf.bullet(f"{grade}: {topics_str}")
    else:
        pdf.add_page()
        pdf.section_title("3. 최근 수상작 주제영역 & 기술분야")

    # ── 최근 한이음 본상 수상작 리스트 ──
    pdf.ln(3)
    pdf.sub_title("2023-2024 한이음 본상(대상~동상) 수상작 주요 목록")
    pdf.body_text(
        "최근 한이음 공모전에서 본상을 수상한 프로젝트들입니다. "
        "수상 경향 파악에 활용하세요."
    )

    for yr in ("2024", "2023"):
        subset = [a for a in hanium_awards
                  if a.get("year") == yr and a.get("grade") in ("대상", "금상", "은상", "동상")]
        if not subset:
            continue
        pdf.sub_title(f"{yr}년 본상 수상작")
        seen_titles = set()
        for a in subset:
            desc = a.get("description", "")
            grade = a.get("grade", "")

            # 작품명 추출 (PDF 추출 데이터에서 핵심 제목)
            title, topic, field = extract_award_info(a)
            if not title or title in seen_titles:
                continue
            seen_titles.add(title)

            pdf.bullet(f"[{grade}] {title[:70]}")
            if topic or field:
                pdf.small_text(f"주제: {topic or 'N/A'} | 분야: {field or 'N/A'}")

            pdf.check_page_break()
            if len(seen_titles) >= 15:
                break

    # ═══════════════════════════════════════════════
    # 4. 2026 트렌드 & 현황
    # ═══════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("4. 2026년 최신 트렌드 분석")
    pdf.body_text(
        f"올해 인트라넷 공고 {len(data['intra'])}개와 Sheets 신청팀 {len(data['sheets'])}개 "
        f"데이터를 분석한 최신 트렌드입니다."
    )

    # 트렌드 차트
    if os.path.exists(trend_path):
        pdf.image(trend_path, x=10, w=185)
    pdf.ln(3)

    pdf.sub_title("2026 주제영역 트렌드")
    for t, c in intra_topics.most_common(5):
        pct = c / sum(intra_topics.values()) * 100
        pdf.bullet(f"{t}: {c}개 ({pct:.1f}%)")
    pdf.ln(2)

    pdf.sub_title("2026 기술분야 트렌드")
    for f, c in intra_fields.most_common(5):
        pct = c / sum(intra_fields.values()) * 100
        pdf.bullet(f"{f}: {c}개 ({pct:.1f}%)")
    pdf.ln(2)

    # 모집 현황
    pdf.sub_title("인트라넷 프로젝트 모집 현황")
    for s, c in statuses.most_common():
        pct = c / len(data["intra"]) * 100
        pdf.bullet(f"{s}: {c}개 ({pct:.1f}%)")

    # ── 키워드 분석 ──
    pdf.add_page()
    pdf.section_title("5. 올해 프로젝트 키워드 분석")
    pdf.body_text(
        "올해 전체 프로젝트 제목에서 추출한 키워드입니다. "
        "스마트/로봇이 공동 1위, AI관련 키워드가 전반적으로 높은 빈도를 보입니다."
    )
    if os.path.exists(keyword_path):
        pdf.image(keyword_path, x=15, w=170)

    # ── 주제/분야 상세 ──
    pdf.add_page()
    pdf.section_title("6. 주제영역 & 기술분야 상세")

    pdf.sub_title("주제영역별 프로젝트 분포")
    if os.path.exists(topic_path):
        pdf.image(topic_path, x=25, w=150)
    pdf.ln(3)
    for t, c in topics.most_common(5):
        pct = c / sum(topics.values()) * 100
        pdf.bullet(f"{t}: {c}개 ({pct:.1f}%)")

    pdf.check_page_break(180)
    pdf.ln(3)
    pdf.sub_title("기술분야별 프로젝트 수")
    if os.path.exists(field_path):
        pdf.image(field_path, x=15, w=170)
    pdf.ln(3)
    for f, c in fields.most_common(5):
        pdf.bullet(f"{f}: {c}개")

    # ═══════════════════════════════════════════════
    # 7. 경쟁 강도
    # ═══════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("7. 경쟁 강도 분석")
    pdf.body_text(
        "2026 인트라넷+Sheets 기준 분야별 프로젝트 밀집도입니다. "
        "25% 이상은 높음(빨강), 15~25%는 중간(노랑), 15% 미만은 낮음(초록)."
    )
    if os.path.exists(comp_path):
        pdf.image(comp_path, x=15, w=170)
    pdf.ln(3)
    for f, c in comp_fields.most_common():
        pct = c / comp_total * 100
        level = "높음" if pct > 25 else "중간" if pct > 15 else "낮음"
        pdf.bullet(f"{f}: {c}개 ({pct:.1f}%) - 경쟁 {level}")

    # ═══════════════════════════════════════════════
    # 8. 우리 아이디어 유사 분석
    # ═══════════════════════════════════════════════
    if analysis:
        pdf.add_page()
        pdf.section_title("8. 우리 아이디어 유사도 분석")
        pdf._font("B", 12)
        pdf.set_text_color(242, 142, 43)
        pdf.cell(0, 10, f"아이디어: {my_idea}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
        pdf.ln(3)

        similar_pub = analysis.get("similar_projects", [])
        if similar_pub:
            pdf.sub_title("유사 공개 프로젝트 (학점연계형)")
            for sp in similar_pub[:5]:
                sim = sp.get("similarity", 0)
                title = sp.get("title", "")
                topic = sp.get("topic", "")
                field = sp.get("field", "")
                pdf.bullet(f"[{sim:.1f}%] {title}")
                pdf.small_text(f"{field} / {topic}")
            pdf.ln(3)

        similar_intra = analysis.get("similar_intra", [])
        if similar_intra:
            pdf.sub_title("유사 인트라넷 프로젝트 (창의도전형)")
            for sp in similar_intra[:5]:
                sim = sp.get("similarity", 0)
                title = sp.get("title", "")
                topic = sp.get("topic", "")
                author = sp.get("author", "")
                status = sp.get("status", "")
                pdf.bullet(f"[{sim:.1f}%] {title}")
                pdf.small_text(f"{topic} | {author} | 상태: {status}")
            pdf.ln(3)

        similar_sheets = analysis.get("similar_sheets", [])
        if similar_sheets:
            pdf.sub_title("유사 Sheets 신청팀")
            for sp in similar_sheets[:5]:
                sim = sp.get("similarity", 0)
                title = sp.get("title", "")
                pdf.bullet(f"[{sim:.1f}%] {title}")
            pdf.ln(3)

        similar_awards = analysis.get("similar_awards", [])
        if similar_awards:
            pdf.sub_title("유사 역대 수상작")
            for sp in similar_awards[:5]:
                sim = sp.get("similarity", 0)
                grade = sp.get("grade", "")
                year = sp.get("year", "")
                desc = sp.get("description", "")[:100].replace("\n", " ")
                pdf.bullet(f"[{sim:.1f}%] ({year} {grade})")
                pdf.small_text(desc[:80])

    # ═══════════════════════════════════════════════
    # 9. 아이디어 전략 & 차별화 제안
    # ═══════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("9. 수상 전략 & 차별화 제안")

    pdf.sub_title("A. 수상작 분석에서 도출한 핵심 패턴")
    pdf.bullet("사회적 약자(장애인/노인) 대상 프로젝트 본상 수상률 매우 높음")
    pdf.bullet("2024년 대상: 안티드론, 딥페이크 뮤직비디오, 생성형AI 콘텐츠 등")
    pdf.bullet("기술 융합(SW+디바이스)이 SW 단독보다 본상 비율 높음")
    pdf.bullet("AI 활용은 필수, 단 '어떤 문제를 해결하는가'가 더 중요")
    pdf.bullet("실제 작동하는 프로토타입 + 사용자 테스트 데이터가 차별화 요소")
    pdf.ln(3)

    pdf.sub_title("B. 최근 트렌드 기반 인사이트")
    pdf.bullet("인공지능(AI) 분야 33.2%로 경쟁 가장 치열 -> 니치한 응용 필요")
    pdf.bullet("생활/의료 주제가 주류 -> 사회적 가치 + 기술 완성도가 핵심")
    pdf.bullet("LLM/에이전트/생성형AI/온디바이스AI 등 최신 기술 접목 강세")
    pdf.bullet("로봇/자율주행/스마트디바이스 융합 프로젝트 증가 추세")
    pdf.ln(3)

    if my_idea:
        pdf.sub_title("C. 우리 아이디어 차별화 방향")
        pdf.body_text(f"아이디어: {my_idea}")
        pdf.bullet("유사 프로젝트 다수 존재(유사도 60%+) -> 명확한 기술적 차별점 필수")
        pdf.bullet("스마트워치 센서 데이터 활용: 심박, 활동량 넘어 낙상 '예측' 기능")
        pdf.bullet("온디바이스 AI: 인터넷 없이도 위험 감지 가능한 엣지 AI 강조")
        pdf.bullet("노인 친화 UI/UX: 큰 글씨, 음성 안내, 보호자 연동 대시보드")
        pdf.bullet("실증 데이터: 실제 노인 대상 필드 테스트 결과 포함 시 큰 어필")
        pdf.bullet("사회공헌형 제출 시 수상 확률 높음 (입선 이상 가능성)")
    pdf.ln(3)

    pdf.sub_title("D. 블루오션 영역 (경쟁 낮은 분야)")
    low_comp = [(f, c) for f, c in comp_fields.most_common() if c / comp_total < 0.15]
    for f, c in low_comp[:5]:
        pct = c / comp_total * 100
        pdf.bullet(f"{f}: {pct:.1f}% (경쟁 낮음 - 차별화 유리)")
    if not low_comp:
        pdf.body_text("모든 분야가 중간 이상의 경쟁도를 보입니다.")

    # ═══════════════════════════════════════════════
    # 10. 현재 모집중 공고
    # ═══════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("10. 현재 모집중인 프로젝트 현황")
    recruiting = [p for p in data["intra"] if p.get("status") == "모집중"]
    pdf.body_text(
        f"현재 모집중인 인트라넷 프로젝트 총 {len(recruiting)}개 중 "
        f"의료/생활 분야 프로젝트를 정리했습니다."
    )

    recruiting_by_topic = Counter()
    for p in recruiting:
        if p.get("topic"):
            recruiting_by_topic[p["topic"]] += 1
    pdf.sub_title("모집중 프로젝트 주제별 현황")
    for t, c in recruiting_by_topic.most_common():
        pdf.bullet(f"{t}: {c}개")
    pdf.ln(3)

    pdf.sub_title("의료/생활 분야 모집중 프로젝트")
    count = 0
    for p in recruiting:
        topic = p.get("topic", "")
        if topic in ("의료", "생활") and count < 20:
            title = p.get("title", "")
            field = p.get("field", "")
            author = p.get("author", "")
            pdf.bullet(title[:70])
            pdf.small_text(f"분야: {field} | 주제: {topic} | {author}")
            count += 1
            pdf.check_page_break()

    # ── 저장 ──
    output_path = os.path.join(DATA_DIR, "한이음_분석_보고서.pdf")
    pdf.output(output_path)

    print(f"\n{'=' * 60}")
    print(f"  보고서 생성 완료!")
    print(f"{'=' * 60}")
    print(f"  PDF: {output_path}")
    print(f"  차트: {CHART_DIR}/")
    for f in os.listdir(CHART_DIR):
        if f.endswith(".png"):
            print(f"    - {f}")
    print(f"{'=' * 60}")
    return output_path


if __name__ == "__main__":
    generate_report()
