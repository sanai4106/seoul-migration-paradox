# Seoul Migration Paradox — 서울 인구이동의 역설

국민대학교 대학원 AI빅데이터프로그래밍 조별과제

## 폴더 구성
```
raw/            KOSIS 원천 데이터 3개 (다운로드 그대로)
preprocess.py   전처리 → data/*.csv
analysis.py     확장 분석 공용 함수 (고령화 분해 · 4유형 · 2035 전망)
eda.py          가설 5개 + 확장 분석 → figures/*.png, results.json
app.py          Streamlit Data App (10개 화면)
data/           정제 데이터 (앱이 읽는 파일)
figures/        EDA 그래프
```

## 실행 순서
```bash
pip install -r requirements.txt
python preprocess.py      # raw → data
python eda.py             # data → figures, results.json
streamlit run app.py      # 브라우저에서 http://localhost:8501
```
data/ 폴더가 이미 들어 있으므로 앱만 볼 때는 `streamlit run app.py`만 실행하면 됩니다.

## 데이터 출처 (KOSIS)
| 파일 | 통계표 | 작성기관 |
|---|---|---|
| raw/migration_sgg_age.xls | 시군구/성/연령(5세)별 이동자수 (서울 25개 구, 2015~2025) | 국가데이터처 국내인구이동통계 |
| raw/seoul_gg_od.xlsx | 전출지/전입지(시도)/성/연령(5세)별 이동자수 (서울·경기) | 국가데이터처 국내인구이동통계 |
| raw/population_sgg_age.xls | 행정구역(시군구)별/1세별 주민등록인구 (각 연도 12월) | 행정안전부 주민등록인구현황 |

## 주요 정의
- 순이동률(‰) = 순이동 ÷ 해당 연령 인구(12월 주민등록인구) × 1,000
- 연평균 순이동률(‰) = 기간 누적 순이동 ÷ 연평균 인구 ÷ 연수 × 1,000
- 고령인구 비율(%) = 65세 이상 인구 ÷ 전체 인구 × 100
- 이동 역설 지역 = 고령화 변화폭(2015→2025) > 0 이면서 65세 이상 연평균 순이동률 < 0
- 권역: 서울시 5대 생활권. 도심권 = 종로·중구·용산, 외곽권 = 나머지 22개 구
- 자치구 순이동에는 서울 안 다른 구로의 이동이 포함되고, 서울 전체 순이동은 시도 간 이동만 반영됩니다.

## 앱 화면 (10개)
| 화면 | 내용 | 주요 Streamlit 기능 |
|---|---|---|
| 🏠 개요 | KPI 4개, 25개 구 지도, 연도별 추이, 핵심 발견 | st.metric(delta), st.map, st.bar_chart, st.line_chart, st.expander |
| ① 연령별 이동 | H1 연령별 순이동·순이동률, 특정 연도 전입/전출 | st.tabs, st.toggle, st.select_slider, st.multiselect |
| ② 지역별 비교 | H2 도심 vs 외곽, 25개 구 순위, 구별 추이 | st.radio, st.area_chart, plotly |
| ③ 고령화 역설 | H3 사분면, 구별 상세 | plotly scatter, 이중축 |
| ④ 서울↔경기 | H4 양방향 막대, 연도별 누적 면적 | plotly, st.area_chart |
| ⑤ 연도별 변화 | H5 연령×연도 히트맵, 두 연도 비교 | st.pyplot(seaborn), st.line_chart |
| ⭐ 고령화 분해 | 고령인구 비율 변화 = 제자리 고령화 + 이동 효과 | plotly 누적막대, waterfall, st.latex |
| ⭐ 4유형 지도 | 청년×고령 순이동률로 자치구 4유형 분류 (기준선 조정) | st.slider, st.map(color/size), st.column_config |
| ⭐ 2035 시나리오 | Hamilton-Perry 전망 + 이동 강도 시뮬레이터 | st.slider, st.metric, st.bar_chart |
| 📋 자치구 리포트 | 구별 자동 리포트 생성·다운로드 | st.selectbox, st.download_button |

사이드바: 메뉴(radio), 분석 기간(slider), 권역 필터(multiselect), 선택 기간 CSV 다운로드

## 확장 분석 정의
- **고령화 분해**: 이동이 없었다면의 비율 R* = (65+ 인구 − 65+ 순이동) ÷ (전체 인구 − 전체 순이동).
  이동 효과 = 실제 비율 − R*, 제자리 고령화 = R* − 시작 비율. 이동 후 연령 상승·사망은 반영하지 않은 근사.
- **4유형**: x = 20~39세 연평균 순이동률(기준 0‰), y = 65+ 연평균 순이동률(기준 25개 구 평균), 2016~2025.
- **2035 전망**: Hamilton-Perry 법 — 코호트 변화율 P2025(x+10) ÷ P2015(x)를 2025 인구에 적용. 0~9세는 20~44세 대비 비율 고정.
  시나리오는 연령집단 연평균 순이동률 × 10년을 (강도 − 1)만큼 가감. 공식 장래인구추계가 아닌 추세 외삽.
