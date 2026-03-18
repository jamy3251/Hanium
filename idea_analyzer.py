"""
아이디어 유사도 분석기 (Idea Similarity Analyzer)
─────────────────────────────────────────────────
모든 크롤링 데이터를 통합하여 내 아이디어와 유사한 프로젝트 TOP 10을 보여줍니다.

사용법:
  python idea_analyzer.py
  python idea_analyzer.py "AI 기반 자율주행 드론 배송 시스템"
"""

import json
import os
import sys
import time

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.prompt import Prompt
from rich.text import Text
from rich import box

from config import DATA_DIR

console = Console()

MODEL_NAME = "jhgan/ko-sroberta-multitask"

# ── 데이터 소스 정의 ──────────────────────────────────────────────

SOURCES = [
    {
        "key": "public",
        "label": "공개 프로젝트",
        "file": "public_projects.json",
        "title_field": "title",
        "text_fields": ["title", "description", "raw_text"],
        "desc_fields": ["raw_text"],
        "extra_fields": {"분야": "field", "상태": "status", "유형": "type"},
    },
    {
        "key": "intra",
        "label": "인트라넷 프로젝트",
        "file": "intra_projects.json",
        "title_field": "title",
        "text_fields": ["title", "description", "raw_text"],
        "desc_fields": ["raw_text"],
        "extra_fields": {"분야": "field", "유형": "type", "작성자": "author"},
    },
    {
        "key": "sheets",
        "label": "실시간 신청팀",
        "file": "sheets_teams.json",
        "title_field": "프로젝트명",
        "text_fields": ["프로젝트명", "기술분야", "주제영역"],
        "desc_fields": ["기술분야", "주제영역"],
        "extra_fields": {"분야": "기술분야", "주제": "주제영역"},
    },
    {
        "key": "awards",
        "label": "역대 수상작",
        "file": "award_projects.json",
        "title_field": "title_line",
        "text_fields": ["title_line", "description"],
        "desc_fields": ["description"],
        "extra_fields": {"연도": "year", "등급": "grade"},
    },
]


def load_all_projects():
    """모든 데이터 소스에서 프로젝트를 로드하고 통합한다."""
    all_projects = []
    source_counts = {}

    for src in SOURCES:
        path = os.path.join(DATA_DIR, src["file"])
        if not os.path.exists(path):
            source_counts[src["label"]] = 0
            continue

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        count = 0
        for item in data:
            title = item.get(src["title_field"], "").strip()
            if not title:
                continue

            # 비교용 텍스트 생성
            text_parts = []
            for field in src["text_fields"]:
                val = item.get(field, "")
                if val:
                    text_parts.append(str(val))
            compare_text = " ".join(text_parts).strip()
            if not compare_text:
                continue

            # 부가 정보 추출
            extras = {}
            for display_name, data_key in src["extra_fields"].items():
                extras[display_name] = str(item.get(data_key, "-"))[:20]

            # 설명 텍스트 추출
            desc_parts = []
            for field in src.get("desc_fields", []):
                val = item.get(field, "")
                if val:
                    desc_parts.append(str(val).strip())
            raw_desc = " ".join(desc_parts).strip()
            desc = raw_desc.replace(title, "").strip()
            for remove_key in ["field", "status", "type", "topic", "members"]:
                remove_val = item.get(remove_key, "")
                if remove_val:
                    desc = desc.replace(str(remove_val), "").strip()
            desc = " ".join(desc.split())
            if len(desc) < 5:
                desc = " | ".join(
                    f"{k}: {v}" for k, v in extras.items() if v and v != "-"
                )

            all_projects.append({
                "title": title,
                "description": desc[:120] if desc else "",
                "compare_text": compare_text,
                "source": src["label"],
                "source_key": src["key"],
                "extras": extras,
                "raw": item,
            })
            count += 1

        source_counts[src["label"]] = count

    return all_projects, source_counts


def analyze_idea(my_idea, top_k=10):
    """내 아이디어와 전체 프로젝트의 유사도를 분석한다."""

    # 1) 데이터 로드
    console.print()
    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]{task.description}"),
        transient=True,
    ) as progress:
        progress.add_task("데이터 로드 중...", total=None)
        all_projects, source_counts = load_all_projects()

    if not all_projects:
        console.print("[bold red]분석할 데이터가 없습니다. 먼저 크롤링을 실행하세요.[/]")
        return None

    # 데이터 현황 출력
    total = len(all_projects)
    status_parts = []
    for label, count in source_counts.items():
        if count > 0:
            status_parts.append(f"{label} {count}개")
    console.print(
        f"  [dim]총 {total}개 프로젝트 로드 완료 ({', '.join(status_parts)})[/]"
    )

    # 2) 모델 로드 & 임베딩
    console.print()
    from sentence_transformers import SentenceTransformer, util

    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]{task.description}"),
        transient=True,
    ) as progress:
        progress.add_task(f"임베딩 모델 로딩 중 ({MODEL_NAME})...", total=None)
        model = SentenceTransformer(MODEL_NAME)

    console.print(f"  [dim]모델 로딩 완료[/]")

    # 3) 유사도 계산
    console.print()
    my_emb = model.encode(my_idea, convert_to_tensor=True)
    compare_texts = [p["compare_text"] for p in all_projects]

    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]{task.description}"),
        BarColumn(),
        TextColumn("{task.percentage:>3.0f}%"),
    ) as progress:
        task = progress.add_task(
            f"{total}개 프로젝트 유사도 계산 중...", total=total
        )
        # 배치 인코딩
        proj_embs = model.encode(
            compare_texts,
            convert_to_tensor=True,
            show_progress_bar=False,
            batch_size=64,
        )
        progress.update(task, completed=total)

    scores = util.cos_sim(my_emb, proj_embs)[0]

    # 4) 점수 매기기 & 정렬
    scored = []
    for i, score in enumerate(scores):
        sim = round(score.item() * 100, 1)
        scored.append({
            **all_projects[i],
            "similarity": sim,
        })
    scored.sort(key=lambda x: x["similarity"], reverse=True)

    top_results = scored[:top_k]

    # 5) 결과 출력
    print_results(my_idea, top_results, scored, source_counts)

    # 6) 결과 저장
    save_results(my_idea, top_results, scored)

    return top_results


def similarity_bar(score):
    """유사도 점수를 시각적 바로 표현한다."""
    filled = int(score / 5)  # 0~20 블록
    bar = "#" * filled + "-" * (20 - filled)

    if score >= 80:
        color = "bold red"
    elif score >= 60:
        color = "bold yellow"
    elif score >= 40:
        color = "bold green"
    else:
        color = "dim"

    return f"[{color}]{bar} {score:5.1f}%[/]"


def print_results(my_idea, top_results, all_scored, source_counts):
    """분석 결과를 보기 좋게 출력한다."""

    console.print()
    console.print(
        Panel.fit(
            f"[bold white]{my_idea}[/]",
            title="[bold cyan]내 아이디어[/]",
            border_style="cyan",
        )
    )

    # ── TOP 10 통합 결과 테이블 ──
    console.print()
    table = Table(
        title="[bold]유사 프로젝트 TOP 10[/]",
        box=box.ROUNDED,
        show_lines=True,
        title_style="bold cyan",
        padding=(0, 1),
    )
    table.add_column("순위", style="bold cyan", justify="center", width=4)
    table.add_column("유사도", width=30, no_wrap=True)
    table.add_column("프로젝트명", style="white", max_width=40)
    table.add_column("설명", style="dim", max_width=35)
    table.add_column("출처", style="magenta", width=14)

    for i, item in enumerate(top_results, 1):
        desc = item.get("description", "")

        # 순위 강조
        if i == 1:
            rank = f"[bold red]1[/]"
        elif i <= 3:
            rank = f"[bold yellow]{i}[/]"
        else:
            rank = str(i)

        table.add_row(
            rank,
            similarity_bar(item["similarity"]),
            item["title"][:40],
            desc[:35] if desc else "-",
            item["source"],
        )

    console.print(table)

    # ── 소스별 최고 유사도 ──
    console.print()
    source_table = Table(
        title="[bold]데이터 소스별 최고 유사도[/]",
        box=box.SIMPLE_HEAVY,
        title_style="bold cyan",
    )
    source_table.add_column("소스", style="magenta", width=18)
    source_table.add_column("최고 유사도", width=30)
    source_table.add_column("해당 프로젝트", max_width=50)

    source_bests = {}
    for item in all_scored:
        key = item["source"]
        if key not in source_bests or item["similarity"] > source_bests[key]["similarity"]:
            source_bests[key] = item

    for label in ["공개 프로젝트", "인트라넷 프로젝트", "실시간 신청팀", "역대 수상작"]:
        if label in source_bests:
            best = source_bests[label]
            source_table.add_row(
                label,
                similarity_bar(best["similarity"]),
                best["title"][:50],
            )

    console.print(source_table)

    # ── 유사도 분포 ──
    console.print()
    ranges = {
        "80% 이상 (매우 유사)": 0,
        "60~80% (유사)": 0,
        "40~60% (관련)": 0,
        "40% 미만 (다름)": 0,
    }
    for item in all_scored:
        s = item["similarity"]
        if s >= 80:
            ranges["80% 이상 (매우 유사)"] += 1
        elif s >= 60:
            ranges["60~80% (유사)"] += 1
        elif s >= 40:
            ranges["40~60% (관련)"] += 1
        else:
            ranges["40% 미만 (다름)"] += 1

    dist_table = Table(
        title="[bold]전체 프로젝트 유사도 분포[/]",
        box=box.SIMPLE_HEAVY,
        title_style="bold cyan",
    )
    dist_table.add_column("유사도 범위", width=22)
    dist_table.add_column("프로젝트 수", justify="right", width=10)
    dist_table.add_column("비율", width=30)

    total = len(all_scored)
    colors = ["bold red", "bold yellow", "bold green", "dim"]
    for (label, count), color in zip(ranges.items(), colors):
        pct = count / total * 100 if total else 0
        bar_len = int(pct / 2)
        bar = "#" * bar_len + "-" * (50 - bar_len)
        dist_table.add_row(
            f"[{color}]{label}[/]",
            str(count),
            f"[{color}]{bar} {pct:.1f}%[/]",
        )

    console.print(dist_table)

    # ── 종합 평가 ──
    print_evaluation(top_results, all_scored)


def print_evaluation(top_results, all_scored):
    """종합 평가를 출력한다."""
    if not top_results:
        return

    top1_sim = top_results[0]["similarity"]
    top5_avg = sum(r["similarity"] for r in top_results[:5]) / min(5, len(top_results))

    # 수상작 중 최고 유사도 찾기
    award_best = None
    for item in all_scored:
        if item["source_key"] == "awards":
            if award_best is None or item["similarity"] > award_best["similarity"]:
                award_best = item

    console.print()

    # 판정
    if top1_sim >= 80:
        verdict_color = "red"
        verdict_icon = "!!"
        verdict_title = "높은 중복 위험"
        verdict_msg = (
            "기존 프로젝트와 매우 유사합니다.\n"
            "핵심 차별화 포인트를 반드시 확보하거나 방향을 수정하세요.\n"
            "동일한 문제를 다루더라도 접근 방식·기술 스택·타겟 사용자를 바꿔보세요."
        )
    elif top1_sim >= 60:
        verdict_color = "yellow"
        verdict_icon = "!"
        verdict_title = "유사 프로젝트 존재"
        verdict_msg = (
            "비슷한 주제의 프로젝트가 있습니다.\n"
            "차별화된 기술적 접근이나 새로운 관점을 추가하면 충분히 경쟁력 있습니다.\n"
            "유사 프로젝트의 한계점을 분석하고 이를 개선하는 방향을 제시하세요."
        )
    elif top1_sim >= 40:
        verdict_color = "green"
        verdict_icon = "OK"
        verdict_title = "양호 - 관련 분야 존재"
        verdict_msg = (
            "관련 분야의 프로젝트는 있지만 직접적 중복은 낮습니다.\n"
            "기존 수상작의 강점을 참고하되, 독자적 방향으로 발전시키세요.\n"
            "중복 리스크가 낮아 안전한 아이디어입니다."
        )
    else:
        verdict_color = "bright_green"
        verdict_icon = "★"
        verdict_title = "신선한 아이디어!"
        verdict_msg = (
            "기존에 없는 새로운 영역의 아이디어입니다.\n"
            "심사위원에게 신선하게 다가갈 수 있습니다.\n"
            "완성도 높은 구현이 수상의 핵심 포인트가 됩니다."
        )

    eval_text = (
        f"[bold {verdict_color}][{verdict_icon}] {verdict_title}[/]\n\n"
        f"  최고 유사도:          [bold]{top1_sim}%[/]\n"
        f"  상위 5개 평균 유사도: [bold]{top5_avg:.1f}%[/]\n"
    )
    if award_best:
        eval_text += f"  수상작 최고 유사도:   [bold]{award_best['similarity']}%[/] ({award_best['title'][:30]})\n"

    eval_text += f"\n{verdict_msg}"

    console.print(
        Panel(
            eval_text,
            title=f"[bold {verdict_color}]종합 평가[/]",
            border_style=verdict_color,
            padding=(1, 2),
        )
    )


def save_results(my_idea, top_results, all_scored):
    """분석 결과를 JSON으로 저장한다."""
    out = {
        "my_idea": my_idea,
        "analyzed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_compared": len(all_scored),
        "top_10": [
            {
                "rank": i + 1,
                "title": r["title"],
                "description": r.get("description", ""),
                "similarity": r["similarity"],
                "source": r["source"],
                "extras": r["extras"],
            }
            for i, r in enumerate(top_results)
        ],
        "distribution": {
            "very_similar_80+": sum(1 for s in all_scored if s["similarity"] >= 80),
            "similar_60_80": sum(1 for s in all_scored if 60 <= s["similarity"] < 80),
            "related_40_60": sum(1 for s in all_scored if 40 <= s["similarity"] < 60),
            "different_below_40": sum(1 for s in all_scored if s["similarity"] < 40),
        },
    }

    out_path = os.path.join(DATA_DIR, "idea_analysis.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    console.print(f"\n[dim]결과 저장: {out_path}[/]")


def interactive_mode():
    """대화형 모드로 여러 아이디어를 연속 분석한다."""
    console.print(
        Panel.fit(
            "[bold]아이디어 유사도 분석기[/]\n"
            "크롤링된 전체 프로젝트 데이터와 내 아이디어의 유사도를 분석합니다.\n\n"
            "[dim]• 공개 프로젝트 + 인트라넷 + 실시간 신청팀 + 역대 수상작 통합 분석\n"
            "• 코사인 유사도 기반 TOP 10 유사 프로젝트 추출\n"
            "• 중복 위험도 및 수상 가능성 평가[/]",
            title="[bold cyan]HanCrawler Idea Analyzer[/]",
            border_style="cyan",
        )
    )

    while True:
        console.print()
        try:
            my_idea = Prompt.ask(
                "[bold cyan]분석할 아이디어를 입력하세요[/] [dim](종료: q)[/]"
            )
        except (KeyboardInterrupt, EOFError):
            break

        if not my_idea.strip() or my_idea.strip().lower() == "q":
            break

        start = time.time()
        analyze_idea(my_idea.strip())
        elapsed = time.time() - start
        console.print(f"\n[dim]분석 소요 시간: {elapsed:.1f}초[/]")

    console.print("\n[dim]종료합니다.[/]")


def main():
    if len(sys.argv) > 1:
        # CLI 인자로 아이디어 전달
        my_idea = " ".join(sys.argv[1:])
        console.print(
            Panel.fit(
                "[bold]아이디어 유사도 분석기[/]",
                title="[bold cyan]HanCrawler Idea Analyzer[/]",
                border_style="cyan",
            )
        )
        start = time.time()
        analyze_idea(my_idea)
        elapsed = time.time() - start
        console.print(f"\n[dim]분석 소요 시간: {elapsed:.1f}초[/]")
    else:
        interactive_mode()


if __name__ == "__main__":
    main()
