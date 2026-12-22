"""Command line for juneplot: list palettes, print a palette's colours, show the font install steps."""

from __future__ import annotations

import argparse
import sys

from . import core

FONTS = """\
mkdir -p $HOME/.local/share/fonts && cd $HOME/.local/share/fonts

curl -L https://download.gnu.org.ua/release/newcm/newcm-7.0.1.txz | tar -xJ --strip-components=2 --wildcards "*.otf"
curl -L https://downloads.sourceforge.net/project/cm-unicode/cm-unicode/0.7.0/cm-unicode-0.7.0-otf.tar.xz | tar -xJ --strip-components=1 cm-unicode-0.7.0/cmuntt.otf
curl -L "https://github.com/google/fonts/raw/main/ofl/lora/Lora-Italic%5Bwght%5D.ttf" -o Lora-Italic.ttf

fc-cache -f
"""

D3_SCALE = {
    "categorical": "d3.scaleOrdinal().range({})",
    "sequential": "d3.scaleQuantize().range({})",
    "diverging": "d3.scaleQuantize().range({})",
    "bivariate": "{}",
}


def _quoted(cols: list[str]) -> str:
    return "[" + ", ".join(f'"{c}"' for c in cols) + "]"


def cmd_palettes(args: argparse.Namespace) -> int:
    ids = core.names()
    if args.kind is None:
        for kind, names in ids.items():
            print(f"{kind}: {', '.join(names)}")
        return 0
    if args.kind not in ids:
        print(f"unknown kind '{args.kind}'; choose from {', '.join(ids)}", file=sys.stderr)
        return 2
    print("\n".join(ids[args.kind]))
    return 0


def cmd_colors(args: argparse.Namespace) -> int:
    try:
        kind, _ = core._find(args.palette)
        cols = core.colors(args.palette, args.classes)
    except KeyError as err:
        print(err.args[0], file=sys.stderr)
        return 2
    if args.format == "hex":
        print("\n".join(cols))
    elif args.format == "python":
        print(_quoted(cols))
    else:
        print(D3_SCALE[kind].format(_quoted(cols)) + ";")
    return 0


def cmd_fonts(_: argparse.Namespace) -> int:
    print(FONTS, end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="juneplot",
        description="Palettes and typography for publication-quality maps and charts. Use it from Python with `import juneplot as june`.",
        epilog="Run `juneplot <command> --help` for the options of one command.",
    )
    parser.add_argument("--version", action="version", version=f"juneplot {core_version()}")
    sub = parser.add_subparsers(dest="command", metavar="command")

    pal = sub.add_parser("palettes", help="list palette ids", description="List palette ids, grouped by kind.")
    pal.add_argument("kind", nargs="?", help="categorical, sequential, diverging, bivariate, or a theme id")
    pal.set_defaults(run=cmd_palettes)

    col = sub.add_parser("colors", help="print the colours of one palette",
                         description="Print the colours of one palette. Ramps are sampled to -n classes.")
    col.add_argument("palette", help="a palette id, for example convocation or varsity")
    col.add_argument("-n", "--classes", type=int, help="number of classes for ramps, or colours to keep")
    col.add_argument("-f", "--format", choices=["hex", "python", "d3"], default="hex",
                     help="hex: one per line; python: a list; d3: a scale (default: hex)")
    col.set_defaults(run=cmd_colors)

    fonts = sub.add_parser("fonts", help="print the commands that install the typefaces",
                           description="Print the shell commands that install the three typefaces. Fonts are not bundled.")
    fonts.set_defaults(run=cmd_fonts)
    return parser


def core_version() -> str:
    from . import __version__
    return __version__


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
