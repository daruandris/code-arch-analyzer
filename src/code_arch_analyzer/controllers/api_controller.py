import os
from flask import Blueprint, request, jsonify
from code_arch_analyzer.model.analyzer_service import AnalyzerService

api_bp = Blueprint('api', __name__)

@api_bp.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json()
    folder_path = data.get('path')

    if not folder_path or not os.path.isdir(folder_path):
        return jsonify({"error": "Incorrect path"}), 400
    
    analyzer_service = AnalyzerService()
    result = analyzer_service.analyze_project(folder_path)

    return jsonify(result)