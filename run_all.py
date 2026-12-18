"""Start all 8 services and the API gateway with one command: python run_all.py

Each one is still a separate process on its own port. Press Ctrl+C to stop all.
Optionally start a subset:  python run_all.py user_service restaurant_service api_gateway
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ALL = ["user_service", "restaurant_service", "menu_service", "cart_service",
       "order_service", "payment_service", "tracking_service", "delivery_service", "api_gateway"]


def main():
    chosen = sys.argv[1:] or ALL
    procs = []
    for name in chosen:
        if name not in ALL:
            sys.exit(f"Unknown service: {name}. Choose from: {', '.join(ALL)}")
        procs.append((name, subprocess.Popen([sys.executable, str(ROOT / name / "app.py")])))
        print(f"started {name}")
    print("\nGateway: http://127.0.0.1:5000   (Ctrl+C to stop everything)\n")
    try:
        while True:
            time.sleep(1)
            for name, p in procs:
                if p.poll() is not None:
                    print(f"{name} exited with code {p.returncode}")
                    procs = [(n, q) for n, q in procs if q is not p]
            if not procs:
                break
    except KeyboardInterrupt:
        pass
    finally:
        for _, p in procs:
            p.terminate()
        print("stopped")


if __name__ == "__main__":
    main()
