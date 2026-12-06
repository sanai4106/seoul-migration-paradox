"""
Seoul Migration Paradox — 데이터 전처리
원천(KOSIS) 3개 파일을 분석용 정제 데이터셋 4개로 변환한다.

입력 (raw/ 폴더)
  raw/migration_sgg_age.xls   시군구/성/연령(5세)별 이동자수 (서울 + 25개 구, 2015~2025)
  raw/seoul_gg_od.xlsx        전출지/전입지(시도)/성/연령(5세)별 이동자수 (서울·경기)
  raw/population_sgg_age.xls  행정구역(시군구)별/1세별 주민등록인구 (각 연도 12월)

출력 (data/ 폴더)
  data/migration.csv   연도 × 지역 × 연령(5세) : 전입, 전출, 순이동, 인구, 순이동률
  data/district.csv    연도 × 자치구 : 고령인구 비율, 65+ 순이동 등
  data/paradox.csv     자치구별 고령화 변화폭 × 65+ 연평균 순이동률 (사분면)
  data/seoul_gg.csv    연도 × 연령(5세) : 서울→경기, 경기→서울, 순이동
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path("raw")
OUT = Path("data")
YEARS = list(range(2015, 2026))
AGE5 = ["0 - 4세", "5 - 9세", "10 - 14세", "15 - 19세", "20 - 24세", "25 - 29세",
        "30 - 34세", "35 - 39세", "40 - 44세", "45 - 49세", "50 - 54세", "55 - 59세",
        "60 - 64세", "65 - 69세", "70 - 74세", "75 - 79세", "80세이상"]
AGE_LABEL = {a: a.replace(" ", "").replace("세이상", "+").replace("세", "") for a in AGE5}  # '0-4', ..., '80+'
OLD = ["65-69", "70-74", "75-79", "80+"]

# 연구계획서의 주요 비교 연령그룹
def age_group(a):
    lo = 80 if a == "80+" else int(a.split("-")[0])
    if lo < 20: return "0~19세"
    if lo < 40: return "20~39세"
    if lo < 60: return "40~59세"
    if lo < 65: return "60~64세"
    return "65세 이상"

# 서울시 5대 생활권 (서울시 도시기본계획) → 도심권 vs 외곽권
ZONE = {
    "도심권": ["종로구", "중구", "용산구"],
    "동북권": ["성동구", "광진구", "동대문구", "중랑구", "성북구", "강북구", "도봉구", "노원구"],
    "서북권": ["은평구", "서대문구", "마포구"],
    "서남권": ["양천구", "강서구", "구로구", "금천구", "영등포구", "동작구", "관악구"],
    "동남권": ["서초구", "강남구", "송파구", "강동구"],
}
GU2ZONE = {g: z for z, gs in ZONE.items() for g in gs}
GU = [g for gs in ZONE.values() for g in gs]


# ---------- 읽기 ----------
def read_kosis(path):
    """KOSIS 엑셀 다운로드 읽기. 진짜 xlsx면 pandas로, 'XML 스프레드시트(.xls)'면 직접 파싱."""
    head = open(path, "rb").read(512)
    if head[:2] == b"PK":
        return pd.read_excel(path, header=None, dtype=object)
    if path.suffix == ".csv":
        return pd.read_csv(path, header=None, dtype=object, encoding="cp949")
    from lxml import etree
    NS = {"ss": "urn:schemas-microsoft-com:office:spreadsheet"}
    SS = "{%s}" % NS["ss"]
    txt = open(path, "rb").read().decode("euc-kr", errors="replace")
    txt = re.sub(r"<\?xml[^>]*\?>", "", txt, count=1)
    root = etree.fromstring(txt.encode("utf-8"), parser=etree.XMLParser(recover=True, huge_tree=True))
    ws = root.findall(".//ss:Worksheet", NS)[0]
    rows = []
    for r in ws.findall(".//ss:Row", NS):
        vals, col = {}, 0
        for c in r.findall("ss:Cell", NS):
            if c.get(SS + "Index"):
                col = int(c.get(SS + "Index")) - 1
            d = c.find("ss:Data", NS)
            vals[col] = d.text if d is not None else None
            col += 1
        rows.append(vals)
    ncol = max(max(v) + 1 for v in rows if v)
    return pd.DataFrame([[v.get(i) for i in range(ncol)] for v in rows], dtype=object)


def header_row(df, first):
    """첫 열 값이 first 인 행을 헤더로 찾아 그 아래를 데이터로 반환."""
    i = df.index[df[0].astype(str).str.strip() == first][0]
    body = df.iloc[i + 1:].copy()
    body.columns = [str(c).strip() for c in df.iloc[i]]
    return body


def year_cols(cols):
    """'2015 년', '2015.12 월' → 2015 (2026.09 같은 월 단위 추가 열은 제외)."""
    m = {}
    for c in cols:
        s = str(c)
        if re.fullmatch(r"\d{4} 년", s):
            m[c] = int(s[:4])
        elif re.fullmatch(r"\d{4}\.12 월", s):
            m[c] = int(s[:4])
    return {c: y for c, y in m.items() if y in YEARS}


# ---------- ① 시군구 연령별 이동 ----------
def load_migration():
    df = header_row(read_kosis(RAW / "migration_sgg_age.xls"), "행정구역(시군구)별")
    yc = year_cols(df.columns)
    df = df[df["연령별"].isin(AGE5 + ["계"])]
    long = df.melt(id_vars=["행정구역(시군구)별", "연령별", "항목"], value_vars=list(yc), var_name="col", value_name="v")
    long["연도"] = long["col"].map(yc)
    long["v"] = pd.to_numeric(long["v"], errors="coerce")
    long["항목"] = long["항목"].str.replace(r"\[.*\]", "", regex=True).map({"총전입": "전입", "총전출": "전출", "순이동": "순이동"})
    wide = long.pivot_table(index=["연도", "행정구역(시군구)별", "연령별"], columns="항목", values="v", aggfunc="sum").reset_index()
    wide = wide.rename(columns={"행정구역(시군구)별": "지역", "연령별": "연령"})
    wide["연령"] = wide["연령"].map(lambda a: AGE_LABEL.get(a, "계"))
    return wide[["연도", "지역", "연령", "전입", "전출", "순이동"]]


# ---------- ③ 주민등록인구 (1세 → 5세 그룹) ----------
def age1_to_5(a):
    a = str(a).strip()
    if a == "계":
        return "계"
    n = int(re.match(r"\d+", a).group())
    if n >= 80:
        return "80+"
    lo = n // 5 * 5
    return f"{lo}-{lo + 4}"


def load_population():
    df = header_row(read_kosis(RAW / "population_sgg_age.xls"), "행정구역(시군구)별")
    yc = year_cols(df.columns)
    long = df.melt(id_vars=["행정구역(시군구)별", "연령별"], value_vars=list(yc), var_name="col", value_name="인구")
    long["연도"] = long["col"].map(yc)
    long["인구"] = pd.to_numeric(long["인구"], errors="coerce")
    long["연령"] = long["연령별"].map(age1_to_5)
    pop = long.groupby(["연도", "행정구역(시군구)별", "연령"], as_index=False)["인구"].sum()
    return pop.rename(columns={"행정구역(시군구)별": "지역"})


# ---------- ② 서울 ↔ 경기 ----------
def load_seoul_gg():
    raw = read_kosis(RAW / "seoul_gg_od.xlsx")
    years = raw.iloc[0].tolist()
    kinds = raw.iloc[1].tolist()
    body = raw.iloc[2:].copy()
    body[[0, 1]] = body[[0, 1]].ffill()
    body = body[(body[0] == "경기도") & (body[1] == "서울특별시") & body[3].isin(AGE5 + ["계"])]
    rec = []
    for _, r in body.iterrows():
        for j in range(4, raw.shape[1]):
            y = int(str(years[j])[:4])
            if y not in YEARS:
                continue
            rec.append((y, r[3], "이동" if str(kinds[j]).startswith("이동자수") else "순이동", pd.to_numeric(r[j])))
    t = pd.DataFrame(rec, columns=["연도", "연령", "k", "v"]).pivot_table(index=["연도", "연령"], columns="k", values="v").reset_index()
    # 전출지=경기, 전입지=서울 행: 이동 = 경기→서울, 순이동 = 서울 기준(경기→서울 − 서울→경기)
    t["경기→서울"] = t["이동"]
    t["서울→경기"] = t["이동"] - t["순이동"]
    t["서울 순이동(대 경기)"] = t["순이동"]
    t["연령"] = t["연령"].map(lambda a: AGE_LABEL.get(a, "계"))
    return t[["연도", "연령", "서울→경기", "경기→서울", "서울 순이동(대 경기)"]]


def main():
    OUT.mkdir(exist_ok=True)
    mig, pop, sg = load_migration(), load_population(), load_seoul_gg()

    # 결합: 연도 × 지역 × 연령
    m = mig.merge(pop, on=["연도", "지역", "연령"], how="left")
    m["순이동률"] = m["순이동"] / m["인구"] * 1000          # ‰ (연말 주민등록인구 기준)
    m["연령그룹"] = m["연령"].map(lambda a: "계" if a == "계" else age_group(a))
    m["권역"] = m["지역"].map(GU2ZONE).fillna("서울 전체")
    m["도심/외곽"] = np.where(m["권역"] == "도심권", "도심권", np.where(m["권역"] == "서울 전체", "서울 전체", "외곽권"))
    assert m.loc[m["연령"] != "계", "인구"].notna().all(), "인구 결합 실패"
    m.to_csv(OUT / "migration.csv", index=False, encoding="utf-8-sig")

    # 자치구 × 연도 요약
    g = m[m["지역"].isin(GU) & (m["연령"] != "계")]
    d = g.groupby(["연도", "지역"]).agg(인구=("인구", "sum"), 순이동=("순이동", "sum")).reset_index()
    old = g[g["연령"].isin(OLD)].groupby(["연도", "지역"]).agg(고령인구=("인구", "sum"), 고령_전입=("전입", "sum"),
                                                              고령_전출=("전출", "sum"), 고령_순이동=("순이동", "sum")).reset_index()
    d = d.merge(old, on=["연도", "지역"])
    d["고령인구비율"] = d["고령인구"] / d["인구"] * 100
    d["고령_순이동률"] = d["고령_순이동"] / d["고령인구"] * 1000
    d["권역"] = d["지역"].map(GU2ZONE)
    d.to_csv(OUT / "district.csv", index=False, encoding="utf-8-sig")

    # 고령화 역설 사분면: 2015→2025 고령화 변화폭 × 65+ 연평균 순이동률
    a, b = d[d["연도"] == 2015].set_index("지역"), d[d["연도"] == 2025].set_index("지역")
    p = pd.DataFrame({
        "권역": a["권역"],
        "고령인구비율_2015": a["고령인구비율"], "고령인구비율_2025": b["고령인구비율"],
        "고령인구_2015": a["고령인구"], "고령인구_2025": b["고령인구"],
    })
    p["고령화변화폭"] = p["고령인구비율_2025"] - p["고령인구비율_2015"]
    cum = d.groupby("지역").agg(고령_누적순이동=("고령_순이동", "sum"), 고령인구_평균=("고령인구", "mean"))
    p = p.join(cum)
    p["고령_연평균순이동률"] = p["고령_누적순이동"] / p["고령인구_평균"] / len(YEARS) * 1000
    p["고령인구증가"] = p["고령인구_2025"] - p["고령인구_2015"]
    p["이동역설지역"] = (p["고령화변화폭"] > 0) & (p["고령_연평균순이동률"] < 0)
    p.reset_index().rename(columns={"index": "지역"}).to_csv(OUT / "paradox.csv", index=False, encoding="utf-8-sig")

    sg.to_csv(OUT / "seoul_gg.csv", index=False, encoding="utf-8-sig")
    print(f"migration {len(m):,}행 · district {len(d)}행 · paradox {len(p)}개 구 · seoul_gg {len(sg)}행 저장 완료")


if __name__ == "__main__":
    main()
