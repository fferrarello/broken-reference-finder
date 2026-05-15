import maya.cmds as cmds
import maya.utils as utils
import os
import re
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

class MayaRefFinder:
    """
    Core logic for finding broken references, missing textures, and naming issues in Maya.
    """
    
    NAMING_CONVENTION = {
        "mesh": "geo_",
        "joint": "jnt_",
        "nurbsCurve": "ctrl_",
        "shadingEngine": "SG_",
        "file": "tex_"
    }

    @staticmethod
    def get_broken_references():
        """Returns a list of broken reference nodes and their paths."""
        broken = []
        references = cmds.ls(type='reference')
        for ref in references:
            if "sharedReferenceNode" in ref or "_UNKNOWN_REF_NODE_" in ref:
                continue
            
            try:
                path = cmds.referenceQuery(ref, filename=True)
                if not os.path.exists(path):
                    broken.append({"node": ref, "path": path, "type": "Reference"})
            except:
                # If query fails, it's likely a broken/unloaded ref that Maya can't resolve
                broken.append({"node": ref, "path": "Unknown / Unresolved", "type": "Reference"})
        
        return broken

    @staticmethod
    def get_missing_textures():
        """Returns a list of file nodes with missing texture paths."""
        missing = []
        file_nodes = cmds.ls(type='file')
        for node in file_nodes:
            path = cmds.getAttr(f"{node}.fileTextureName")
            if path and not os.path.exists(path):
                missing.append({"node": node, "path": path, "type": "Texture"})
        return missing

    @staticmethod
    def get_duplicate_namespaces():
        """Returns namespaces that might be redundant or duplicated."""
        # Correct flag for Maya 2027+ is listOnlyNamespaces
        all_ns = cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True)
        duplicates = []
        seen = set()
        for ns in all_ns:
            base_name = ns.split(":")[-1]
            if base_name in seen and base_name not in ["UI", "shared"]:
                duplicates.append({"node": ns, "path": "Duplicate Base Name", "type": "Namespace"})
            seen.add(base_name)
        return duplicates

    @classmethod
    def check_naming_conventions(cls):
        """Checks nodes against the NAMING_CONVENTION rules."""
        issues = []
        for node_type, prefix in cls.NAMING_CONVENTION.items():
            nodes = cmds.ls(type=node_type)
            for node in nodes:
                # Ignore nodes in references or default Maya nodes
                if ":" in node or "|" in node: continue
                if node.startswith(prefix): continue
                
                suggested = f"{prefix}{node}"
                issues.append({
                    "node": node, 
                    "path": f"Missing prefix '{prefix}'", 
                    "type": "Naming", 
                    "suggestion": suggested
                })
        return issues

    @staticmethod
    def fix_naming(node, new_name):
        """Renames a node."""
        if cmds.objExists(node):
            return cmds.rename(node, new_name)
        return None

    def run_all_checks(self, root_path=None):
        """Runs all checks. If root_path is provided, focus on that directory."""
        results = []
        
        # We can pass root_path to sub-functions if they need it
        results.extend(self.get_broken_references())
        results.extend(self.get_missing_textures())
        results.extend(self.get_duplicate_namespaces())
        results.extend(self.check_naming_conventions())
        
        # If root_path is set, we could filter results that are outside that path
        if root_path:
            results = [r for r in results if root_path.lower() in r.get('path', '').lower()]
            
        return results

class MayaBridgeHandler(BaseHTTPRequestHandler):
    """Handles requests from the Web Dashboard."""
    
    def do_GET(self):
        from urllib.parse import urlparse, parse_qs
        parsed_url = urlparse(self.path)
        params = parse_qs(parsed_url.query)

        if parsed_url.path == '/scan':
            root_path = params.get('path', [None])[0]
            try:
                # Run Maya logic in the main thread
                data = utils.executeInMainThreadWithResult(MayaRefFinder().run_all_checks, root_path)
                self._send_response(data)
            except Exception as e:
                self.send_error(500, str(e))
        elif parsed_url.path == '/fix':
            node = params.get('node', [None])[0]
            suggestion = params.get('suggestion', [None])[0]
            
            if node and suggestion:
                try:
                    # Execute rename in Maya's main thread
                    utils.executeInMainThreadWithResult(MayaRefFinder.fix_naming, node, suggestion)
                    self._send_response({"status": "Success", "node": node, "fixed_to": suggestion})
                except Exception as e:
                    self.send_error(500, str(e))
            else:
                self.send_error(400, "Missing node or suggestion")
        else:
            self.send_error(404)

    def _send_response(self, data):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

def start_maya_server(port=8001):
    """Starts the bridge server in a background thread."""
    server = HTTPServer(('localhost', port), MayaBridgeHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    print(f"Maya Bridge Server started on http://localhost:{port}")

if __name__ == "__main__":
    start_maya_server()
