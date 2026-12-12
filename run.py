import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5000"))
    if app.config["DEBUG"]:
        app.run(host=host, port=port, debug=True)
    else:
        from waitress import serve
        print(f"Serving SugarBliss in production mode on http://{host}:{port}")
        serve(app, host=host, port=port)