"""Copybook CUSTREC: the 64-byte EBCDIC (cp037) account record from Halcyon's core banking system (HCB).

The layout and encodings follow the Chapter 28 integration lab so that the two chapters describe the same
record: zoned-decimal balance with a trailing overpunch sign, a Julian YYDDD update date, and a one-byte
status code whose meaning changed between release v3 (D = dormant, B = deceased) and release v4
(D = deceased, M = dormant). The release did not change the copybook version header, which is the failure
the chapter's contract has to catch.
"""
from __future__ import annotations
import datetime as dt

CP = "cp037"
REC_LEN = 64
LAYOUT = [  # name, offset, length
    ("ACCT_NO", 0, 12), ("CUST_ID", 12, 9), ("SURNAME", 21, 20), ("STATUS", 41, 1), ("ARR_IND", 42, 1),
    ("BAL", 43, 11), ("LAST_UPD", 54, 5), ("VULN", 59, 1), ("FILLER", 60, 4),
]
OVERPUNCH_POS = "{ABCDEFGHI"
OVERPUNCH_NEG = "}JKLMNOPQR"
# Status semantics by release. The logical value is what the analytical store holds.
STATUS_V3 = {"A": "active", "D": "dormant", "B": "deceased", "F": "frozen"}
STATUS_V4 = {"A": "active", "M": "dormant", "D": "deceased", "F": "frozen"}
ENCODE_V3 = {v: k for k, v in STATUS_V3.items()}
ENCODE_V4 = {v: k for k, v in STATUS_V4.items()}


class DecodeError(ValueError):
    """A record that cannot be decoded: it goes to the dead-letter table with this reason."""


def overpunch(pence: int, width: int = 11) -> str:
    digits = f"{abs(pence):0{width}d}"
    return digits[:-1] + (OVERPUNCH_POS if pence >= 0 else OVERPUNCH_NEG)[int(digits[-1])]


def unoverpunch(s: str) -> int:
    if len(s) < 2 or not s[:-1].isdigit():
        raise DecodeError(f"BAL not zoned decimal: {s!r}")
    last = s[-1]
    if last in OVERPUNCH_POS:
        return int(s[:-1] + str(OVERPUNCH_POS.index(last)))
    if last in OVERPUNCH_NEG:
        return -int(s[:-1] + str(OVERPUNCH_NEG.index(last)))
    raise DecodeError(f"BAL overpunch sign invalid: {last!r}")


def julian(d: dt.date) -> str:
    return f"{d.year % 100:02d}{d.timetuple().tm_yday:03d}"


def from_julian(s: str) -> dt.date:
    if len(s) != 5 or not s.isdigit():
        raise DecodeError(f"LAST_UPD not YYDDD: {s!r}")
    yy, ddd = int(s[:2]), int(s[2:])
    if not 1 <= ddd <= 366:
        raise DecodeError(f"LAST_UPD day out of range: {s!r}")
    return dt.date(2000 + yy, 1, 1) + dt.timedelta(days=ddd - 1)


def encode(state: dict, release: str = "v3") -> bytes:
    """Encode a logical account state as the 64-byte record the given HCB release would emit."""
    code = (ENCODE_V4 if release == "v4" else ENCODE_V3)[state["status"]]
    fields = {"ACCT_NO": state["account_ref"], "CUST_ID": state["customer_id"], "SURNAME": state["surname"].upper(),
              "STATUS": code, "ARR_IND": "Y" if state["months_in_arrears"] > 0 else "N",
              "BAL": overpunch(state["balance_pence"]), "LAST_UPD": julian(state["last_updated"]),
              "VULN": "V" if state["vulnerable"] else " ", "FILLER": state.get("filler", "")}
    rec = "".join(fields[n].ljust(ln)[:ln] for n, _, ln in LAYOUT)
    assert len(rec) == REC_LEN
    return rec.encode(CP)


def split(raw: bytes) -> dict:
    """Structural decode only: bytes to named fixed-width text fields. No business meaning is applied."""
    if len(raw) != REC_LEN:
        raise DecodeError(f"record length {len(raw)} != {REC_LEN}")
    text = raw.decode(CP)
    return {n: text[o:o + ln] for n, o, ln in LAYOUT}
