"""환율스퀘어 데이터 업데이트 스크립트

ECB(유럽중앙은행) 일별 기준환율을 받아 8개 통화의 '통화 강도'를 계산하고
docs/data.js 와 docs/data.json 으로 저장한다. 외부 라이브러리 없이 표준 라이브러리만 사용.

원리
  s_c        = ln(통화 c 1단위의 EUR 가치)
  strength_c = s_c - mean(s_all)          # 8개 통화 평균 대비 강도
  어떤 통화쌍 A/B (A 1단위당 B 개수) = exp(strength_A - strength_B)
  -> USD/KRW = USD/X * X/KRW 항등식이 모든 X 에 대해 정확히 성립한다.

사용법
  python update.py                  # 인터넷에서 ECB 데이터 받기
  python update.py --zip 파일.zip    # 받아둔 eurofxref-hist.zip 사용
"""
import argparse
import csv
import io
import json
import math
import os
import sys
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone

ECB_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
CURRENCIES = ["USD", "KRW", "EUR", "JPY", "GBP", "CNY", "AUD", "MXN"]
START_DATE = "2006-01-01"  # CNY 가 ECB 에 안정적으로 들어온 이후
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "docs")
KST = timezone(timedelta(hours=9))


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "fx-square/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def parse_ecb(zip_bytes: bytes):
    """ECB CSV -> [(date, {ccy: units per EUR})] (날짜 오름차순)"""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        text = z.read(name).decode("utf-8-sig")
    rows = []
    reader = csv.DictReader(io.StringIO(text))
    for rec in reader:
        rec = {(k or "").strip(): (v or "").strip() for k, v in rec.items()}
        d = rec.get("Date")
        if not d or d < START_DATE:
            continue
        rates = {}
        ok = True
        for c in CURRENCIES:
            if c == "EUR":
                rates[c] = 1.0
                continue
            v = rec.get(c, "")
            try:
                rates[c] = float(v)
            except ValueError:
                ok = False
                break
            if rates[c] <= 0:
                ok = False
                break
        if ok:
            rows.append((d, rates))
    rows.sort(key=lambda x: x[0])
    return rows


def compute(rows):
    dates, strength = [], {c: [] for c in CURRENCIES}
    for d, rates in rows:
        s = {c: -math.log(rates[c]) for c in CURRENCIES}  # EUR per 1 unit
        m = sum(s.values()) / len(s)
        dates.append(d)
        for c in CURRENCIES:
            strength[c].append(s[c] - m)
    return dates, strength


def validate(rows, strength):
    """분해 항등식 검증: exp(str_USD - str_KRW) 가 ECB 크로스 USD/KRW 와 일치해야 한다."""
    worst = 0.0
    for i in range(max(0, len(rows) - 500), len(rows)):
        _, r = rows[i]
        ecb_cross = r["KRW"] / r["USD"]
        ours = math.exp(strength["USD"][i] - strength["KRW"][i])
        worst = max(worst, abs(ours / ecb_cross - 1))
        for x in ["EUR", "JPY", "GBP", "CNY", "AUD", "MXN"]:
            prod = math.exp(strength["USD"][i] - strength[x][i]) * math.exp(strength[x][i] - strength["KRW"][i])
            worst = max(worst, abs(prod / ecb_cross - 1))
    if worst > 1e-6:
        raise SystemExit(f"검증 실패: 항등식 오차 {worst:.2e}")
    return worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", help="받아둔 eurofxref-hist.zip 경로")
    args = ap.parse_args()

    raw = open(args.zip, "rb").read() if args.zip else download(ECB_URL)
    rows = parse_ecb(raw)
    if len(rows) < 300:
        raise SystemExit(f"데이터가 너무 적습니다: {len(rows)}행")
    dates, strength = compute(rows)
    err = validate(rows, strength)

    data = {
        "meta": {
            "updated_kst": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
            "last_date": dates[-1],
            "first_date": dates[0],
            "source": "ECB euro foreign exchange reference rates",
            "currencies": CURRENCIES,
            "identity_error": err,
        },
        "dates": dates,
        "strength": {c: [round(v, 6) for v in strength[c]] for c in CURRENCIES},
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    js = json.dumps(data, separators=(",", ":"))
    with open(os.path.join(OUT_DIR, "data.json"), "w", encoding="utf-8") as f:
        f.write(js)
    with open(os.path.join(OUT_DIR, "data.js"), "w", encoding="utf-8") as f:
        f.write("window.FX_DATA=" + js + ";\n")

    last = rows[-1][1]
    print(f"완료: {dates[0]} ~ {dates[-1]} ({len(dates)}일), 항등식 오차 {err:.1e}")
    print(f"최신 USD/KRW = {last['KRW'] / last['USD']:.2f}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa
        print("오류:", e, file=sys.stderr)
        sys.exit(1)
