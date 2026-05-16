import os
import re
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

class StandaloneRefFinder:
    """
    Finds issues in Maya (.ma) and Unreal projects without opening the apps.
    """
    
    @staticmethod
    def scan_maya_ascii(file_path):
        """Parses a Maya ASCII file using regex to find references and textures."""
        if not os.path.exists(file_path) or not file_path.endswith('.ma'):
            return []

        issues = []
        with open(file_path, 'r') as f:
            content = f.read()

        # Find references: file -r ... "path/to/ref.ma"
        ref_matches = re.findall(r'file\s+-r.*?"(.*?)"', content)
        for ref_path in ref_matches:
            if not os.path.exists(ref_path):
                issues.append({
                    "type": "Reference",
                    "node": os.path.basename(ref_path),
                    "path": ref_path,
                    "suggestion": "Relink manually"
                })

        # Find textures: .ftn" "path/to/tex.jpg"
        tex_matches = re.findall(r'\.ftn"\s+"(.*?)"', content)
        for tex_path in tex_matches:
            if not os.path.exists(tex_path):
                issues.append({
                    "type": "Texture",
                    "node": os.path.basename(tex_path),
                    "path": tex_path,
                    "suggestion": "Missing file"
                })

        return issues

    @staticmethod
    def fix_maya_ascii(file_path, old_value, new_value):
        """Performs a search and replace in a Maya ASCII file."""
        if not os.path.exists(file_path) or not file_path.endswith('.ma'):
            return False

        try:
            with open(file_path, 'r') as f:
                content = f.read()
            
            # Create a backup before modifying
            backup_path = file_path + ".bak"
            if not os.path.exists(backup_path):
                with open(backup_path, 'w') as f_bak:
                    f_bak.write(content)
                print(f"Created backup: {backup_path}")
            
            # Simple but effective search and replace for paths and names
            new_content = content.replace(old_value, new_value)
            
            with open(file_path, 'w') as f:
                f.write(new_content)
            return True
        except Exception as e:
            print(f"Error fixing file: {e}")
            return False

    @staticmethod
    def scan_unreal_project(project_path):
        """Checks Unreal project folder for common naming and path issues."""
        if not os.path.isdir(project_path):
            return []

        issues = []
        content_dir = os.path.join(project_path, "Content")
        if not os.path.exists(content_dir):
            return []

        for root, dirs, files in os.walk(content_dir):
            for file in files:
                full_path = os.path.join(root, file)
                # Check path length
                if len(full_path) > 200:
                    issues.append({
                        "type": "Path Length",
                        "node": file,
                        "path": full_path,
                        "suggestion": "Shorten name/path"
                    })
                
                # Check naming convention based on folder/extension (Simple check)
                if file.endswith('.uasset'):
                    name = file.replace('.uasset', '')
                    # Very basic check for SM_, T_, M_ prefixes
                    if not any(name.startswith(p) for p in ["SM_", "T_", "M_", "BP_", "SK_"]):
                        issues.append({
                            "type": "Naming",
                            "node": name,
                            "path": full_path,
                            "suggestion": f"Prefix needed"
                        })
        return issues

class StandaloneBridgeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed_url = urlparse(self.path)
        params = parse_qs(parsed_url.query)
        
        # Add CORS headers
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()

        platform = params.get('platform', ['maya'])[0]
        path = params.get('path', [None])[0]

        if parsed_url.path == '/scan':
            if not path:
                self.wfile.write(json.dumps([]).encode())
                return

            finder = StandaloneRefFinder()
            if platform == 'maya':
                results = finder.scan_maya_ascii(path)
            else:
                results = finder.scan_unreal_project(path)
            
            self.wfile.write(json.dumps(results).encode())

        elif parsed_url.path == '/fix':
            platform = params.get('platform', ['maya'])[0]
            node = params.get('node', [None])[0] # For naming, this is the old name
            suggestion = params.get('suggestion', [None])[0]
            path = params.get('path', [None])[0] # The .ma file or project path

            if platform == 'maya' and path and path.endswith('.ma'):
                # In standalone maya fix, we replace the 'node' (which could be the path)
                # with the suggestion.
                success = StandaloneRefFinder.fix_maya_ascii(path, node, suggestion)
                if success:
                    self.wfile.write(json.dumps({"status": "Success"}).encode())
                else:
                    self.send_error(500, "Failed to write to file")
            else:
                # For Unreal or other, mock success for now
                self.wfile.write(json.dumps({"status": "Success (Mock)"}).encode())

def run_bridge(port=8000):
    server = HTTPServer(('localhost', port), StandaloneBridgeHandler)
    print(f"Standalone Bridge running on http://localhost:{port}")
    server.serve_forever()

if __name__ == "__main__":
    run_bridge()
