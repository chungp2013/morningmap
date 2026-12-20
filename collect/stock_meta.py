"""Short sector groups for the heatmap, and logo handling.

FDR's KRX industry names are long and sometimes misleading (Samsung Electronics is
filed under 통신 및 방송 장비), so the big names get a hand-picked group and the
rest fall back to keyword rules on the industry text.
"""
import base64, io, pathlib

GROUP = {
    # KOSPI
    "005930": "반도체", "005935": "반도체", "000660": "반도체", "009150": "IT부품",
    "373220": "2차전지", "006400": "2차전지",
    "207940": "바이오", "068270": "바이오",
    "005380": "자동차", "000270": "자동차", "012330": "자동차",
    "032830": "금융", "105560": "금융", "055550": "금융", "086790": "금융",
    "028260": "지주·상사", "034730": "지주·상사", "402340": "지주·상사",
    "012450": "방산·에너지", "034020": "방산·에너지",
    # KOSDAQ
    "196170": "바이오", "000250": "바이오", "310210": "바이오", "028300": "바이오",
    "298380": "바이오", "226950": "바이오",
    "247540": "2차전지", "086520": "2차전지",
    "036930": "반도체장비", "222800": "반도체장비", "058470": "반도체장비", "039030": "반도체장비",
    "240810": "반도체장비", "403870": "반도체장비", "031980": "반도체장비", "319660": "반도체장비",
    "277810": "로봇", "108490": "로봇",
    "053800": "SW·기타", "437730": "SW·기타",
    # NASDAQ
    "NVDA": "반도체", "AVGO": "반도체", "MU": "반도체", "AMD": "반도체", "ASML": "반도체",
    "INTC": "반도체", "TXN": "반도체",
    "GOOGL": "인터넷·SW", "GOOG": "인터넷·SW", "MSFT": "인터넷·SW", "META": "인터넷·SW",
    "PLTR": "인터넷·SW", "PANW": "인터넷·SW",
    "AAPL": "하드웨어·통신", "CSCO": "하드웨어·통신", "SPCX": "하드웨어·통신",
    "AMZN": "소비·유통", "WMT": "소비·유통", "COST": "소비·유통", "TSLA": "자동차",
}
RULES = [("반도체", "반도체"), ("전지", "2차전지"), ("의약", "바이오"), ("연구개발", "바이오"),
         ("자동차", "자동차"), ("금융", "금융"), ("보험", "금융"), ("은행", "금융"),
         ("소프트웨어", "SW·기타"), ("Technology", "인터넷·SW"), ("Consumer", "소비·유통")]
# Shorter labels for heatmap tiles (the sheet still shows the full name).
SHORT = {"삼성바이오로직스": "삼성바이오", "한화에어로스페이스": "한화에어로", "두산에너빌리티": "두산에너빌",
         "LG에너지솔루션": "LG엔솔", "레인보우로보틱스": "레인보우", "피에스케이홀딩스": "PSK홀딩스",
         "하나금융지주": "하나금융", "주성엔지니어링": "주성엔지", "이오테크닉스": "이오테크",
         "에이비엘바이오": "ABL바이오", "현대모비스": "현대모비스", "HD현대마린솔루션": "HD마린솔루션"}
# Korean names for US tickers, so "애플" or "엔비디아" finds them in search.
# "display|other search words".
KO = {"AAPL": "애플", "MSFT": "마이크로소프트", "NVDA": "엔비디아", "AMZN": "아마존", "GOOGL": "알파벳 A|구글",
      "GOOG": "알파벳 C|구글", "META": "메타|페이스북", "TSLA": "테슬라", "AVGO": "브로드컴", "NFLX": "넷플릭스",
      "COST": "코스트코", "AMD": "AMD|에이엠디", "PLTR": "팔란티어", "MU": "마이크론", "INTC": "인텔",
      "QCOM": "퀄컴", "ASML": "ASML", "ADBE": "어도비", "CSCO": "시스코", "PEP": "펩시코", "SBUX": "스타벅스",
      "PYPL": "페이팔", "ABNB": "에어비앤비", "BKNG": "부킹홀딩스", "TXN": "텍사스인스트루먼트", "AMGN": "암젠",
      "GILD": "길리어드", "VRTX": "버텍스", "ISRG": "인튜이티브서지컬", "MSTR": "스트래티지|마이크로스트래티지",
      "COIN": "코인베이스", "APP": "앱러빈", "CRWD": "크라우드스트라이크", "PANW": "팔로알토", "WMT": "월마트",
      "TMUS": "티모바일", "ARM": "ARM|암", "SHOP": "쇼피파이", "MELI": "메르카도리브레", "DASH": "도어대시",
      "MDLZ": "몬델리즈", "LRCX": "램리서치", "AMAT": "어플라이드머티리얼즈", "KLAC": "KLA", "MRVL": "마벨",
      "SNPS": "시놉시스", "CDNS": "케이던스", "CMCSA": "컴캐스트", "ADP": "ADP", "INTU": "인튜이트",
      "HON": "하니웰", "LIN": "린데", "ORLY": "오라일리", "MAR": "메리어트", "CEG": "컨스텔레이션에너지",
      "SPCX": "스페이스X", "AZN": "아스트라제네카", "PDD": "PDD|테무", "DDOG": "데이터독", "ZS": "지스케일러",
      "FTNT": "포티넷", "WDAY": "워크데이", "TTD": "트레이드데스크", "ROP": "로퍼", "CTAS": "신타스",
      "MNST": "몬스터베버리지", "KDP": "큐리그닥터페퍼", "KHC": "크래프트하인즈", "EA": "일렉트로닉아츠",
      "TEAM": "아틀라시안", "ADI": "아나로그디바이스", "NXPI": "NXP", "ON": "온세미", "MCHP": "마이크로칩",
      "GFS": "글로벌파운드리스", "CSX": "CSX", "PCAR": "팩카", "FAST": "패스널", "ODFL": "올드도미니언",
      "AXON": "액손", "REGN": "리제네론", "BIIB": "바이오젠", "IDXX": "아이덱스", "DXCM": "덱스콤"}
# Tickers EDGAR does not resolve (checked 2026-12-20): no SEC button for these.
NO_SEC = {"SPCX"}
# Logos that are not a logo (FMP returned a photo).
BAD_LOGO = {"000720.KS"}


def group(code, sec):
    if code in GROUP:
        return GROUP[code]
    for kw, g in RULES:
        if kw in (sec or ""):
            return g
    return "기타"


def logo_uri(path, size=72):
    """Logo as a small PNG data URI, plus whether it is square enough for a tile."""
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    sq = 0.6 <= w / h <= 1.7
    # white-on-transparent logos vanish on a white chip: flag them for a dark chip
    px = [(r, g, b) for r, g, b, a in im.getdata() if a > 40]
    light = bool(px) and sum((r + g + b) / 765 for r, g, b in px) / len(px) > 0.88 and \
        sum(1 for _, _, _, a in im.getdata() if a < 40) > w * h * 0.15
    im.thumbnail((size * 2 if not sq else size, size))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), sq, light
