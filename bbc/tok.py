#!/usr/bin/env python3
"""Tokenise a BBC BASIC (BASIC II) listing into a program file the BBC can LOAD or CHAIN: the other half of detok.py.

    tok.py LISTING OUT

LISTING is plain text, one numbered line a line (as detok.py prints it, or a listing typed from a magazine).  The rules are the
BASIC II ROM's tokeniser: keywords anywhere outside strings (longest match), a "conditional" keyword followed by a letter or digit is part
of a name, PAGE / PTR / TIME / LOMEM / HIMEM get the statement token at the start of a statement, PROC / FN names are copied, line numbers
after GOTO / GOSUB / RESTORE / THEN / ELSE / TRACE (and commas after them) become &8D tokens, and REM, DATA and * commands keep the rest of
the line as text.  \\xNN in the listing is one byte (detok.py writes teletext codes in strings that way).

Used to run a magazine type-in, read from a listing, on a headless BBC (bbc/beebjit_check.py) as the reference for a port.
"""
import re
import sys

# keyword: (token, flags).  Flags as in the ROM: 1 conditional, 2 middle of statement, 4 start of statement, 8 FN/PROC name follows,
# 16 line numbers follow, 32 rest of line is text, 64 pseudo-variable (+&40 at the start of a statement).
KW = {
    "AND": (0x80, 0), "ABS": (0x94, 0), "ACS": (0x95, 0), "ADVAL": (0x96, 0), "ASC": (0x97, 0), "ASN": (0x98, 0), "ATN": (0x99, 0),
    "AUTO": (0xC6, 16), "BGET": (0x9A, 1), "BPUT": (0xD5, 3), "COLOUR": (0xFB, 2), "CALL": (0xD6, 2), "CHAIN": (0xD7, 2),
    "CHR$": (0xBD, 0), "CLEAR": (0xD8, 1), "CLOSE": (0xD9, 3), "CLG": (0xDA, 1), "CLS": (0xDB, 1), "COS": (0x9B, 0),
    "COUNT": (0x9C, 1), "DATA": (0xDC, 32), "DEG": (0x9D, 0), "DEF": (0xDD, 0), "DELETE": (0xC7, 16), "DIV": (0x81, 0),
    "DIM": (0xDE, 2), "DRAW": (0xDF, 2), "ENDPROC": (0xE1, 1), "END": (0xE0, 1), "ENVELOPE": (0xE2, 2), "ELSE": (0x8B, 20),
    "EVAL": (0xA0, 0), "ERL": (0x9E, 1), "ERROR": (0x85, 4), "EOF": (0xC5, 1), "EOR": (0x82, 0), "ERR": (0x9F, 1),
    "EXP": (0xA1, 0), "EXT": (0xA2, 1), "FOR": (0xE3, 2), "FALSE": (0xA3, 1), "FN": (0xA4, 8), "GOTO": (0xE5, 18),
    "GET$": (0xBE, 0), "GET": (0xA5, 0), "GOSUB": (0xE4, 18), "GCOL": (0xE6, 2), "HIMEM": (0x93, 67), "INPUT": (0xE8, 2),
    "IF": (0xE7, 2), "INKEY$": (0xBF, 0), "INKEY": (0xA6, 0), "INT": (0xA8, 0), "INSTR(": (0xA7, 0), "LIST": (0xC9, 16),
    "LINE": (0x86, 0), "LOAD": (0xC8, 2), "LOMEM": (0x92, 67), "LOCAL": (0xEA, 2), "LEFT$(": (0xC0, 0), "LEN": (0xA9, 0),
    "LET": (0xE9, 4), "LOG": (0xAB, 0), "LN": (0xAA, 0), "MID$(": (0xC1, 0), "MODE": (0xEB, 2), "MOD": (0x83, 0),
    "MOVE": (0xEC, 2), "NEXT": (0xED, 2), "NEW": (0xCA, 1), "NOT": (0xAC, 0), "OLD": (0xCB, 1), "ON": (0xEE, 2),
    "OFF": (0x87, 0), "OR": (0x84, 0), "OPENIN": (0x8E, 0), "OPENOUT": (0xAE, 0), "OPENUP": (0xAD, 0), "OSCLI": (0xFF, 2),
    "PRINT": (0xF1, 2), "PAGE": (0x90, 67), "PTR": (0x8F, 67), "PI": (0xAF, 1), "PLOT": (0xF0, 2), "POINT(": (0xB0, 0),
    "PROC": (0xF2, 10), "POS": (0xB1, 1), "RETURN": (0xF8, 1), "REPEAT": (0xF5, 0), "REPORT": (0xF6, 1), "READ": (0xF3, 2),
    "REM": (0xF4, 32), "RUN": (0xF9, 1), "RAD": (0xB2, 0), "RESTORE": (0xF7, 18), "RIGHT$(": (0xC2, 0), "RND": (0xB3, 1),
    "RENUMBER": (0xCC, 16), "STEP": (0x88, 0), "SAVE": (0xCD, 2), "SGN": (0xB4, 0), "SIN": (0xB5, 0), "SQR": (0xB6, 0),
    "SPC": (0x89, 0), "STR$": (0xC3, 0), "STRING$(": (0xC4, 0), "SOUND": (0xD4, 2), "STOP": (0xFA, 1), "TAN": (0xB7, 0),
    "THEN": (0x8C, 20), "TO": (0xB8, 0), "TAB(": (0x8A, 0), "TRACE": (0xFC, 18), "TIME": (0x91, 67), "TRUE": (0xB9, 1),
    "UNTIL": (0xFD, 2), "USR": (0xBA, 0), "VDU": (0xEF, 2), "VAL": (0xBB, 0), "VPOS": (0xBC, 1), "WIDTH": (0xFE, 2),
}
BYNAME = sorted(KW, key=len, reverse=True)


def alnum(c):
    return c.isascii() and (c.isalnum() or c == '_')


def unescape(s):
    return re.sub(r'\\x([0-9a-fA-F]{2})', lambda m: chr(int(m.group(1), 16)), s)


def encode_lineno(n):
    lo, hi = n & 0xFF, n >> 8
    return bytes([0x8D, ((lo & 0xC0) >> 2 | (hi & 0xC0) >> 4) ^ 0x54, (lo & 0x3F) | 0x40, (hi & 0x3F) | 0x40])


def tokenise_line(text):
    out, i, start, linenum = bytearray(), 0, True, False
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = text.find('"', i + 1)
            j = n if j < 0 else j + 1
            out += text[i:j].encode('latin-1'); i = j; continue
        if c == ':':
            out.append(0x3A); i += 1; start, linenum = True, False; continue
        if c == ',' or c == ' ':
            out.append(ord(c)); i += 1; continue
        if c == '*' and start:
            out += text[i:].encode('latin-1'); break
        if c.isdigit() or c == '.':
            j = i
            while j < n and (text[j].isdigit() or text[j] == '.'):
                j += 1
            if linenum and c != '.' and text[i:j].isdigit():
                out += encode_lineno(int(text[i:j]))
            else:
                out += text[i:j].encode('latin-1'); linenum = False
            i = j; continue
        if c == '&':
            j = i + 1
            while j < n and text[j] in '0123456789ABCDEFabcdef':
                j += 1
            out += text[i:j].encode('latin-1'); i = j; start, linenum = False, False; continue
        if c.isalpha():
            kw = next((k for k in BYNAME if text.startswith(k, i)), None)
            if kw is not None:
                tok, fl = KW[kw]
                after = i + len(kw)
                if fl & 1 and after < n and alnum(text[after]):
                    kw = None
            if kw is None:
                j = i
                while j < n and alnum(text[j]):
                    j += 1
                out += text[i:j].encode('latin-1'); i = j; start, linenum = False, False; continue
            if fl & 64 and start:
                tok += 0x40
            out.append(tok); i = after
            if fl & 8:
                j = i
                while j < n and alnum(text[j]):
                    j += 1
                out += text[i:j].encode('latin-1'); i = j
            if fl & 32:
                out += text[i:].encode('latin-1'); break
            if fl & 16:
                linenum = True
            if fl & 2:
                start = False
            if fl & 4:
                start = True
            continue
        out += c.encode('latin-1'); i += 1; start, linenum = False, False
    return bytes(out)


def tokenise(listing):
    prog = bytearray()
    for raw in listing.splitlines():
        if not raw.strip():
            continue
        m = re.match(r'\s*(\d+)\s?(.*)$', raw)
        if not m:
            raise ValueError('no line number: %r' % raw)
        body = tokenise_line(unescape(m.group(2)))
        num = int(m.group(1))
        if len(body) + 4 > 255:
            raise ValueError('line %d too long' % num)
        prog += bytes([0x0D, num >> 8, num & 0xFF, len(body) + 4]) + body
    return bytes(prog + b'\x0d\xff')


if __name__ == '__main__':
    open(sys.argv[2], 'wb').write(tokenise(open(sys.argv[1], encoding='latin-1').read()))
