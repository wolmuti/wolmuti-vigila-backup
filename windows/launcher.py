"""Entry point used by PyInstaller to build vigila.exe."""
import sys

from vigila.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
