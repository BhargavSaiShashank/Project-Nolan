import argparse
from .core import Engine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", action="store_true")
    parser.add_argument("--command")
    args = parser.parse_args()
    engine = Engine()
    if args.command:
        print(engine.run(args.command))
    elif args.cli:
        def approve(message):
            return input(message + " [y/N] ").strip().lower() == "y"
        while True:
            try:
                print(engine.run(input("You > "), approve))
            except (EOFError, KeyboardInterrupt):
                engine.stop()
                break
    else:
        from .ui import dashboard
        dashboard(engine)


if __name__ == "__main__":
    main()
