import maya.cmds as cmds
import maya.utils as utils
import os
import re
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

class StandaloneRefFinder:
    """Analiza archivos .ma como texto sin abrirlos."""
    @staticmethod
    def scan_ma_file(file_path):
        if not os.path.exists(file_path) or not file_path.endswith('.ma'):
            return []
        issues = []
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            # Buscar referencias
            refs = re.findall(r'file\s+-r.*?"(.*?)"', content)
            for r in refs:
                if not os.path.exists(r):
                    issues.append({"node": os.path.basename(r), "path": r, "type": "Reference", "suggestion": "Relink manually"})
            # Buscar texturas
            texs = re.findall(r'\.ftn"\s+"(.*?)"', content)
            for t in texs:
                if not os.path.exists(t):
                    issues.append({"node": os.path.basename(t), "path": t, "type": "Texture", "suggestion": "Relink manually"})
        except: pass
        return issues

class MayaRefFinder:
    NAMING_CONVENTION = {"mesh": "geo_", "joint": "jnt_", "nurbsCurve": "ctrl_", "shadingEngine": "SG_", "file": "tex_"}

    def run_all_checks(self, target_path=None):
        # Si el target_path es un archivo .ma diferente al actual, hacemos scan standalone
        current_file = cmds.file(q=True, sn=True)
        
        if target_path and target_path.endswith('.ma') and target_path.replace("\\", "/") != current_file.replace("\\", "/"):
            print(f"Scanning external file: {target_path}")
            return StandaloneRefFinder.scan_ma_file(target_path)
        
        # De lo contrario, escaneamos la escena abierta
        print("Scanning active Maya scene...")
        results = []
        # Refs
        for ref in cmds.ls(type='reference'):
            if "sharedReferenceNode" in ref: continue
            try:
                p = cmds.referenceQuery(ref, filename=True)
                if not os.path.exists(p): results.append({"node": ref, "path": p, "type": "Reference", "suggestion": "Relink"})
            except: pass
        # Textures
        for node in cmds.ls(type='file'):
            p = cmds.getAttr(f"{node}.fileTextureName")
            if p and not os.path.exists(p): results.append({"node": node, "path": p, "type": "Texture", "suggestion": "Relink"})
        # Naming
        for node_type, prefix in self.NAMING_CONVENTION.items():
            for node in cmds.ls(type=node_type, long=True):
                if ":" in node: continue
                short = node.split("|")[-1]
                if not short.startswith(prefix):
                    results.append({"node": node, "path": f"Type: {node_type}", "type": "Naming", "suggestion": f"{prefix}{short}"})
        
        return results

class MayaBridgeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        from urllib.parse import urlparse, parse_qs
        parsed = urlparse(self.path); params = parse_qs(parsed.query)
        self.send_response(200); self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*'); self.end_headers()

        if parsed.path == '/scan':
            path = params.get('path', [None])[0]
            if path == "ping":
                self.wfile.write(json.dumps([]).encode())
                return
            data = utils.executeInMainThreadWithResult(MayaRefFinder().run_all_checks, path)
            self.wfile.write(json.dumps(data).encode())
        elif parsed.path == '/fix':
            node = params.get('node', [None])[0]
            sug = params.get('suggestion', [None])[0]
            type_issue = params.get('type', [None])[0]
            
            # Solo podemos hacer fix en vivo si es la escena abierta
            success = False
            if cmds.objExists(node) or (type_issue == 'Reference' and any(ref for ref in cmds.ls(type='reference') if ref == node)):
                if type_issue == 'Texture':
                    utils.executeInMainThreadWithResult(lambda: cmds.setAttr(f"{node}.fileTextureName", sug, type="string") if cmds.nodeType(node)=='file' else None)
                    success = True
                elif type_issue == 'Reference':
                    def do_ref_fix():
                        try:
                            cmds.file(sug, loadReference=node)
                            return True
                        except: return False
                    success = utils.executeInMainThreadWithResult(do_ref_fix)
                else:
                    utils.executeInMainThreadWithResult(cmds.rename, node, sug)
                    success = True
            
            self.wfile.write(json.dumps({"status": "Success" if success else "Fail"}).encode())

def start_server():
    try:
        server = HTTPServer(('localhost', 8001), MayaBridgeHandler)
        t = threading.Thread(target=server.serve_forever); t.daemon = True; t.start()
        print("Maya Health Bridge V3 ONLINE (Port 8001)")
    except: pass

if __name__ == "__main__":
    start_server()
    # Abrir Dashboard si no esta abierto
    db_path = os.path.join(os.path.dirname(__file__), "web_app", "index.html")
    if os.path.exists(db_path): webbrowser.open(f"file:///{db_path}")
