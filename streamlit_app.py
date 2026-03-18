"""
HanCrawler - 아이디어 유사도 분석기 (Streamlit Web App)
팀원들과 공유하여 각자 아이디어를 입력하고 유사도를 분석할 수 있습니다.

실행: streamlit run streamlit_app.py
"""

import json
import os
import time

import streamlit as st
import pandas as pd

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
MODEL_NAME = "jhgan/ko-sroberta-multitask"

# ── 페이지 설정 ──────────────────────────────────────────────────

st.set_page_config(
    page_title="아이디어 유사도 분석기",
    page_icon="🔍",
    layout="wide",
)

# ── 데이터 소스 정의 ──────────────────────────────────────────────

SOURCES = [
    {
        "key": "public",
        "label": "공개 프로젝트",
        "emoji": "📂",
        "file": "public_projects.json",
        "title_field": "title",
        "text_fields": ["title", "description", "raw_text"],
        "desc_fields": ["raw_text"],
        "extra_fields": {"분야": "field", "상태": "status", "유형": "type"},
    },
    {
        "key": "intra",
        "label": "인트라넷 프로젝트",
        "emoji": "🔒",
        "file": "intra_projects.json",
        "title_field": "title",
        "text_fields": ["title", "description", "raw_text"],
        "desc_fields": ["raw_text"],
        "extra_fields": {"분야": "field", "유형": "type", "작성자": "author"},
    },
    {
        "key": "sheets",
        "label": "실시간 신청팀",
        "emoji": "📊",
        "file": "sheets_teams.json",
        "title_field": "프로젝트명",
        "text_fields": ["프로젝트명", "기술분야", "주제영역"],
        "desc_fields": ["기술분야", "주제영역"],
        "extra_fields": {"분야": "기술분야", "주제": "주제영역"},
    },
    {
        "key": "awards",
        "label": "역대 수상작",
        "emoji": "🏆",
        "file": "award_projects.json",
        "title_field": "title_line",
        "text_fields": ["title_line", "description"],
        "desc_fields": ["description"],
        "extra_fields": {"연도": "year", "등급": "grade"},
    },
]


# ── 캐싱: 데이터 로드 ────────────────────────────────────────────

@st.cache_data
def load_all_projects():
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

            text_parts = []
            for field in src["text_fields"]:
                val = item.get(field, "")
                if val:
                    text_parts.append(str(val))
            compare_text = " ".join(text_parts).strip()
            if not compare_text:
                continue

            extras = {}
            for display_name, data_key in src["extra_fields"].items():
                extras[display_name] = str(item.get(data_key, "-"))[:20]

            # 설명 텍스트 추출 (타이틀 제거 후 정리)
            desc_parts = []
            for field in src.get("desc_fields", []):
                val = item.get(field, "")
                if val:
                    desc_parts.append(str(val).strip())
            raw_desc = " ".join(desc_parts).strip()
            # 타이틀과 겹치는 앞부분 제거 & 불필요한 메타 정보 정리
            desc = raw_desc.replace(title, "").strip()
            # 앞쪽 메타 태그 제거 (유형, 상태 등)
            for remove_key in ["field", "status", "type", "topic", "members"]:
                remove_val = item.get(remove_key, "")
                if remove_val:
                    desc = desc.replace(str(remove_val), "").strip()
            # 연속 공백·줄바꿈 정리
            desc = " ".join(desc.split())
            # 너무 짧으면 extras 정보로 대체
            if len(desc) < 5:
                desc = " · ".join(
                    f"{k} {v}" for k, v in extras.items() if v and v != "-"
                )

            all_projects.append({
                "title": title,
                "description": desc[:120] if desc else "",
                "compare_text": compare_text,
                "source": src["label"],
                "source_key": src["key"],
                "emoji": src["emoji"],
                "extras": extras,
            })
            count += 1

        source_counts[src["label"]] = count

    return all_projects, source_counts


# ── 캐싱: 모델 로드 ──────────────────────────────────────────────

@st.cache_resource
def load_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)


@st.cache_data
def encode_projects(_model, texts):
    return _model.encode(texts, convert_to_tensor=True, show_progress_bar=False, batch_size=64)


# ── 필터 프리셋 정의 ──────────────────────────────────────────────

FILTER_PRESETS = {
    "전체": None,
    "🏆 수상작만": ["awards"],
    "📊 신청팀 & 인트라넷": ["sheets", "intra"],
    "📂 공개 프로젝트만": ["public"],
}


# ── 유사도 분석 ───────────────────────────────────────────────────

def analyze(my_idea, top_k=10, source_filter=None):
    from sentence_transformers import util

    all_projects, source_counts = load_all_projects()
    if not all_projects:
        st.error("분석할 데이터가 없습니다. 먼저 크롤링을 실행하세요.")
        return None

    # 소스 필터 적용
    if source_filter:
        filtered = [p for p in all_projects if p["source_key"] in source_filter]
    else:
        filtered = all_projects

    if not filtered:
        st.error("선택한 필터에 해당하는 데이터가 없습니다.")
        return None

    model = load_model()

    compare_texts = [p["compare_text"] for p in filtered]
    proj_embs = encode_projects(model, tuple(compare_texts))

    my_emb = model.encode(my_idea, convert_to_tensor=True)
    scores = util.cos_sim(my_emb, proj_embs)[0]

    scored = []
    for i, score in enumerate(scores):
        scored.append({
            **filtered[i],
            "similarity": round(score.item() * 100, 1),
        })
    scored.sort(key=lambda x: x["similarity"], reverse=True)

    return scored[:top_k], scored, source_counts


# ── TOP 10 렌더링 ─────────────────────────────────────────────────

def render_top10(top_results):
    """TOP 10 결과 카드를 렌더링한다."""
    if not top_results:
        st.info("유사한 프로젝트가 없습니다.")
        return

    for i, item in enumerate(top_results):
        sim = item["similarity"]

        if sim >= 80:
            color = "#ff4b4b"
            badge = "🔴"
        elif sim >= 60:
            color = "#ffa726"
            badge = "🟡"
        elif sim >= 40:
            color = "#66bb6a"
            badge = "🟢"
        else:
            color = "#90a4ae"
            badge = "⚪"

        extras_str = " · ".join(
            f"**{k}:** {v}" for k, v in item["extras"].items() if v and v != "-"
        )
        desc = item.get("description", "")

        with st.container():
            c1, c2 = st.columns([1, 12])
            with c1:
                st.markdown(
                    f"<div style='text-align:center; font-size:1.8rem; font-weight:bold; color:{color};'>{i+1}</div>",
                    unsafe_allow_html=True,
                )
            with c2:
                st.markdown(f"**{item['title']}** {badge}")
                if desc:
                    st.caption(desc)
                st.markdown(
                    f"`{sim}%` · {item['emoji']} {item['source']} · {extras_str}"
                )
                st.progress(sim / 100)


# ── UI ────────────────────────────────────────────────────────────

def main():
    # 헤더
    st.markdown(
        """
        <div style="text-align: center; padding: 1rem 0 0.5rem 0;">
            <h1 style="margin-bottom: 0.2rem;">🔍 아이디어 유사도 분석기</h1>
            <p style="color: #888; font-size: 1.1rem;">
                한이음 크롤링 데이터 기반 · 내 아이디어와 겹치는 프로젝트를 찾아줍니다
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()

    # 데이터 현황
    all_projects, source_counts = load_all_projects()
    total = len(all_projects)

    cols = st.columns(len(SOURCES))
    for col, src in zip(cols, SOURCES):
        count = source_counts.get(src["label"], 0)
        col.metric(
            label=f"{src['emoji']} {src['label']}",
            value=f"{count:,}개",
        )

    st.markdown(f"<p style='text-align:center; color:#888;'>총 <b>{total:,}</b>개 프로젝트 데이터 비교</p>", unsafe_allow_html=True)

    st.divider()

    # 아이디어 입력
    my_idea = st.text_area(
        "💡 분석할 아이디어를 입력하세요",
        placeholder="예: AI 기반 자율주행 드론 배송 시스템",
        height=100,
    )

    analyze_btn = st.button("🚀 유사도 분석 시작", type="primary", use_container_width=True)

    if analyze_btn and my_idea.strip():
        start = time.time()

        # 모든 필터에 대해 한번에 분석
        with st.spinner("임베딩 모델 로딩 & 유사도 계산 중..."):
            result_all = analyze(my_idea.strip(), source_filter=None)
            result_awards = analyze(my_idea.strip(), source_filter=["awards"])
            result_teams = analyze(my_idea.strip(), source_filter=["sheets", "intra"])

        if result_all is None:
            return

        elapsed = time.time() - start
        _, all_scored, source_counts = result_all
        st.success(f"분석 완료! ({elapsed:.1f}초 소요, {len(all_scored):,}개 프로젝트 비교)")

        # ── 탭 UI ──
        tab_all, tab_awards, tab_teams = st.tabs([
            "📋 전체 TOP 10",
            "🏆 수상작만 보기",
            "📊 신청팀 & 인트라넷만 보기",
        ])

        filter_results = {
            "all": result_all,
            "awards": result_awards,
            "teams": result_teams,
        }

        for tab, key in [(tab_all, "all"), (tab_awards, "awards"), (tab_teams, "teams")]:
            with tab:
                result = filter_results[key]
                if result is None:
                    st.warning("해당 필터에 데이터가 없습니다.")
                    continue

                top_results, scored, _ = result

                render_top10(top_results)

        # ── 소스별 최고 유사도 (전체 기준) ──
        st.markdown("### 📊 데이터 소스별 최고 유사도")

        source_bests = {}
        for item in all_scored:
            key = item["source"]
            if key not in source_bests or item["similarity"] > source_bests[key]["similarity"]:
                source_bests[key] = item

        active_sources = [s for s in SOURCES if s["label"] in source_bests]
        if active_sources:
            cols = st.columns(len(active_sources))
            for col, src in zip(cols, active_sources):
                best = source_bests[src["label"]]
                with col:
                    st.metric(
                        label=f"{src['emoji']} {src['label']}",
                        value=f"{best['similarity']}%",
                    )
                    st.caption(best["title"][:40])

        # ── 유사도 분포 ──
        st.markdown("### 📈 유사도 분포")

        dist = {
            "🔴 80% 이상 (매우 유사)": sum(1 for s in all_scored if s["similarity"] >= 80),
            "🟡 60~80% (유사)": sum(1 for s in all_scored if 60 <= s["similarity"] < 80),
            "🟢 40~60% (관련)": sum(1 for s in all_scored if 40 <= s["similarity"] < 60),
            "⚪ 40% 미만 (다름)": sum(1 for s in all_scored if s["similarity"] < 40),
        }

        dist_df = pd.DataFrame({
            "범위": list(dist.keys()),
            "프로젝트 수": list(dist.values()),
        })
        st.dataframe(dist_df, use_container_width=True, hide_index=True)

        # ── 종합 평가 ──
        st.markdown("### 🎯 종합 평가")

        top_results_all = result_all[0]
        top1_sim = top_results_all[0]["similarity"]
        top5_avg = sum(r["similarity"] for r in top_results_all[:5]) / min(5, len(top_results_all))

        award_best = None
        for item in all_scored:
            if item["source_key"] == "awards":
                if award_best is None or item["similarity"] > award_best["similarity"]:
                    award_best = item

        if top1_sim >= 80:
            st.error(
                f"**⚠️ 높은 중복 위험**\n\n"
                f"- 최고 유사도: **{top1_sim}%** · 상위 5개 평균: **{top5_avg:.1f}%**\n"
                f"- 기존 프로젝트와 매우 유사합니다.\n"
                f"- 핵심 차별화 포인트를 반드시 확보하거나 방향을 수정하세요.\n"
                f"- 동일한 문제를 다루더라도 접근 방식·기술 스택·타겟 사용자를 바꿔보세요."
            )
        elif top1_sim >= 60:
            st.warning(
                f"**⚡ 유사 프로젝트 존재**\n\n"
                f"- 최고 유사도: **{top1_sim}%** · 상위 5개 평균: **{top5_avg:.1f}%**\n"
                f"- 비슷한 주제의 프로젝트가 있습니다.\n"
                f"- 차별화된 기술적 접근이나 새로운 관점을 추가하면 충분히 경쟁력 있습니다.\n"
                f"- 유사 프로젝트의 한계점을 분석하고 이를 개선하는 방향을 제시하세요."
            )
        elif top1_sim >= 40:
            st.success(
                f"**✅ 양호 - 관련 분야 존재**\n\n"
                f"- 최고 유사도: **{top1_sim}%** · 상위 5개 평균: **{top5_avg:.1f}%**\n"
                f"- 관련 분야의 프로젝트는 있지만 직접적 중복은 낮습니다.\n"
                f"- 기존 수상작의 강점을 참고하되, 독자적 방향으로 발전시키세요."
            )
        else:
            st.success(
                f"**🌟 신선한 아이디어!**\n\n"
                f"- 최고 유사도: **{top1_sim}%** · 상위 5개 평균: **{top5_avg:.1f}%**\n"
                f"- 기존에 없는 새로운 영역의 아이디어입니다.\n"
                f"- 심사위원에게 신선하게 다가갈 수 있습니다.\n"
                f"- 완성도 높은 구현이 수상의 핵심 포인트가 됩니다."
            )

        if award_best:
            st.info(f"🏆 **가장 유사한 수상작:** {award_best['title'][:50]} ({award_best['similarity']}%)")

    elif analyze_btn:
        st.warning("아이디어를 입력해주세요.")

    # 푸터
    st.divider()
    st.markdown(
        "<p style='text-align:center; color:#888; font-size:0.85rem;'>"
        "HanCrawler Idea Analyzer · 한국어 BERT 임베딩 기반 코사인 유사도 분석"
        "</p>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
