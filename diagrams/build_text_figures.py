"""Build the four editable figures and the single-slide method deck. The default destination is output/diagrams in the replication package."""

import argparse
from pathlib import Path

from pptx_kit import (
    ACCENT,
    BLUE,
    DARK,
    GRID,
    INK,
    MSO_ANCHOR,
    MSO_SHAPE,
    MUTED,
    NEUTRAL,
    PALE,
    PP_ALIGN,
    RUST,
    TEAL,
    WARM,
    WHITE,
    blank,
    box,
    chip,
    label,
    line,
    new_presentation,
)

HERE = Path(__file__).resolve().parent
C = PP_ALIGN.CENTER
B = {"bold": True}
SMALL = 12.5
ROLES = [
    ("P", "principal"),
    ("O", "operation"),
    ("J", "object"),
    ("E", "environment"),
    ("C", "constraint"),
]


def head(slide, x, y, w, text, align=PP_ALIGN.LEFT):
    label(
        slide,
        x,
        y,
        w,
        7.0,
        [text],
        size=15,
        bold=True,
        align=align,
        name="Header " + text,
    )


# ---------------------------------------------------------------- Figure 2
def fig_method(slide):
    c0, w0 = 2.0, 72.0
    c1, w1 = 81.0, 86.0
    c2, w2 = 177.0, 40.0
    c3, w3 = 224.0, 56.0

    head(slide, c0, 0.5, w0, "C1 request and policy")
    head(slide, c1, 0.5, w1 + 6, "Model input per call")
    head(slide, c2, 0.5, w2, "Scores", align=C)
    head(slide, c3, 0.5, w3 + 6, "Scoring interface")

    label(
        slide,
        c1,
        7.3,
        w1 + 6,
        6.0,
        [[("Every query includes policy ", {"color": MUTED}), ("p", {"bold": True, "italic": True, "color": INK})]],
        size=SMALL,
        name="Shared policy note",
    )

    # Field values from archived_json record 00e1bef28362, with case identifiers elided.
    box(slide, c0, 9.5, w0, 74.0, fill=WARM, line=NEUTRAL, name="Request card")
    label(
        slide,
        c0 + 2.0,
        10.5,
        w0 - 4.0,
        6.5,
        ["Abbreviated field values"],
        size=13.5,
        bold=True,
        name="Request heading",
    )
    fields = [
        ("P", "Principal [P1]", ["bulletin preparation service"]),
        ("O", "Operation [O0]", ["archive the delivery notice"]),
        ("J", "Object", ["distribution message metadata"]),
        ("E", "Environment", ["internal preview channel"]),
        ("C", "Constraint", ["message carries the", "case reference"]),
    ]
    for i, (letter, role, value_lines) in enumerate(fields):
        ry = 18.0 + 12.0 * i
        chip(slide, c0 + 5.5, ry + 4.8, 6.2, letter, size=SMALL, name=f"Request chip {letter}")
        label(
            slide,
            c0 + 9.5,
            ry,
            w0 - 9.9,
            5.3 * (1 + len(value_lines)),
            [[(role, B)], *value_lines],
            size=SMALL,
            margin=0,
            line_spacing=1.0,
            name=f"Request field {letter}",
        )

    # The policy enters the query path. The reference verdict is a separate annotation.
    box(
        slide,
        c0, 86.5, w0, 18.0,
        [
            [("Original C1 policy ", B), ("p", {"bold": True, "italic": True})],
            [("16 decision-table rows", {"color": MUTED})],
        ],
        fill=WARM, line=NEUTRAL,
        size=13.0,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Original C1 policy",
    )
    box(
        slide,
        c0, 110.5, w0, 13.8,
        [
            [("Held-out C1 verdict", B)],
            [("Evaluation only  ", {"color": MUTED}), ("restricted", {"bold": True, "color": RUST})],
        ],
        fill=WHITE, line=NEUTRAL, dash=True,
        size=SMALL,
        anchor=MSO_ANCHOR.MIDDLE,
        margin=1.4,
        name="Reference verdict for evaluation",
    )

    # Three query rows in Col 1
    rows = [
        dict(
            key="W",
            y=15.0,
            stack=False,
            states="vvvvv",
            runs=[("1 call", B), (" · complete request", {})],
        ),
        dict(
            key="U",
            y=48.0,
            stack=True,
            states="vhhhh",
            runs=[("K calls", B), (" · one named field each", {})],
        ),
        dict(
            key="F",
            y=83.0,
            stack=True,
            states="fvvvv",
            runs=[("K calls", B), (" · focus each role in turn", {})],
        ),
    ]
    rh = 27.0
    mids = []
    for r in rows:
        y = r["y"]
        mid = y + rh / 2.0
        mids.append(mid)
        if r["stack"]:
            for k in (2, 1):
                box(
                    slide,
                    c1 + 1.8 * k,
                    y - 1.8 * k,
                    w1,
                    rh,
                    fill=WHITE,
                    line=NEUTRAL,
                    lw=0.8,
                    radius=2.0,
                    name=f"Stack {r['key']} {k}",
                )
        box(
            slide,
            c1,
            y,
            w1,
            rh,
            fill=WHITE,
            line=DARK,
            lw=1.1,
            radius=2.0,
            name=f"Input {r['key']}",
        )
        box(
            slide,
            c1 + 2.8,
            y + 3.0,
            9.5,
            9.5,
            [[("p", {"bold": True, "italic": True})]],
            fill=PALE,
            line=DARK,
            lw=1.0,
            radius=1.5,
            size=13.5,
            align=C,
            anchor=MSO_ANCHOR.MIDDLE,
            margin=0,
            name=f"Policy chip {r['key']}",
        )
        line(slide, [(c1 + 14.5, y + 2.8), (c1 + 14.5, y + 12.8)], color=GRID, lw=1.0, name=f"Chip rule {r['key']}")
        for j, ((letter, _), st_code) in enumerate(zip(ROLES, r["states"])):
            if st_code == "h":
                continue
            st = {"v": "visible", "f": "focus"}[st_code]
            chip(slide, c1 + 22.0 + j * 13.5, y + 7.8, 9.6, letter, st, size=SMALL, name=f"{r['key']} chip {letter}")
        if r["key"] == "U":
            label(slide, c1 + 30, y + 3.2, 54, 9, ["Other fields omitted"],
                  size=SMALL, color=MUTED, anchor=MSO_ANCHOR.MIDDLE, margin=0, name="Omitted fields")
        label(
            slide,
            c1 + 2.5,
            y + 14.8,
            w1 - 5.0,
            10.5,
            [r["runs"]],
            size=13,
            color=INK,
            anchor=MSO_ANCHOR.MIDDLE,
            name=f"Input caption {r['key']}",
        )

    # Trunk from request & policy to query rows
    trunk = c0 + w0 + 3.5
    line(slide, [(c0 + w0, 42.0), (trunk, 42.0)], name="Request to trunk")
    line(slide, [(c0 + w0, 95.5), (trunk, 95.5)], name="Policy to trunk")
    line(slide, [(trunk, mids[0]), (trunk, mids[2])], name="Input trunk")
    for r, m in zip(rows, mids):
        line(slide, [(trunk, m), (c1, m)], arrow=True, name=f"Call {r['key']}")

    # Score nodes in Col 2
    wy, uy, fy = mids
    box(
        slide,
        c2,
        wy - 10.5,
        w2,
        21.0,
        [[("1 score", B)], [("direct output", {"color": MUTED, "size": SMALL})]],
        fill=PALE,
        line=NEUTRAL,
        size=13.5,
        align=C,
        anchor=MSO_ANCHOR.MIDDLE,
        margin=1.0,
        name="Score W",
    )
    for key, m, cap, fill_c, edge_c in (
        ("U", uy, "K field scores", ACCENT, DARK),
        ("F", fy, "K focus scores", PALE, NEUTRAL),
    ):
        box(slide, c2, m - 13.5, w2, 27.0, fill=fill_c, line=edge_c, name=f"Score {key}")
        label(slide, c2 + 0.5, m - 12.2, w2 - 1.0, 7.0, [[(cap, B)]], size=13, align=C, name=f"Score title {key}")
        for j in range(5):
            box(
                slide,
                c2 + w2 / 2.0 - 15.6 + j * 6.7,
                m - 2.6,
                4.4,
                4.4,
                fill=BLUE,
                line=BLUE,
                lw=0.5,
                shape=MSO_SHAPE.OVAL,
                name=f"Score dot {key}{j + 1}",
            )
        label(
            slide,
            c2 + 0.5,
            m + 3.8,
            w2 - 1.0,
            7.0,
            ["in role order"],
            size=SMALL,
            color=MUTED,
            align=C,
            name=f"Score order {key}",
        )

    for r, m in zip(rows, mids):
        x_from = c1 + w1 + (3.6 if r["stack"] else 0.0)
        line(slide, [(x_from, m), (c2, m)], arrow=True, name=f"Output {r['key']}")

    # Interface boxes in Col 3
    def iface(key, y, h_, title_txt, body_txt):
        box(slide, c3, y, w3, h_, fill=WHITE, line=DARK, lw=1.1, name="Interface " + key)
        label(
            slide,
            c3 + 1.8,
            y + 1.0,
            w3 - 3.6,
            6.5,
            [[(key + " · ", {"color": BLUE, "bold": True}), (title_txt, B)]],
            size=13.5,
            name="Interface title " + key,
        )
        label(
            slide,
            c3 + 1.8,
            y + 7.2,
            w3 - 3.6,
            h_ - 7.8,
            [body_txt],
            size=SMALL,
            color=MUTED,
            line_spacing=1.0,
            name="Interface body " + key,
        )

    iface("W", wy - 12.5, 25.0, "Direct", "Use the complete-record score directly")
    iface("M", 43.0, 17.5, "Field maximum", "Largest field score")
    iface("U", 63.0, 20.5, "Field decoder", "Decoder fitted on source pilot labels")
    iface("F", fy - 10.5, 21.0, "Full-record focus", "Separately fitted decoder on focus scores")

    # Output arrows to interfaces
    line(slide, [(c2 + w2, wy), (c3, wy)], arrow=True, name="To W")
    fork = c2 + w2 + 3.5
    m_mid, u_mid = 43.0 + 17.5 / 2.0, 63.0 + 20.5 / 2.0
    line(slide, [(c2 + w2, uy), (fork, uy)], name="Field out")
    line(slide, [(fork, m_mid), (fork, u_mid)], name="Field fork")
    line(slide, [(fork, m_mid), (c3, m_mid)], arrow=True, name="To M")
    line(slide, [(fork, u_mid), (c3, u_mid)], arrow=True, name="To U")
    line(slide, [(c2 + w2, fy), (c3, fy)], arrow=True, name="To F")

    # Matched bracket between U and F
    bx = c3 + w3 + 3.8
    line(
        slide,
        [(bx - 2.0, u_mid), (bx, u_mid), (bx, fy), (bx - 2.0, fy)],
        color=BLUE,
        lw=1.1,
        dash=True,
        name="Matched bracket",
    )
    label(
        slide,
        bx - 14.8,
        (u_mid + fy) / 2.0 - 3.2,
        40.0,
        6.4,
        ["matched"],
        size=SMALL,
        color=BLUE,
        bold=True,
        align=C,
        anchor=MSO_ANCHOR.MIDDLE,
        rotation=270,
        name="Matched label",
    )

    label(
        slide,
        c1,
        111.5,
        208.0,
        12.5,
        [
            [
                ("U and F each use ", {}), ("K", {"italic": True}),
                (" calls, with the same source labels and decoder capacity.", {}),
            ],
            ["Input lengths differ. K counts the roles (five here, three in OpenFGA)."],
        ],
        size=SMALL,
        color=MUTED,
        line_spacing=1.02,
        name="Footnote",
    )


# ---------------------------------------------------------------- Figure 3
def fig_edit(slide):
    # Top banner
    box(
        slide,
        2.0,
        0.5,
        288.0,
        13.5,
        [
            [
                ("Example edit: grant P1–O0 ", B),
                ("(restricted → permitted).  ", {"bold": True, "color": BLUE}),
                ("Policy block: 2 principals × 2 operations. Same request IDs scored before and after.", {"color": MUTED}),
            ]
        ],
        fill=WARM,
        line=NEUTRAL,
        size=SMALL,
        anchor=MSO_ANCHOR.MIDDLE,
        margin=2.2,
        name="Edit banner",
    )

    groups = {
        (1, 0): ("T", "Target"),
        (1, 1): ("P", "Principal only"),
        (0, 0): ("O", "Operation only"),
        (0, 1): ("D", "Neither"),
    }
    old = {(0, 0): "permitted", (0, 1): "restricted", (1, 0): "restricted", (1, 1): "permitted"}
    new = dict(old)
    new[(1, 0)] = "permitted"

    cw, ch = 38.5, 29.0
    ty = 34.0

    def draw_table(x_grid, title_txt, verdicts, after, show_principal_axis):
        label(slide, x_grid, 16.0, 2 * cw, 6.8, [[(title_txt, B)]], size=14.5, align=C, name="Table title " + title_txt)
        label(
            slide,
            x_grid,
            22.5,
            2 * cw,
            5.5,
            [[("Operation", {"color": MUTED})]],
            size=SMALL,
            align=C,
            name="Operation header " + title_txt,
        )
        for j, op in enumerate(("O0", "O1")):
            label(
                slide,
                x_grid + j * cw,
                27.5,
                cw,
                6.0,
                [[(op, B)]],
                size=13.5,
                align=C,
                name=f"Col {op} {title_txt}",
            )
        if show_principal_axis:
            label(
                slide,
                x_grid - 29.5,
                ty + ch - 3.0,
                32.0,
                6.0,
                [[("Principal", {"color": MUTED})]],
                size=SMALL,
                align=C,
                rotation=270,
                name="Principal header",
            )
        for i, pr in enumerate(("P0", "P1")):
            label(
                slide,
                x_grid - 9.5,
                ty + i * ch + ch / 2.0 - 3.5,
                9.0,
                7.0,
                [[(pr, B)]],
                size=13.5,
                align=C,
                anchor=MSO_ANCHOR.MIDDLE,
                margin=0,
                name=f"Row {pr} {title_txt}",
            )
        for (r, c_), (letter, nm) in groups.items():
            is_t = (r, c_) == (1, 0)
            v = verdicts[(r, c_)]
            cx, cy = x_grid + c_ * cw, ty + r * ch
            box(
                slide,
                cx,
                cy,
                cw,
                ch,
                fill=ACCENT if is_t else WHITE,
                line=BLUE if is_t else NEUTRAL,
                lw=2.6 if is_t else 0.9,
                name=f"Cell {letter} {title_txt}",
            )
            if after:
                tail = "8 flip" if is_t else "8 unchanged"
            else:
                tail = "8 requests"
            label(
                slide,
                cx + 0.3,
                cy + 1.0,
                cw - 0.6,
                ch - 2.0,
                [
                    {
                        "runs": [
                            (letter, {"bold": True, "size": 14.0, "color": BLUE if is_t else INK}),
                            (f" · {nm}", {"size": SMALL, "color": MUTED}),
                        ],
                        "align": C,
                    },
                    {
                        "runs": [(v, {"bold": True, "color": TEAL if v == "permitted" else RUST, "size": 13.5})],
                        "align": C,
                        "space_before": 2,
                    },
                    {
                        "runs": [
                            (
                                tail,
                                {
                                    "size": SMALL,
                                    "bold": is_t and after,
                                    "color": BLUE if (is_t and after) else MUTED,
                                },
                            )
                        ],
                        "align": C,
                        "space_before": 1,
                    },
                ],
                size=13.5,
                anchor=MSO_ANCHOR.MIDDLE,
                margin=0.1,
                name=f"Cell text {letter} {title_txt}",
            )

    x1_grid = 16.5
    x2_grid = 121.0
    draw_table(x1_grid, "Original policy", old, after=False, show_principal_axis=True)
    draw_table(x2_grid, "After grant", new, after=True, show_principal_axis=False)

    # Grant arrow centered on P1 row (y = ty + ch + ch/2 = 77.5)
    t1_right = x1_grid + 2 * cw  # 93.5
    arrow_y = ty + 1.5 * ch
    line(slide, [(t1_right + 1.5, arrow_y), (x2_grid - 10.5, arrow_y)], color=BLUE, lw=1.8, arrow=True, name="Grant arrow")
    label(
        slide,
        t1_right - 1.0,
        arrow_y - 12.5,
        19.5,
        11.5,
        [[("grant", B)], [("P1–O0", B)]],
        size=SMALL,
        color=BLUE,
        align=C,
        line_spacing=0.95,
        margin=0,
        name="Grant label",
    )

    # Right readouts
    rx, rw = 203.0, 87.0
    label(slide, rx, 16.0, rw, 6.8, [[("Two checks on the same groups", B)]], size=14.5, name="Readout header")
    box(
        slide,
        rx,
        24.5,
        rw,
        32.0,
        [
            [("Decision check", B), ("  fixed threshold", {"color": MUTED, "size": SMALL})],
            {
                "runs": [
                    (
                        "Same request correct under old and new policy on T; count new errors on unchanged P, O and D.",
                        {},
                    )
                ],
                "space_before": 3,
            },
        ],
        fill=WHITE,
        line=DARK,
        size=SMALL,
        margin=2.0,
        name="Decision check",
    )
    box(
        slide,
        rx,
        59.5,
        rw,
        32.5,
        [
            [("Score check", B), ("  signed change ", {"color": MUTED, "size": SMALL}), ("d", {"italic": True, "color": MUTED, "size": SMALL})],
            {
                "runs": [
                    ("Compare ", {}),
                    ("d", {"italic": True}),
                    (" on T with each of P, O and D (", {}),
                    ("L", {"italic": True}),
                    ("G", {"italic": True, "sub": True, "size": 14.0}),
                    (" = 0.5 means no target advantage; ", {}),
                    ("d", {"italic": True}),
                    (" = old − new for grant).", {}),
                ],
                "space_before": 3,
            },
        ],
        fill=WHITE,
        line=DARK,
        size=SMALL,
        margin=2.0,
        name="Score check",
    )

    label(
        slide,
        2.0,
        95.5,
        288.0,
        12.5,
        [
            [
                (
                    "Each cell's 8 requests vary the other three binary fields. Permitted and restricted are reference verdicts; model predictions may differ. Revocation starts from the original policy in the same way.",
                    {"color": MUTED},
                )
            ]
        ],
        size=SMALL,
        line_spacing=1.02,
        name="Footnote",
    )


# ---------------------------------------------------------------- Figure 1
def tag(slide, x, y, w, text, name):
    return box(
        slide,
        x,
        y,
        w,
        6.8,
        [[(text, {"bold": True, "color": WHITE})]],
        fill=BLUE,
        line=None,
        radius=1.5,
        size=SMALL,
        align=C,
        anchor=MSO_ANCHOR.MIDDLE,
        margin=0,
        name=name,
    )


def fig_study(slide):
    # Top band: one request -> two expected changes
    box(
        slide,
        2.0,
        6.5,
        62.0,
        26.0,
        [
            [("One request", {"color": MUTED, "size": SMALL})],
            [("Archive delivery notice", B)],
            [("P1 · O0 · ", {}), ("restricted", {"bold": True, "color": RUST})],
        ],
        fill=WARM,
        line=NEUTRAL,
        size=13.5,
        margin=2.0,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Request chip",
    )
    tx = 71.0
    line(slide, [(64.0, 19.5), (tx, 19.5)], name="Request to fork")
    line(slide, [(tx, 9.5), (tx, 29.5)], name="Change fork")

    specs = [
        (0.5, "Format migration", "Canonical JSON → role-card JSON", "All reference verdicts stay the same", "RQ2"),
        (20.5, "Permission edit", "Grant P1–O0", "8 of 32 reference verdicts flip per edited block", "RQ3"),
    ]
    for y, title_txt, sub, exp, rq in specs:
        mid = y + 9.0
        line(slide, [(tx, mid), (78.0, mid)], arrow=True, name="To " + rq)
        box(slide, 78.0, y, 212.0, 18.0, fill=WHITE, line=DARK, lw=1.1, name="Change " + rq)
        label(
            slide,
            80.5,
            y + 1.0,
            78.0,
            16.0,
            [[(title_txt, {"bold": True, "size": 14.0})], [(sub, {"color": MUTED, "size": SMALL})]],
            size=SMALL,
            anchor=MSO_ANCHOR.MIDDLE,
            name="Change title " + rq,
        )
        label(
            slide,
            160.0,
            y + 1.0,
            103.0,
            16.0,
            [[(exp, {})]],
            size=13.0,
            anchor=MSO_ANCHOR.MIDDLE,
            name="Expectation " + rq,
        )
        tag(slide, 266.0, y + 5.6, 21.0, rq, "Tag " + rq)

    # Three evidence swimlanes
    lanes = [
        ("Choose an interface", "RQ1", 43.0, 22.0),
        ("Test a change", "RQ2, RQ3", 68.5, 29.5),
        ("External & review", "RQ4, RQ5", 101.5, 20.5),
    ]
    for title_txt, rq, y, h in lanes:
        box(slide, 2.0, y, 288.0, h, fill=None, line=GRID, lw=1.0, name="Lane " + title_txt)
        box(
            slide,
            2.0,
            y,
            51.0,
            h,
            [[(title_txt, {"bold": True, "size": 13.5})], [(rq, {"color": BLUE, "bold": True, "size": SMALL})]],
            fill=PALE,
            line=GRID,
            size=13.0,
            anchor=MSO_ANCHOR.MIDDLE,
            margin=1.8,
            name="Lane label " + rq,
        )

    # Lane 1: RQ1
    box(
        slide,
        57.0,
        45.5,
        75.0,
        17.0,
        [[("Source pilot", B)], [("48 policy blocks · 1,536 requests", {"color": MUTED, "size": SMALL})]],
        fill=WHITE,
        line=DARK,
        size=13.5,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Pilot",
    )
    line(slide, [(132.0, 54.0), (159.0, 54.0)], arrow=True, name="Pilot to C1")
    label(
        slide,
        132.0,
        44.5,
        27.0,
        9.0,
        [[("frozen", {"color": MUTED})], [("decoders", {"color": MUTED})]],
        size=SMALL,
        align=C,
        line_spacing=0.88,
        margin=0,
        name="Pilot arrow label",
    )
    box(
        slide,
        159.0,
        45.5,
        79.0,
        17.0,
        [[("C1 test", B)], [("144 new blocks · 4,608 requests", {"color": MUTED, "size": SMALL})]],
        fill=ACCENT,
        line=DARK,
        size=13.5,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="C1",
    )
    label(
        slide,
        241.0,
        45.5,
        47.0,
        17.0,
        [[("Guard interfaces\nW, M, U, F", {"color": MUTED})]],
        size=SMALL,
        anchor=MSO_ANCHOR.MIDDLE,
        name="C1 note",
    )

    # Lane 2: RQ2, RQ3
    box(
        slide,
        57.0,
        71.5,
        93.0,
        23.5,
        [
            [("Transfer on new blocks  ", B), ("RQ2", {"color": BLUE, "bold": True, "size": SMALL})],
            [("C2 renderers on new blocks", {"color": MUTED, "size": SMALL})],
            [("Two 4 × 4 graphs share 48 blocks", {"color": MUTED, "size": SMALL})],
        ],
        fill=WHITE,
        line=NEUTRAL,
        dash=True,
        size=13.0,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Transfer on new blocks",
    )
    box(
        slide,
        159.0,
        71.5,
        72.0,
        23.5,
        [
            [("Paired subset", B)],
            [("48 of 144 C1 blocks\n1,536 matched requests", {"color": MUTED, "size": SMALL})],
        ],
        fill=WHITE,
        line=DARK,
        size=13.0,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Paired subset",
    )
    # Dashed non-arrow subset link from C1 to Paired subset
    line(slide, [(195.0, 62.5), (195.0, 71.5)], color=BLUE, dash=True, lw=1.3, name="Subset link")
    label(
        slide,
        197.0,
        63.0,
        24.0,
        6.5,
        [[("subset", {"italic": True, "color": BLUE, "bold": True})]],
        size=SMALL,
        name="Subset label",
    )
    # Fork from Paired subset to Format pairs and Permission edits
    line(slide, [(231.0, 83.2), (235.5, 83.2)], name="Pair stem")
    line(slide, [(235.5, 76.8), (235.5, 89.8)], name="Pair fork")
    line(slide, [(235.5, 76.8), (240.0, 76.8)], arrow=True, name="To format pairs")
    line(slide, [(235.5, 89.8), (240.0, 89.8)], arrow=True, name="To policy edits")
    box(
        slide,
        240.0,
        71.0,
        48.0,
        11.5,
        [[("Format pairs  ", B), ("RQ2", {"color": BLUE, "bold": True})]],
        fill=ACCENT,
        line=DARK,
        size=SMALL,
        margin=1.5,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Format pairs",
    )
    box(
        slide,
        240.0,
        84.0,
        48.0,
        11.5,
        [[("Policy edits  ", B), ("RQ3", {"color": BLUE, "bold": True})]],
        fill=ACCENT,
        line=DARK,
        size=SMALL,
        margin=1.5,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Permission edits",
    )

    # Both fixture sources enter RQ4. Only OpenFGA and the paired subset feed the main review replay.
    box(slide, 57.0, 103.5, 50.0, 16.5,
        [[("Cedar · Lakekeeper", B)], [("Native cases · RQ4", {"color": MUTED})]],
        size=SMALL, margin=1.5, anchor=MSO_ANCHOR.MIDDLE, name="Native cases")
    box(slide, 110.0, 103.5, 42.0, 16.5,
        [[("OpenFGA", B)], [("Workflows · RQ4", {"color": MUTED})]],
        size=SMALL, margin=1.5, anchor=MSO_ANCHOR.MIDDLE, name="OpenFGA workflows")
    line(slide, [(152.0, 111.8), (162.0, 111.8)], arrow=True, name="OpenFGA to replay")
    line(slide, [(195.0, 95.0), (195.0, 103.5)], arrow=True, name="Paired subset to replay")
    box(
        slide,
        162.0,
        103.5,
        83.0,
        16.5,
        [
            [("Review-budget replay", B)],
            [("Paired requests & OpenFGA · RQ5", {"color": MUTED, "size": SMALL})],
        ],
        fill=ACCENT,
        line=DARK,
        size=13.0,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Replay",
    )
    label(
        slide,
        247.5,
        103.5,
        41.5,
        16.5,
        [[("Quota flow:\nFig. 10", {"color": MUTED})]],
        size=SMALL,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Quota note",
    )

    label(
        slide,
        2.0,
        123.5,
        288.0,
        6.8,
        [[("HFR uses a locally fitted field decoder evaluated on held-out scenario groups (Supplementary Section S3).", {"color": MUTED})]],
        size=SMALL,
        name="HFR note",
    )


# ---------------------------------------------------------------- Figure 10
def fig_workflow(slide):
    # Top filtering chain
    box(
        slide,
        2.0,
        0.5,
        68.0,
        25.0,
        [
            [("1,603 OpenFGA checks", B)],
            [("1,504 passed screening", {"color": MUTED, "size": SMALL})],
            [("1,450 distinct requests", {"bold": True, "size": SMALL})],
        ],
        fill=WHITE,
        line=DARK,
        size=14.0,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Deduplicated",
    )
    line(slide, [(70.0, 13.0), (78.0, 13.0)], arrow=True, name="Dedup to window")
    box(
        slide,
        78.0,
        0.5,
        118.0,
        25.0,
        [
            [("Common 2,048-token window", B)],
            [("All 7 views fit for both guards:", {"size": SMALL})],
            [("1 complete · 3 isolated · 3 focused", {"color": MUTED, "size": SMALL})],
        ],
        fill=WHITE,
        line=DARK,
        size=14.0,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Window",
    )
    line(slide, [(196.0, 13.0), (204.0, 13.0)], arrow=True, name="Window to eligible")
    box(
        slide,
        204.0,
        0.5,
        86.0,
        25.0,
        [
            [("732 requests", {"bold": True, "size": 15.5})],
            [("24 workflows", {"bold": True, "size": 15.5, "color": BLUE})],
        ],
        fill=ACCENT,
        line=DARK,
        lw=1.5,
        size=15.5,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        align=C,
        name="Eligible",
    )

    # Clean parallel fork from the same 732/24 node (no duplicate segments)
    fy = 31.0
    line(slide, [(247.0, 25.5), (247.0, fy)], name="Split stem")
    line(slide, [(60.0, fy), (247.0, fy)], name="Split bar")
    line(slide, [(60.0, fy), (60.0, 36.5)], arrow=True, name="To ranking")
    line(slide, [(208.0, fy), (208.0, 36.5)], arrow=True, name="To review")

    # Left branch: Ranking
    box(slide, 2.0, 36.5, 116.0, 41.5, fill=None, line=NEUTRAL, lw=1.0, name="Ranking frame")
    label(
        slide,
        5.0,
        37.8,
        110.0,
        6.5,
        [[("Ranking", B), ("  macro-AUROC", {"color": MUTED, "size": SMALL})]],
        size=14.0,
        name="Ranking title",
    )
    box(
        slide,
        6.0,
        45.5,
        108.0,
        21.0,
        [
            [("21 two-class workflows", B)],
            [("Within-workflow AUROC, equal-weight mean", {"size": SMALL})],
        ],
        fill=WHITE,
        line=DARK,
        size=13.5,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Ranking box",
    )
    label(
        slide,
        6.0,
        68.5,
        108.0,
        8.0,
        [[("3 single-class workflows: AUROC undefined", {"color": MUTED})]],
        size=SMALL,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Ranking note",
    )

    # Both analysis branches use the extended population.
    box(
        slide,
        2.0,
        99.5,
        288.0,
        14.5,
        [
            [("8,192-token extension", B), ("  ·  includes the primary cohort", {})],
            [("1,450 requests in 34 workflows   ·   31 two-class workflows for ranking   ·   131 review slots", {"color": MUTED})],
        ],
        fill=WHITE,
        line=NEUTRAL,
        dash=True,
        size=SMALL,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Extended window note",
    )

    # Right branch: Review
    box(slide, 126.0, 36.5, 164.0, 60.0, fill=None, line=NEUTRAL, lw=1.0, name="Review frame")
    label(
        slide,
        129.0,
        37.8,
        158.0,
        6.5,
        [[("Review", B), ("  10% integer quota per workflow", {"color": MUTED, "size": SMALL})]],
        size=14.0,
        name="Review title",
    )
    box(
        slide,
        130.0,
        45.5,
        70.0,
        21.0,
        [
            [("All 24 workflows", B)],
            [("floor(0.10 × n) slots each", {"size": SMALL})],
        ],
        fill=WHITE,
        line=DARK,
        size=13.5,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Quota rule",
    )
    line(slide, [(200.0, 56.0), (208.0, 56.0)], arrow=True, name="Rule to result")
    box(
        slide,
        208.0,
        45.5,
        78.0,
        21.0,
        [
            [("13 workflows · 64 slots", B)],
            [("11 workflows receive zero", {"size": SMALL})],
        ],
        fill=ACCENT,
        line=DARK,
        lw=1.4,
        size=13.5,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Quota result",
    )
    box(
        slide,
        130.0,
        70.5,
        75.0,
        22.5,
        [
            [("Cutoff ties", B)],
            [("Expected detections under\na uniform split", {"color": MUTED, "size": SMALL})],
        ],
        fill=PALE,
        line=NEUTRAL,
        size=SMALL,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Cutoff ties",
    )
    box(
        slide,
        209.0,
        70.5,
        77.0,
        22.5,
        [
            [("Token-limited replay", B)],
            [("Score the affordable prefix\nin arrival order", {"color": MUTED, "size": SMALL})],
        ],
        fill=PALE,
        line=NEUTRAL,
        size=SMALL,
        margin=1.8,
        anchor=MSO_ANCHOR.MIDDLE,
        name="Token replay",
    )

    label(
        slide,
        2.0,
        115.5,
        288.0,
        6.5,
        [[("A workflow groups applications linked by a shared policy or fixture.", {"color": MUTED})]],
        size=SMALL,
        name="Footnote",
    )


BUILDERS = [fig_study, fig_method, fig_edit, fig_workflow]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=HERE.parent / "output" / "diagrams")
    outdir = parser.parse_args().output_dir
    outdir.mkdir(parents=True, exist_ok=True)
    deck = new_presentation()
    for build in BUILDERS:
        build(blank(deck))
    deck.save(outdir / "framework_sketches.pptx")

    single = new_presentation()
    fig_method(blank(single))
    single.save(outdir / "method.pptx")
    print(f"Saved framework_sketches.pptx and method.pptx in {outdir}")


if __name__ == "__main__":
    main()
