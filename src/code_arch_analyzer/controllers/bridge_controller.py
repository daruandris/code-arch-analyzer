import webview

class BridgeController:
    def __init__(self):
        self._window = None

    # ==========================================
    # DIALOG METHODS
    # ==========================================

    def save_graph_json(self, json_data: str) -> bool:
        if not self._window:
            return False

        result = self._window.create_file_dialog(
            webview.FileDialog.SAVE,
            allow_multiple=False,
            file_types=("JSON files (*.json)", "All files (*.*)"),
            save_filename="architecture_graph.json",
        )

        if not result:
            return False

        save_path = result if isinstance(result, str) else result[0]
        
        try:
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(json_data)
            return True
        except Exception as e:
            print(f"Error saving the file: {e}")
            return False

    def select_folder(self) -> str | None:
        if not self._window:
            return None

        result = self._window.create_file_dialog(
            webview.FileDialog.FOLDER, allow_multiple=False
        )

        if not result:
            return None
            
        return result[0] if isinstance(result, tuple) else result