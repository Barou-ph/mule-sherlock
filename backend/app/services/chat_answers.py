"""Evidence summaries for the chatbox when the language model is unavailable."""

import re
import unicodedata

from app.services.investigation_engine import DESCRIPTIONS


def _overview(question, evidence, vi):
    if re.search(r"pattern|behavioral|mau hanh vi|tin hieu|dau hieu", question):
        flags = [(code, count) for code, count in evidence["flag_counts"].items()
                 if code != "NO_STRONG_RULE_SIGNAL" and not code.startswith("SOURCE_")]
        flags = sorted(flags, key=lambda item: (-item[1], item[0]))[:5]
        if not flags:
            return "Chưa có tín hiệu nổi bật." if vi else "No prominent rule signals were found."
        lines = [f"{code} ({count:,})" for code, count in flags]
        return ("Các tín hiệu phổ biến theo số tài khoản: " if vi else "Most frequent signals by account count: ") + ", ".join(lines) + "."

    if re.search(r"priorit|top|urgent|highest|workflow|uu tien|diem cao|cao nhat", question):
        ranked = evidence["top_priority_accounts"][:5]
        if not ranked:
            return "Chưa có tài khoản để xếp hạng." if vi else "There are no accounts to rank."
        accounts = ", ".join(f"{row['account_id']} ({row['risk_score']}/100)" for row in ranked)
        if vi:
            return f"Các tài khoản có điểm rà soát cao nhất: {accounts}. Mở từng hồ sơ để xem tín hiệu và đối chiếu giao dịch gốc."
        return f"Accounts with the highest review scores: {accounts}. Open each account to review its signals and check the source transactions."

    if re.search(r"how many|count|total|summar|overview|risk|bao nhieu|so luong|tong|tom tat|rui ro", question):
        counts = {level: evidence[f"{level}_risk_accounts"] for level in ("high", "medium", "low")}
        if vi:
            return (f"Dữ liệu đang hoạt động có {evidence['total_accounts']:,} tài khoản và "
                    f"{evidence['total_transactions']:,} giao dịch. Mức rủi ro cao: {counts['high']:,}, "
                    f"trung bình: {counts['medium']:,}, thấp: {counts['low']:,} tài khoản.")
        return (f"The active dataset has {evidence['total_accounts']:,} accounts and "
                f"{evidence['total_transactions']:,} transactions. Account counts by review priority: "
                f"high {counts['high']:,}, medium {counts['medium']:,}, low {counts['low']:,}.")

    return ("Hãy hỏi về số tài khoản theo mức rủi ro, các tín hiệu phổ biến hoặc tài khoản cần ưu tiên rà soát."
            if vi else "Ask about account counts by risk level, common signals, or accounts to prioritize.")


def _account(question, evidence, vi):
    account = evidence["account"]
    if re.search(r"transaction|behavior|evidence|giao dich|hanh vi|bang chung", question):
        ids = evidence["transaction_ids"][:5]
        if vi:
            answer = (f"Tài khoản {account['account_id']} có {account['transaction_count']:,} giao dịch và "
                      f"{account['counterparties']:,} đối tác.")
        else:
            answer = (f"Account {account['account_id']} has {account['transaction_count']:,} transactions and "
                      f"{account['counterparties']:,} counterparties.")
        if ids:
            label = "Một số mã giao dịch để kiểm tra" if vi else "Sample transaction IDs to review"
            answer += f" {label}: {', '.join(ids)}."
        return answer

    if re.search(r"why|score|priority|prioriti|risk|vi sao|tai sao|diem|uu tien|rui ro", question):
        flags = [code for code in account["flags"] if code != "NO_STRONG_RULE_SIGNAL" and not code.startswith("SOURCE_")]
        if vi:
            score = f"Tài khoản {account['account_id']} có điểm ưu tiên rà soát {account['risk_score']}/100."
            details = f" Tín hiệu đã ghi nhận: {', '.join(flags)}." if flags else " Chưa có tín hiệu nổi bật."
        else:
            score = f"Account {account['account_id']} has a review priority score of {account['risk_score']}/100."
            details = " " + " ".join(DESCRIPTIONS.get(code, code) for code in flags) if flags else " No prominent signals were recorded."
        return score + details

    if re.search(r"next|recommend|steps|de xuat|tiep theo|kiem tra", question):
        return ("Xem phần giải thích điểm rủi ro, kiểm tra giao dịch và đối tác liên quan, rồi đối chiếu với hồ sơ được phép truy cập."
                if vi else "Review the risk explanation, check the related transactions and counterparties, then corroborate with authorized records.")

    return ("Hãy hỏi về điểm rủi ro, giao dịch liên quan hoặc các bước rà soát tài khoản."
            if vi else "Ask about the account's risk score, related transactions, or next review steps.")


def answer_from_data(question: str, evidence: dict, language: str | None) -> dict:
    folded = unicodedata.normalize("NFKD", question.lower()).replace("đ", "d")
    normalized = " ".join("".join(char for char in folded if not unicodedata.combining(char)).split())
    vi = language == "vi" or (language is None and (
        normalized != " ".join(question.lower().split())
        or re.search(r"bao nhieu|tai khoan|rui ro|giao dich|kiem tra", normalized)
    ))
    answer = _account if "account" in evidence else _overview
    return {
        "answer": answer(normalized, evidence, vi),
        "key_findings": [],
        "recommended_actions": [],
        "limitations": ["Câu trả lời dựa trên số liệu và quy tắc rà soát." if vi else "This answer uses dataset metrics and review rules."],
        "model": "dataset",
        "ai_generated": False,
    }
