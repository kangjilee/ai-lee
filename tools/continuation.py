from typing import List, Dict
import time

SENTINEL = "<EOS>"  # 완결 신호(마지막에만 1회 출력)

def _stitch(prev: str, chunk: str, window: int = 200) -> str:
    """
    간단 중복 제거: prev의 말미와 chunk의 겹침을 완화해 붙임.
    완벽한 LCS는 아니지만, 실제 스트림 이어쓰기에서 중복 억제에 충분.
    """
    if not prev:
        return chunk
    if chunk in prev:
        return ""  # 이미 포함됨
    tail = prev[-window:]
    idx = chunk.find(tail)
    if idx > 0:
        return chunk[idx + len(tail):]
    return chunk

def _needs_more(finish_reason: str | None, text: str) -> bool:
    # 토큰 한도(length)로 끝났거나, EOS가 없거나, 비정상 종료(None)면 더 받기
    if finish_reason == "length":
        return True
    if not text.strip().endswith(SENTINEL):
        return True
    return False

def generate_until_done(client, model: str, messages: List[Dict], *,
                        chunk_tokens: int = 800,
                        max_continuations: int = 6,
                        request_kwargs: Dict | None = None) -> str:
    """
    스트리밍으로 생성 → 끊기면 자동 이어쓰기.
    return: SENTINEL 제거된 최종 텍스트
    """
    request_kwargs = request_kwargs or {}
    acc = ""
    rounds = 0

    # 완결 신호를 안내(중복 방지 규칙 포함)
    sys_tail = (
        "규칙: 최종 완결 시 맨 끝에 한 번만 <EOS> 를 붙여라. "
        "중간에 끊기면 <EOS>를 쓰지 말고, 이후 요청에서 이어서 써라."
    )
    # 이미 시스템/유저 메시지에 규칙이 있으면 중복 추가하지 않음
    if not any(sys_tail in (m.get("content","")) for m in messages):
        messages = messages + [{"role": "system", "content": sys_tail}]

    while rounds <= max_continuations:
        rounds += 1
        finish_reason = None
        chunk_buf = []

        try:
            it = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.2,
                max_tokens=chunk_tokens,
                stream=True,
                **request_kwargs
            )
            for ev in it:
                ch = getattr(ev.choices[0].delta, "content", None)
                if ch:
                    chunk_buf.append(ch)
                # 스트림 마지막 조각에서만 finish_reason이 들어오는 구현도 있음
                finish_reason = getattr(ev.choices[0], "finish_reason", finish_reason)
        except Exception as e:
            # 네트워크/타임아웃 등 비정상 종료 → 이어쓰기
            chunk = f"\n[stream-exception:{e.__class__.__name__}]"
            acc += _stitch(acc, chunk)
            finish_reason = None

        chunk = "".join(chunk_buf)
        acc += _stitch(acc, chunk)

        if not _needs_more(finish_reason, acc):
            break  # <EOS>로 정상 완결

        # 이어쓰기 프롬프트: 겹침 최소화를 위해 말미 앵커만 제공
        anchor = acc[-240:]  # 너무 길게 주지 말 것
        messages = messages + [{
            "role": "user",
            "content": (
                "방금 멈춘 지점 바로 뒤에서 이어서 계속 써라. "
                "이미 쓴 내용은 절대 반복하지 말라. 참고 앵커:\n" + anchor
            )
        }]

    # 최종 정리: SENTINEL 제거
    out = acc.strip()
    if out.endswith(SENTINEL):
        out = out[:-len(SENTINEL)].rstrip()
    return out