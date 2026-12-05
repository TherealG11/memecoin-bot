import json, sys, time, urllib.request
out = sys.argv[1]
def get(symbol, interval, start_ms, limit=1000):
    url = f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}&startTime={start_ms}"
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(url, timeout=30))
        except Exception as e:
            time.sleep(2 ** i)
    raise SystemExit("fetch failed")
rows, start = [], 1502928000000  # 17.08.2017
while True:
    k = get("BTCUSDT", "1d", start)
    if not k: break
    rows += k
    if len(k) < 1000: break
    start = k[-1][0] + 86400000
json.dump(rows, open(f"{out}/btc_1d.json", "w"))
h = get("BTCUSDT", "1h", int((time.time() - 10 * 86400) * 1000))
json.dump(h, open(f"{out}/btc_1h.json", "w"))
print(len(rows), "Tageskerzen,", len(h), "Stundenkerzen; letzte Stunde:", time.strftime('%d.%m %H:%M', time.gmtime(h[-1][0]/1000)), "Kurs", h[-1][4])
