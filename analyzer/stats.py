"""분야/주제별 통계 및 동향 분석"""
import json
import os
from collections import Counter
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from config import DATA_DIR

console = Console()


def load_data():
    """모든 수집 데이터를 로드한다."""
    data = {}
    files = {
        "public": "public_projects.json",
        "intra": "intra_projects.json",
        "awards": "award_projects.json",
        "sheets": "sheets_teams.json",
    }
    for key, fname in files.items():
        path = os.path.join(DATA_DIR, fname)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data[key] = json.load(f)
        else:
            data[key] = []
    return data


def show_field_stats(data):
    """분야별 통계를 보여준다."""
    table = Table(title="분야별 프로젝트 수", show_lines=True)
    table.add_column("분야", style="cyan")
    table.add_column("공개", justify="right")
    table.add_column("인트라넷", justify="right")
    table.add_column("Sheets", justify="right")
    table.add_column("합계", justify="right", style="bold")

    pub_fields = Counter(p.get("field", "기타") for p in data["public"])
    intra_fields = Counter(p.get("field", "기타") for p in data["intra"])
    sheets_fields = Counter(p.get("기술분야", "기타") for p in data["sheets"])

    all_fields = sorted(set(pub_fields) | set(intra_fields) | set(sheets_fields))
    for field in all_fields:
        if not field:
            continue
        p = pub_fields.get(field, 0)
        i = intra_fields.get(field, 0)
        s = sheets_fields.get(field, 0)
        table.add_row(field, str(p), str(i), str(s), str(p + i + s))

    console.print(table)


def show_topic_stats(data):
    """주제별 통계를 보여준다."""
    table = Table(title="주제별 프로젝트 수", show_lines=True)
    table.add_column("주제", style="cyan")
    table.add_column("공개", justify="right")
    table.add_column("인트라넷", justify="right")
    table.add_column("Sheets", justify="right")
    table.add_column("합계", justify="right", style="bold")

    pub_topics = Counter(p.get("topic", "기타") for p in data["public"])
    intra_topics = Counter(p.get("topic", "기타") for p in data["intra"])
    sheets_topics = Counter(p.get("주제영역", "기타") for p in data["sheets"])

    all_topics = sorted(set(pub_topics) | set(intra_topics) | set(sheets_topics))
    for topic in all_topics:
        if not topic:
            continue
        p = pub_topics.get(topic, 0)
        i = intra_topics.get(topic, 0)
        s = sheets_topics.get(topic, 0)
        table.add_row(topic, str(p), str(i), str(s), str(p + i + s))

    console.print(table)


def show_type_stats(data):
    """유형별 통계를 보여준다."""
    table = Table(title="유형별 프로젝트 수", show_lines=True)
    table.add_column("유형", style="cyan")
    table.add_column("공개", justify="right")
    table.add_column("인트라넷", justify="right")

    pub_types = Counter(p.get("type", "기타") for p in data["public"])
    intra_types = Counter(p.get("type", "기타") for p in data["intra"])

    all_types = sorted(set(pub_types) | set(intra_types))
    for t in all_types:
        if not t:
            continue
        table.add_row(t, str(pub_types.get(t, 0)), str(intra_types.get(t, 0)))

    console.print(table)


def show_trend_analysis(data):
    """전체 동향 분석을 보여준다."""
    console.print(Panel.fit("[bold cyan]전체 동향 분석[/]", style="cyan"))

    # 데이터 현황
    console.print(f"\n  [bold]데이터 현황[/]")
    console.print(f"    공개 프로젝트:     {len(data['public']):,}개")
    console.print(f"    인트라넷 공고:     {len(data['intra']):,}개")
    console.print(f"    Sheets 신청팀:     {len(data['sheets']):,}개")
    console.print(f"    역대 수상작:       {len(data['awards']):,}개")

    # 인기 분야 TOP 5
    all_fields = []
    for p in data["public"]:
        if p.get("field"):
            all_fields.append(p["field"])
    for p in data["intra"]:
        if p.get("field"):
            for f in p["field"].split(","):
                all_fields.append(f.strip())
    for p in data["sheets"]:
        if p.get("기술분야"):
            all_fields.append(p["기술분야"])

    field_counter = Counter(all_fields)
    console.print(f"\n  [bold]인기 분야 TOP 5[/]")
    for field, count in field_counter.most_common(5):
        bar = "#" * min(count // 10, 40)
        console.print(f"    {field:20s} {count:4d}개 [dim]{bar}[/]")

    # 인기 주제 TOP 5
    all_topics = []
    for p in data["public"]:
        if p.get("topic"):
            all_topics.append(p["topic"])
    for p in data["intra"]:
        if p.get("topic"):
            all_topics.append(p["topic"])
    for p in data["sheets"]:
        if p.get("주제영역"):
            all_topics.append(p["주제영역"])

    topic_counter = Counter(all_topics)
    console.print(f"\n  [bold]인기 주제 TOP 5[/]")
    for topic, count in topic_counter.most_common(5):
        bar = "#" * min(count // 10, 40)
        console.print(f"    {topic:20s} {count:4d}개 [dim]{bar}[/]")

    # 올해 트렌드 (인트라넷 + Sheets)
    console.print(f"\n  [bold]2026 올해 트렌드 (인트라넷 + Sheets 기준)[/]")
    current_fields = Counter()
    current_topics = Counter()
    for p in data["intra"]:
        if p.get("field"):
            for f in p["field"].split(","):
                current_fields[f.strip()] += 1
        if p.get("topic"):
            current_topics[p["topic"]] += 1
    for p in data["sheets"]:
        if p.get("기술분야"):
            current_fields[p["기술분야"]] += 1
        if p.get("주제영역"):
            current_topics[p["주제영역"]] += 1

    console.print(f"    [cyan]분야:[/] ", end="")
    for f, c in current_fields.most_common(5):
        console.print(f"{f}({c}) ", end="")
    console.print()

    console.print(f"    [cyan]주제:[/] ", end="")
    for t, c in current_topics.most_common(5):
        console.print(f"{t}({c}) ", end="")
    console.print()

    # 키워드 빈도 (제목 기반)
    console.print(f"\n  [bold]프로젝트 제목 키워드 빈도 TOP 15[/]")
    all_titles = []
    for p in data["public"]:
        all_titles.append(p.get("title", ""))
    for p in data["intra"]:
        all_titles.append(p.get("title", ""))
    for p in data["sheets"]:
        all_titles.append(p.get("프로젝트명", ""))

    keywords = Counter()
    stop_words = {"기반", "위한", "활용한", "시스템", "플랫폼", "개발", "및", "의", "를", "을",
                  "서비스", "앱", "App", "어플", "프로젝트", "통한", "이용한", "대한"}
    for title in all_titles:
        words = title.replace("(", " ").replace(")", " ").replace(",", " ").split()
        for w in words:
            w = w.strip()
            if len(w) >= 2 and w not in stop_words:
                keywords[w] += 1

    for kw, count in keywords.most_common(15):
        bar = "#" * min(count // 5, 40)
        console.print(f"    {kw:20s} {count:4d}회 [dim]{bar}[/]")

    # 경쟁 분석
    console.print(f"\n  [bold]경쟁 강도 (분야별 프로젝트 밀집도)[/]")
    total = sum(current_fields.values()) or 1
    for f, c in current_fields.most_common():
        pct = c / total * 100
        level = "높음" if pct > 25 else "중간" if pct > 15 else "낮음"
        color = "red" if level == "높음" else "yellow" if level == "중간" else "green"
        console.print(f"    {f:25s} {pct:5.1f}% [{color}]{level}[/]")


def show_all_stats():
    """모든 통계를 표시한다."""
    data = load_data()
    show_trend_analysis(data)
    console.print()
    show_field_stats(data)
    console.print()
    show_topic_stats(data)
    console.print()
    show_type_stats(data)
