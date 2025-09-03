"""
HTTP Fetch Extension for AI-LEE
Uses standard library urllib for external network calls
All external network operations require L2 approval
"""

import urllib.request
import urllib.parse
import urllib.error
import json
import time
import os
from typing import Dict, Any, Optional

class HttpFetch:
    """HTTP client with L2 approval requirement for external network calls"""
    
    def __init__(self):
        self.memory = None
        self.agent_runner = None
        self._init_memory()
    
    def _init_memory(self):
        """Initialize memory connection if available"""
        try:
            import sys
            sys.path.insert(0, 'extensions')
            from memory import memory
            self.memory = memory
        except ImportError:
            pass
    
    def _require_l2_approval(self, operation: str, url: str) -> bool:
        """Request L2 approval for external network operations"""
        print(f"[L2 APPROVAL REQUIRED] {operation}: {url}")
        print("External network operations require manual L2 approval.")
        print("This operation will be queued for approval.")
        
        if self.memory:
            self.memory.event("network_operation_requested", {
                "operation": operation,
                "url": url,
                "timestamp": time.time(),
                "status": "pending_approval"
            })
        
        return False  # Always requires manual approval
    
    def http_get(self, url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 30) -> Dict[str, Any]:
        """
        Perform HTTP GET request
        
        Args:
            url: Target URL
            headers: Optional HTTP headers
            timeout: Request timeout in seconds
            
        Returns:
            Dict with status, data, headers, and error info
        """
        if not self._require_l2_approval("HTTP_GET", url):
            return {
                "status": "approval_required",
                "url": url,
                "error": "L2 approval required for external network access",
                "data": None,
                "headers": {},
                "status_code": None
            }
        
        try:
            # Create request
            req = urllib.request.Request(url)
            
            # Add headers
            if headers:
                for key, value in headers.items():
                    req.add_header(key, value)
            
            # Add User-Agent
            req.add_header('User-Agent', 'AI-LEE/v0.3 (http_fetch extension)')
            
            # Make request
            with urllib.request.urlopen(req, timeout=timeout) as response:
                data = response.read().decode('utf-8')
                response_headers = dict(response.headers)
                status_code = response.status
            
            result = {
                "status": "success",
                "url": url,
                "data": data,
                "headers": response_headers,
                "status_code": status_code,
                "error": None
            }
            
            if self.memory:
                self.memory.event("http_get_success", {
                    "url": url,
                    "status_code": status_code,
                    "response_size": len(data)
                })
            
            return result
            
        except urllib.error.HTTPError as e:
            error_msg = f"HTTP {e.code}: {e.reason}"
            result = {
                "status": "http_error",
                "url": url,
                "data": None,
                "headers": {},
                "status_code": e.code,
                "error": error_msg
            }
            
            if self.memory:
                self.memory.event("http_get_error", {
                    "url": url,
                    "error": error_msg,
                    "status_code": e.code
                })
            
            return result
            
        except urllib.error.URLError as e:
            error_msg = f"URL Error: {e.reason}"
            result = {
                "status": "url_error",
                "url": url,
                "data": None,
                "headers": {},
                "status_code": None,
                "error": error_msg
            }
            
            if self.memory:
                self.memory.event("http_get_error", {
                    "url": url,
                    "error": error_msg,
                    "type": "url_error"
                })
            
            return result
            
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            result = {
                "status": "error",
                "url": url,
                "data": None,
                "headers": {},
                "status_code": None,
                "error": error_msg
            }
            
            if self.memory:
                self.memory.event("http_get_error", {
                    "url": url,
                    "error": error_msg,
                    "type": "unexpected"
                })
            
            return result
    
    def http_post(self, url: str, data: Any = None, headers: Optional[Dict[str, str]] = None, timeout: int = 30) -> Dict[str, Any]:
        """
        Perform HTTP POST request
        
        Args:
            url: Target URL
            data: POST data (dict, str, or bytes)
            headers: Optional HTTP headers
            timeout: Request timeout in seconds
            
        Returns:
            Dict with status, data, headers, and error info
        """
        if not self._require_l2_approval("HTTP_POST", url):
            return {
                "status": "approval_required",
                "url": url,
                "error": "L2 approval required for external network access",
                "data": None,
                "headers": {},
                "status_code": None
            }
        
        try:
            # Prepare data
            if data is not None:
                if isinstance(data, dict):
                    post_data = urllib.parse.urlencode(data).encode('utf-8')
                    content_type = 'application/x-www-form-urlencoded'
                elif isinstance(data, str):
                    post_data = data.encode('utf-8')
                    content_type = 'text/plain'
                else:
                    post_data = data
                    content_type = 'application/octet-stream'
            else:
                post_data = None
                content_type = None
            
            # Create request
            req = urllib.request.Request(url, data=post_data)
            
            # Add headers
            if headers:
                for key, value in headers.items():
                    req.add_header(key, value)
            
            # Set content type if not provided
            if content_type and 'Content-Type' not in (headers or {}):
                req.add_header('Content-Type', content_type)
            
            # Add User-Agent
            req.add_header('User-Agent', 'AI-LEE/v0.3 (http_fetch extension)')
            
            # Make request
            with urllib.request.urlopen(req, timeout=timeout) as response:
                response_data = response.read().decode('utf-8')
                response_headers = dict(response.headers)
                status_code = response.status
            
            result = {
                "status": "success",
                "url": url,
                "data": response_data,
                "headers": response_headers,
                "status_code": status_code,
                "error": None
            }
            
            if self.memory:
                self.memory.event("http_post_success", {
                    "url": url,
                    "status_code": status_code,
                    "response_size": len(response_data),
                    "request_size": len(post_data) if post_data else 0
                })
            
            return result
            
        except Exception as e:
            # Similar error handling as GET
            error_msg = str(e)
            result = {
                "status": "error",
                "url": url,
                "data": None,
                "headers": {},
                "status_code": None,
                "error": error_msg
            }
            
            if self.memory:
                self.memory.event("http_post_error", {
                    "url": url,
                    "error": error_msg
                })
            
            return result
    
    def save_response(self, response: Dict[str, Any], filename: str) -> bool:
        """Save HTTP response data to vault directory"""
        if response.get("status") != "success" or not response.get("data"):
            return False
        
        vault_dir = "vault"
        os.makedirs(vault_dir, exist_ok=True)
        
        filepath = os.path.join(vault_dir, filename)
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(response["data"])
            
            if self.memory:
                self.memory.event("response_saved", {
                    "url": response.get("url"),
                    "filename": filename,
                    "size": len(response["data"])
                })
            
            return True
            
        except Exception as e:
            if self.memory:
                self.memory.event("save_error", {
                    "filename": filename,
                    "error": str(e)
                })
            return False


# Global instance
http_fetch = HttpFetch()

# Convenience functions
def http_get(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 30) -> Dict[str, Any]:
    """Convenience function for HTTP GET"""
    return http_fetch.http_get(url, headers, timeout)

def http_post(url: str, data: Any = None, headers: Optional[Dict[str, str]] = None, timeout: int = 30) -> Dict[str, Any]:
    """Convenience function for HTTP POST"""
    return http_fetch.http_post(url, data, headers, timeout)