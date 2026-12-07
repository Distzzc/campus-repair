"""Prepare current PKU Visual Identity fonts from a locally obtained font bundle."""
import argparse
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable


FONTS = {'FZDBSJW.TTF': 'fz-display.woff2', 'FZHTJW.TTF': 'fz-hei.woff2'}
OUTPUT = Path(__file__).resolve().parents[1] / 'campus_repair' / 'static' / 'pku-fonts'


def convert(source, output):
    with TTFont(source) as font:
        character_map = dict(font.getBestCmap())
        if any(point >= 0xffff for point in character_map):
            raise ValueError('Expected the BMP mapping of the published PKU font bundle')
        # The older bundled fonts contain overlapping cmap ranges that browsers reject.
        # Rebuild the Unicode tables from the mapped characters and keep the original glyph outlines.
        font['cmap'].tables = []
        for platform, encoding in ((0, 3), (3, 1)):
            table = CmapSubtable.newSubtable(4)
            table.platformID = platform
            table.platEncID = encoding
            table.language = 0
            table.cmap = character_map
            font['cmap'].tables.append(table)
        font.flavor = 'woff2'
        font.save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Extracted fangzheng directory from the PKU Visual Identity font bundle')
    source = parser.parse_args().source
    for filename in FONTS:
        if not (source / filename).is_file():
            parser.error(f'Missing {filename} in the supplied directory')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for filename, output in FONTS.items():
        convert(source / filename, OUTPUT / output)


if __name__ == '__main__':
    main()
