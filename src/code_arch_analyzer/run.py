import threading
import webbrowser

from code_arch_analyzer import create_app


def open_browser():
    webbrowser.open_new("http://127.0.0.1:5000")


def main():
    app = create_app()
    threading.Timer(1.0, open_browser).start()
    app.run(port=5000)


if __name__ == "__main__":
    main()
