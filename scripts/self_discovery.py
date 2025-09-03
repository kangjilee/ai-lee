#!/usr/bin/env python3
"""
Self-Discovery Script for AI-LEE
Scans OS/Python version/paths/available tools and stores capability map in memory
"""

import os
import sys
import platform
import subprocess
import json
from pathlib import Path

# Add extensions to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'extensions'))

def discover_system_info():
    """Discover basic system information"""
    return {
        "os": platform.system(),
        "os_version": platform.version(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "processor": platform.processor(),
        "hostname": platform.node(),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "python_executable": sys.executable
    }

def discover_python_capabilities():
    """Discover Python-specific capabilities"""
    capabilities = {
        "version_info": {
            "major": sys.version_info.major,
            "minor": sys.version_info.minor,
            "micro": sys.version_info.micro
        },
        "modules": {}
    }
    
    # Test for standard library modules
    standard_modules = [
        'urllib.request', 'urllib.parse', 'json', 'sqlite3', 'hashlib',
        'time', 'datetime', 'os', 'sys', 'subprocess', 'pathlib',
        'csv', 're', 'zipfile', 'tempfile', 'shutil', 'glob'
    ]
    
    for module in standard_modules:
        try:
            __import__(module)
            capabilities["modules"][module] = True
        except ImportError:
            capabilities["modules"][module] = False
    
    return capabilities

def discover_filesystem_capabilities():
    """Discover filesystem and path information"""
    current_dir = os.getcwd()
    home_dir = Path.home()
    
    capabilities = {
        "current_directory": current_dir,
        "home_directory": str(home_dir),
        "writable_directories": [],
        "project_structure": {}
    }
    
    # Test write access to common directories
    test_dirs = [current_dir, str(home_dir), "/tmp" if os.path.exists("/tmp") else None]
    test_dirs = [d for d in test_dirs if d]  # Remove None values
    
    for directory in test_dirs:
        try:
            test_file = os.path.join(directory, ".ai_lee_test_write")
            with open(test_file, 'w') as f:
                f.write("test")
            os.remove(test_file)
            capabilities["writable_directories"].append(directory)
        except:
            pass
    
    # Scan project structure
    project_dirs = ['workspace', 'memory', 'vault', 'prompts', 'extensions', 'exports', 'evals', 'scripts']
    for dirname in project_dirs:
        if os.path.exists(dirname):
            capabilities["project_structure"][dirname] = {
                "exists": True,
                "is_directory": os.path.isdir(dirname),
                "file_count": len([f for f in os.listdir(dirname) if os.path.isfile(os.path.join(dirname, f))])
            }
        else:
            capabilities["project_structure"][dirname] = {"exists": False}
    
    return capabilities

def discover_tool_availability():
    """Discover available command-line tools"""
    tools_to_check = [
        'git', 'python', 'python3', 'pip', 'pip3', 
        'curl', 'wget', 'zip', 'unzip', 'tar'
    ]
    
    capabilities = {}
    
    for tool in tools_to_check:
        try:
            # Try to get version info
            result = subprocess.run([tool, '--version'], 
                                  capture_output=True, 
                                  text=True, 
                                  timeout=5)
            if result.returncode == 0:
                capabilities[tool] = {
                    "available": True,
                    "version_info": result.stdout.strip()[:100]  # Limit output
                }
            else:
                capabilities[tool] = {"available": False, "error": "non-zero exit code"}
                
        except subprocess.TimeoutExpired:
            capabilities[tool] = {"available": False, "error": "timeout"}
        except FileNotFoundError:
            capabilities[tool] = {"available": False, "error": "not found"}
        except Exception as e:
            capabilities[tool] = {"available": False, "error": str(e)[:50]}
    
    return capabilities

def discover_network_capabilities():
    """Discover network-related capabilities (without making actual network calls)"""
    capabilities = {
        "localhost_accessible": False,
        "dns_resolution": False,
        "common_ports": []
    }
    
    # Test localhost connectivity (safe)
    try:
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        result = sock.connect_ex(('localhost', 22))  # SSH port - commonly open or filtered
        sock.close()
        capabilities["localhost_accessible"] = True
    except:
        pass
    
    # Test DNS resolution (safe, no external calls)
    try:
        import socket
        socket.gethostbyname('localhost')
        capabilities["dns_resolution"] = True
    except:
        pass
    
    return capabilities

def run_self_discovery():
    """Run complete self-discovery and store results in memory"""
    print("=== AI-LEE Self-Discovery Starting ===")
    
    # Collect all capability data
    capability_map = {
        "discovery_timestamp": __import__('time').time(),
        "system": discover_system_info(),
        "python": discover_python_capabilities(),
        "filesystem": discover_filesystem_capabilities(),
        "tools": discover_tool_availability(),
        "network": discover_network_capabilities()
    }
    
    print(f"System: {capability_map['system']['os']} {capability_map['system']['os_version']}")
    print(f"Python: {capability_map['python']['version_info']['major']}.{capability_map['python']['version_info']['minor']}.{capability_map['python']['version_info']['micro']}")
    print(f"Project Directory: {capability_map['filesystem']['current_directory']}")
    print(f"Writable Directories: {len(capability_map['filesystem']['writable_directories'])}")
    
    # Count available modules and tools
    available_modules = sum(1 for available in capability_map['python']['modules'].values() if available)
    available_tools = sum(1 for tool in capability_map['tools'].values() if tool.get('available', False))
    
    print(f"Available Modules: {available_modules}/{len(capability_map['python']['modules'])}")
    print(f"Available Tools: {available_tools}/{len(capability_map['tools'])}")
    
    # Store in memory system
    try:
        from memory import kv_set, event
        
        # Store complete capability map
        kv_set("capability_map", json.dumps(capability_map, indent=2))
        
        # Store summary
        summary = {
            "os": capability_map['system']['os'],
            "python_version": f"{capability_map['python']['version_info']['major']}.{capability_map['python']['version_info']['minor']}",
            "available_modules": available_modules,
            "available_tools": available_tools,
            "project_directories": len([d for d in capability_map['filesystem']['project_structure'].values() if d.get('exists')])
        }
        kv_set("capability_summary", json.dumps(summary))
        
        # Log discovery event
        event("self_discovery_completed", {
            "total_capabilities_discovered": len(capability_map),
            "system_os": capability_map['system']['os'],
            "python_version": capability_map['system']['python_version'],
            "available_modules": available_modules,
            "available_tools": available_tools
        })
        
        print("[OK] Capability map stored in memory system")
        
    except ImportError:
        print("[WARN] Memory system not available, storing to file")
        # Fallback: store to file
        with open('workspace/capability_map.json', 'w') as f:
            json.dump(capability_map, f, indent=2)
        print("[OK] Capability map stored to workspace/capability_map.json")
    
    print("=== Self-Discovery Complete ===")
    return capability_map

if __name__ == "__main__":
    run_self_discovery()