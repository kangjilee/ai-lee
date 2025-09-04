#!/usr/bin/env python3
"""
Enhanced Memory System Smoke Test
3-Layer 메모리 시스템 안정성 및 기능 검증
"""
import sys
import os
import traceback
from pathlib import Path

# 루트 디렉토리 추가
sys.path.insert(0, str(Path(__file__).parent.parent))

def test_import_safety():
    """테스트 1: Import 안전성 (의존 모듈 없어도 실행)"""
    print("=== 테스트 1: Import 안전성 ===")
    try:
        # 3-layer 모듈이 없어도 동작해야 함
        from enhanced_memory_system import create_enhanced_memory
        mem = create_enhanced_memory({})
        print("[OK] Enhanced Memory 생성 성공")
        return True
    except Exception as e:
        print(f"[FAIL] Enhanced Memory 생성 실패: {e}")
        traceback.print_exc()
        return False

def test_sensitive_data_gating():
    """테스트 2: 민감정보 게이팅 (high/medium 자동저장 차단)"""
    print("\n=== 테스트 2: 민감정보 게이팅 ===")
    try:
        from enhanced_memory_system import create_enhanced_memory
        mem = create_enhanced_memory({})
        
        # 고신뢰도여도 민감정보는 차단되어야 함
        text = "제 이름은 김철수이고, 전화번호는 010-1234-5678입니다. 취미는 독서예요."
        extracted = mem.auto_extract_and_save(text, confidence=0.99)
        
        # 결과 검증
        name_blocked = False
        phone_blocked = False
        hobby_saved = False
        
        for item in extracted:
            if "name" in item["key"]:
                name_blocked = not item["auto_saved"]
            elif "phone" in item["key"]:
                phone_blocked = not item["auto_saved"] 
            elif "hobby" in item["key"]:
                hobby_saved = item["auto_saved"]
        
        if name_blocked and phone_blocked and hobby_saved:
            print("[OK] 민감정보 게이팅 정상 (이름/전화 차단, 취미 저장)")
            return True
        else:
            print(f"[FAIL] 민감정보 게이팅 실패: 이름차단={name_blocked}, 전화차단={phone_blocked}, 취미저장={hobby_saved}")
            return False
            
    except Exception as e:
        print(f"[FAIL] 민감정보 게이팅 테스트 실패: {e}")
        traceback.print_exc()
        return False

def test_context_preferences():
    """테스트 3: Preferences 컨텍스트 출력 (플랫 Top-K)"""
    print("\n=== 테스트 3: Preferences 컨텍스트 ===")
    try:
        from enhanced_memory_system import create_enhanced_memory
        mem = create_enhanced_memory({})
        
        # 데이터 저장 (3-Layer 승격되도록)
        mem.remember("user.hobby", "Helldivers 2", True)
        mem.remember("user.son.hobby", "코딩", True)
        
        # 컨텍스트 생성
        context = mem.get_enhanced_context(token_limit=400)
        
        # PREFERENCES 블록 확인
        if "[PREFERENCES]" in context:
            prefs_section = context.split("[PREFERENCES]")[1].split("\n\n")[0]
            lines = [line.strip() for line in prefs_section.split("\n") if line.strip()]
            
            if len(lines) > 0 and ":" in lines[0]:
                print("[OK] PREFERENCES 블록 정상 출력:")
                for line in lines[:3]:  # 상위 3개만 출력
                    print(f"   {line}")
                return True
            else:
                print(f"[FAIL] PREFERENCES 형식 오류: {prefs_section[:100]}")
                return False
        else:
            print("[FAIL] PREFERENCES 블록 없음")
            print(f"컨텍스트: {context[:300]}...")
            return False
            
    except Exception as e:
        print(f"[FAIL] 컨텍스트 테스트 실패: {e}")
        traceback.print_exc()
        return False

def test_delete_evidence():
    """테스트 4: 삭제 Evidence (삭제 전 값 기록)"""
    print("\n=== 테스트 4: 삭제 Evidence ===")
    try:
        from enhanced_memory_system import create_enhanced_memory
        mem = create_enhanced_memory({})
        
        # 저장 후 삭제
        mem.verified_save("test.key", "삭제될값")
        mem.verified_delete("test.key")
        
        # 이벤트 로그에서 삭제 기록 확인
        if hasattr(mem.three_layer, 'search_episodes'):
            episodes = mem.three_layer.search_episodes(kind="delete", limit=5)
            
            delete_found = False
            for ep in episodes:
                if "삭제:" in ep.get("text", "") and "삭제될값" in ep.get("text", ""):
                    delete_found = True
                    break
            
            if delete_found:
                print("[OK] 삭제 Evidence 정상 (삭제된 값 포함)")
                return True
            else:
                print("[FAIL] 삭제 Evidence 없음")
                return False
        else:
            print("[WARN] search_episodes 없음 (Fallback 모드)")
            return True  # Fallback에서는 패스
            
    except Exception as e:
        print(f"[FAIL] 삭제 Evidence 테스트 실패: {e}")
        traceback.print_exc()
        return False

def test_search_integration():
    """테스트 5: 통합 스마트 검색"""
    print("\n=== 테스트 5: 통합 검색 ===")
    try:
        from enhanced_memory_system import create_enhanced_memory
        mem = create_enhanced_memory({})
        
        # 데이터 준비
        mem.verified_save("user.hobby", "Helldivers 2")
        mem.verified_save("user.son.name", "김민수")
        
        # 스마트 검색
        results = mem.smart_search("게임 좋아하는 것")
        
        # 결과 검증
        has_semantic = len(results["semantic_facts"]) > 0
        has_summary = len(results["summary"]) > 10
        
        if has_semantic and has_summary:
            print(f"[OK] 통합 검색 정상: {len(results['semantic_facts'])}개 사실, 요약 {len(results['summary'])}자")
            return True
        else:
            print(f"[FAIL] 통합 검색 부족: 사실={len(results['semantic_facts'])}, 요약={len(results['summary'])}")
            return False
            
    except Exception as e:
        print(f"[FAIL] 통합 검색 테스트 실패: {e}")
        traceback.print_exc()
        return False

def test_conversation_recording():
    """테스트 6: 대화 기록 및 자동 추출"""
    print("\n=== 테스트 6: 대화 기록 ===")
    try:
        from enhanced_memory_system import create_enhanced_memory
        mem = create_enhanced_memory({})
        
        # 대화 기록
        user_msg = "우리 아들이 코딩을 정말 좋아해요. 주말마다 프로그래밍 공부해요."
        assistant_msg = "아들분이 코딩에 관심이 많으시네요!"
        
        extracted = mem.record_conversation_turn(user_msg, assistant_msg)
        
        # 추출 결과 확인
        if len(extracted) > 0:
            auto_saved_count = sum(1 for e in extracted if e.get("auto_saved"))
            print(f"[OK] 대화 기록 정상: {len(extracted)}개 추출, {auto_saved_count}개 자동저장")
            return True
        else:
            print("[FAIL] 대화에서 정보 추출 없음")
            return False
            
    except Exception as e:
        print(f"[FAIL] 대화 기록 테스트 실패: {e}")
        traceback.print_exc()
        return False

def main():
    """전체 스모크 테스트 실행"""
    print("Enhanced Memory System - Smoke Test")
    print("=" * 50)
    
    tests = [
        test_import_safety,
        test_sensitive_data_gating, 
        test_context_preferences,
        test_delete_evidence,
        test_search_integration,
        test_conversation_recording
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"[FAIL] 테스트 예외: {e}")
    
    print("\n" + "=" * 50)
    print(f"테스트 결과: {passed}/{total} 통과 ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("[SUCCESS] 모든 테스트 통과 - Enhanced Memory 시스템 안정화 완료!")
        return 0
    else:
        print("[WARN]  일부 테스트 실패 - 추가 점검 필요")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)