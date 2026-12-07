"""
    Run the local Web UI of NegoLog (tournaments and domain editor) together with its API.

    Usage:
        python app.py              # http://127.0.0.1:5000
        python app.py -p 5001      # Another port
"""
import argparse

from api import create_app

app = create_app()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the local Web UI of NegoLog.")
    parser.add_argument("-p", "-port", "--port", type=int, default=5000, help="Port of the Web UI (default: 5000)")

    app.run(port=parser.parse_args().port, threaded=True)
