from flask import Flask
from code_arch_analyzer.controllers.main_controller import main_bp
from code_arch_analyzer.controllers.api_controller import api_bp


def create_app():
    app = Flask(__name__)
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)

    return app
