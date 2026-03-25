import webview
import os

class BridgeController:
    def __init__(self):
        self.window = None

    def save_graph_json(self, json_data):
        if not self.window:
            return False
            
        result = self.window.create_file_dialog(
            webview.SAVE_DIALOG,
            allow_multiple=False,
            file_types=("JSON files (*.json)", "All files (*.*)"),
            save_filename="architecture_graph.json"
        )

        if result:
            save_path = result if isinstance(result, str) else result[0]
            try:
                with open(save_path, 'w', encoding='utf-8') as f:
                    f.write(json_data)
                return True
            except Exception as e:
                print(f"Hiba a fájl mentésekor: {e}")
                return False
        return False