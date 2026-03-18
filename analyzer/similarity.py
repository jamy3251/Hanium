"""로컬 LLM을 이용한 유사도 분석"""
import json
import os
from sentence_transformers import SentenceTransformer, util
from rich.console import Console
from rich.table import Table
from config import DATA_DIR

console = Console()

# 한국어 지원 임베딩 모델 (최초 실행 시 자동 다운로드)
MODEL_NAME = "jhgan/ko-sroberta-multitask"


class SimilarityAnalyzer:
    def __init__(self):
        console.print(f"[cyan]임베딩 모델 로딩 중: {MODEL_NAME}[/]")
        self.model = SentenceTransformer(MODEL_NAME)
        console.print("[green]모델 로딩 완료[/]")

    def compute_similarity(self, text_a, text_b):
        """두 텍스트 간 코사인 유사도를 계산한다."""
        emb_a = self.model.encode(text_a, convert_to_tensor=True)
        emb_b = self.model.encode(text_b, convert_to_tensor=True)
        score = util.cos_sim(emb_a, emb_b).item()
        return score

    def find_similar_projects(self, my_idea, projects, top_k=10):
        """내 아이디어와 가장 유사한 프로젝트 top_k개를 찾는다."""
        console.print(f"[cyan]{len(projects)}개 프로젝트와 유사도 비교 중...[/]")

        my_emb = self.model.encode(my_idea, convert_to_tensor=True)

        project_texts = []
        for p in projects:
            text = p.get("title", "") + " " + p.get("description", "") + " " + p.get("raw_text", "")
            project_texts.append(text.strip())

        proj_embs = self.model.encode(project_texts, convert_to_tensor=True, show_progress_bar=True)
        scores = util.cos_sim(my_emb, proj_embs)[0]

        # 점수와 프로젝트를 매칭하여 정렬
        scored = []
        for i, score in enumerate(scores):
            scored.append({
                **projects[i],
                "similarity": round(score.item() * 100, 1),
            })
        scored.sort(key=lambda x: x["similarity"], reverse=True)

        return scored[:top_k]

    def find_similar_awards(self, my_idea, awards, top_k=10):
        """내 아이디어와 가장 유사한 수상작 top_k개를 찾는다."""
        console.print(f"[cyan]{len(awards)}개 수상작과 유사도 비교 중...[/]")

        my_emb = self.model.encode(my_idea, convert_to_tensor=True)

        award_texts = []
        for a in awards:
            text = a.get("title_line", "") + " " + a.get("description", "")
            award_texts.append(text.strip())

        award_embs = self.model.encode(award_texts, convert_to_tensor=True, show_progress_bar=True)
        scores = util.cos_sim(my_emb, award_embs)[0]

        scored = []
        for i, score in enumerate(scores):
            scored.append({
                **awards[i],
                "similarity": round(score.item() * 100, 1),
            })
        scored.sort(key=lambda x: x["similarity"], reverse=True)

        return scored[:top_k]

    def analyze(self, my_idea):
        """전체 분석을 수행한다."""
        results = {"my_idea": my_idea}

        # 1. 공개 프로젝트와 비교
        pub_path = os.path.join(DATA_DIR, "public_projects.json")
        if os.path.exists(pub_path):
            with open(pub_path, "r", encoding="utf-8") as f:
                projects = json.load(f)
            similar_projects = self.find_similar_projects(my_idea, projects)
            results["similar_projects"] = similar_projects
            self._print_table("현재 진행 프로젝트 유사도 TOP 10", similar_projects,
                              key_col="title", extra_cols=["field", "status"])
        else:
            console.print("[yellow]공개 프로젝트 데이터 없음. 먼저 크롤링을 실행하세요.[/]")

        # 2. 인트라넷 프로젝트와 비교
        intra_path = os.path.join(DATA_DIR, "intra_projects.json")
        if os.path.exists(intra_path):
            with open(intra_path, "r", encoding="utf-8") as f:
                intra = json.load(f)
            similar_intra = self.find_similar_projects(my_idea, intra)
            results["similar_intra"] = similar_intra
            self._print_table("인트라넷 프로젝트 유사도 TOP 10", similar_intra,
                              key_col="title")
        else:
            console.print("[yellow]인트라넷 프로젝트 데이터 없음.[/]")

        # 3. Sheets 실시간 신청팀과 비교
        sheets_path = os.path.join(DATA_DIR, "sheets_teams.json")
        if os.path.exists(sheets_path):
            with open(sheets_path, "r", encoding="utf-8") as f:
                sheets = json.load(f)
            # Sheets 데이터를 프로젝트 형식으로 변환
            sheets_projects = []
            for s in sheets:
                sheets_projects.append({
                    "title": s.get("프로젝트명", ""),
                    "field": s.get("기술분야", ""),
                    "topic": s.get("주제영역", ""),
                    "raw_text": " ".join(str(v) for v in s.values()),
                })
            similar_sheets = self.find_similar_projects(my_idea, sheets_projects)
            results["similar_sheets"] = similar_sheets
            self._print_table("실시간 신청팀 유사도 TOP 10 (Sheets)", similar_sheets,
                              key_col="title", extra_cols=["field", "topic"])
        else:
            console.print("[yellow]Sheets 데이터 없음. Sheets 크롤링을 실행하세요.[/]")

        # 4. 수상작과 비교
        award_path = os.path.join(DATA_DIR, "award_projects.json")
        if os.path.exists(award_path):
            with open(award_path, "r", encoding="utf-8") as f:
                awards = json.load(f)
            similar_awards = self.find_similar_awards(my_idea, awards)
            results["similar_awards"] = similar_awards
            self._print_table("역대 수상작 유사도 TOP 10", similar_awards,
                              key_col="title_line", extra_cols=["year", "grade"])

            # 수상 확률 추정
            self._estimate_winning_chance(my_idea, awards, similar_awards)
        else:
            console.print("[yellow]수상작 데이터 없음. PDF를 먼저 처리하세요.[/]")

        # 결과 저장
        out_path = os.path.join(DATA_DIR, "analysis_result.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        console.print(f"\n[bold green]분석 결과 저장: {out_path}[/]")

        return results

    def _estimate_winning_chance(self, my_idea, all_awards, similar_awards):
        """수상 확률을 추정한다."""
        console.print("\n[bold cyan]--- 수상 확률 추정 ---[/]")

        if not similar_awards:
            console.print("[yellow]비교할 수상작이 없습니다.[/]")
            return

        top1_sim = similar_awards[0]["similarity"]
        top5_avg = sum(a["similarity"] for a in similar_awards[:5]) / min(5, len(similar_awards))

        # 유사도 기반 판단
        console.print(f"\n  가장 유사한 수상작과의 유사도: [bold]{top1_sim}%[/]")
        console.print(f"  상위 5개 수상작 평균 유사도:   [bold]{top5_avg:.1f}%[/]")

        if top1_sim > 80:
            console.print("\n  [bold red]주의: 기존 수상작과 매우 유사합니다![/]")
            console.print("  -> 차별화 포인트를 더 강화하거나 방향을 수정하는 것을 추천합니다.")
            console.print("  -> 중복 리스크: 높음 | 수상 가능성: 차별화 없으면 낮음")
        elif top1_sim > 60:
            console.print("\n  [bold yellow]참고: 유사한 주제의 수상작이 존재합니다.[/]")
            console.print("  -> 접근 방식이나 기술 스택에서 차별점을 두면 좋습니다.")
            console.print("  -> 중복 리스크: 중간 | 수상 가능성: 차별화 시 보통~높음")
        elif top1_sim > 40:
            console.print("\n  [bold green]양호: 관련 분야는 있지만 직접적 중복은 낮습니다.[/]")
            console.print("  -> 기존 수상작의 강점을 참고하면 좋습니다.")
            console.print("  -> 중복 리스크: 낮음 | 수상 가능성: 보통~높음")
        else:
            console.print("\n  [bold green]좋음: 새로운 영역의 아이디어입니다![/]")
            console.print("  -> 심사위원에게 신선하게 다가갈 수 있습니다.")
            console.print("  -> 중복 리스크: 매우 낮음 | 수상 가능성: 완성도에 따라 높음")

    def _print_table(self, title, items, key_col="title", extra_cols=None):
        """결과를 테이블로 출력한다."""
        table = Table(title=f"\n{title}", show_lines=True)
        table.add_column("순위", style="bold", width=4)
        table.add_column("유사도", style="cyan", width=7)
        table.add_column("프로젝트", style="white", max_width=60)
        if extra_cols:
            for col in extra_cols:
                table.add_column(col, style="dim", max_width=15)

        for i, item in enumerate(items, 1):
            row = [
                str(i),
                f"{item['similarity']}%",
                str(item.get(key_col, "N/A"))[:60],
            ]
            if extra_cols:
                for col in extra_cols:
                    row.append(str(item.get(col, "-"))[:15])
            table.add_row(*row)

        console.print(table)
