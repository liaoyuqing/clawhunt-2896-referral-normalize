"""支持 python -m referral_normalize 直接调用归一化命令。"""

from __future__ import annotations

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
