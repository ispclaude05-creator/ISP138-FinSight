"""Draw a statement as a PDF. One paginated table drawer, one style per statement (STYLES), and a separate drawer
for the no-table layout (S15). Layouts are original; none copies a real bank's template."""
import io
import random

from PIL import Image, ImageFilter
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape, letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

LABEL = "SYNTHETIC TEST DATA — NOT A REAL BANK STATEMENT"
T = "/usr/share/fonts/truetype/"   # Debian/Ubuntu: fonts-dejavu fonts-liberation fonts-crosextra-carlito fonts-freefont-ttf
FONTS = {"dejavu": ("dejavu/DejaVuSans.ttf", "dejavu/DejaVuSans-Bold.ttf"),
         "mono": ("dejavu/DejaVuSansMono.ttf", "dejavu/DejaVuSansMono-Bold.ttf"),
         "serif": ("freefont/FreeSerif.ttf", "freefont/FreeSerifBold.ttf"),
         "carlito": ("crosextra/Carlito-Regular.ttf", "crosextra/Carlito-Bold.ttf"),
         "sans": ("freefont/FreeSans.ttf", "freefont/FreeSansBold.ttf")}
for name, (reg, bold) in FONTS.items():
    pdfmetrics.registerFont(TTFont(name, T + reg))
    pdfmetrics.registerFont(TTFont(name + "-b", T + bold))


# ---------- formatting ----------
def group(paise, indian=True):
    whole, dec = divmod(abs(paise), 100)
    s = f"{whole:,}"
    if indian and whole >= 1000:
        head, tail = str(whole)[:-3], str(whole)[-3:]
        parts = []
        while head:
            parts.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(parts + [tail])
    return f"{s}.{dec:02d}"


def money(p, fmt):
    """fmt: plain | western | raw | rs | signed | crdr | paren | trail"""
    neg = p < 0
    n = group(p, fmt != "western")
    if fmt == "raw":
        return ("-" if neg else "") + n.replace(",", "")
    if fmt == "rs":
        return ("-" if neg else "") + "₹" + n
    if fmt == "signed":
        return ("-" if neg else "+") + "₹" + n
    if fmt == "crdr":
        return n + (" Dr" if neg else " Cr")
    if fmt == "paren":
        return f"({n})" if neg else n
    if fmt == "trail":
        return n + ("-" if neg else "+")
    return ("-" if neg else "") + n


def cell(t, i, key, st):
    a = t["amount"]
    if key in ("date", "vdate"):
        return (t["dt"] if key == "date" else t["value_date"]).strftime(st["datefmt"])
    return {"sno": lambda: str(i + 1), "time": lambda: t["dt"].strftime("%H:%M"),
            "narr": lambda: t["narration"], "ref": lambda: t["ref"],
            "debit": lambda: money(-a, st["amt"]) if a < 0 else st.get("empty", ""),
            "credit": lambda: money(a, st["amt"]) if a > 0 else st.get("empty", ""),
            "signed": lambda: money(a, st["amt"]), "abs": lambda: money(abs(a), st["amt"]),
            "drcr": lambda: st.get("marks", ("DR", "CR"))[a > 0], "bal": lambda: money(t["balance"], st["bal"])}[key]()


def wrap(text, font, size, width):
    """Break at spaces, after / and -, and inside a token only when it is wider than the column."""
    out, line = [], ""
    token = ""
    tokens = []
    for ch in text:
        token += ch
        if ch in " /-":
            tokens.append(token)
            token = ""
    for tok in tokens + [token]:
        if pdfmetrics.stringWidth((line + tok).rstrip(), font, size) <= width:
            line += tok
            continue
        if line:
            out.append(line.rstrip())
            line = ""
        while pdfmetrics.stringWidth(tok.rstrip(), font, size) > width:
            n = len(tok)
            while pdfmetrics.stringWidth(tok[:n], font, size) > width:
                n -= 1
            out.append(tok[:n])
            tok = tok[n:]
        line = tok
    return out + [line.rstrip()] if line.strip() or not out else out


# ---------- styles ----------
# cols: (heading, key, width share, align). look: grid | lines | zebra | bare | boxed
WD = [("Date", "date", 11, "l"), ("Narration", "narr", 45, "l"), ("Withdrawal", "debit", 13, "r"), ("Deposit", "credit", 13, "r"), ("Balance", "bal", 15, "r")]
S02 = dict(font="carlito", size=9, page=A4, datefmt="%d-%b-%Y", amt="signed", bal="rs", look="lines", color="#0F766E", header="split", summary="top",
           cols=[("Txn Date", "date", 13, "l"), ("Description", "narr", 52, "l"), ("Amount (₹)", "signed", 16, "r"), ("Closing Balance (₹)", "bal", 19, "r")])
S08 = dict(font="dejavu", size=7.2, page=A4, datefmt="%d %b %Y", amt="plain", bal="rs", look="bare", color="#C2410C", header="centre", summary="top",
           cols=[("Date", "date", 13, "l"), ("Time", "time", 7, "l"), ("Details", "narr", 47, "l"), ("Amount", "abs", 11, "r"), ("Type", "drcr", 6, "c"), ("Balance", "bal", 14, "r")],
           marks=("Dr", "Cr"))
STYLES = {
    "S01": dict(font="sans", size=8.2, page=A4, datefmt="%d/%m/%Y", amt="plain", bal="plain", look="zebra", color="#1E3A8A", header="banner", summary="both", cols=WD),
    "S02": S02,
    "S03": dict(font="mono", size=6.8, page=A4, datefmt="%d-%m-%y", amt="raw", bal="crdr", look="bare", color="#111111", header="passbook", summary="rows",
                carry=True, cols=[("DATE", "date", 9, "l"), ("PARTICULARS", "narr", 41, "l"), ("CHQ/REF NO", "ref", 14, "l"), ("DEBIT", "debit", 11, "r"), ("CREDIT", "credit", 11, "r"), ("BALANCE", "bal", 16, "r")]),
    "S04": dict(font="dejavu", size=7.8, page=landscape(A4), datefmt="%d %B %Y", amt="rs", bal="rs", look="lines", color="#7C2D12", header="split", summary="top",
                cols=[("Transaction Date", "date", 14, "l"), ("Time", "time", 6, "l"), ("Value Date", "vdate", 14, "l"), ("Transaction Details", "narr", 36, "l"), ("Amount", "abs", 11, "r"), ("DR / CR", "drcr", 7, "c"), ("Available Balance", "bal", 13, "r")]),
    "S05": dict(font="carlito", size=7.8, page=A4, datefmt="%d/%m/%y", amt="western", bal="western", look="grid", color="#374151", header="compact", summary="bottom",
                cols=[("Date", "date", 9, "l"), ("Time", "time", 6, "l"), ("Transaction Remarks", "narr", 46, "l"), ("Debit", "debit", 12, "r"), ("Credit", "credit", 12, "r"), ("Balance", "bal", 14, "r")], empty="-"),
    "S06": dict(font="serif", size=8.8, page=letter, datefmt="%d.%m.%Y", amt="plain", bal="paren", look="grid", color="#4C1D95", header="banner", summary="both",
                cols=[("Post Date", "date", 12, "l"), ("Transaction Particulars", "narr", 43, "l"), ("Debit (INR)", "debit", 14, "r"), ("Credit (INR)", "credit", 14, "r"), ("Balance (INR)", "bal", 16, "r")]),
    "S07": dict(font="serif", size=9.4, page=A4, datefmt="%d-%m-%Y", amt="plain", bal="crdr", look="boxed", color="#14532D", header="centre", summary="rows", carry=True,
                cols=[("Sl", "sno", 5, "r"), ("Date", "date", 12, "l"), ("Particulars", "narr", 42, "l"), ("Withdrawals", "debit", 13, "r"), ("Deposits", "credit", 13, "r"), ("Balance", "bal", 16, "r")]),
    "S08": S08,
    # Credit is printed before debit here: a reader that assumes debit-then-credit swaps every sign.
    "S09": dict(font="dejavu", size=6.9, page=A4, datefmt="%Y-%m-%d", amt="plain", bal="plain", look="zebra", color="#0E7490", header="compact", summary="top",
                cols=[("Date", "date", 10, "l"), ("Value Dt", "vdate", 10, "l"), ("Narration", "narr", 41, "l"), ("Deposit (Cr)", "credit", 12, "r"), ("Withdrawal (Dr)", "debit", 13, "r"), ("Balance", "bal", 13, "r")]),
    # No year in the date column.
    "S10": dict(font="carlito", size=9, page=A4, datefmt="%d %b", amt="plain", bal="plain", look="zebra", color="#9D174D", header="split", summary="both",
                cols=[("#", "sno", 5, "r"), ("Date", "date", 8, "l"), ("Payment details", "narr", 47, "l"), ("Money out", "debit", 12, "r"), ("Money in", "credit", 12, "r"), ("Balance", "bal", 13, "r")]),
    "S11": dict(font="sans", size=8.6, page=letter, datefmt="%d-%b-%y", amt="plain", bal="plain", look="lines", color="#7F1D1D", header="banner", summary="bottom", split=True,
                cols=[("Date", "date", 11, "l"), ("Narration", "narr", 30, "l"), ("Ref. No.", "ref", 15, "l"), ("Withdrawal Amt.", "debit", 14, "r"), ("Deposit Amt.", "credit", 13, "r"), ("Closing Balance", "bal", 15, "r")]),
    "S12": dict(font="mono", size=7, page=A4, datefmt="%d/%m/%Y", amt="plain", bal="plain", look="lines", color="#1F2937", header="passbook", summary="top",
                cols=[("TXN DATE", "date", 12, "l"), ("VALUE DT", "vdate", 12, "l"), ("PARTICULARS", "narr", 36, "l"), ("DR AMOUNT", "debit", 13, "r"), ("CR AMOUNT", "credit", 13, "r"), ("BALANCE", "bal", 14, "r")]),
    "S13": S08, "S14": S02,
    "S15": dict(font="sans", size=9, page=A4, datefmt="%A, %d %B %Y", amt="trail", bal="plain", look="cards", color="#5B21B6", header="centre", summary="bottom", cols=[]),
}
MARGIN = 36


class Page:
    """Canvas plus the page furniture every statement shares: header, footer, label, page numbers."""

    def __init__(self, st, meta):
        self.st, self.meta, self.buf = st, meta, io.BytesIO()
        self.W, self.H = st["page"]
        self.c = canvas.Canvas(self.buf, pagesize=st["page"], invariant=1)
        self.c.setTitle(f"{meta['sid']} synthetic test statement")
        self.c.setSubject(LABEL)
        self.c.setAuthor("FinSight test data generator")
        self.n, self.col = 0, HexColor(st["color"])
        self.start()

    def text(self, x, y, s, size=None, bold=False, align="l", color="#111111"):
        f = self.st["font"] + ("-b" if bold else "")
        self.c.setFont(f, size or self.st["size"])
        self.c.setFillColor(HexColor(color) if isinstance(color, str) else color)
        {"l": self.c.drawString, "r": self.c.drawRightString, "c": self.c.drawCentredString}[align](x, y, s)

    def start(self):
        self.n += 1
        W, H, m, st = self.W, self.H, self.meta, self.st
        self.text(MARGIN, 22, LABEL, 7, color="#4B5563")
        self.text(W - MARGIN, 22, {"passbook": f"PAGE NO. {self.n}", "compact": f"{self.n}", "split": f"Page {self.n}"}.get(st["header"], f"Page {self.n} of {m['pages']}"), 7, align="r", color="#555555")
        self.y = H - 40
        if self.n > 1:
            self.text(MARGIN, H - 26, f"{m['bank']} · A/c {m['acct']}", 7, color="#555555")
            self.text(W - MARGIN, H - 26, m["name"], 7, align="r", color="#555555")
            return
        info = [("Account holder", m["name"]), ("Account number", m["acct"]), ("Account type", m["type"]), ("Branch", "Testpur Main (fictional)"),
                ("Statement period", m["period"]), ("Currency", "INR")]
        kind = st["header"]
        if kind == "banner":
            self.c.setFillColor(self.col)
            self.c.rect(0, H - 62, W, 62, stroke=0, fill=1)
            self.text(MARGIN, H - 38, m["bank"], 19, True, color="#FFFFFF")
            self.text(W - MARGIN, H - 36, "Account Statement", 11, align="r", color="#FFFFFF")
            self.y = H - 84
            self.pairs(info, 2)
        elif kind == "split":
            self.text(MARGIN, H - 48, m["bank"], 17, True, color=self.col)
            self.text(MARGIN, H - 62, "e-Statement of account", 9, color="#555555")
            y = H - 42
            for k, v in info:
                self.text(W - 290, y, k, 8, color="#666666")
                self.text(W - MARGIN, y, v, 8, True, "r")
                y -= 12
            self.y = y - 8
        elif kind == "centre":
            self.text(W / 2, H - 50, m["bank"], 18, True, "c", self.col)
            self.text(W / 2, H - 65, "Statement of Account", 10, align="c")
            self.c.setStrokeColor(self.col)
            self.c.line(MARGIN, H - 73, W - MARGIN, H - 73)
            self.y = H - 90
            self.pairs(info, 2)
        elif kind == "compact":
            self.text(MARGIN, H - 42, f"{m['bank']} | Transaction statement", 12, True, color=self.col)
            self.text(MARGIN, H - 56, f"{m['name']}  |  A/c {m['acct']}  |  {m['type']}  |  INR", 8)
            self.text(MARGIN, H - 68, f"Period: {m['period']}", 8)
            self.y = H - 84
        else:   # passbook
            self.text(W / 2, H - 46, m["bank"].upper(), 13, True, "c")
            self.text(W / 2, H - 58, "TESTPUR MAIN (FICTIONAL) - STATEMENT OF ACCOUNT", 8, align="c")
            self.y = H - 78
            self.pairs([(k.upper(), v.upper()) for k, v in info], 1)

    def pairs(self, info, cols):
        size = 8
        step = (self.W - 2 * MARGIN) / cols
        for i, (k, v) in enumerate(info):
            x = MARGIN + (i % cols) * step
            y = self.y - (i // cols) * 13
            self.text(x, y, k, size, color="#555555")
            self.text(x + (105 if cols == 1 else 88), y, v, size, True)
        self.y -= ((len(info) - 1) // cols + 1) * 13 + 6

    def new(self):
        self.c.showPage()
        self.start()

    def summary(self):
        m, bal = self.meta, self.st["bal"]
        items = [("Opening Balance", money(m["opening"], bal)), ("Total Debits", money(m["debits"], "plain")),
                 ("Total Credits", money(m["credits"], "plain")), ("Closing Balance", money(m["closing"], bal))]
        if self.y < 90:
            self.new()
        w = (self.W - 2 * MARGIN) / 4
        self.c.setStrokeColor(self.col)
        self.c.setLineWidth(.6)
        self.c.rect(MARGIN, self.y - 28, 4 * w, 34)
        for i, (k, _) in enumerate(items):
            self.text(MARGIN + i * w + 8, self.y - 5, k, 7.5, color="#555555")
        for i, (_, v) in enumerate(items):
            self.text(MARGIN + i * w + 8, self.y - 20, v, 10, True)
        self.y -= 48

    def end(self):
        self.text(MARGIN, max(self.y - 14, 32), "End of statement. Computer generated for software testing; no signature required.", 7, color="#666666")
        self.c.save()
        return self.buf.getvalue()


def table(p, txns, stats):
    st, c = p.st, p.c
    size, lead = st["size"], st["size"] * 1.25
    total = sum(x[2] for x in st["cols"])
    width = p.W - 2 * MARGIN
    x, geo = MARGIN, []
    for title, key, w, al in st["cols"]:
        geo.append((title, key, x, w / total * width, al))
        x += w / total * width
    p.geo = geo
    grid, pad, bottom = st["look"] in ("grid", "boxed"), 3.2, 44

    def put(g, y, s, bold=False, color="#111111"):
        _, _, gx, gw, al = g
        p.text({"l": gx + 3, "r": gx + gw - 3, "c": gx + gw / 2}[al], y, s, size, bold, al, color)

    def head():
        h = lead + 2 * pad
        if st["look"] in ("zebra", "grid"):
            c.setFillColor(p.col)
            c.rect(MARGIN, p.y - h, width, h, stroke=0, fill=1)
        for g in geo:
            put(g, p.y - pad - size, g[0], True, "#FFFFFF" if st["look"] in ("zebra", "grid") else p.col)
        c.setStrokeColor(p.col)
        c.setLineWidth(.8)
        if st["look"] == "bare" and st["font"] == "mono":
            c.setDash(2, 2)
        c.line(MARGIN, p.y - h, MARGIN + width, p.y - h)
        c.setDash()
        p.y -= h

    def line(cells, shade=False):
        """cells: list of lists of text lines, one per column."""
        h = max(len(x) for x in cells) * lead + 2 * pad
        if shade:
            c.setFillColor(HexColor("#F1F4F9"))
            c.rect(MARGIN, p.y - h, width, h, stroke=0, fill=1)
        for g, ls in zip(geo, cells):
            for k, s in enumerate(ls):
                put(g, p.y - pad - size - k * lead, s)
        c.setStrokeColor(HexColor("#9CA3AF" if grid else "#D1D5DB"))
        c.setLineWidth(.4)
        if grid:
            for g in geo:
                c.rect(g[2], p.y - h, g[3], h)
        elif st["look"] == "lines":
            c.line(MARGIN, p.y - h, MARGIN + width, p.y - h)
        p.y -= h

    def carry(label, bal):
        line([[label] if g[1] == "narr" else [money(bal, st["bal"])] if g[1] == "bal" else [""] for g in geo])

    head()
    if st["summary"] == "rows":
        carry("OPENING BALANCE", p.meta["opening"])
    prev = p.meta["opening"]
    for i, t in enumerate(txns):
        cells = [wrap(cell(t, i, g[1], st), st["font"], size, g[3] - 6) if g[1] == "narr" else [cell(t, i, g[1], st)] for g in geo]
        n = len(cells[[g[1] for g in geo].index("narr")])
        stats["wrapped"] += n > 1
        room = p.y - bottom - (lead + 2 * pad if st.get("carry") else 0)
        if n * lead + 2 * pad > room:
            fit = int((room - 2 * pad) // lead)
            rest = None
            if st.get("split") and n >= 3 and fit >= 1:   # the row starts on this page and its narration ends on the next
                rest = [x[fit:] or [""] if g[1] == "narr" else [""] for g, x in zip(geo, cells)]
                line([x[:fit] for x in cells])
                stats["split_rows"].append(t["id"])
            if st.get("carry"):
                carry("CARRIED FORWARD", prev)
            p.new()
            head()
            if st.get("carry"):
                carry("BROUGHT FORWARD", prev)
            if rest:
                line(rest)
                prev = t["balance"]
                continue
        line(cells, st["look"] == "zebra" and i % 2)
        prev = t["balance"]
    if st["summary"] == "rows":
        carry("CLOSING BALANCE", p.meta["closing"])
    p.y -= 12


def cards(p, txns):
    """S15: no table. Newest first, one date heading per day, two lines per payment, trailing + or -."""
    day = None
    for t in reversed(txns):
        if p.y < 90:
            p.new()
            day = None
        if t["dt"].date() != day:
            day = t["dt"].date()
            p.y -= 6
            p.text(MARGIN, p.y - 10, t["dt"].strftime(p.st["datefmt"]), 10, True, color=p.col)
            p.y -= 18
        p.text(MARGIN + 14, p.y - 9, t["narration"], 9)
        p.text(p.W - MARGIN, p.y - 9, money(t["amount"], "trail"), 10.5, True, "r")
        p.text(MARGIN + 14, p.y - 20, f"{t['dt'].strftime('%I:%M %p')}  ·  Ref {t['ref']}", 7, color="#777777")
        p.text(p.W - MARGIN, p.y - 20, f"Bal {money(t['balance'], 'plain')}", 7, align="r", color="#777777")
        p.y -= 28
    p.y -= 14


def draw(sid, meta, txns):
    """Returns (pdf bytes, stats). Drawn twice so that 'Page x of y' knows y."""
    st, pages = STYLES[sid], "?"
    for _ in range(2):
        stats = {"wrapped": 0, "split_rows": []}
        p = Page(st, {**meta, "pages": pages})
        if st["summary"] in ("top", "both"):
            p.summary()
        cards(p, txns) if st["look"] == "cards" else table(p, txns, stats)
        if st["summary"] in ("bottom", "both"):
            p.summary()
        data = p.end()
        pages = stats["pages"] = p.n
    stats["geo"] = getattr(p, "geo", [])
    return data, stats


# ---------- special OCR versions ----------
def garble(s, R):
    """Typical OCR slips on about one character in 25, plus lost spaces."""
    swap = {"0": "O", "1": "l", "5": "S", "8": "B", "6": "G", "O": "0", "I": "l", "S": "5", ",": ".", "m": "rn", "B": "8", "-": "~"}
    # "00" is never changed: it is what stops a test reference from looking like a real phone number
    keep = {i + k for i in range(len(s) - 1) if s[i:i + 2] == "00" for k in (0, 1)}
    return "".join(ch if i in keep else swap[ch] if ch in swap and R.random() < .07 else "" if ch == " " and R.random() < .04 else ch
                   for i, ch in enumerate(s))


def scan(pdf, sid, rough):
    """Turn the drawn PDF into page images. rough=False: a clean office scan with no text layer. rough=True: a poor
    photocopy with an invisible text layer full of OCR mistakes; the picture is right, the text is not."""
    import pdfplumber
    import pypdfium2
    R = random.Random(sid)
    out = io.BytesIO()
    c = canvas.Canvas(out, invariant=1)
    c.setTitle(f"{sid} synthetic test statement")
    c.setSubject(LABEL)
    doc, words, errors = pypdfium2.PdfDocument(pdf), pdfplumber.open(io.BytesIO(pdf)), 0
    for i in range(len(doc)):
        W, H = doc[i].get_size()
        im = doc[i].render(scale=(105 if rough else 150) / 72).to_pil().convert("L")
        if rough:
            im = im.filter(ImageFilter.GaussianBlur(.55))
        noise = Image.frombytes("L", im.size, R.randbytes(im.size[0] * im.size[1]))
        im = Image.blend(im, noise, .16 if rough else .04)
        im = im.rotate(R.uniform(.5, 1.0) * R.choice((-1, 1)) * (1 if rough else .5), fillcolor=215, resample=Image.Resampling.BICUBIC)
        jpg = io.BytesIO()
        im.save(jpg, "JPEG", quality=38 if rough else 55)
        c.setPageSize((W, H))
        c.drawImage(ImageReader(io.BytesIO(jpg.getvalue())), 0, 0, W, H)
        if rough:
            for w in words.pages[i].extract_words(keep_blank_chars=True, x_tolerance=2):
                g = garble(w["text"], R)
                errors += g != w["text"]
                t = c.beginText(w["x0"], H - w["bottom"] + 2)
                t.setTextRenderMode(3)
                t.setFont("carlito", 8)
                t.textOut(g)
                c.drawText(t)
        c.showPage()
    c.save()
    return out.getvalue(), errors
