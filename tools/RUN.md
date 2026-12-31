# 시세 카드 갱신 절차 (예약 작업용)

1. 저장소 준비
   - `add_repo`로 `islandpeople-sys/market-widgets`를 access="push"로 붙이고, 안내대로 `/home/claude/market-widgets`에 clone한다.
2. 원자료 받기: `mkdir -p /home/claude/mw-raw`
   각 도구의 응답 JSON을 **그대로** 아래 파일 이름으로 저장한다.
   응답이 파일로 저장되면(`_save_result_to_file: true`) 그 파일을 복사하고, 대화에 그대로 나오면 Write로 원문 그대로 쓴다.

   | 파일 | 도구와 인자 |
   |---|---|
   | kr_KOSPI_quote.json | PlayMCP `koreaStock-market_get_index` index=KOSPI mode=quote |
   | kr_KOSPI_hist.json | 같은 도구 index=KOSPI mode=history period=D limit=30 |
   | kr_KOSDAQ_quote.json | 같은 도구 index=KOSDAQ mode=quote |
   | kr_KOSDAQ_hist.json | 같은 도구 index=KOSDAQ mode=history period=D limit=30 |
   | us_GSPC_quote.json | FMP `indexes` endpoint=index-quote symbol=^GSPC |
   | us_IXIC_quote.json | FMP `indexes` endpoint=index-quote symbol=^IXIC |
   | us_DJI_quote.json | FMP `indexes` endpoint=index-quote symbol=^DJI |
   | us_GSPC_hist.json | FMP `indexes` endpoint=index-historical-price-eod-light symbol=^GSPC from_date=(오늘-45일) |
   | us_IXIC_hist.json | 위와 같고 symbol=^IXIC |
   | us_DJI_hist.json | 위와 같고 symbol=^DJI |
   | uw_SOXX.json | Unusual Whales `get_ticker_candles_by_range` ticker=SOXX range=5m interval=1m end_interval=0d session=regular |
   | uw_MU.json | 위와 같고 ticker=MU |
   | uw_ANT.json | 위와 같고 ticker=ANT |

   어떤 도구가 실패하면 그 파일은 만들지 않는다(빌드가 이전 값을 유지한다). 같은 호출을 여러 번 재시도하지 않는다(최대 1회).
3. 빌드: `cd /home/claude/market-widgets && python3 tools/build_data.py /home/claude/mw-raw data.json`
   출력의 가격·등락률이 상식적인지 확인한다.
4. 반영: data.json만 바뀌었으면 커밋하고 push한다.
   `git add data.json && git -c user.name=islandpeople-sys -c user.email=islandpeople-sys@users.noreply.github.com commit -m "data: <시각>" && git push origin main`
   변화가 없으면 커밋하지 않는다. index.html 등 다른 파일은 건드리지 않는다.
5. 보고는 한두 줄(갱신된 항목 수, 실패한 도구). 메시지 전송·알림·노션 작업은 하지 않는다.
