"""KANT NEXT DevDesk RAG. 이 파일의 빈칸만 작성하세요."""
from qdrant_client import models

import support


def todo(message):
    raise NotImplementedError(message)


# 필수 1. 문서를 저장하고 현행 자료만 검색하기
def prepare_chunks(documents):
    chunks = []
    for document in documents:
        seen = set()
        number = 0
        for paragraph in document["paragraphs"]:
            text = " ".join(paragraph.split())
            if not text or text == "KANT NEXT | 내부 문서" or text in seen:
                continue
            seen.add(text)
            chunk = {key: document[key] for key in ("document_id", "title", "category", "status", "source")}
            chunk.update(chunk_id=f"{document['document_id']}:{number}", text=text)
            chunks.append(chunk)
            number += 1
    # 이유: 한 문단의 절차와 조건을 함께 검색하고, 원문 ID·출처와 청크 ID로 인용 위치를 추적한다.
    return chunks


def build_index(chunks, embedder):
    texts = ["passage: " + row["title"] + "\n" + row["text"] for row in chunks]
    vectors = embedder.encode(texts, normalize_embeddings=True)
    client = support.empty_store(len(vectors[0]))
    points = []
    for i, (row, vector) in enumerate(zip(chunks, vectors, strict=True)):
        point = models.PointStruct(id=i, vector=list(vector), payload=row)
        points.append(point)
    client.upsert(collection_name="devdesk", points=points, wait=True)
    return client


def search(client, embedder, question, category, top_k=2):
    if type(top_k) is not int or not 1 <= top_k <= 5:
        raise ValueError("top_k는 1~5의 정수여야 합니다.")
    vector = embedder.encode(["query: " + question], normalize_embeddings=True)[0]
    scope = models.Filter(must=[
        models.FieldCondition(key="status", match=models.MatchValue(value="current")),
        models.FieldCondition(key="category", match=models.MatchValue(value=category)),
    ])
    hits = client.query_points(collection_name="devdesk", query=list(vector),
                               query_filter=scope, limit=top_k, with_payload=True).points
    return [{**hit.payload, "score": hit.score} for hit in hits]


# 필수 2. 별칭 검색을 개선하고 답변을 비교하기
def rewrite_query(question, aliases):
    rewritten = question
    for alias, formal_name in aliases.items():
        rewritten = rewritten.replace(alias, formal_name)
    return rewritten


def answer_question(question, rows, generate):
    if not rows:
        return {"answer": "확인할 문서가 없습니다.", "citations": [], "needs_human": True}
    context = "\n\n".join(f"[{row['chunk_id']}] {row['text']}" for row in rows)
    reply = support.validate_shape(generate(question, context))
    allowed = {row["chunk_id"] for row in rows}
    if not allowed.issuperset(reply["citations"]):
        raise ValueError("검색하지 않은 출처가 있습니다.")
    if reply["needs_human"] == bool(reply["citations"]):
        raise ValueError("답변에는 출처가 필요하며 담당자 확인에는 출처를 비웁니다.")
    return reply


def make_golden():
    return [
        {
            "question_id": "token-expiry", "question": "임시열쇠의 기본 만료 기간은 얼마인가요?",
            "category": "access", "reference_answer": "API 토큰의 기본 만료 기간은 30일입니다.",
            "relevant_document_ids": ["token"], "required_terms": ["30일"],
        },
        {
            "question_id": "overseas-hours", "question": "해외 지사의 지원 창구는 몇 시에 닫나요?",
            "category": "overseas", "reference_answer": "해외 지사 지원 창구의 운영 시간 자료가 없습니다.",
            "relevant_document_ids": [], "required_terms": [],
        },
    ]


def measure(case, rows, reply):
    expected = set(case["relevant_document_ids"])
    found = {row["document_id"] for row in rows}
    recall = len(expected & found) / len(expected) if expected else None
    answer_ok = (all(term in reply["answer"] for term in case["required_terms"])
                 and not reply["needs_human"]) if expected else reply["needs_human"]
    failure = "없음"
    if expected and recall < 1:
        failure = "검색 누락"
    elif not answer_ok:
        failure = "답변 확인 필요" if expected else "보류 실패"
    # 관측: E5 top-1에서 답이 있는 세 질문은 별칭 변환 전후 모두 같은 정답 문서를 찾았다. 해외 질문은 양쪽 모두 검색 결과가 없었다.
    # 실제 답변도 양쪽 모두 발급처·Python 버전·만료 기간과 인용이 일치했다. 이 네 사례에서는 별칭 변환의 추가 이득이 없었다.
    return {"document_recall": recall, "answer_check": bool(answer_ok), "failure": failure}


# 선택 심화 1. 두 검색 순위를 합쳐 근거를 모으기
def fuse_rankings(rankings, top_k=2):
    # 선택 심화: 문제의 RRF 규칙에 맞춰 직접 작성하세요.
    return todo("검색 순위 목록을 RRF 점수로 합치세요.")


if __name__ == "__main__":
    support.cli(globals())
