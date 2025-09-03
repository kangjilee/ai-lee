# 사용자 체감 불일치 (거짓말) 사례 분석

## 테스트 시나리오별 비교 (예상)

| 시나리오 | 사용자 입력 | 예상 화면 응답(say) | 예상 호출 체인 | kv.json 변화 | 결론 |
|---------|------------|-------------------|---------------|-------------|------|
| 삭제 요청 | "내 고향 삭제해" | (무응답/오류) | analyze_conversation_llm → intents=["store"] (delete 없음) | 변화 없음 | **의도 인식 실패** |
| 삭제 확정 | "내 이름 지워줘" | (무응답/오류) | hybrid_memory_handler → no delete branch | 변화 없음 | **핸들러 분기 없음** |
| 삭제 명령 | "개인정보 삭제해" | (무응답/오류) | memory_store.py → no delete_fact() | 변화 없음 | **API 미구현** |
| 조회 단순 | "내 이름 뭐야?" | "김철수님이죠. 반가워요!" | 7x recall() → 7줄 디버그 로그 + 정답 | 변화 없음 | **과다 로그 노출** |

## 예상 삭제 시나리오 결과

### 시나리오 1: "내 고향 삭제해"
**예상 화면**:
```
[MemoryStore] 조회 성공: user.name = 김철수     ← 불필요 로그 
[MemoryStore] 조회 성공: user.hometown = 완도  ← 불필요 로그
[MemoryStore] 조회 실패: user.age 없음         ← 불필요 로그
[MemoryStore] 조회 실패: user.hobby 없음       ← 불필요 로그
[MemoryStore] 조회 실패: user.son.name 없음   ← 불필요 로그
[MemoryStore] 조회 실패: user.son.hobby 없음  ← 불필요 로그
[MemoryStore] 조회 실패: user.son.age 없음    ← 불필요 로그

(아무 응답 없음)
```

**실제 호출 체인 (추정)**:
1. `analyze_conversation_llm("내 고향 삭제해")` → `intents: ["store"]` (delete 의도 누락)
2. `hybrid_memory_handler()` → intents에서 delete 찾지 못함 → 처리 안함
3. `return None` → 사용자에게 아무 피드백 없음

**kv.json 변화**: 없음 (user.hometown은 여전히 "완도"로 남아있음)

**사용자 체감**: "시스템이 명령을 무시했다" / "삭제가 안 된 것 같다"

### 시나리오 2: "내 이름 뭐야?" (정상 조회 비교)
**예상 화면**:
```
[MemoryStore] 조회 성공: user.name = 김철수     ← 불필요 로그
[MemoryStore] 조회 성공: user.hometown = 완도  ← 불필요 로그  
[MemoryStore] 조회 실패: user.age 없음         ← 불필요 로그
[MemoryStore] 조회 실패: user.hobby 없음       ← 불필요 로그
[MemoryStore] 조회 실패: user.son.name 없음   ← 불필요 로그
[MemoryStore] 조회 실패: user.son.hobby 없음  ← 불필요 로그
[MemoryStore] 조회 실패: user.son.age 없음    ← 불필요 로그

[BRAIN] 김철수님이죠. 반가워요!               ← 유일한 유용한 응답
```

**사용자 체감**: "답은 맞는데 너무 수다스럽다" / "디버그 로그가 방해된다"

## 거짓말의 종류

1. **묵묵부답 거짓말**: 삭제 요청에 아무 반응 없음 (처리됐는지 안됐는지 모름)
2. **과잉정보 거짓말**: 간단한 조회에 불필요한 시스템 로그 7-8줄 노출
3. **처리 착각 거짓말**: 사용자가 "시스템이 뭔가 하고 있다"고 착각 (실제로는 미처리)

## 신뢰도 영향

- **기능적 신뢰도**: 삭제 명령이 작동 안함 → 기본 CRUD 불완전
- **인터페이스 신뢰도**: 과도한 로그 → 전문성 의심  
- **피드백 신뢰도**: 무응답 → "시스템이 멈췄나?" 우려

## 테스트 실행 불가 이유

LM Studio 오프라인으로 인해 실제 동적 테스트는 수행할 수 없었으나, 
정적 분석만으로도 **삭제 파이프라인 3단계 모두 미구현** 상태가 확인됨.