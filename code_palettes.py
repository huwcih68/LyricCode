"""Seven coordinated syntax palettes for bright and dark backgrounds."""

TOKEN_KEYS = ("comment", "string", "number", "keyword", "literal", "function",
              "variable", "other", "operator", "bracket", "cursor", "line", "active_line")


def palette(label, colors):
    return label, dict(zip(TOKEN_KEYS, colors.split()))


PALETTES = {
    "classic": palette("Classic — nền tối",
        "#86a778 #e9bb96 #b5cea8 #c792ea #75baff #82d9ef #e69aa5 #d4d9e3 #89ddff #e8cc80 #e7edf8 #718099 #dce5f4"),
    "ocean": palette("Ocean — nền tối",
        "#83aaa5 #a6e3a1 #f9cf83 #89b4fa #c6b4ff #67e8f9 #b4dafa #e0f2fe #94e2d5 #f5d99b #b9f3ff #7d9bac #d4f3ff"),
    "sakura": palette("Sakura — nền tối",
        "#b5a0b9 #ffcfb3 #f2d7a0 #e4adff #bbbcff #ffb3d1 #f6bdce #f6e7f2 #cdbbff #f7d4a1 #fff0f7 #a58b9f #ffe0ee"),
    "amber": palette("Amber — nền tối",
        "#a7ac83 #f8d477 #f6b886 #ffac7b #bfcf92 #ffe7ab #eac59b #f5ead2 #e0d292 #ffd79b #fff3ca #9c9278 #f3dfb4"),
    "daylight": palette("Daylight — nền sáng",
        "#52634b #9c3518 #245c2b #742299 #174d9a #00566b #922a4b #202938 #294f87 #735500 #172033 #556174 #243347"),
    "forest": palette("Forest — nền sáng",
        "#56664d #5e4900 #725019 #4a3782 #235c63 #165939 #663f51 #1e332b #315d51 #744a20 #123a2a #52685b #204635"),
    "berry": palette("Berry — nền sáng",
        "#715b70 #8f3537 #79500d #733493 #4e4699 #713359 #274f78 #322636 #5e3b84 #875015 #412039 #756173 #4d2b48"),
}


def get_palette(name):
    return PALETTES.get(name, PALETTES["classic"])[1]
