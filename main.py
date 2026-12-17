"""RANBHOOMI - launcher."""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)


def main():
    try:
        from app import RanbhoomiApp
        RanbhoomiApp().run()
    except Exception:
        import traceback
        os.makedirs(os.path.join(ROOT, "saves"), exist_ok=True)
        with open(os.path.join(ROOT, "saves", "crash.log"), "w") as fh:
            fh.write(traceback.format_exc())
        traceback.print_exc()
        input("The game crashed - details are in saves/crash.log. Press Enter to close.")


if __name__ == "__main__":
    main()
