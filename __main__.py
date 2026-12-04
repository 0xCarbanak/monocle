import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cli import parse_config
from runner import O365Recon


def main():
    try:
        config = parse_config()
        recon = O365Recon(config)
        recon.run()
    except KeyboardInterrupt:
        print("\n[!] Interrupted by user")
        sys.exit(1)


if __name__ == "__main__":
    main()
