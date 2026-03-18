"""한이음 프로젝트 아이디어 탐색 크롤러 - 메인 실행"""
import sys
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, IntPrompt

console = Console()

MENU_TEXT = (
    "[bold cyan]한이음 프로젝트 아이디어 탐색기[/]\n\n"
    "[bold]-- 데이터 수집 --[/]\n"
    "1. 공개 프로젝트 목록 크롤링\n"
    "2. 인트라넷 프로젝트 크롤링 (로그인)\n"
    "3. Google Sheets 신청팀 데이터 수집\n"
    "4. 우수작품 PDF 다운로드\n"
    "5. PDF 수상작 데이터 추출\n\n"
    "[bold]-- 분석 --[/]\n"
    "6. 내 아이디어 유사도 분석\n"
    "7. 전체 동향 & 통계 보기\n"
    "8. CSV 파일 내보내기\n\n"
    "[bold]-- 일괄 --[/]\n"
    "9. 전체 실행 (수집 + 분석)\n"
    "0. 종료"
)
CHOICES = [str(i) for i in range(10)]


def show_menu():
    console.print(Panel.fit(MENU_TEXT, title="메뉴"))
    return IntPrompt.ask("선택", choices=CHOICES)


def run_public_crawl():
    from crawler.public_crawler import crawl_project_list, save_projects
    projects = crawl_project_list()
    if projects:
        save_projects(projects)
    return projects


def run_intra_crawl():
    from crawler.auth_crawler import HaniumSession, save_intra_projects
    hs = HaniumSession(headless=True)
    try:
        if hs.login():
            projects = hs.crawl_intra_projects()
            if projects:
                save_intra_projects(projects)
            return projects
    finally:
        hs.close()
    return []


def run_sheets_crawl():
    from crawler.sheets_crawler import crawl_sheets, save_sheets_data
    teams = crawl_sheets()
    if teams:
        save_sheets_data(teams)
    return teams


def run_pdf_download():
    from crawler.pdf_crawler import crawl_award_list, download_pdfs
    awards = crawl_award_list()
    if awards:
        return download_pdfs(awards)
    return []


def run_pdf_extract():
    from crawler.pdf_crawler import process_all_pdfs
    return process_all_pdfs()


def run_analysis():
    from idea_analyzer import analyze_idea
    my_idea = Prompt.ask("\n[bold cyan]분석할 프로젝트 아이디어를 입력하세요[/]")
    if not my_idea.strip():
        console.print("[red]아이디어를 입력해주세요.[/]")
        return
    analyze_idea(my_idea.strip())


def run_stats():
    from analyzer.stats import show_all_stats
    show_all_stats()


def run_export():
    from analyzer.exporter import export_all_to_csv
    export_all_to_csv()


def run_all():
    steps = [
        ("1/6 공개 프로젝트 크롤링", run_public_crawl),
        ("2/6 인트라넷 프로젝트 크롤링", run_intra_crawl),
        ("3/6 Google Sheets 신청팀 수집", run_sheets_crawl),
        ("4/6 우수작품 PDF 다운로드", run_pdf_download),
        ("5/6 PDF 수상작 데이터 추출", run_pdf_extract),
    ]
    for label, func in steps:
        console.print(f"\n[bold]== {label} ==[/]")
        func()

    console.print(f"\n[bold]== 6/6 동향 분석 & CSV 내보내기 ==[/]")
    run_stats()
    run_export()

    console.print(f"\n[bold]== 유사도 분석 ==[/]")
    run_analysis()


def main():
    console.print(Panel.fit(
        "[bold]한이음 프로젝트 아이디어 탐색 크롤러[/]\n"
        "다른 팀 프로젝트 & 역대 수상작과 유사도를 비교합니다.",
        style="cyan",
    ))

    while True:
        try:
            choice = show_menu()
        except KeyboardInterrupt:
            console.print("\n[dim]종료합니다.[/]")
            break

        actions = {
            0: None,
            1: run_public_crawl,
            2: run_intra_crawl,
            3: run_sheets_crawl,
            4: run_pdf_download,
            5: run_pdf_extract,
            6: run_analysis,
            7: run_stats,
            8: run_export,
            9: run_all,
        }

        if choice == 0:
            break

        action = actions.get(choice)
        if action:
            action()


if __name__ == "__main__":
    main()
