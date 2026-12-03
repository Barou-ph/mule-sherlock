"""Read-only investigation queries over one analysis snapshot."""

import re
import unicodedata
from datetime import date

import pandas as pd

from app.data import schemas as S
from app.graph.paths import find_candidate_paths
from app.services.risk_service import account_risk, transaction_records


def _normalize(question):
    folded = unicodedata.normalize("NFKD", question.lower().replace("đ", "d"))
    return "".join(char for char in folded if not unicodedata.combining(char))


def _accounts_mentioned(question, account_ids):
    known = {account_id.casefold(): account_id for account_id in account_ids}
    prose = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", question)
    tokens = re.findall(r"[\w-]+", prose)
    return list(dict.fromkeys(known[token.casefold()] for token in tokens if token.casefold() in known))


def _result(answer, limitation, *, accounts=(), records=(), paths=()):
    return {"answer": answer, "limitations": [limitation], "account_ids": list(accounts),
            "transactions": list(records), "paths": list(paths)}


def _rank(question, tx, analysis, vi, limitation):
    dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", question)
    days = re.search(r"(?:last|past|recent)\s+(\d+)\s+days?|(?<!\d)(\d+)\s+ngay", question)
    recent = re.search(r"\b(?:last|past|recent|cuoi|gan day|qua)\b", question)
    try:
        if dates:
            if len(dates) != 2:
                raise ValueError
            start, end = [pd.Timestamp(date.fromisoformat(value), tz="UTC") for value in dates]
        elif days and recent and not tx[S.TIMESTAMP].dropna().empty:
            count = int(days.group(1) or days.group(2))
            if not 1 <= count <= 366:
                raise ValueError
            end = tx[S.TIMESTAMP].max().normalize()
            start = end - pd.Timedelta(days=count - 1)
        else:
            raise ValueError
        if start > end:
            raise ValueError
        window = tx[(tx[S.TIMESTAMP] >= start) & (tx[S.TIMESTAMP] < end + pd.Timedelta(days=1))]
    except (ValueError, OverflowError):
        return _result("Nhập hai ngày theo YYYY-MM-DD hoặc số ngày cuối từ 1 đến 366." if vi else
                       "Enter two dates as YYYY-MM-DD or request the last 1 to 366 days.", limitation)

    active_ids = set(window[S.SOURCE]) | set(window[S.DESTINATION])
    rows = analysis.scored[analysis.scored.account_id.isin(active_ids)]
    if re.search(r"high.risk|rui ro cao", question):
        rows = rows[rows.risk_level == "HIGH"]
    rows = rows.sort_values(["risk_score", "account_id"], ascending=[False, True]).head(5)
    bounds = f"{start.date()} → {end.date()} (UTC)"
    lines = [f"{row.account_id} · {row.risk_score}/100" +
             (f" · {', '.join(row.flags[:3])}" if row.flags else "") for row in rows.itertuples()]
    heading = (f"{bounds}. Có {len(window):,} giao dịch. Ưu tiên rà soát:" if vi else
               f"{bounds}. {len(window):,} transactions. Review priorities:")
    empty = "Không có tài khoản phù hợp." if vi else "No matching accounts."
    note = ("Khoảng ngày lọc các tài khoản có giao dịch. Điểm rủi ro được tính trên toàn bộ dữ liệu đang phân tích." if vi else
            "The date range filters for account activity. Risk scores use the full dataset under analysis.")
    evidence = []
    for account_id in rows.account_id:
        related = window[(window[S.SOURCE] == account_id) | (window[S.DESTINATION] == account_id)]
        evidence.extend(related.nlargest(2, S.AMOUNT)[S.TRANSACTION_ID])
    return _result("\n".join([heading, *(lines or [empty])]), note, accounts=rows.account_id,
                   records=transaction_records(window, evidence))


def _trace(tx, analysis, ids, vi):
    note = ("Các đường đi biểu thị giao dịch theo thứ tự thời gian. Cần xác minh nguồn tiền qua từng chặng." if vi else
            "Paths show time-ordered transactions. Verify the source of funds at each hop.")
    if len(ids) != 2:
        return _result("Hãy nhập hai mã tài khoản hợp lệ theo thứ tự nguồn → đích." if vi else
                       "Enter two valid account IDs in source → destination order.", note)
    if not analysis.directed:
        return _result("Bộ dữ liệu này thiếu chiều giao dịch để truy vết." if vi else
                       "This dataset lacks the transfer direction needed for tracing.", note, accounts=ids)
    result = find_candidate_paths(tx[tx[S.TIMESTAMP].notna()], *ids, max_paths=3, max_expansions=25000)
    paths = [[hop["transaction_id"] for hop in path["hops"]] for path in result["paths"]]
    title = (f"{ids[0]} → {ids[1]}. Đường đi tìm thấy: {result['path_count']}." if vi else
             f"{ids[0]} → {ids[1]}. Candidate paths found: {result['path_count']}.")
    if result["truncated"]:
        title += " Đã đạt giới hạn tìm kiếm." if vi else " The search reached its limit."
    note += " Tối đa 4 chặng trong 72 giờ cho mỗi đường đi." if vi else " Up to 4 hops within 72 hours per path."
    return _result(title, note, accounts=ids, paths=paths,
                   records=transaction_records(tx, [item for path in paths for item in path]))


def _explain(tx, analysis, account_id, vi, limitation):
    detail = account_risk(account_id, tx, analysis)
    title = (f"Tài khoản {account_id} có điểm ưu tiên {detail['risk_score']}/100." if vi else
             f"Account {account_id} has a review priority score of {detail['risk_score']}/100.")
    lines = [f"{rule['code']} · +{rule['points']:g}" +
             (f" · {', '.join(rule['transaction_ids'][:3])}" if rule['transaction_ids'] else "")
             for rule in detail["rules"][:5]]
    empty = "Chưa có quy tắc nổi bật." if vi else "No prominent rule fired."
    cited = list(dict.fromkeys(tid for rule in detail["rules"][:5] for tid in rule["transaction_ids"][:3]))
    ml = detail["ml"]
    if ml["available"]:
        lines.append(f"Thứ hạng ML: {ml['rank']}/{ml['ranked_accounts']}." if vi else
                     f"ML rank: {ml['rank']}/{ml['ranked_accounts']}.")
    result = _result("\n".join([title, *(lines or [empty])]), limitation, accounts=[account_id],
                     records=transaction_records(tx, cited))
    result["ranking_model_version"] = ml.get("model_version")
    return result


def query_chat(question, language, account_id, tx, analysis):
    normalized = _normalize(question)
    vi = language == "vi" or (language is None and normalized != question.lower())
    limitation = ("Điểm rủi ro dùng để ưu tiên rà soát. Cần đối chiếu bằng chứng trước khi kết luận." if vi else
                  "Risk scores prioritize review. Check the evidence before drawing conclusions.")
    if re.search(r"truy vet|duong di|dong tien tu|trace|candidate path|transaction path", normalized):
        return _trace(tx, analysis, _accounts_mentioned(question, analysis.scores), vi)
    if not account_id and re.search(r"\b(?:\d+\s+(?:ngay|days?)|\d{4}-\d{2}-\d{2})\b", normalized):
        return _rank(normalized, tx, analysis, vi, limitation)
    if re.search(r"vi sao|tai sao|giai thich|explain|why", normalized):
        ids = [account_id] if account_id else _accounts_mentioned(question, analysis.scores)
        if len(ids) == 1:
            return _explain(tx, analysis, ids[0], vi, limitation)
    return None
