"""Import or verify an already cached local Qwen model."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from resolveai.llm.qwen import DEFAULT_PATH, MODEL, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    if args.source is not None:
        verify(args.source)
        if not DEFAULT_PATH.exists():
            DEFAULT_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with TemporaryDirectory(dir=DEFAULT_PATH.parent) as tmp:
                stage = Path(tmp) / MODEL
                shutil.copytree(args.source, stage)
                stage.chmod(0o700)
                for file in stage.iterdir():
                    file.chmod(0o600)
                verify(stage)
                stage.rename(DEFAULT_PATH)
    verify(DEFAULT_PATH)
    print(f"Verified local {MODEL}")


if __name__ == "__main__":
    main()
