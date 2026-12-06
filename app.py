"""
Seoul Migration Paradox — 서울 인구이동의 역설  (Data App v2)

실행:  pip install -r requirements.txt  →  streamlit run app.py
구성:  🏠 개요 · ① 연령별 · ② 지역별 · ③ 고령화 역설 · ④ 서울↔경기 · ⑤ 연도별
       ⭐ 고령화 분해 · ⭐ 4유형 지도 · ⭐ 2035 시나리오 · 📋 자치구 리포트
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns
import streamlit as st

import analysis as A

st.set_page_config(page_title="Seoul Migration Paradox", page_icon="🏙️", layout="wide")

D = Path(__file__).parent / "data"
AGES, GROUPS, OLD = A.AGES, A.GROUPS, A.OLD
NAVY, CORAL, TEAL, GOLD, GREY = "#1B2F40", "#E4572E", "#3E8E8C", "#E9A23B", "#B8C2C9"
ZONE_COLOR = {"도심권": CORAL, "동북권": NAVY, "서북권": TEAL, "서남권": GOLD, "동남권": "#8E6C8A"}

for f in ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR"]:
    if any(f == x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = f
        break
plt.rcParams["axes.unicode_minus"] = False


# ======================= 데이터 =======================
@st.cache_data
def load():
    m = pd.read_csv(D / "migration.csv")
    d = pd.read_csv(D / "district.csv")
    sg = pd.read_csv(D / "seoul_gg.csv")
    return m, d, sg


@st.cache_data
def cached_decompose(y0, y1):
    return A.decompose(load()[0], y0, y1)


@st.cache_data
def cached_typology(y0, y1, x_cut, y_cut):
    return A.typology(load()[0], y0, y1, x_cut, y_cut)


@st.cache_data
def cached_project_all(f_old, f_young):
    return A.project_all(load()[0], f_old, f_young)


def rate_table(df, keys):
    n = df["연도"].nunique()
    y = df.groupby(keys + ["연도"]).agg(전입=("전입", "sum"), 전출=("전출", "sum"), 순이동=("순이동", "sum"), 인구=("인구", "sum")).reset_index()
    o = y.groupby(keys).agg(전입=("전입", "sum"), 전출=("전출", "sum"), 순이동=("순이동", "sum"), 인구=("인구", "mean")).reset_index()
    o["연평균순이동률"] = o["순이동"] / o["인구"] / n * 1000
    return o


def paradox_table(d, y0, y1):
    a, b = d[d["연도"] == y0].set_index("지역"), d[d["연도"] == y1].set_index("지역")
    per = d[d["연도"].between(y0, y1)].groupby("지역").agg(누적=("고령_순이동", "sum"), 평균=("고령인구", "mean"))
    p = pd.DataFrame({"권역": a["권역"], "고령인구비율_시작": a["고령인구비율"], "고령인구비율_끝": b["고령인구비율"],
                      "고령인구_끝": b["고령인구"], "고령인구증가": b["고령인구"] - a["고령인구"]})
    p["고령화변화폭"] = p["고령인구비율_끝"] - p["고령인구비율_시작"]
    p["고령_누적순이동"] = per["누적"]
    p["고령_연평균순이동률"] = per["누적"] / per["평균"] / (y1 - y0 + 1) * 1000
    p["이동역설지역"] = (p["고령화변화폭"] > 0) & (p["고령_연평균순이동률"] < 0)
    return p.reset_index().rename(columns={"index": "지역"})


def style(fig, h=420):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=100, b=10), title=dict(y=0.97, yanchor="top"), plot_bgcolor="white",
                      legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"), font=dict(size=13))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#EEF2F4", zerolinecolor="#5E6B76")
    return fig


def csv_bytes(df):
    return df.to_csv(index=False).encode("utf-8-sig")


m, d, sg = load()
YMIN, YMAX = int(m["연도"].min()), int(m["연도"].max())

# ======================= 사이드바 =======================
st.sidebar.title("🏙️ Seoul Migration Paradox")
st.sidebar.caption("서울 인구이동의 역설 · KOSIS 2015~2025")
PAGES = ["🏠 개요", "① 연령별 이동", "② 지역별 비교", "③ 고령화 역설", "④ 서울↔경기", "⑤ 연도별 변화",
         "⭐ 고령화 분해", "⭐ 4유형 지도", "⭐ 2035 시나리오", "📋 자치구 리포트"]
page = st.sidebar.radio("메뉴", PAGES)
st.sidebar.markdown("---")
y0, y1 = st.sidebar.slider("분석 기간", YMIN, YMAX, (YMIN, YMAX))
zones = st.sidebar.multiselect("권역 필터", list(A.ZONE), default=list(A.ZONE))
GU_SEL = [g for g in A.GU if A.GU2ZONE[g] in zones] or A.GU
st.sidebar.caption(f"선택된 자치구 {len(GU_SEL)}개")
with st.sidebar.expander("지표 정의"):
    st.markdown("- **순이동률(‰)** = 순이동 ÷ 해당 연령 인구(12월) × 1,000\n"
                "- **연평균 순이동률** = 기간 누적 순이동 ÷ 연평균 인구 ÷ 연수 × 1,000\n"
                "- **고령인구 비율** = 65세 이상 ÷ 전체 인구 × 100\n"
                "- **이동 역설 지역** = 고령화↑ 이면서 65+ 순유출")

mp = m[m["연도"].between(y0, y1)]
S = mp[(mp["지역"] == "서울특별시") & (mp["연령"] != "계")]
G = mp[mp["지역"].isin(GU_SEL) & (mp["연령"] != "계")]
dp = d[d["연도"].between(y0, y1) & d["지역"].isin(GU_SEL)]
st.sidebar.download_button("⬇️ 선택 기간 데이터 (CSV)", csv_bytes(mp), f"seoul_migration_{y0}_{y1}.csv", "text/csv")
st.sidebar.caption("출처: 국가데이터처 국내인구이동통계, 행정안전부 주민등록인구현황 (KOSIS)")


# ======================= 구 경계 지도 =======================
@st.cache_data
def load_geo():
    import json
    return json.loads((D / "seoul_gu.geojson").read_text(encoding="utf-8"))


def gu_map(df, h=520, zoom=9.6):
    """자치구 경계를 유형 색으로 칠하고 구 이름을 표시. df: 지역·유형·고령인구·lat·lon"""
    fig = px.choropleth_map(df, geojson=load_geo(), locations="지역", featureidkey="properties.SIG_KOR_NM",
                            color="유형", color_discrete_map=A.TYPE_COLOR, opacity=0.75,
                            hover_name="지역", hover_data={"지역": False, "유형": True, "고령인구": ":,"},
                            map_style="white-bg", center=dict(lat=37.5512, lon=126.99), zoom=zoom)
    fig.update_traces(marker_line_color="white", marker_line_width=1.5)
    fig.add_trace(go.Scattermap(lat=df["lat"], lon=df["lon"], mode="text", text=df["지역"],
                                textfont=dict(size=12, color="white"), hoverinfo="skip", showlegend=False))
    fig.update_layout(height=h, margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation="h", y=0, x=0, yanchor="bottom"))
    return fig

# ======================= 🏠 개요 =======================
if page == PAGES[0]:
    st.title("🏙️ 나이가 들면 서울을 떠난다?")
    st.markdown("##### 서울 25개 자치구의 연령별 인구이동과 **고령화의 역설** — 고령인구가 늘어나는 곳이 반드시 노인이 이사 오는 곳은 아니다")
    tot = m[(m["지역"] == "서울특별시") & (m["연령"] == "계")].set_index("연도")["순이동"]
    old = d.groupby("연도")[["고령인구", "인구"]].sum()
    share = old["고령인구"] / old["인구"] * 100
    par = paradox_table(d, y0, y1) if y0 < y1 else None
    c = st.columns(4)
    c[0].metric(f"서울 순이동 ({y1})", f"{tot[y1]:,}명", f"{tot[y1] - tot[y0]:+,}명 vs {y0}")
    c[1].metric(f"65세 이상 인구 ({y1})", f"{int(old.loc[y1, '고령인구']):,}명", f"{int(old.loc[y1, '고령인구'] - old.loc[y0, '고령인구']):+,}명")
    c[2].metric(f"고령인구 비율 ({y1})", f"{share[y1]:.1f}%", f"{share[y1] - share[y0]:+.1f}%p")
    c[3].metric("이동 역설 자치구", f"{int(par['이동역설지역'].sum())} / 25" if par is not None else "-", "고령화↑ + 고령층 순유출", delta_color="off")

    left, right = st.columns([3, 2])
    with left:
        st.subheader("자치구별 고령인구 분포")
        typ, _, _ = cached_typology(max(y0, YMIN + 1), y1, 0.0, None) if y1 > YMIN else cached_typology(YMIN + 1, YMAX, 0.0, None)
        st.plotly_chart(gu_map(typ[["지역", "lat", "lon", "고령인구", "유형"]]), use_container_width=True)
        st.caption("구 경계 색 = 고령화 4유형 (🔴 세대교체 🟢 세대공존 🟠 동반이탈 ⚫ 고립고령화) · 구에 마우스를 올리면 65세 이상 인구가 보입니다")
    with right:
        st.subheader("서울 연도별 순이동")
        st.bar_chart(tot.loc[y0:y1].rename("순이동(명)"), color=NAVY, height=260)
        st.subheader("고령인구 비율 추이")
        st.line_chart(share.loc[y0:y1].rename("고령인구 비율(%)"), color=CORAL, height=200)

    with st.expander("📌 핵심 발견 5가지 (2015~2025)", expanded=True):
        st.markdown("1. 서울을 가장 많이 떠난 연령은 **30대**(−37만 명). 65세 이상(−20만 명)은 그 절반\n"
                    "2. **도심권 고령층이 오히려 가장 빠르게 이탈** (−20.7‰ vs 외곽 −11.4‰)\n"
                    "3. **25개 구 모두** 고령화↑ + 고령층 순유출 → 고령화는 *제자리 고령화*\n"
                    "4. 이동은 17개 구에서 고령화를 **늦췄고**, 8개 구(도봉·노원·강북 등)에서 **앞당겼다**\n"
                    "5. 추세가 이어지면 2035년 서울 고령인구 비율 **27.9%**, 도봉·강북은 **약 40%**")

# ======================= ① 연령별 =======================
elif page == PAGES[1]:
    st.header("① 연령별 서울 순이동")
    st.caption("가설 1 — 서울을 가장 많이 떠나는 연령층은 고령층이 아닐 수 있다")
    t = rate_table(S, ["연령"]).set_index("연령").reindex(AGES)
    tg = rate_table(S, ["연령그룹"]).set_index("연령그룹").reindex(GROUPS)
    c = st.columns(4)
    c[0].metric("서울 누적 순이동", f"{int(t['순이동'].sum()):,}명")
    c[1].metric("30대 (30~39세)", f"{int(t.loc[['30-34', '35-39'], '순이동'].sum()):,}명")
    c[2].metric("40~59세", f"{int(tg.loc['40~59세', '순이동']):,}명")
    c[3].metric("65세 이상", f"{int(tg.loc['65세 이상', '순이동']):,}명")
    tab1, tab2, tab3 = st.tabs(["📊 연령별 막대", "🔍 특정 연도", "📄 표"])
    with tab1:
        rate_mode = st.toggle("순이동률(‰)로 보기", value=False)
        col = "연평균순이동률" if rate_mode else "순이동"
        sel = st.multiselect("강조할 연령", AGES, default=["30-34", "35-39"])
        colors = [CORAL if a in sel else (NAVY if a in OLD else GREY) for a in AGES]
        fig = go.Figure(go.Bar(x=AGES, y=t[col], marker_color=colors, hovertemplate="%{x}세<br>%{y:,.1f}<extra></extra>"))
        st.plotly_chart(style(fig.update_layout(title=f"{y0}~{y1} 연령별 {'연평균 순이동률(‰)' if rate_mode else '누적 순이동(명)'}")), use_container_width=True)
    with tab2:
        yr = st.select_slider("연도 선택", options=list(range(y0, y1 + 1)), value=y1)
        one = S[S["연도"] == yr].set_index("연령").reindex(AGES)[["전입", "전출"]]
        st.bar_chart(one, color=[TEAL, CORAL], stack=False, height=380)
        st.caption(f"{yr}년 서울 연령별 전입(시도 간) vs 전출")
    with tab3:
        st.dataframe(tg[["전입", "전출", "순이동", "연평균순이동률"]].style.format("{:,.1f}"), use_container_width=True)
        st.download_button("⬇️ 연령별 표 CSV", csv_bytes(t.reset_index()), "age_table.csv")
    worst = t["순이동"].idxmin()
    st.info(f"💡 {y0}~{y1} 순유출이 가장 큰 5세 연령대는 **{worst}세**({int(t.loc[worst, '순이동']):,}명)입니다.")

# ======================= ② 지역별 =======================
elif page == PAGES[2]:
    st.header("② 자치구·권역별 이동 비교")
    st.caption("가설 2 — 서울 중심부(도심권)는 고령층의 순유입·잔류 특성이 강할 수 있다")
    tab1, tab2, tab3 = st.tabs(["도심 vs 외곽", "자치구 순위", "자치구 추이"])
    with tab1:
        zt = rate_table(G, ["도심/외곽", "연령그룹"])
        fig = px.bar(zt, x="연령그룹", y="연평균순이동률", color="도심/외곽", barmode="group", text_auto=".1f",
                     category_orders={"연령그룹": GROUPS}, color_discrete_map={"도심권": CORAL, "외곽권": NAVY},
                     title="도심권(종로·중구·용산) vs 외곽권 연평균 순이동률(‰)")
        st.plotly_chart(style(fig), use_container_width=True)
    with tab2:
        grp = st.radio("연령그룹", GROUPS, index=4, horizontal=True)
        gt = rate_table(G[G["연령그룹"] == grp], ["지역", "권역"]).sort_values("연평균순이동률")
        fig = px.bar(gt, x="연평균순이동률", y="지역", color="권역", orientation="h", color_discrete_map=ZONE_COLOR,
                     title=f"자치구별 {grp} 연평균 순이동률(‰), {y0}~{y1}")
        st.plotly_chart(style(fig, 650).update_yaxes(categoryorder="total descending"), use_container_width=True)
    with tab3:
        gu = st.selectbox("자치구", GU_SEL, index=GU_SEL.index("종로구") if "종로구" in GU_SEL else 0)
        gy = G[G["지역"] == gu].pivot_table(index="연도", columns="연령그룹", values="순이동", aggfunc="sum").reindex(columns=GROUPS)
        st.area_chart(gy, height=380)
        st.caption(f"{gu} 연령그룹별 순이동(명) — 0 아래는 순유출")

# ======================= ③ 고령화 역설 =======================
elif page == PAGES[3]:
    st.header("③ 고령화 역설 탐색")
    st.caption("가설 3 (핵심) — 고령인구 비율이 증가하는 지역에서도 고령층은 오히려 유출될 수 있다")
    if y0 == y1:
        st.warning("고령화 변화폭을 계산하려면 시작 연도와 끝 연도가 달라야 합니다.")
        st.stop()
    p = paradox_table(d, y0, y1)
    p = p[p["지역"].isin(GU_SEL)]
    n = int(p["이동역설지역"].sum())
    inc, net = int(p["고령인구증가"].sum()), int(p["고령_누적순이동"].sum())
    c = st.columns(3)
    c[0].metric("이동 역설 지역", f"{n} / {len(p)}개 구")
    c[1].metric(f"고령인구 증가 ({y0}→{y1})", f"+{inc:,}명")
    c[2].metric("같은 기간 65+ 누적 순이동", f"{net:,}명")
    fig = px.scatter(p, x="고령화변화폭", y="고령_연평균순이동률", color="권역", size="고령인구_끝", hover_name="지역",
                     color_discrete_map=ZONE_COLOR, size_max=28,
                     labels={"고령화변화폭": f"고령인구 비율 변화폭 ({y0}→{y1}, %p)", "고령_연평균순이동률": "65세 이상 연평균 순이동률(‰)"})
    fig.add_hline(y=0, line_color="#5E6B76"); fig.add_vline(x=0, line_color="#5E6B76")
    xmax, ymin = max(p["고령화변화폭"].max() * 1.1, 1), min(p["고령_연평균순이동률"].min() * 1.1, -1)
    fig.add_shape(type="rect", x0=0, x1=xmax, y0=ymin, y1=0, fillcolor=CORAL, opacity=0.07, line_width=0)
    fig.add_annotation(x=xmax, y=ymin, text="<b>고령화↑ · 고령층 유출 = 이동 역설</b>", showarrow=False, xanchor="right", yanchor="bottom", font=dict(color=CORAL))
    st.plotly_chart(style(fig, 560).update_layout(title="고령화 역설 사분면"), use_container_width=True)
    r = np.corrcoef(p["고령화변화폭"], p["고령_연평균순이동률"])[0, 1] if len(p) > 2 else np.nan
    st.info(f"💡 {len(p)}개 구 중 **{n}개 구**가 이동 역설 지역입니다. 고령화 변화폭과 65+ 순이동률의 상관계수 r = {r:.2f}")
    gu = st.selectbox("자치구 상세", p["지역"].tolist(), index=0)
    g = d[(d["지역"] == gu) & d["연도"].between(y0, y1)]
    fig = go.Figure()
    fig.add_bar(x=g["연도"], y=g["고령_순이동"], name="65+ 순이동(명)", marker_color=CORAL)
    fig.add_scatter(x=g["연도"], y=g["고령인구비율"], name="고령인구 비율(%)", yaxis="y2", line=dict(color=NAVY, width=3))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", title="%"), title=f"{gu}: 고령인구 비율 ↑ vs 65+ 순이동")
    st.plotly_chart(style(fig), use_container_width=True)

# ======================= ④ 서울↔경기 =======================
elif page == PAGES[4]:
    st.header("④ 서울 ↔ 경기 연령별 이동")
    st.caption("가설 4 — 서울에서 경기도로 이동하는 주요 연령층은 고령층보다 중년층일 수 있다")
    s = sg[sg["연도"].between(y0, y1)]
    a = s[s["연령"] != "계"].groupby("연령")[["서울→경기", "경기→서울", "서울 순이동(대 경기)"]].sum().reindex(AGES).reset_index()
    net = a.set_index("연령")["서울 순이동(대 경기)"]
    mid = ["30-34", "35-39", "40-44", "45-49", "50-54", "55-59"]
    c = st.columns(3)
    c[0].metric("서울→경기 순유출", f"{int(-net.sum()):,}명")
    c[1].metric("30~59세 비중", f"{net[mid].sum() / net.sum() * 100:.1f}%")
    c[2].metric("65세 이상 비중", f"{net[OLD].sum() / net.sum() * 100:.1f}%")
    fig = go.Figure()
    fig.add_bar(y=a["연령"], x=-a["서울→경기"], orientation="h", name="서울 → 경기", marker_color=NAVY, customdata=a["서울→경기"], hovertemplate="%{y}: %{customdata:,}명<extra></extra>")
    fig.add_bar(y=a["연령"], x=a["경기→서울"], orientation="h", name="경기 → 서울", marker_color=TEAL)
    fig.add_scatter(y=a["연령"], x=a["서울 순이동(대 경기)"], mode="markers", name="서울 순이동", marker=dict(color=CORAL, size=10))
    fig.update_layout(barmode="overlay", title=f"서울 ↔ 경기 연령별 이동 ({y0}~{y1} 누적, 명)")
    st.plotly_chart(style(fig, 560).update_yaxes(autorange="reversed"), use_container_width=True)
    yearly = s[s["연령"] != "계"].copy()
    yearly["연령그룹"] = yearly["연령"].map(lambda x: "65세 이상" if x in OLD else ("30~59세" if x in mid else "기타"))
    st.area_chart(yearly.pivot_table(index="연도", columns="연령그룹", values="서울 순이동(대 경기)", aggfunc="sum"), height=320)
    st.caption("연도별 서울의 대경기 순이동(명), 연령그룹별 누적 면적")

# ======================= ⑤ 연도별 =======================
elif page == PAGES[5]:
    st.header("⑤ 연도별 이동 패턴 변화")
    st.caption("가설 5 — 동일한 연령층의 이동 패턴도 과거와 현재가 다를 수 있다")
    area = st.selectbox("지역", ["서울특별시"] + GU_SEL)
    a = mp[(mp["지역"] == area) & (mp["연령"] != "계")]
    hm = a.pivot_table(index="연령", columns="연도", values="순이동률").reindex(AGES)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    sns.heatmap(hm, cmap="RdBu", center=0, vmin=-45, vmax=45, annot=True, fmt=".0f", annot_kws={"size": 7}, cbar_kws={"label": "‰"}, ax=ax)
    ax.set_title(f"{area} 연령별 순이동률 (‰)"); ax.set_xlabel(""); ax.set_ylabel("")
    st.pyplot(fig)
    c1, c2 = st.columns(2)
    ya = c1.selectbox("비교 연도 A", list(hm.columns), index=0)
    yb = c2.selectbox("비교 연도 B", list(hm.columns), index=len(hm.columns) - 1)
    st.line_chart(pd.DataFrame({str(ya): hm[ya], str(yb): hm[yb]}).reindex(AGES), color=[GREY, CORAL], height=320)

# ======================= ⭐ 고령화 분해 =======================
elif page == PAGES[6]:
    st.header("⭐ 고령화 분해: 이동은 고령화를 늦췄나, 앞당겼나?")
    st.markdown("고령인구 비율의 변화를 **제자리 고령화**(기존 주민의 연령 상승·사망)와 **이동 효과**(전입·전출)로 나눕니다.")
    with st.expander("📐 계산 방법"):
        st.latex(r"R^{*}_{1}=\frac{O_1-\text{고령 순이동}}{T_1-\text{전체 순이동}},\quad \text{이동효과}=R_1-R^{*}_{1},\quad \text{제자리고령화}=R^{*}_{1}-R_0")
        st.caption("R = 65세 이상 비율, O = 65세 이상 인구, T = 전체 인구. 이동 후의 연령 상승·사망은 반영하지 않은 근사치입니다.")
    if y0 == y1:
        st.warning("시작 연도와 끝 연도를 다르게 선택하세요."); st.stop()
    dec = cached_decompose(y0, y1)
    dec = dec[dec["지역"].isin(GU_SEL)].sort_values("이동효과")
    slowed, accel = (dec["이동효과"] < 0).sum(), (dec["이동효과"] > 0).sum()
    c = st.columns(3)
    c[0].metric("평균 제자리 고령화", f"{dec['제자리고령화'].mean():+.2f}%p")
    c[1].metric("이동이 고령화를 늦춘 구", f"{slowed}개", "고령층 유출 + 청년 유입", delta_color="off")
    c[2].metric("이동이 고령화를 앞당긴 구", f"{accel}개", "청년 유출 > 고령층 유출", delta_color="off")
    long = dec.melt(id_vars="지역", value_vars=["제자리고령화", "고령층이동효과", "비고령층이동효과"], var_name="요인", value_name="%p")
    fig = px.bar(long, x="%p", y="지역", color="요인", orientation="h", barmode="relative",
                 color_discrete_map={"제자리고령화": GREY, "고령층이동효과": TEAL, "비고령층이동효과": CORAL},
                 category_orders={"지역": dec["지역"].tolist()}, title=f"고령인구 비율 변화 분해 ({y0}→{y1}, %p)")
    st.plotly_chart(style(fig, 680), use_container_width=True)
    gu = st.selectbox("자치구 분해 상세", dec["지역"].tolist()[::-1])
    r = dec.set_index("지역").loc[gu]
    wf = go.Figure(go.Waterfall(x=[f"{y0} 고령비율", "제자리 고령화", "고령층 이동", "비고령층 이동", f"{y1} 고령비율"],
                                measure=["absolute", "relative", "relative", "relative", "total"],
                                y=[r["고령비율_시작"], r["제자리고령화"], r["고령층이동효과"], r["비고령층이동효과"], 0],
                                texttemplate="%{y:.2f}", decreasing={"marker": {"color": TEAL}}, increasing={"marker": {"color": CORAL}},
                                totals={"marker": {"color": NAVY}}))
    st.plotly_chart(style(wf.update_layout(title=f"{gu} 고령인구 비율(%) 변화 경로"), 380), use_container_width=True)
    st.info(f"💡 {gu}: 고령인구 비율 {r['고령비율_시작']:.1f}% → {r['고령비율_끝']:.1f}%. "
            f"제자리 고령화 {r['제자리고령화']:+.2f}%p, 이동 효과 {r['이동효과']:+.2f}%p "
            f"({'이동이 고령화를 늦춤' if r['이동효과'] < 0 else '이동이 고령화를 앞당김'}).")

# ======================= ⭐ 4유형 지도 =======================
elif page == PAGES[7]:
    st.header("⭐ 자치구 고령화 4유형")
    st.markdown("**청년(20~39세)** 과 **고령층(65+)** 의 이동 방향을 함께 보면 같은 '고령화'도 성격이 전혀 다릅니다.")
    ty0 = max(y0, YMIN + 1)
    if ty0 > y1:
        st.warning("유형 분류에는 2016년 이후 기간이 필요합니다."); st.stop()
    base, _, ydef = A.typology(m, ty0, y1)
    c1, c2 = st.columns(2)
    xcut = c1.slider("청년 순이동률 기준선 (‰)", -10.0, 10.0, 0.0, 0.5)
    ycut = c2.slider("고령 순이동률 기준선 (‰)", -20.0, 0.0, float(round(ydef, 1)), 0.5, help="기본값 = 25개 구 전체 평균")
    typ, _, _ = cached_typology(ty0, y1, xcut, ycut)
    typ = typ[typ["지역"].isin(GU_SEL)]
    cnt = typ["유형"].value_counts()
    cols = st.columns(4)
    for i, k in enumerate(A.TYPE_INFO):
        cols[i].metric(k, f"{int(cnt.get(k, 0))}개 구", A.TYPE_INFO[k][0], delta_color="off")
    left, right = st.columns([3, 2])
    with left:
        fig = px.scatter(typ, x="청년순이동률", y="고령순이동률", color="유형", size="고령인구", hover_name="지역",
                         color_discrete_map=A.TYPE_COLOR, size_max=26,
                         labels={"청년순이동률": "20~39세 연평균 순이동률(‰)", "고령순이동률": "65세 이상 연평균 순이동률(‰)"})
        fig.add_vline(x=xcut, line_color="#5E6B76"); fig.add_hline(y=ycut, line_color="#5E6B76", line_dash="dash")
        st.plotly_chart(style(fig, 560).update_layout(title=f"4유형 사분면 ({ty0}~{y1})"), use_container_width=True)
    with right:
        st.plotly_chart(gu_map(typ[["지역", "lat", "lon", "고령인구", "유형"]], h=560, zoom=8.9), use_container_width=True)
    st.subheader("유형별 정책 방향")
    st.dataframe(typ.sort_values(["유형", "고령순이동률"])[["지역", "권역", "유형", "청년순이동률", "고령순이동률", "정책 방향"]],
                 column_config={"청년순이동률": st.column_config.NumberColumn(format="%.1f ‰"),
                                "고령순이동률": st.column_config.NumberColumn(format="%.1f ‰")},
                 hide_index=True, use_container_width=True)
    st.download_button("⬇️ 유형 분류 결과 CSV", csv_bytes(typ.drop(columns=["lat", "lon"])), "typology.csv")

# ======================= ⭐ 2035 시나리오 =======================
elif page == PAGES[8]:
    st.header("⭐ 2035 고령화 시나리오 시뮬레이터")
    st.markdown("2015→2025 **코호트 변화율(Hamilton-Perry 법)** 로 2035년 인구를 전망하고, 이동 강도를 바꿔 봅니다.")
    c1, c2 = st.columns(2)
    f_old = c1.slider("고령층(65+) 이동 강도", 0.0, 2.0, 1.0, 0.1, help="1 = 지난 10년 추세 유지, 0 = 이동 없음, 2 = 2배")
    f_young = c2.slider("청년층(20~39) 이동 강도", 0.0, 2.0, 1.0, 0.1)
    base = cached_project_all(1.0, 1.0).set_index("지역")
    scen = cached_project_all(f_old, f_young).set_index("지역")
    s0, s1 = base.loc["서울특별시"], scen.loc["서울특별시"]
    c = st.columns(4)
    c[0].metric("서울 고령비율 2025", f"{s1['고령비율_2025']:.1f}%")
    c[1].metric("서울 고령비율 2035", f"{s1['고령비율_2035']:.1f}%", f"{s1['고령비율_2035'] - s0['고령비율_2035']:+.1f}%p vs 추세", delta_color="inverse")
    c[2].metric("2035 80세 이상 비율", f"{s1['80세이상비율_2035']:.1f}%")
    c[3].metric("40% 이상 자치구", f"{int((scen.loc[A.GU, '고령비율_2035'] >= 40).sum())}개")
    show = scen.loc[GU_SEL].reset_index().sort_values("고령비율_2035")
    fig = go.Figure()
    fig.add_bar(y=show["지역"], x=show["고령비율_2035"], orientation="h", name="2035 전망", marker_color=CORAL)
    fig.add_scatter(y=show["지역"], x=show["고령비율_2025"], mode="markers", name="2025 실제", marker=dict(color="white", line=dict(color=NAVY, width=2), size=9))
    fig.add_vline(x=20, line_dash="dot", line_color="#5E6B76", annotation_text="초고령 20%")
    st.plotly_chart(style(fig.update_layout(title="자치구별 고령인구 비율: 2025 → 2035 (%)"), 680), use_container_width=True)
    gu = st.selectbox("인구 구조 비교", ["서울특별시"] + GU_SEL)
    pp = A.project(m, gu, f_old, f_young)
    pyr = pd.DataFrame({"2025": pp["2025"] / pp["2025"].sum() * 100, "2035": pp["2035"] / pp["2035"].sum() * 100}).reindex(AGES)
    st.bar_chart(pyr, color=[NAVY, CORAL], stack=False, height=360)
    st.caption(f"{gu} 연령 구조 (%) — 2035는 전망치")
    with st.expander("⚠️ 전망의 한계"):
        st.markdown("- 지난 10년 추세(사망·이동)가 그대로 이어진다는 가정의 **추세 외삽**이며 공식 장래인구추계가 아닙니다.\n"
                    "- 0~9세는 20~44세 대비 비율을 2025년 수준으로 고정했습니다.\n"
                    "- 시나리오는 연령집단별 연평균 순이동률을 10년 누적해 단순 가감한 근사치입니다.")

# ======================= 📋 자치구 리포트 =======================
else:
    st.header("📋 자치구 리포트 카드")
    gu = st.selectbox("자치구 선택", A.GU, index=A.GU.index("용산구"))
    dec = cached_decompose(YMIN, YMAX).set_index("지역").loc[gu]
    typ = cached_typology(YMIN + 1, YMAX, 0.0, None)[0].set_index("지역").loc[gu]
    pj = cached_project_all(1.0, 1.0).set_index("지역").loc[gu]
    par = paradox_table(d, YMIN, YMAX).set_index("지역").loc[gu]
    st.subheader(f"{gu} · {A.GU2ZONE[gu]} · {typ['유형']}")
    c = st.columns(4)
    c[0].metric("고령인구 비율 2025", f"{dec['고령비율_끝']:.1f}%", f"{dec['변화폭']:+.1f}%p (2015 대비)", delta_color="inverse")
    c[1].metric("65+ 연평균 순이동률", f"{par['고령_연평균순이동률']:.1f}‰")
    c[2].metric("이동 효과", f"{dec['이동효과']:+.2f}%p", "고령화 늦춤" if dec["이동효과"] < 0 else "고령화 앞당김", delta_color="off")
    c[3].metric("2035 고령비율 전망", f"{pj['고령비율_2035']:.1f}%")
    rank = paradox_table(d, YMIN, YMAX).sort_values("고령_연평균순이동률").reset_index(drop=True)
    pos = int(rank.index[rank["지역"] == gu][0]) + 1
    report = (f"# {gu} 인구이동 리포트 (2015~2025)\n\n"
              f"- 권역: {A.GU2ZONE[gu]} / 유형: **{typ['유형']}** ({typ['특징']})\n"
              f"- 고령인구 비율: {dec['고령비율_시작']:.1f}% → {dec['고령비율_끝']:.1f}% ({dec['변화폭']:+.2f}%p)\n"
              f"- 그중 제자리 고령화 {dec['제자리고령화']:+.2f}%p, 이동 효과 {dec['이동효과']:+.2f}%p\n"
              f"- 65세 이상 누적 순이동 {int(par['고령_누적순이동']):,}명, 연평균 {par['고령_연평균순이동률']:.1f}‰ (25개 구 중 유출 {pos}위)\n"
              f"- 20~39세 연평균 순이동률 {typ['청년순이동률']:.1f}‰\n"
              f"- 2035 고령인구 비율 전망(추세 유지): {pj['고령비율_2035']:.1f}%\n"
              f"- 정책 방향: {typ['정책 방향']}\n")
    st.markdown(report)
    gy = d[d["지역"] == gu].set_index("연도")
    c1, c2 = st.columns(2)
    c1.line_chart(gy["고령인구비율"].rename("고령인구 비율(%)"), color=CORAL, height=250)
    c2.bar_chart(gy["고령_순이동"].rename("65+ 순이동(명)"), color=NAVY, height=250)
    st.download_button("⬇️ 리포트 다운로드 (Markdown)", report.encode("utf-8"), f"{gu}_report.md", "text/markdown")
