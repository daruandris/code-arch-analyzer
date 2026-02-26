from flask import Flask

def create_app():
    app = Flask(__name__)
    
    from code_arch_analyzer.controllers.main_controller import main_bp
    from code_arch_analyzer.controllers.api_controller import api_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)
    
    return app