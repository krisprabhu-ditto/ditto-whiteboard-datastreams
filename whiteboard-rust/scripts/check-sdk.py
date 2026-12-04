#!/usr/bin/env python3
"""Build and verify the pinned crates.io SDK and its native library."""
from pathlib import Path
import os
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
if "DOCS_RS" in os.environ:
    sys.exit("Unset DOCS_RS: this gate requires native linking and executable tests.")
if sys.platform == "darwin":
    # Match the selected Xcode toolchain, rather than an inherited CLT SDKROOT.
    os.environ["SDKROOT"] = subprocess.check_output(
        ["xcrun", "--sdk", "macosx", "--show-sdk-path"], text=True
    ).strip()
command = ["cargo", "build", "--locked", "-p", "whiteboard-app", "--features", "ditto"]
result = subprocess.run(command, cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
(root / "sdk-build.log").write_text(result.stdout)
print(result.stdout)
if result.returncode:
    sys.exit(result.returncode)
subprocess.run(["cargo", "test", "--workspace", "--all-targets", "--locked", "--features", "ditto"], cwd=root, check=True)
subprocess.run(["cargo", "clippy", "--workspace", "--all-targets", "--locked", "--features", "ditto", "--", "-D", "warnings"], cwd=root, check=True)
