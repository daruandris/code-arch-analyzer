from flask import Flask, render_template, request, jsonify
from code_arch_analyzer.analyzer.code_parser import CodeParser
import os
import webbrowser
import threading

base_dir = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__,
            template_folder=os.path.join(base_dir, 'templates'),
            static_folder=os.path.join(base_dir, 'static'))


@app.route("/")
def index():
    return render_template("index.html")

@app.route("/analyze", methods=["POST"])
def api_endpoint():
    data = request.get_json()
    folder_path = data.get('path')

    if not os.path.isdir(folder_path):
        return jsonify({"error": "Incorrect path"}), 400
    
    code_parser = CodeParser(folder_path)
    raw_data = code_parser.analyze()

    return jsonify(raw_data)

def open_browser():
    webbrowser.open_new("http://127.0.0.1:5000")

def main():
    threading.Timer(1.0, open_browser).start()
    app.run(port=5000)

if __name__ == "__main__":
    main()
    