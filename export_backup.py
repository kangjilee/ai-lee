"""
자동 백업 + 작업 요약 + 1~50 슬롯 회전 + 복구 시스템

이 모듈은 프로젝트의 핵심 파일들을 자동으로 백업하고 관리하는 시스템을 제공합니다.
- 저장 위치: exports/ 
- 파일명: backup-<슬롯2자리>-<YYYYMMDD-HHMM>-<요약50자이내>.zip
- 슬롯: 01~50 순환 (51번째는 01로 덮어쓰기)
- 안전한 복구 및 미리보기 기능
"""

import os
import re
import json
import zipfile
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Union
import glob


def sanitize_summary(text: str) -> str:
    """파일명에 사용할 수 없는 문자 제거 및 50자 제한
    
    Args:
        text: 원본 요약 텍스트
        
    Returns:
        파일명에 안전한 요약 문자열 (최대 50자)
    """
    if not text:
        return "untitled"
    
    # 파일명에 사용할 수 없는 문자 제거
    text = re.sub(r'[<>:"/\\|?*]', '', text)
    # 연속된 공백을 하나로
    text = re.sub(r'\s+', ' ', text).strip()
    
    # 한글 안전하게 50자 제한 (더 의미있는 요약 가능)
    if len(text) > 50:
        text = text[:47] + "..."
    
    return text or "untitled"


def list_existing_backups() -> List[Dict]:
    """exports/ 의 백업 zip을 스캔해서 목록 반환
    
    Returns:
        백업 파일 정보 리스트: [{"name": str, "path": str, "slot": str, 
                                "saved_at": str, "summary": str, "file_count": int}]
        slot과 saved_at 기준으로 정렬됨
    """
    exports_dir = Path("exports")
    if not exports_dir.exists():
        return []
    
    backups = []
    backup_pattern = re.compile(r'backup-(\d{2})-(\d{8}-\d{4})-(.+)\.zip')
    
    for zip_path in exports_dir.glob("backup-*.zip"):
        match = backup_pattern.match(zip_path.name)
        if match:
            slot, datetime_str, summary = match.groups()
            file_count = 0
            
            # zip 내부의 BACKUP.json에서 파일 개수 확인
            try:
                with zipfile.ZipFile(zip_path, 'r') as zf:
                    if 'BACKUP.json' in zf.namelist():
                        backup_info = json.loads(zf.read('BACKUP.json').decode('utf-8'))
                        file_count = backup_info.get('file_count', 0)
                    else:
                        file_count = len(zf.namelist()) - 1  # BACKUP.json 제외
            except Exception:
                file_count = 0
            
            backups.append({
                "name": zip_path.name,
                "path": str(zip_path),
                "slot": slot,
                "saved_at": f"{datetime_str[:4]}-{datetime_str[4:6]}-{datetime_str[6:8]} {datetime_str[9:11]}:{datetime_str[11:13]}",
                "summary": summary.replace('-', ' '),
                "file_count": file_count
            })
    
    # slot 번호와 저장 시간으로 정렬
    backups.sort(key=lambda x: (x['slot'], x['saved_at']))
    return backups


def get_next_slot() -> int:
    """다음 사용할 슬롯 번호 반환
    
    Returns:
        1~50 범위의 다음 슬롯 번호
    """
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


def bump_slot(current: int) -> int:
    """현재 슬롯에서 다음 슬롯으로 증가 (50 다음은 1)
    
    Args:
        current: 현재 슬롯 번호
        
    Returns:
        다음 슬롯 번호 (1~50 순환)
    """
    next_slot = 1 if current >= 50 else current + 1
    
    exports_dir = Path("exports")
    exports_dir.mkdir(exist_ok=True)
    
    slot_file = exports_dir / "NEXT_SLOT"
    slot_file.write_text(str(next_slot))
    
    return next_slot


def create_auto_backup(work_summary: str) -> str:
    """현재 프로젝트를 zip으로 백업 생성
    
    Args:
        work_summary: 작업 요약 (파일명에 포함됨)
        
    Returns:
        생성된 zip 파일의 전체 경로
        
    Raises:
        Exception: 백업 생성 실패 시
    """
    try:
        exports_dir = Path("exports")
        exports_dir.mkdir(exist_ok=True)
        
        slot = get_next_slot()
        timestamp = datetime.now().strftime("%Y%m%d-%H%M")
        safe_summary = sanitize_summary(work_summary)
        
        zip_name = f"backup-{slot:02d}-{timestamp}-{safe_summary}.zip"
        zip_path = exports_dir / zip_name
        
        # 기본 제외 패턴
        exclude_patterns = [
            'exports/**', 'memory/**', 'vault/**', '__pycache__/**',
            '*.sqlite', '.venv/**', '.env', '*.log', '.git/**',
            '*.pyc', '*.pyo', 'node_modules/**', '.DS_Store'
        ]
        
        # 포함할 파일 찾기
        include_patterns = [
            '*.py', '*.js', '*.ts', '*.json', '*.yaml', '*.yml',
            '*.md', '*.txt', '*.sh', '*.bat', '*.toml', '*.cfg',
            '*.ini', '*.conf', 'Dockerfile*', 'requirements*.txt',
            'package.json', 'package-lock.json', '.claude/**',
            'evals/**', 'scripts/**', 'extensions/**'
        ]
        
        project_root = Path(".")
        files_to_backup = []
        
        # 포함 패턴으로 파일 수집
        for pattern in include_patterns:
            for file_path in project_root.glob(pattern):
                if file_path.is_file():
                    # 제외 패턴 확인
                    should_exclude = False
                    for exclude_pattern in exclude_patterns:
                        if file_path.match(exclude_pattern) or str(file_path).replace('\\', '/').startswith(exclude_pattern.replace('/**', '')):
                            should_exclude = True
                            break
                    
                    if not should_exclude:
                        files_to_backup.append(file_path)
        
        # 중요한 루트 파일들도 포함
        root_files = ['STATUS.md', 'RUNLOG.md', 'README.md', 'agent_runner.py', 'runner_min.py']
        for root_file in root_files:
            file_path = project_root / root_file
            if file_path.exists() and file_path not in files_to_backup:
                files_to_backup.append(file_path)
        
        if not files_to_backup:
            raise Exception("백업할 파일이 없습니다. 프로젝트 디렉터리를 확인해주세요.")
        
        # ZIP 파일 생성
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for file_path in files_to_backup:
                arcname = str(file_path).replace('\\', '/')
                zf.write(file_path, arcname)
            
            # BACKUP.json 메타데이터 추가
            backup_info = {
                "slot": f"{slot:02d}",
                "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "summary": work_summary,
                "file_count": len(files_to_backup),
                "root": ".",
                "include_globs": include_patterns,
                "exclude_globs": exclude_patterns
            }
            zf.writestr("BACKUP.json", json.dumps(backup_info, indent=2, ensure_ascii=False))
        
        # INDEX.md 갱신
        _update_index_md()
        
        # 다음 슬롯으로 증가
        bump_slot(slot)
        
        return str(zip_path)
        
    except Exception as e:
        raise Exception(f"백업 생성 실패: {str(e)}")


def preview_backup(slot: int) -> Dict:
    """해당 슬롯의 최신 백업 정보와 파일 목록 미리보기
    
    Args:
        slot: 슬롯 번호 (1~50)
        
    Returns:
        백업 정보 딕셔너리: {"metadata": dict, "file_count": int, "sample_files": list}
        
    Raises:
        Exception: 백업을 찾을 수 없거나 읽기 실패 시
    """
    try:
        backups = list_existing_backups()
        slot_backups = [b for b in backups if b['slot'] == f"{slot:02d}"]
        
        if not slot_backups:
            raise Exception(f"슬롯 {slot:02d}의 백업을 찾을 수 없습니다.")
        
        # 가장 최근 백업 선택
        latest_backup = slot_backups[-1]
        zip_path = Path(latest_backup['path'])
        
        with zipfile.ZipFile(zip_path, 'r') as zf:
            file_list = zf.namelist()
            
            # BACKUP.json 메타데이터 읽기
            metadata = {}
            if 'BACKUP.json' in file_list:
                metadata = json.loads(zf.read('BACKUP.json').decode('utf-8'))
            
            # 파일 목록 샘플 (최대 10개)
            sample_files = [f for f in file_list if f != 'BACKUP.json'][:10]
            
            return {
                "metadata": metadata,
                "file_count": len(file_list) - 1,  # BACKUP.json 제외
                "sample_files": sample_files,
                "zip_name": latest_backup['name'],
                "zip_size": f"{zip_path.stat().st_size / 1024:.1f}KB"
            }
            
    except Exception as e:
        raise Exception(f"슬롯 {slot:02d} 미리보기 실패: {str(e)}")


def compare_backups(a: int, b: int) -> Dict:
    """두 슬롯의 백업 파일 목록 비교
    
    Args:
        a: 첫 번째 슬롯 번호
        b: 두 번째 슬롯 번호
        
    Returns:
        비교 결과: {"slot_a": int, "slot_b": int, "added": int, "removed": int, "common": int}
    """
    try:
        # 각 슬롯의 최신 백업 찾기
        backups = list_existing_backups()
        
        slot_a_backups = [bk for bk in backups if bk['slot'] == f"{a:02d}"]
        slot_b_backups = [bk for bk in backups if bk['slot'] == f"{b:02d}"]
        
        if not slot_a_backups:
            raise Exception(f"슬롯 {a:02d}의 백업을 찾을 수 없습니다.")
        if not slot_b_backups:
            raise Exception(f"슬롯 {b:02d}의 백업을 찾을 수 없습니다.")
        
        # 파일 목록 추출
        def get_files_from_backup(backup_path):
            with zipfile.ZipFile(backup_path, 'r') as zf:
                return set(f for f in zf.namelist() if f != 'BACKUP.json')
        
        files_a = get_files_from_backup(slot_a_backups[-1]['path'])
        files_b = get_files_from_backup(slot_b_backups[-1]['path'])
        
        common = len(files_a & files_b)
        only_in_b = len(files_b - files_a)  # b에만 있음 (added)
        only_in_a = len(files_a - files_b)  # a에만 있음 (removed)
        
        return {
            "slot_a": a,
            "slot_b": b,
            "slot_a_name": slot_a_backups[-1]['name'],
            "slot_b_name": slot_b_backups[-1]['name'],
            "added": only_in_b,
            "removed": only_in_a,
            "common": common,
            "total_a": len(files_a),
            "total_b": len(files_b)
        }
        
    except Exception as e:
        raise Exception(f"슬롯 {a:02d}와 {b:02d} 비교 실패: {str(e)}")


def restore_backup(
    slot: int,
    mode: str = "extract",
    paths: Optional[List[str]] = None,
    safe_dir: str = "workspace/restore"
) -> Dict:
    """백업 복구 실행
    
    Args:
        slot: 슬롯 번호
        mode: "preview" | "extract" | "apply"
        paths: 특정 파일만 복구할 경우 경로 리스트
        safe_dir: extract 모드에서 사용할 안전 디렉터리
        
    Returns:
        복구 결과: {"mode": str, "target_dir": str, "restored_files": int, "note": str}
    """
    try:
        backups = list_existing_backups()
        slot_backups = [b for b in backups if b['slot'] == f"{slot:02d}"]
        
        if not slot_backups:
            raise Exception(f"슬롯 {slot:02d}의 백업을 찾을 수 없습니다.")
        
        latest_backup = slot_backups[-1]
        zip_path = Path(latest_backup['path'])
        
        with zipfile.ZipFile(zip_path, 'r') as zf:
            all_files = [f for f in zf.namelist() if f != 'BACKUP.json']
            
            # 특정 경로만 선택한 경우 필터링
            if paths:
                target_files = []
                for path in paths:
                    matching_files = [f for f in all_files if f.endswith(path) or path in f]
                    target_files.extend(matching_files)
                target_files = list(set(target_files))  # 중복 제거
            else:
                target_files = all_files
            
            if mode == "preview":
                # 미리보기만 반환
                metadata = json.loads(zf.read('BACKUP.json').decode('utf-8')) if 'BACKUP.json' in zf.namelist() else {}
                return {
                    "mode": "preview",
                    "target_dir": "N/A",
                    "restored_files": len(target_files),
                    "note": f"복구 예정 파일: {len(target_files)}개",
                    "metadata": metadata,
                    "sample_files": target_files[:10]
                }
            
            elif mode == "extract":
                # 안전 디렉터리에 추출
                timestamp = datetime.now().strftime("%Y%m%d-%H%M")
                extract_dir = Path(safe_dir) / f"slot-{slot:02d}-{timestamp}"
                extract_dir.mkdir(parents=True, exist_ok=True)
                
                extracted_count = 0
                for file_name in target_files:
                    try:
                        zf.extract(file_name, extract_dir)
                        extracted_count += 1
                    except Exception:
                        continue
                
                return {
                    "mode": "extract",
                    "target_dir": str(extract_dir),
                    "restored_files": extracted_count,
                    "note": f"안전 디렉터리에 {extracted_count}개 파일 추출 완료"
                }
                
            elif mode == "apply":
                # 실제 워킹 디렉터리에 적용
                exclude_patterns = ['exports/**', 'memory/**', 'vault/**']
                
                applied_count = 0
                project_root = Path(".")
                
                for file_name in target_files:
                    # 제외 패턴 확인
                    should_exclude = False
                    for exclude_pattern in exclude_patterns:
                        if file_name.startswith(exclude_pattern.replace('/**', '')):
                            should_exclude = True
                            break
                    
                    if should_exclude:
                        continue
                    
                    try:
                        target_path = project_root / file_name
                        target_path.parent.mkdir(parents=True, exist_ok=True)
                        
                        with zf.open(file_name) as source, open(target_path, 'wb') as target:
                            shutil.copyfileobj(source, target)
                        
                        applied_count += 1
                    except Exception:
                        continue
                
                return {
                    "mode": "apply",
                    "target_dir": str(project_root),
                    "restored_files": applied_count,
                    "note": f"워킹 디렉터리에 {applied_count}개 파일 복구 완료"
                }
            
            else:
                raise Exception(f"지원하지 않는 모드: {mode}")
                
    except Exception as e:
        raise Exception(f"슬롯 {slot:02d} 복구 실패: {str(e)}")


def _update_index_md():
    """exports/INDEX.md 파일을 백업 목록으로 갱신"""
    exports_dir = Path("exports")
    index_file = exports_dir / "INDEX.md"
    
    backups = list_existing_backups()
    
    with open(index_file, 'w', encoding='utf-8') as f:
        f.write("# Backup Index\n\n")
        f.write("| Slot | Saved At           | Message              | FileCount | Name |\n")
        f.write("|------|--------------------|----------------------|-----------|------|\n")
        
        for backup in backups:
            f.write(f"| {backup['slot']} | {backup['saved_at']} | {backup['summary'][:20]} | {backup['file_count']} | {backup['name']} |\n")


if __name__ == "__main__":
    # 간단한 테스트 실행
    print("=== 백업 시스템 테스트 ===")
    
    try:
        # 테스트 백업 생성
        backup_path = create_auto_backup("시스템 테스트")
        print(f"OK 백업 생성 성공: {backup_path}")
        
        # 백업 목록 확인
        backups = list_existing_backups()
        print(f"OK 총 {len(backups)}개 백업 확인")
        
        if backups:
            # 첫 번째 백업 미리보기
            latest_slot = int(backups[-1]['slot'])
            preview = preview_backup(latest_slot)
            print(f"OK 슬롯 {latest_slot:02d} 미리보기: {preview['file_count']}개 파일")
            
    except Exception as e:
        print(f"ERROR 테스트 실패: {e}")