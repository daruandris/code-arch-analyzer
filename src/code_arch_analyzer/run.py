import webview
from code_arch_analyzer import create_app

def main():
    app = create_app()

    webview.create_window(
        title='Code Arch Analyzer', 
        url=app, 
        maximized=True
    )

    webview.start()

if __name__ == "__main__":
    main()