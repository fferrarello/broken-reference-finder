import unreal
import os
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import queue

# Comunicación
request_queue = queue.Queue()
response_queue = queue.Queue()

class UnrealRefFinder:
    @staticmethod
    def run_all_checks():
        results = []
        try:
            # 1. Assets (Disco)
            ar = unreal.AssetRegistryHelpers.get_asset_registry()
            assets = ar.get_assets_by_path("/Game", recursive=True)
            for a in assets:
                name = str(a.asset_name)
                path = str(a.package_name)
                cls = a.asset_class_path.asset_name
                # Si es un redirector (duplicado fantasma), no lo listamos pero lo limpiaremos luego
                if cls == 'ObjectRedirector': continue
                
                if cls in ['StaticMesh', 'Texture2D']:
                    prefix = "SM_" if cls == 'StaticMesh' else "T_"
                    if not name.startswith(prefix):
                        results.append({"node": name, "path": path, "type": "Naming", "suggestion": f"{prefix}{name}", "source": "Asset"})
            
            # 2. Actors (Escena - Más agresivo para detectar objetos con hijos)
            actors = unreal.EditorLevelLibrary.get_all_level_actors()
            for actor in actors:
                name = actor.get_actor_label()
                # Buscamos cualquier Actor que tenga un componente de malla o sea un StaticMeshActor
                is_mesh = actor.get_component_by_class(unreal.StaticMeshComponent)
                if (isinstance(actor, unreal.StaticMeshActor) or is_mesh) and not name.startswith("SM_"):
                    results.append({"node": name, "path": "Scene Object", "type": "Naming", "suggestion": f"SM_{name}", "source": "Actor", "actor_ptr": actor})
        except Exception as e: print(f"Scan Error: {e}")
        return results

    @staticmethod
    def fix_item(item_data, new_name):
        try:
            if item_data.get("source") == "Actor":
                actor = item_data.get("actor_ptr")
                if actor and unreal.EditorLevelLibrary.get_all_level_actors(): # Check if scene is still loaded
                    try:
                        actor.set_actor_label(new_name)
                        return True
                    except: return False
            else:
                obj_path = item_data.get("path")
                new_path = f"{obj_path.rsplit('/', 1)[0]}/{new_name}"
                
                # 1. Renombrar
                if unreal.EditorAssetLibrary.rename_asset(obj_path, new_path):
                    unreal.EditorAssetLibrary.save_asset(new_path)
                    # 2. LIMPIEZA: Fix Up Redirectors para borrar el archivo viejo físicamente
                    UnrealRefFinder.fix_redirectors()
                    return True
        except: pass
        return False

    @staticmethod
    def fix_redirectors():
        """Limpia los archivos duplicados (redirectors) en la carpeta Content"""
        ar = unreal.AssetRegistryHelpers.get_asset_registry()
        # Buscamos redirectors en todo el proyecto
        filter = unreal.ARFilter(class_names=["ObjectRedirector"], package_paths=["/Game"], recursive_paths=True)
        redirectors = ar.get_assets(filter)
        
        if redirectors:
            redirector_objs = [unreal.EditorAssetLibrary.load_asset(str(r.package_name)) for r in redirectors]
            unreal.AssetToolsHelpers.get_asset_tools().fixup_referencers(redirector_objs)
            unreal.log(f"Fixed {len(redirectors)} redirectors. Ghost files should be gone.")

class UnrealBridgeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path); params = parse_qs(parsed.query)
        self.send_response(200); self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*'); self.end_headers()

        if "path=ping" in self.path:
            self.wfile.write(json.dumps([]).encode()); return

        if "/scan" in self.path:
            request_queue.put({"cmd": "scan"})
            self.wfile.write(json.dumps(response_queue.get()).encode())
        elif "/fix" in self.path:
            request_queue.put({"cmd": "fix", "id": params.get('node', [None])[0], "name": params.get('suggestion', [None])[0]})
            self.wfile.write(json.dumps({"status": "Success" if response_queue.get() else "Fail"}).encode())

last_results = []
def unreal_tick(delta_time):
    global last_results
    if not request_queue.empty():
        req = request_queue.get()
        if req["cmd"] == "scan":
            last_results = UnrealRefFinder.run_all_checks()
            serializable = [dict(r, actor_ptr=None) for r in last_results]
            for s in serializable: s.pop("actor_ptr", None)
            response_queue.put(serializable)
        elif req["cmd"] == "fix":
            target = next((i for i in last_results if i["node"] == req["id"]), None)
            response_queue.put(UnrealRefFinder.fix_item(target, req["name"]) if target else False)
    return True

def run_unreal_server():
    try:
        server = HTTPServer(('127.0.0.1', 8003), UnrealBridgeHandler)
        server.serve_forever()
    except: pass

if __name__ == "__main__":
    try: unreal.unregister_slate_post_tick_callback(tick_handle)
    except: pass
    tick_handle = unreal.register_slate_post_tick_callback(unreal_tick)
    threading.Thread(target=run_unreal_server, daemon=True).start()
    unreal.log("--- UNREAL BRIDGE V7 (TURBO CLEAN) ONLINE ---")
