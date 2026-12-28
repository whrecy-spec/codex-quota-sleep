# Private entry for the native GUI; no CLI setup for end users.
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from quotasleep.desktop import main
raise SystemExit(main())
