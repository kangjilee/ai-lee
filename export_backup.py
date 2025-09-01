#!/usr/bin/env python3
"""
AI-LEE Backup Export System
Creates backup archives in exports/ directory with timestamp
"""

import os
import sys
import zipfile
import shutil
from datetime import datetime
from pathlib import Path

class BackupExporter:
    def __init__(self, verbose=True):
        self.verbose = verbose
        self.timestamp = datetime.now().strftime('%Y%m%d-%H%M')
        self.backup_name = f"backup-{self.timestamp}.zip"
        self.backup_path = os.path.join('exports', self.backup_name)
        
    def log(self, message, level="INFO"):
        if self.verbose:
            timestamp = datetime.now().strftime('%H:%M:%S')
            print(f"[{timestamp}] {level}: {message}")
    
    def ensure_exports_dir(self):
        """Ensure exports directory exists"""
        if not os.path.exists('exports'):
            os.makedirs('exports')
            self.log("Created exports directory")
    
    def get_files_to_backup(self):
        """Get list of files and directories to backup"""
        backup_items = []
        
        # Core files
        core_files = [
            'STATUS.md',
            'RUNLOG.md', 
            'CHANGELOG.md',
            'tasks.json',
            'agent_runner.py'
        ]
        
        for file in core_files:
            if os.path.exists(file):
                backup_items.append(file)
        
        # Directories to backup
        directories = [
            'workspace',
            'memory',
            'vault', 
            'prompts',
            'extensions',
            'evals',
            'scripts'
        ]
        
        for directory in directories:
            if os.path.exists(directory):
                # Add all files in directory
                for root, dirs, files in os.walk(directory):
                    for file in files:
                        file_path = os.path.join(root, file)
                        backup_items.append(file_path)
        
        return backup_items
    
    def create_backup(self):
        """Create the backup zip file"""
        self.log("Starting backup creation...")
        
        self.ensure_exports_dir()
        files_to_backup = self.get_files_to_backup()
        
        if not files_to_backup:
            self.log("No files found to backup", "ERROR")
            return False
        
        self.log(f"Found {len(files_to_backup)} files to backup")
        
        try:
            with zipfile.ZipFile(self.backup_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for file_path in files_to_backup:
                    if os.path.exists(file_path):
                        # Add file to zip with relative path
                        zipf.write(file_path, file_path)
                        if self.verbose:
                            self.log(f"  Added: {file_path}")
                    else:
                        self.log(f"  Skipped (not found): {file_path}", "WARN")
                
                # Add backup metadata
                metadata = {
                    'backup_date': datetime.now().isoformat(),
                    'version': 'v0.1',
                    'files_count': len(files_to_backup),
                    'created_by': 'export_backup.py'
                }
                
                import json
                metadata_json = json.dumps(metadata, indent=2)
                zipf.writestr('backup_metadata.json', metadata_json)
                
            self.log(f"Backup created successfully: {self.backup_path}")
            
            # Get backup file size
            backup_size = os.path.getsize(self.backup_path)
            size_mb = backup_size / (1024 * 1024)
            self.log(f"Backup size: {size_mb:.2f} MB")
            
            return True
            
        except Exception as e:
            self.log(f"Failed to create backup: {e}", "ERROR")
            return False
    
    def list_existing_backups(self):
        """List existing backup files"""
        if not os.path.exists('exports'):
            self.log("No exports directory found")
            return []
        
        backups = []
        for file in os.listdir('exports'):
            if file.startswith('backup-') and file.endswith('.zip'):
                file_path = os.path.join('exports', file)
                stat = os.stat(file_path)
                size_mb = stat.st_size / (1024 * 1024)
                created = datetime.fromtimestamp(stat.st_ctime)
                
                backups.append({
                    'name': file,
                    'path': file_path,
                    'size_mb': size_mb,
                    'created': created
                })
        
        return sorted(backups, key=lambda x: x['created'], reverse=True)
    
    def cleanup_old_backups(self, keep_count=5):
        """Keep only the most recent N backups"""
        backups = self.list_existing_backups()
        
        if len(backups) <= keep_count:
            self.log(f"Only {len(backups)} backups found, no cleanup needed")
            return
        
        to_delete = backups[keep_count:]
        self.log(f"Cleaning up {len(to_delete)} old backups (keeping {keep_count} most recent)")
        
        for backup in to_delete:
            try:
                os.remove(backup['path'])
                self.log(f"  Deleted: {backup['name']}")
            except Exception as e:
                self.log(f"  Failed to delete {backup['name']}: {e}", "ERROR")
    
    def update_runlog(self, success):
        """Update the run log"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        status = "SUCCESS" if success else "FAILED"
        
        log_entry = f"[{timestamp}] BACKUP: Export backup {status} - {self.backup_name}\n"
        
        try:
            with open('RUNLOG.md', 'a', encoding='utf-8') as f:
                f.write(log_entry)
            self.log("Updated RUNLOG.md")
        except Exception as e:
            self.log(f"Failed to update RUNLOG: {e}", "ERROR")

def main():
    """Main function"""
    print("AI-LEE Backup Export System v0.1")
    print("-" * 40)
    
    exporter = BackupExporter(verbose=True)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == '--list':
            backups = exporter.list_existing_backups()
            if not backups:
                print("No backups found.")
            else:
                print(f"\nFound {len(backups)} backup(s):")
                for backup in backups:
                    print(f"- {backup['name']} ({backup['size_mb']:.2f} MB) - {backup['created'].strftime('%Y-%m-%d %H:%M')}")
            return
        elif sys.argv[1] == '--cleanup':
            exporter.cleanup_old_backups()
            return
    
    # Create backup
    success = exporter.create_backup()
    exporter.update_runlog(success)
    
    if success:
        print(f"\nBackup created successfully: {exporter.backup_path}")
        
        # Auto cleanup old backups
        exporter.cleanup_old_backups(keep_count=5)
        
    else:
        print("\nBackup creation failed")
        sys.exit(1)

if __name__ == '__main__':
    main()