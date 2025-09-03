# Live Conversation Fuzzer Report

## Summary
agent_runner 라이브 퍼즈(확장판): 저장/삭제/요약/토픽·관계/정규화/재시작/TruthMode 검증

Generated: 20250904_083316

## Overall Results
**PASS: ❌**

| Metric | Value | Threshold | Status |
|--------|-------|-----------|--------|
| Evidence Hit Rate | 0.000 | ≥0.98 | ❌ |
| Empty Say Rate | 0.000 | ≤0.01 | ✅ |
| Recall Precision | 0.000 | ≥0.93 | ❌ |
| Normalization Rate | 0.000 | ≥0.95 | ❌ |
| Summary Exposed | False | True | ❌ |
| Restart Recall OK | 0.000 | ≥0.9 | ❌ |

## Run Details
Total Runs: 2
Average Turns: 0.0

## Recommendations

### Issues Found
- Evidence hit rate below threshold - check [SAVE]/[DELETE]/[RECALL] markers
- Recall precision low - check memory retrieval accuracy
- Summary paths not exposed - check snapshot/rolling_summary inclusion
