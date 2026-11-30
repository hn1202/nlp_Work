#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零依赖 PDF 文本层解码器（Identity-H + ToUnicode CMap，课件型 PDF）。

背景：workbuddy-pdf CLI 对「1.27考研英语大作文模板（英一英二通用）.pdf」报
"cannot read the input PDF"，本脚本自行完成全链路解码：
  xref 表 -> 页面顺序 -> 字体资源 -> ToUnicode CMap -> 内容流按 Tm/TD 定位 -> 逐页文本。

关键修正：
  1) 用 xref + trailer 精确定位对象，避免在二进制流里误匹配 "N 0 obj"；
  2) 每个文本片段单独记录 (y, x)，按坐标重排，而非按流中出现顺序拼接。
"""
import re
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PDF:
    def __init__(self, path: Path):
        self.data = path.read_bytes()
        self.offsets = {}
        self.trailer = {}
        self._parse_xref()

    # ---------- xref ----------
    def _parse_xref(self):
        d = self.data
        tail = d[-4096:]
        sm = re.findall(rb"startxref\s+(\d+)", d)
        seen = set()
        for s in reversed(sm):
            start = int(s)
            if start in seen or start >= len(d):
                continue
            seen.add(start)
            if self._parse_xref_at(start):
                return
        # 兜底：全文件扫描对象偏移
        for m in re.finditer(rb"(?m)^(\d+)\s+(\d+)\s+obj\b", d):
            self.offsets[int(m.group(1))] = m.start()

    def _parse_xref_at(self, start: int) -> bool:
        d = self.data
        seg = d[start:start + 400000]
        if not re.match(rb"\s*xref", seg):
            return False
        m = re.match(rb"\s*xref\s+(\d+)\s+(\d+)\s*", seg)
        if not m:
            return False
        first = int(m.group(1))
        count = int(m.group(2))
        body = seg[m.end():]
        # 逐条 20 字节定长项（兼容 PDF 1.7 传统 xref）
        pos = 0
        entries = []
        for i in range(count):
            chunk = body[pos:pos + 20]
            em = re.match(rb"\s*(\d{10})\s+(\d{5})\s+([nf])", chunk)
            if not em:
                entries = []
                break
            if em.group(3) == b"n":
                entries.append(int(em.group(1)))
            else:
                entries.append(None)
            pos += 20
        if not entries:
            return False
        for i, off in enumerate(entries):
            if off is not None:
                self.offsets.setdefault(first + i, off)
        # trailer
        tm = re.search(rb"trailer\s*<<(.*?)>>", seg, re.S)
        if tm:
            self.trailer = self._parse_dict(tm.group(1))
        # /Prev 链
        prev = self.trailer.get("Prev")
        if isinstance(prev, int) and prev not in seen_prev(self):
            self._parse_xref_at(prev)
        return True

    def _parse_dict(self, raw: bytes) -> dict:
        out = {}
        for m in re.finditer(rb"/(\w+)\s+(\d+)\s+0\s+R", raw):
            out[m.group(1).decode()] = int(m.group(2))
        for m in re.finditer(rb"/(\w+)\s*<<", raw):
            k = m.group(1).decode()
            out.setdefault(k, None)
        return out

    # ---------- 对象 ----------
    def obj_stream(self, num: int):
        off = self.offsets.get(num)
        if off is None:
            return None
        d = self.data
        seg = d[off:off + 2_000_000]
        sm = re.search(rb"stream\r?\n", seg)
        if not sm:
            return None
        end = seg.find(b"endstream", sm.end())
        raw = seg[sm.end():end if end > 0 else len(seg)]
        try:
            return zlib.decompress(raw)
        except Exception:
            try:
                return zlib.decompressobj().decompress(raw)
            except Exception:
                return None

    def obj_dict(self, num: int) -> bytes:
        off = self.offsets.get(num)
        if off is None:
            return b""
        seg = self.data[off:off + 1500]
        em = re.search(rb"<<(.*?)>>\s*(?:stream|endobj)", seg, re.S)
        return em.group(1) if em else b""


def seen_prev(pdf: "PDF"):
    return set()


def parse_cmap(stream: bytes) -> dict:
    cm = {}
    for blk in re.findall(rb"beginbfchar(.*?)endbfchar", stream, re.S):
        for a, b in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            cm[int(a, 16)] = "".join(
                chr(int(b[i:i + 4], 16)) for i in range(0, len(b), 4))
    for blk in re.findall(rb"beginbfrange(.*?)endbfrange", stream, re.S):
        for a, b, c in re.findall(
                rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            lo, hi, st = int(a, 16), int(b, 16), int(c, 16)
            for k in range(lo, hi + 1):
                cm[k] = chr(st + k - lo)
    return cm


TOKEN = re.compile(
    rb"(?P<tm>(?P<a>[-\d\.]+)\s+(?P<b>[-\d\.]+)\s+(?P<c>[-\d\.]+)\s+(?P<d>[-\d\.]+)\s+"
    rb"(?P<x>[-\d\.]+)\s+(?P<y>[-\d\.]+)\s+Tm)"
    rb"|(?P<font>/(?P<fname>[A-Za-z0-9]+)\s+(?P<fsize>[-\d\.]+)\s+Tf)"
    rb"|(?P<hex><(?P<hexdata>[0-9A-Fa-f]+)>\s*Tj)"
    rb"|(?P<hexarr>\[(?P<arrdata>[^\]]*)\]\s*TJ)"
    rb"|(?P<td>(?P<tdx>[-\d\.]+)\s+(?P<tdy>[-\d\.]+)\s+TD)"
    rb"|(?P<tstar>(?:[-\d\.]+\s+){0,2}T\*)"
)


def hex_to_text(hexdata: bytes, cm) -> str:
    h = hexdata.decode()
    if len(h) % 4:
        h = h.zfill((len(h) // 4 + 1) * 4)
    out = []
    for i in range(0, len(h), 4):
        cid = int(h[i:i + 4], 16)
        if cm and cid in cm:
            out.append(cm[cid])
        else:
            out.append(chr(cid) if 32 <= cid < 0x2E80 else "")
    return "".join(out)


def decode_page(content: bytes, font_res: dict):
    """返回片段列表 [(y, x, text)]。

    坐标必须落在用户空间：TD 在**文本空间**平移，需乘以当前 Tm 的线性变换
    (a,b,c,d)；否则 PowerPoint 导出的 0.05 缩放会让所有片段挤在一起乱序。
    """
    frags = []
    cur_font = None
    # 当前变换矩阵 (a,b,c,d,e,f)
    a = b = c = d = 1.0
    x = y = 0.0
    leading = 0.0
    for m in TOKEN.finditer(content):
        if m.group("font"):
            cur_font = m.group("fname").decode()
            try:
                leading = float(m.group("fsize"))
            except Exception:
                leading = 0.0
        elif m.group("tm"):
            a = float(m.group("a"))
            b = float(m.group("b"))
            c = float(m.group("c"))
            d = float(m.group("d"))
            x = float(m.group("x"))
            y = float(m.group("y"))
        elif m.group("td"):
            tx = float(m.group("tdx"))
            ty = float(m.group("tdy"))
            x += a * tx + b * ty
            y += c * tx + d * ty
        elif m.group("tstar"):
            y += d * leading
            x += 0.0
        elif m.group("hex"):
            t = hex_to_text(m.group("hexdata"), font_res.get(cur_font))
            if t:
                frags.append((y, x, t))
        elif m.group("hexarr"):
            buf = ""
            for h in re.findall(rb"<([0-9A-Fa-f]+)>", m.group("arrdata")):
                buf += hex_to_text(h, font_res.get(cur_font))
            if buf:
                frags.append((y, x, buf))
    return frags


def assemble(frags):
    """按 y 聚行、x 排序拼回文本；同 y 但 x 差距大时视为不同栏。"""
    if not frags:
        return ""
    frags = sorted(frags, key=lambda f: (-f[0], f[1]))
    lines = []
    cur_y = None
    buf = []
    for y, x, t in frags:
        if cur_y is None or abs(y - cur_y) <= 2.5:
            buf.append((x, t))
            cur_y = y if cur_y is None else cur_y
        else:
            lines.append((cur_y, buf))
            buf = [(x, t)]
            cur_y = y
    if buf:
        lines.append((cur_y, buf))

    out = []
    for ly, items in lines:
        items.sort(key=lambda it: it[0])
        # 合并成字符串，段间插入空格
        s = ""
        prev_x = None
        for ix, t in items:
            if prev_x is not None and ix - prev_x > 6:
                s += " "
            s += t
            prev_x = ix + len(t) * 3
        s = re.sub(r"\s{2,}", " ", s).strip()
        if s:
            out.append(s)
    return "\n".join(out)


def main():
    pdf_path = ROOT / "作文" / "1.27考研英语大作文模板（英一英二通用）.pdf"
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:/Users/Hhn/AppData/Local/Temp/pdfread/big27_text.md")
    pdf = PDF(pdf_path)

    # 字体资源名 -> CMap
    font_res = {}
    data = pdf.data
    for m in re.finditer(rb"/(FT\d+)\s+(\d+)\s+0\s+R", data):
        name = m.group(1).decode()
        num = int(m.group(2))
        dic = pdf.obj_dict(num)
        tm = re.search(rb"/ToUnicode\s+(\d+)\s+0\s+R", dic)
        if not tm:
            continue
        st = pdf.obj_stream(int(tm.group(1)))
        if not st:
            continue
        cm = parse_cmap(st)
        if cm:
            font_res[name] = cm

    # 页面顺序
    root = pdf.trailer.get("Root")
    cat = pdf.obj_dict(root) if root else b""
    pm = re.search(rb"/Pages\s+(\d+)\s+0\s+R", cat)
    kids = []
    if pm:
        pnode = pdf.obj_dict(int(pm.group(1)))
        km = re.search(rb"/Kids\s*\[(.*?)\]", pnode, re.S)
        if km:
            kids = [int(x) for x in re.findall(rb"(\d+)\s+0\s+R", km.group(1))]
    if not kids:
        kids = sorted(pdf.offsets)

    pages = []
    for pnum in kids:
        dic = pdf.obj_dict(pnum)
        if b"/Type" not in dic or b"/Page" not in dic:
            continue
        cm_ref = re.search(rb"/Contents\s+(\d+)\s+0\s+R", dic)
        if not cm_ref:
            continue
        content = pdf.obj_stream(int(cm_ref.group(1)))
        if not content:
            continue
        pages.append(assemble(decode_page(content, font_res)))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    body = ["===== PAGE %d =====\n%s" % (i, t) for i, t in enumerate(pages, 1)]
    out_path.write_text("\n\n".join(body), encoding="utf-8")
    sys.stdout.write("pages: %d | chars: %d | out: %s\n" % (
        len(pages), sum(len(p) for p in pages), out_path))


if __name__ == "__main__":
    main()
