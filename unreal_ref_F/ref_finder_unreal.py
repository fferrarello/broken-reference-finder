import unreal
import os
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

class UnrealRefFinder:
    """
    Core logic for finding broken assets and naming issues in Unreal Engine.
    """
    
    NAMING_CONVENTION = {
        "StaticMesh": "SM_",
        "SkeletalMesh": "SK_",
        "Material": "M_",
        "Texture2D": "T_",
        "Blueprint": "BP_",
        "MaterialInstanceConstant": "MI_"
    }

    @staticmethod
    def get_redirectors():
        """Finds all redirectors in the project."""
        asset_reg = unreal.AssetRegistryHelpers.get_asset_registry()
        filter = unreal.ARFilter(class_names=["ObjectRedirector"], recursive_paths=True, package_paths=["/Game"])
        redirectors = asset_reg.get_assets(filter)
        
        results = []
        for asset in redirectors:
            results.append({
                "node": str(asset.asset_name),
                "path": str(asset.package_path),
                "type": "Redirector"
            })
        return results

    @staticmethod
    def get_missing_source_files():
        """Finds assets (mostly textures) where the source file is missing."""
        asset_reg = unreal.AssetRegistryHelpers.get_asset_registry()
        assets = asset_reg.get_assets_by_path("/Game", recursive=True)
        
        results = []
        for asset_data in assets:
            asset = asset_data.get_asset()
            if not asset: continue
            
            # Check if it has source file info (AssetImportData)
            if hasattr(asset, "asset_import_data") and asset.asset_import_data:
                source_files = asset.asset_import_data.get_first_filename()
                if source_files and not os.path.exists(source_files):
                    results.append({
                        "node": str(asset_data.asset_name),
                        "path": source_files,
                        "type": "Missing Source"
                    })
        return results

    @staticmethod
    def check_path_lengths():
        """Finds asset paths exceeding the limit (roughly 260 chars)."""
        asset_reg = unreal.AssetRegistryHelpers.get_asset_registry()
        assets = asset_reg.get_assets_by_path("/Game", recursive=True)
        
        results = []
        for asset in assets:
            full_path = str(asset.package_name)
            if len(full_path) > 200: # Unreal warning threshold is often lower than 260
                results.append({
                    "node": str(asset.asset_name),
                    "path": full_path,
                    "type": "Path Length"
                })
        return results

    @classmethod
    def check_naming_conventions(cls):
        """Checks assets against the NAMING_CONVENTION rules."""
        asset_reg = unreal.AssetRegistryHelpers.get_asset_registry()
        results = []
        
        for class_name, prefix in cls.NAMING_CONVENTION.items():
            filter = unreal.ARFilter(class_names=[class_name], recursive_paths=True, package_paths=["/Game"])
            assets = asset_reg.get_assets(filter)
            
            for asset in assets:
                name = str(asset.asset_name)
                if not name.startswith(prefix):
                    suggested = f"{prefix}{name}"
                    results.append({
                        "node": name,
                        "path": str(asset.package_path),
                        "type": "Naming",
                        "suggestion": suggested
                    })
        return results

    def run_all_checks(self, root_path=None):
        """Runs all checks. If root_path is provided, filter assets by that path."""
        results = []
        results.extend(self.get_redirectors())
        results.extend(self.get_missing_source_files())
        results.extend(self.check_path_lengths())
        results.extend(self.check_naming_conventions())
        
        if root_path:
            results = [r for r in results if root_path.lower() in r.get('path', '').lower()]
            
        return results

class UnrealBridgeHandler(BaseHTTPRequestHandler):
    """Handles requests from the Web Dashboard for Unreal."""
    
    def do_GET(self):
        from urllib.parse import urlparse, parse_qs
        parsed_url = urlparse(self.path)
        params = parse_qs(parsed_url.query)

        if parsed_url.path == '/scan':
            root_path = params.get('path', [None])[0]
            try:
                # In Unreal, we usually don't need executeInMainThread for read-only AssetRegistry ops,
                # but it's safer to keep it consistent if we modify assets.
                finder = UnrealRefFinder()
                data = finder.run_all_checks(root_path)
                self._send_response(data)
            except Exception as e:
                self.send_error(500, str(e))
        elif parsed_url.path == '/fix':
            # Logic for fixing redirectors or renaming assets
            self._send_response({"status": "Success (Mock Fix)"})
        else:
            self.send_error(404)

    def _send_response(self, data):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

def start_unreal_server(port=8002):
    """Starts the bridge server for Unreal."""
    server = HTTPServer(('localhost', port), UnrealBridgeHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    unreal.log(f"Unreal Bridge Server started on http://localhost:{port}")

if __name__ == "__main__":
    start_unreal_server()
