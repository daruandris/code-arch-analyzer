import webview
from code_arch_analyzer import create_app
from code_arch_analyzer.controllers.bridge_controller import BridgeController

def main():
    app = create_app()
    bridge = BridgeController()

    window = webview.create_window(
        title="Code Arch Analyzer", 
        url=app, 
        maximized=True, 
        js_api=bridge
    )

    bridge.window = window

    webview.start()

if __name__ == "__main__":
    main()
