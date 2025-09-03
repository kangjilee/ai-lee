#!/usr/bin/env python3
"""
Git 오토세이브 with 슬롯 태깅 시스템
- 변경 감지 시 자동 커밋
- slot-01~50 태그 회전
- ZIP 백업과 슬롯 번호 동기화
"""

import os
import sys
import subprocess
from pathlib import Path
from datetime import datetime

def get_next_slot():
    """export_backup과 동일한 슬롯 카운터 사용"""
    exports_dir = Path("exports")
    exports_dir.mkdir(exist_ok=True)
    
    slot_file = exports_dir / "NEXT_SLOT"
    
    if slot_file.exists():
        try:
            slot = int(slot_file.read_text().strip())
            if 1 <= slot <= 50:
                return slot
        except (ValueError, FileNotFoundError):
            pass
    
    # 기본값은 1
    slot_file.write_text("1")
    return 1

def bump_slot(current):
    """슬롯 증가 (50 다음은 1)"""
    next_slot = 1 if current >= 50 else current + 1
    
    exports_dir = Path("exports")
    exports_dir.mkdir(exist_ok=True)
    
    slot_file = exports_dir / "NEXT_SLOT"
    slot_file.write_text(str(next_slot))
    
    return next_slot

def run_git_command(cmd):
    """Git 명령 실행"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return result.returncode == 0, result.stdout.strip(), result.stderr.strip()
    except Exception as e:
        return False, "", str(e)

def has_changes():
    """변경사항 확인"""
    success, stdout, stderr = run_git_command("git status --porcelain")
    return success and len(stdout.strip()) > 0

def create_auto_commit():
    """자동 커밋 생성"""
    if not has_changes():
        print("변경사항 없음 - 커밋 생략")
        return False
    
    # 현재 슬롯 가져오기
    slot = get_next_slot()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    # 변경사항 스테이징
    success, stdout, stderr = run_git_command("git add -A")
    if not success:
        print(f"스테이징 실패: {stderr}")
        return False
    
    # 커밋 메시지 생성
    commit_msg = f"autosave: slot-{slot:02d} {timestamp}"
    
    # 커밋 실행
    success, stdout, stderr = run_git_command(f'git commit -m "{commit_msg}"')
    if not success:
        print(f"커밋 실패: {stderr}")
        return False
    
    print(f"✅ 자동 커밋 완료: {commit_msg}")
    
    # 슬롯 태그 생성 (기존 태그 덮어쓰기)
    tag_name = f"slot-{slot:02d}"
    
    # 기존 태그 삭제 (오류 무시)
    run_git_command(f"git tag -d {tag_name}")
    
    # 새 태그 생성
    success, stdout, stderr = run_git_command(f'git tag {tag_name} -m "Auto slot {slot:02d}: {timestamp}"')
    if success:
        print(f"🏷️ 태그 생성: {tag_name}")
    else:
        print(f"⚠️ 태그 생성 실패: {stderr}")
    
    # 다음 슬롯으로 증가
    next_slot = bump_slot(slot)
    print(f"📍 다음 슬롯: {next_slot:02d}")
    
    return True

def watch_and_save(interval=300):
    """백그라운드 모드 - 주기적 자동저장"""
    import time
    
    print(f"🔄 자동저장 감시 시작 (interval: {interval}초)")
    print("Ctrl+C로 중단")
    
    try:
        while True:
            if has_changes():
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 변경사항 감지")
                create_auto_commit()
            else:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] 변경사항 없음")
            
            time.sleep(interval)
            
    except KeyboardInterrupt:
        print("\n👋 자동저장 감시 중단")

def main():
    """메인 실행"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Git Auto-save with Slot Tagging")
    parser.add_argument("--watch", "-w", action="store_true", 
                       help="백그라운드 감시 모드")
    parser.add_argument("--interval", "-i", type=int, default=300,
                       help="감시 간격 (초, 기본값: 300)")
    parser.add_argument("--status", "-s", action="store_true",
                       help="현재 상태 확인")
    
    args = parser.parse_args()
    
    # Git 저장소 확인
    if not Path('.git').exists():
        print("❌ Git 저장소가 아닙니다")
        return 1
    
    if args.status:
        slot = get_next_slot()
        has_change = has_changes()
        success, tags, _ = run_git_command("git tag --list 'slot-*' --sort=-version:refname")
        recent_tags = tags.split('\n')[:5] if success and tags else []
        
        print("Git Auto-save Status")
        print(f"현재 슬롯: {slot:02d}")
        print(f"변경사항: {'있음' if has_change else '없음'}")
        print(f"최근 태그: {', '.join(recent_tags) if recent_tags else '없음'}")
        return 0
    
    if args.watch:
        watch_and_save(args.interval)
    else:
        # 1회 실행
        success = create_auto_commit()
        return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())