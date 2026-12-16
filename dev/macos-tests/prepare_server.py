"""Backport the one floating-point command parser in a disposable macOS 15 build.

Apple's libc++ floating-point std::from_chars needs macOS 26. The integer
overload works on 15. Keep the token bounds, the accepted prefix, and the
zero fallback on invalid or out-of-range input. fast_float is header-only.
"""
import argparse
from pathlib import Path
import subprocess

FILE = "src/map/command_handler.cpp"
HEADER = "#include <charconv>\n"
BEFORE = """            auto       val   = 0.0;
            const auto token = popToken(cmdView);
            std::from_chars(token.data(), token.data() + token.size(), val);
"""
AFTER = """            auto       val   = 0.0;
            const auto token = popToken(cmdView);
            if (fast_float::from_chars(token.data(), token.data() + token.size(), val).ec != std::errc{})
            {
                val = 0.0;
            }
"""


def adapt(source):
    if AFTER in source or "std::from_chars" not in source:
        return source
    if source.count(BEFORE) != 1 or source.count(HEADER) != 1:
        raise ValueError("The command parser changed. Review the macOS 15 compatibility step.")
    return source.replace(HEADER, HEADER + "#include <fast_float/fast_float.h>\n").replace(BEFORE, AFTER)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-checkout", type=Path, required=True)
    args = parser.parse_args()
    root = args.build_checkout.resolve()
    path = root / FILE
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Expected a regular file in the temporary checkout.")
    original = path.read_text(encoding="utf-8")
    modified = adapt(original)
    if original != modified:
        subprocess.run(["git", "-C", str(root), "diff", "--quiet", "HEAD", "--", FILE], check=True)
        path.write_text(modified, encoding="utf-8", newline="\n")
        print("Using fast_float for the macOS 15 double parser. Integer commands are unchanged.")


if __name__ == "__main__":
    main()
