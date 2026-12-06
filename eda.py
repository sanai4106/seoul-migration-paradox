"""
Seoul Migration Paradox — 탐색적 데이터 분석(EDA)
preprocess.py 실행 후 실행.  결과: figures/*.png, results.json
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd
import seaborn as sns

D, F = Path("data"), Path("figures")
F.mkdir(exist_ok=True)

# ---------- 스타일 ----------
for f in ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR"]:
    if any(f == x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = f
        break
plt.rcParams.update({"axes.unicode_minus": False, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#9AA5AD", "axes.labelcolor": "#22313F", "xtick.color": "#5E6B76",
                     "ytick.color": "#5E6B76", "figure.dpi": 150, "axes.titleweight": "bold", "axes.titlesize": 13})
NAVY, CORAL, TEAL, GOLD, GREY = "#1B2F40", "#E4572E", "#3E8E8C", "#E9A23B", "#B8C2C9"

AGES = ["0-4", "5-9", "10-14", "15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49",
        "50-54", "55-59", "60-64", "65-69", "70-74", "75-79", "80+"]
GROUPS = ["0~19세", "20~39세", "40~59세", "60~64세", "65세 이상"]
OLD = ["65-69", "70-74", "75-79", "80+"]
N_YEARS = 11

m = pd.read_csv(D / "migration.csv")
p = pd.read_csv(D / "paradox.csv")
sg = pd.read_csv(D / "seoul_gg.csv")
d = pd.read_csv(D / "district.csv")
R = {}


def rate_by(df, keys):
    """누적 순이동 ÷ 연평균 인구 ÷ 11년 × 1000  = 연평균 순이동률(‰)."""
    y = df.groupby(keys + ["연도"]).agg(순이동=("순이동", "sum"), 인구=("인구", "sum")).reset_index()
    o = y.groupby(keys).agg(순이동=("순이동", "sum"), 인구=("인구", "mean"))
    o["연평균순이동률"] = o["순이동"] / o["인구"] / N_YEARS * 1000
    return o


def save(fig, name):
    fig.tight_layout()
    fig.savefig(F / name, bbox_inches="tight")
    plt.close(fig)


# ============ H1. 서울을 가장 많이 떠나는 연령층 ============
S = m[(m["지역"] == "서울특별시") & (m["연령"] != "계")]
h1 = rate_by(S, ["연령"]).reindex(AGES)
h1g = rate_by(S, ["연령그룹"]).reindex(GROUPS)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
cols = [CORAL if a in ("30-34", "35-39") else (NAVY if a in OLD else GREY) for a in AGES]
ax[0].bar(AGES, h1["순이동"] / 1000, color=cols)
ax[0].set_title("연령별 누적 순이동 (2015~2025, 천 명)")
ax[1].bar(AGES, h1["연평균순이동률"], color=cols)
ax[1].set_title("연령별 연평균 순이동률 (‰)")
for a in ax:
    a.axhline(0, color="#5E6B76", lw=0.8)
    a.tick_params(axis="x", rotation=60)
save(fig, "h1_age_net.png")
top = h1["순이동"].nsmallest(3)
R["H1"] = {
    "by_age": h1.round(1).reset_index().to_dict("records"),
    "by_group": h1g.round(1).reset_index().to_dict("records"),
    "top_outflow_ages": top.index.tolist(),
    "net_30_39": int(h1.loc[["30-34", "35-39"], "순이동"].sum()),
    "net_65plus": int(h1.loc[OLD, "순이동"].sum()),
    "net_total": int(h1["순이동"].sum()),
}

# ============ H2. 도심권 vs 외곽권 ============
G = m[(m["지역"] != "서울특별시") & (m["연령"] != "계")]
h2 = rate_by(G, ["도심/외곽", "연령그룹"])["연평균순이동률"].unstack(0).reindex(GROUPS)
h2z = rate_by(G, ["권역", "연령그룹"])["연평균순이동률"].unstack(0).reindex(GROUPS)
fig, ax = plt.subplots(figsize=(8, 4.2))
x = np.arange(len(GROUPS))
ax.bar(x - 0.2, h2["도심권"], 0.4, color=CORAL, label="도심권 (종로·중구·용산)")
ax.bar(x + 0.2, h2["외곽권"], 0.4, color=NAVY, label="외곽권 (나머지 22개 구)")
ax.set_xticks(x, GROUPS); ax.axhline(0, color="#5E6B76", lw=0.8)
ax.set_title("권역별 · 연령그룹별 연평균 순이동률 (‰, 2015~2025)"); ax.legend(frameon=False)
save(fig, "h2_zone.png")
R["H2"] = {"core_vs_outer": h2.round(1).reset_index().to_dict("records"),
           "five_zones": h2z.round(1).reset_index().to_dict("records")}

# ============ H3. 고령화 역설 ============
fig, ax = plt.subplots(figsize=(8.5, 6))
ax.axhline(0, color="#5E6B76", lw=1); ax.axvline(0, color="#5E6B76", lw=1)
cz = {"도심권": CORAL, "동북권": NAVY, "서북권": TEAL, "서남권": GOLD, "동남권": "#8E6C8A"}
for z, g in p.groupby("권역"):
    ax.scatter(g["고령화변화폭"], g["고령_연평균순이동률"], s=g["고령인구_2025"] / 600, color=cz[z], alpha=0.85, label=z, edgecolor="white")
for _, r in p.iterrows():
    ax.annotate(r["지역"], (r["고령화변화폭"], r["고령_연평균순이동률"]), fontsize=8, xytext=(4, 3), textcoords="offset points")
ax.set_xlim(-1, 14); ax.set_ylim(-30, 6)
ax.text(13.8, 5, "고령화↑ · 고령층 유입", ha="right", va="top", color="#5E6B76", fontsize=9)
ax.text(13.8, -29, "고령화↑ · 고령층 유출 = 이동 역설", ha="right", va="bottom", color=CORAL, fontsize=10, weight="bold")
ax.set_xlabel("고령인구 비율 변화폭 (2015→2025, %p)"); ax.set_ylabel("65세 이상 연평균 순이동률 (‰)")
ax.set_title("서울 25개 자치구 고령화 역설 사분면"); ax.legend(frameon=False, loc="upper left", ncol=5, fontsize=8)
save(fig, "h3_quadrant.png")

corr = float(np.corrcoef(p["고령화변화폭"], p["고령_연평균순이동률"])[0, 1])
old_inc = int(p["고령인구증가"].sum()); old_net = int(p["고령_누적순이동"].sum())
fig, ax = plt.subplots(figsize=(7, 4))
vals = [old_inc - old_net, old_net, old_inc]
ax.bar(["연령 진입 등\n(자연적 고령화)", "65세 이상\n순이동", "고령인구\n순증가"], np.array(vals) / 1000, color=[TEAL, CORAL, NAVY])
for i, v in enumerate(vals):
    ax.text(i, v / 1000 + (15 if v > 0 else -45), f"{v/1000:+,.0f}천", ha="center", fontsize=10, weight="bold")
ax.axhline(0, color="#5E6B76", lw=0.8); ax.set_title("서울 고령인구 증가 분해 (2015→2025, 천 명)")
save(fig, "h3_decomp.png")
R["H3"] = {"n_paradox": int(p["이동역설지역"].sum()), "n_total": len(p), "corr": round(corr, 3),
           "old_increase": old_inc, "old_net_migration": old_net, "aging_in_place": old_inc - old_net,
           "districts": p.round(2).to_dict("records")}

# ============ H4. 서울 ↔ 경기 ============
s4 = sg[sg["연령"] != "계"].set_index(["연도", "연령"])
a4 = s4.groupby("연령").sum().reindex(AGES)
fig, ax = plt.subplots(figsize=(9, 5))
ax.barh(AGES, -a4["서울→경기"] / 1000, color=NAVY, label="서울 → 경기")
ax.barh(AGES, a4["경기→서울"] / 1000, color=TEAL, label="경기 → 서울")
ax.scatter(a4["서울 순이동(대 경기)"] / 1000, AGES, color=CORAL, zorder=3, label="서울 순이동")
ax.axvline(0, color="#5E6B76", lw=0.8); ax.invert_yaxis()
ax.set_title("서울 ↔ 경기 연령별 이동 (2015~2025 누적, 천 명)"); ax.legend(frameon=False, loc="lower left")
save(fig, "h4_seoul_gg.png")
net = a4["서울 순이동(대 경기)"]
mid = ["30-34", "35-39", "40-44", "45-49", "50-54", "55-59"]
R["H4"] = {"by_age": a4.reset_index().to_dict("records"),
           "net_total": int(net.sum()), "net_30_59": int(net[mid].sum()),
           "share_30_59": round(float(net[mid].sum() / net.sum() * 100), 1),
           "net_65plus": int(net[OLD].sum()), "share_65plus": round(float(net[OLD].sum() / net.sum() * 100), 1),
           "net_by_year": sg[sg["연령"] == "계"].set_index("연도")["서울 순이동(대 경기)"].astype(int).to_dict()}

# ============ H5. 2015 vs 2025 ============
hm = S.pivot_table(index="연령", columns="연도", values="순이동률").reindex(AGES)
fig, ax = plt.subplots(figsize=(10, 5.5))
sns.heatmap(hm, cmap="RdBu", center=0, vmin=-45, vmax=45, annot=True, fmt=".0f", annot_kws={"size": 7},
            cbar_kws={"label": "순이동률 (‰)"}, ax=ax)
ax.set_title("서울 연령별 순이동률 변화 (‰)"); ax.set_ylabel(""); ax.set_xlabel("")
save(fig, "h5_heatmap.png")
fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(AGES, hm[2015], marker="o", color=GREY, label="2015")
ax.plot(AGES, hm[2025], marker="o", color=CORAL, label="2025")
ax.axhline(0, color="#5E6B76", lw=0.8); ax.tick_params(axis="x", rotation=60)
ax.set_title("서울 연령별 순이동률: 2015 vs 2025 (‰)"); ax.legend(frameon=False)
save(fig, "h5_compare.png")
tot = m[(m["지역"] == "서울특별시") & (m["연령"] == "계")].set_index("연도")["순이동"]
R["H5"] = {"rate_2015": hm[2015].round(1).to_dict(), "rate_2025": hm[2025].round(1).to_dict(),
           "seoul_net_by_year": tot.astype(int).to_dict()}

json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

print(f"[H1] 최대 순유출 연령: {R['H1']['top_outflow_ages']} | 30대 {R['H1']['net_30_39']:,} vs 65+ {R['H1']['net_65plus']:,}")
print(f"[H2] 65+ 연평균 순이동률 도심권 {h2.loc['65세 이상','도심권']:.1f}‰ vs 외곽권 {h2.loc['65세 이상','외곽권']:.1f}‰")
print(f"[H3] 역설 지역 {R['H3']['n_paradox']}/{R['H3']['n_total']}개 구 | r={corr:.2f} | 고령인구 +{old_inc:,} 중 순이동 {old_net:,}")
print(f"[H4] 서울→경기 순유출 {R['H4']['net_total']:,} 중 30~59세 {R['H4']['share_30_59']}% · 65+ {R['H4']['share_65plus']}%")
print(f"[H5] 서울 순이동 2015 {tot[2015]:,} → 2025 {tot[2025]:,}")


# ================= 확장 분석 (analysis.py) =================
import analysis as A

dec = A.decompose(m, 2015, 2025).sort_values("이동효과")
fig, ax = plt.subplots(figsize=(9, 7))
y = np.arange(len(dec))
ax.barh(y, dec["제자리고령화"], color="#B8C2C9", label="제자리 고령화")
ax.barh(y, dec["이동효과"], left=np.where(dec["이동효과"] < 0, 0, dec["제자리고령화"]),
        color=[TEAL if v < 0 else CORAL for v in dec["이동효과"]], label="이동 효과")
ax.set_yticks(y, dec["지역"]); ax.axvline(0, color="#5E6B76", lw=0.8)
ax.set_title("고령인구 비율 변화 분해 (2015→2025, %p)"); ax.legend(frameon=False)
save(fig, "x1_decompose.png")

typ, xcut, ycut = A.typology(m)
fig, ax = plt.subplots(figsize=(8.5, 6))
for k, g in typ.groupby("유형"):
    ax.scatter(g["청년순이동률"], g["고령순이동률"], s=g["고령인구"] / 600, color=A.TYPE_COLOR[k], label=k, alpha=.85, edgecolor="white")
for _, r in typ.iterrows():
    ax.annotate(r["지역"], (r["청년순이동률"], r["고령순이동률"]), fontsize=8, xytext=(4, 3), textcoords="offset points")
ax.axvline(xcut, color="#5E6B76", lw=1); ax.axhline(ycut, color="#5E6B76", lw=1, ls="--")
ax.set_xlabel("20~39세 연평균 순이동률 (‰)"); ax.set_ylabel("65세 이상 연평균 순이동률 (‰)")
ax.set_title("자치구 고령화 4유형 (2016~2025)"); ax.legend(frameon=False, fontsize=8)
save(fig, "x2_typology.png")

pj = A.project_all(m).sort_values("고령비율_2035")
fig, ax = plt.subplots(figsize=(9, 7))
yy = np.arange(len(pj))
ax.barh(yy, pj["고령비율_2035"], color=[NAVY if g == "서울특별시" else CORAL for g in pj["지역"]], label="2035 전망")
ax.scatter(pj["고령비율_2025"], yy, color="white", edgecolor=NAVY, zorder=3, label="2025 실제")
ax.set_yticks(yy, pj["지역"]); ax.axvline(20, color="#5E6B76", ls=":", lw=1)
ax.set_title("2035 고령인구 비율 전망 (Hamilton-Perry, %)"); ax.legend(frameon=False, loc="lower right")
save(fig, "x3_projection.png")

scen = {f"f_old={fo}": A.project_all(m, f_old=fo).set_index("지역")["고령비율_2035"].round(2).to_dict() for fo in (0, 1, 2)}
scen_y = {f"f_young={fy}": A.project_all(m, f_young=fy).set_index("지역")["고령비율_2035"].round(2).to_dict() for fy in (0, 1, 2)}
R["X"] = {"decompose": dec.round(3).to_dict("records"),
          "n_slowed": int((dec["이동효과"] < 0).sum()), "n_accel": int((dec["이동효과"] > 0).sum()),
          "typology": typ.round(2).drop(columns=["lat", "lon"]).to_dict("records"), "x_cut": xcut, "y_cut": round(ycut, 2),
          "projection": pj.round(2).to_dict("records"), "scenario_old": scen, "scenario_young": scen_y}
json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(f"[X] 이동효과 음수 {R['X']['n_slowed']}개 구 / 양수 {R['X']['n_accel']}개 구 | 유형 {typ['유형'].value_counts().to_dict()}")
print(f"[X] 2035 서울 고령비율 {pj.set_index('지역').loc['서울특별시','고령비율_2035']:.1f}%")
