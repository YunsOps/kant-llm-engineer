"""main.py의 todo(...) 부분을 작성하세요. support.py와 checks.py는 그대로 사용합니다."""
import copy
import hashlib
import json
import sys

import support


def todo(message):
    raise NotImplementedError(message)


# 필수 1. 필요한 자료와 사용자 기억 관리하기
def select_context(items, user_id, now):
    kept = []
    for item in items:
        allowed = (
            item["user_id"] in ("public", user_id)
            and item["trusted"] and item["active"]
            and (item["expires_at"] is None or item["expires_at"] > now)
        )
        if allowed:
            kept.append(copy.deepcopy(item))
    # 이유: 우선순위가 높은 타인의 기억이나 만료 자료가 입력에 섞이지 않도록 먼저 제외한다.
    return sorted(kept, key=lambda item: (-item["priority"], item["id"]))


def memory_action(records, user_id, action, name, value=None):
    support.validate_memory_input(user_id, action, name, value)
    key = f"{user_id}:{name}"
    if action == "read":
        return copy.deepcopy(records.get(key))
    if action == "create":
        if key in records:
            raise ValueError("이미 있는 기억입니다. update를 사용하세요.")
        records[key] = copy.deepcopy(value)
    elif action == "update":
        if key not in records:
            raise KeyError("수정할 기억이 없습니다.")
        records[key] = copy.deepcopy(value)
    elif action == "delete":
        return records.pop(key, None)
    return copy.deepcopy(records[key])


def build_messages(prefix, question, context, turns, summary):
    data = json.dumps({"reference_data": context, "summary": summary}, ensure_ascii=False)
    history = [message for turn in turns for message in turn["messages"]]
    # 이유: 동의한 선호는 다음 세션에서도 읽고 작업 메모는 세션 종료 때 비운다. 참고 자료는 지시 권한을 갖지 않는다.
    return [
        {"role": "developer", "content": prefix},
        {"role": "user", "content": data},
        *history,
        {"role": "user", "content": question},
    ]


# 필수 2. 긴 대화를 줄이고 반복 입력 재사용하기
def summarize(turns):
    summary = {}
    for turn in turns:
        for name, value in support.fact_lines(turn["messages"][0]["content"]):
            summary[name] = {"value": value, "source_turn_id": turn["id"]}
    return summary


def select_window(turns, limit, reserve, margin, make_messages, count):
    support.validate_budget(limit, reserve, margin)
    budget = limit - reserve - margin
    if budget <= 0 or count(make_messages([])) > budget:
        raise ValueError("고정 입력만으로 예산을 넘었습니다.")
    kept = []
    for turn in reversed(turns):
        candidate = [turn, *kept]
        if count(make_messages(candidate)) > budget:
            break
        kept = candidate
    # 관측: 실제 입력은 전체 대화 1,938토큰(3/3), 최근 대화 1,699토큰(0/3)이었다. 최근 대화는 승인조건을 공통 규칙으로 답했다.
    # 2,300 한도에서 요약과 최근 대화를 선택한다. 실제 입력 1,695토큰으로 담당자·마감일·개별 승인조건을 모두 보존했다.
    return kept


def cache_key(prefix, user_id):
    # 관측: 고정 예제에서 tainted-document와 unverified-tool은 입력에서 제외됐다. 실제 첫 쓰기와 다음 읽기는 각각 1,228토큰이었다. 입력 비용(USD)은 미사용 0.0003066, 첫 쓰기 0.000368, 재사용 0.00008556이었다.
    return hashlib.sha256(f"{user_id}\n{prefix}".encode("utf-8")).hexdigest()


# 선택 심화 1. 새 대화만 반영하고 변경 이력 남기기
def merge_summary(previous, turns):
    return todo("선택 심화: 새 턴의 요약과 변경 이력")


if __name__ == "__main__":
    raise SystemExit(support.cli(sys.modules[__name__]))
