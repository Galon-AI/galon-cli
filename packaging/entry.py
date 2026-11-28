"""Entry point of the standalone `galon` binary (PyInstaller): the same `galon` command as `pip install galon`."""
import sys

from galon.terminal import main

if __name__ == "__main__":
    sys.exit(main())
