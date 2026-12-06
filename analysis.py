"""
Seoul Migration Paradox — 공용 분석 함수 (eda.py 와 app.py 가 함께 사용)

확장 분석 3종
  1) decompose()  고령화 분해: 고령인구 비율 변화 = 제자리 고령화 + 이동 효과
  2) typology()   자치구 고령화 4유형: 청년(20~39) 순이동률 × 고령(65+) 순이동률
  3) project()    2035 고령화 전망: Hamilton-Perry(코호트 변화율) + 이동 시나리오
"""
from pathlib import Path

import numpy as np
import pandas as pd

AGES = ["0-4", "5-9", "10-14", "15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49",
        "50-54", "55-59", "60-64", "65-69", "70-74", "75-79", "80+"]
GROUPS = ["0~19세", "20~39세", "40~59세", "60~64세", "65세 이상"]
OLD = AGES[13:]
YOUNG = AGES[4:8]          # 20~39세

ZONE = {
    "도심권": ["종로구", "중구", "용산구"],
    "동북권": ["성동구", "광진구", "동대문구", "중랑구", "성북구", "강북구", "도봉구", "노원구"],
    "서북권": ["은평구", "서대문구", "마포구"],
    "서남권": ["양천구", "강서구", "구로구", "금천구", "영등포구", "동작구", "관악구"],
    "동남권": ["서초구", "강남구", "송파구", "강동구"],
}
GU2ZONE = {g: z for z, gs in ZONE.items() for g in gs}
GU = [g for gs in ZONE.values() for g in gs]

# 구청 위치(근사) — 지도 표시용
GU_XY = {
    "종로구": (37.5735, 126.9790), "중구": (37.5641, 126.9979), "용산구": (37.5326, 126.9905),
    "성동구": (37.5634, 127.0369), "광진구": (37.5385, 127.0823), "동대문구": (37.5744, 127.0396),
    "중랑구": (37.6066, 127.0927), "성북구": (37.5894, 127.0167), "강북구": (37.6396, 127.0257),
    "도봉구": (37.6688, 127.0471), "노원구": (37.6542, 127.0568), "은평구": (37.6027, 126.9291),
    "서대문구": (37.5791, 126.9368), "마포구": (37.5663, 126.9019), "양천구": (37.5170, 126.8665),
    "강서구": (37.5509, 126.8495), "구로구": (37.4954, 126.8874), "금천구": (37.4519, 126.9020),
    "영등포구": (37.5264, 126.8962), "동작구": (37.5124, 126.9393), "관악구": (37.4784, 126.9516),
    "서초구": (37.4837, 127.0324), "강남구": (37.5172, 127.0473), "송파구": (37.5145, 127.1066),
    "강동구": (37.5301, 127.1238),
}

TYPE_INFO = {
    "세대교체형": ("청년 유입 · 고령층 유출 강함", "고령층 주거 안정(임대·재정착 지원), 비자발적 이주 모니터링"),
    "세대공존형": ("청년 유입 · 고령층 유출 약함", "세대 혼합형 생활SOC, 현 구조 유지"),
    "동반이탈형": ("청년 유출 · 고령층 유출 강함", "주거비 부담 완화, 전 세대 정주 여건 점검"),
    "고립고령화형": ("청년 유출 · 고령층 잔류", "돌봄·의료 인프라 선제 확충, 1인 고령가구 관리"),
}
TYPE_COLOR = {"세대교체형": "#E4572E", "세대공존형": "#3E8E8C", "동반이탈형": "#E9A23B", "고립고령화형": "#1B2F40"}


def load(data_dir="data"):
    return pd.read_csv(Path(data_dir) / "migration.csv")


def _gu(m):
    return m[m["지역"].isin(GU) & (m["연령"] != "계")]


def annual_rate(df):
    """연평균 순이동률(‰) = 누적 순이동 ÷ 연평균 인구 ÷ 연수 × 1000"""
    y = df.groupby("연도").agg(n=("순이동", "sum"), p=("인구", "sum"))
    return y["n"].sum() / y["p"].mean() / len(y) * 1000 if len(y) else np.nan


# ---------------- 1) 고령화 분해 ----------------
def decompose(m, y0=2015, y1=2025):
    """
    R = 65세 이상 인구 ÷ 전체 인구 (%)
    이동이 없었다면의 R1* = (고령인구1 − 고령 순이동) ÷ (전체인구1 − 전체 순이동)
      → 이동 효과 = R1 − R1*,  제자리 고령화 = R1* − R0
      → 이동 효과 = 고령층 이동 효과 + 비고령층 이동 효과
    순이동은 y0+1 ~ y1 누적(연말 인구 기준). 이동 후의 연령 상승·사망은 반영하지 않은 근사치.
    """
    g = _gu(m)
    rows = []
    for gu in GU:
        x = g[g["지역"] == gu]
        T0, T1 = x.loc[x["연도"] == y0, "인구"].sum(), x.loc[x["연도"] == y1, "인구"].sum()
        O0 = x.loc[(x["연도"] == y0) & x["연령"].isin(OLD), "인구"].sum()
        O1 = x.loc[(x["연도"] == y1) & x["연령"].isin(OLD), "인구"].sum()
        nm = x[x["연도"].between(y0 + 1, y1)]
        netA, netO = nm["순이동"].sum(), nm.loc[nm["연령"].isin(OLD), "순이동"].sum()
        R0, R1 = O0 / T0 * 100, O1 / T1 * 100
        Rno = (O1 - netO) / (T1 - netA) * 100
        R_oldonly = (O1 - netO) / (T1 - netO) * 100
        rows.append({"지역": gu, "권역": GU2ZONE[gu], "고령비율_시작": R0, "고령비율_끝": R1, "변화폭": R1 - R0,
                     "제자리고령화": Rno - R0, "이동효과": R1 - Rno, "고령층이동효과": R1 - R_oldonly,
                     "비고령층이동효과": R_oldonly - Rno, "전체순이동": netA, "고령순이동": netO})
    return pd.DataFrame(rows)


# ---------------- 2) 4유형 ----------------
def typology(m, y0=2016, y1=2025, x_cut=0.0, y_cut=None):
    """x = 20~39세 연평균 순이동률, y = 65세 이상 연평균 순이동률. y_cut 기본값 = 25개 구 전체 65+ 순이동률."""
    g = _gu(m)
    g = g[g["연도"].between(y0, y1)]
    rows = []
    for gu in GU:
        x = g[g["지역"] == gu]
        rows.append({"지역": gu, "권역": GU2ZONE[gu],
                     "청년순이동률": annual_rate(x[x["연령"].isin(YOUNG)]),
                     "고령순이동률": annual_rate(x[x["연령"].isin(OLD)]),
                     "고령인구": x.loc[(x["연도"] == y1) & x["연령"].isin(OLD), "인구"].sum()})
    t = pd.DataFrame(rows)
    if y_cut is None:
        y_cut = annual_rate(g[g["연령"].isin(OLD)])
    young_in = t["청년순이동률"] >= x_cut
    old_out = t["고령순이동률"] < y_cut
    t["유형"] = np.select([young_in & old_out, young_in & ~old_out, ~young_in & old_out],
                        ["세대교체형", "세대공존형", "동반이탈형"], "고립고령화형")
    t["특징"] = t["유형"].map(lambda k: TYPE_INFO[k][0])
    t["정책 방향"] = t["유형"].map(lambda k: TYPE_INFO[k][1])
    t["lat"] = t["지역"].map(lambda k: GU_XY[k][0])
    t["lon"] = t["지역"].map(lambda k: GU_XY[k][1])
    return t, x_cut, y_cut


# ---------------- 3) 2035 전망 ----------------
def project(m, area, f_old=1.0, f_young=1.0, base0=2015, base1=2025):
    """
    Hamilton-Perry 법: 10년 코호트 변화율 CCR = P2025(x+10) ÷ P2015(x) 를 2025 인구에 적용 → 2035.
    CCR 에는 사망과 '추세 이동'이 함께 들어 있다.
    0~9세 = 2035년 20~44세 × (2025년 0~9세 ÷ 20~44세 비율 유지)
    시나리오: 해당 연령 집단의 2035 인구 × [1 + (f − 1) × 연평균 순이동률 × 10 ÷ 1000]
      f = 1 추세 유지, f = 0 이동 없음, f = 2 이동 2배
    """
    x = m[(m["지역"] == area) & (m["연령"] != "계")]
    P = x.pivot_table(index="연령", columns="연도", values="인구").reindex(AGES)
    p0, p1 = P[base0], P[base1]
    out = pd.Series(0.0, index=AGES)
    for i in range(2, 16):
        out.iloc[i] = p1.iloc[i - 2] * (p1.iloc[i] / p0.iloc[i - 2])
    out["80+"] = p1["80+"] / (p0["70-74"] + p0["75-79"] + p0["80+"]) * (p1["70-74"] + p1["75-79"] + p1["80+"])
    adults = AGES[4:9]
    child = (p1["0-4"] + p1["5-9"]) / p1[adults].sum() * out[adults].sum()
    share = p1["0-4"] / (p1["0-4"] + p1["5-9"])
    out["0-4"], out["5-9"] = child * share, child * (1 - share)
    xr = x[x["연도"].between(base0 + 1, base1)]
    r_old, r_young = annual_rate(xr[xr["연령"].isin(OLD)]), annual_rate(xr[xr["연령"].isin(YOUNG)])
    out[OLD] *= 1 + (f_old - 1) * r_old * 10 / 1000
    out[YOUNG] *= 1 + (f_young - 1) * r_young * 10 / 1000
    return pd.DataFrame({"2025": p1, "2035": out})


def old_share(pop):
    return pop.loc[OLD].sum() / pop.sum() * 100


def project_all(m, f_old=1.0, f_young=1.0):
    rows = []
    for gu in GU + ["서울특별시"]:
        p = project(m, gu, f_old, f_young)
        rows.append({"지역": gu, "권역": GU2ZONE.get(gu, "서울 전체"), "고령비율_2025": old_share(p["2025"]),
                     "고령비율_2035": old_share(p["2035"]), "80세이상비율_2035": p.loc["80+", "2035"] / p["2035"].sum() * 100,
                     "인구변화율": (p["2035"].sum() / p["2025"].sum() - 1) * 100})
    return pd.DataFrame(rows)
