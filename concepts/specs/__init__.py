"""What each concept is: the words and the controls. The drawings are in concepts/draw/.

Each module has a SPECS list. A spec's controls are in encoder order, the most played one first, and their ids are
the keys the drawing function reads. linear() and friends are short ways to write the same few mappings.
"""


def knob(id, label, default, score, moves):
    """0 to 1, shown as the stock 00 to 99."""
    return dict(id=id, label=label, default=default, mapping=dict(kind="linear", minimum=0, maximum=1), unit="none",
                caption="stock00to99", precision=0, score=score, moves=moves)


def linear(id, label, default, lo, hi, score, moves, unit="none", precision=0):
    return dict(id=id, label=label, default=default, mapping=dict(kind="linear", minimum=lo, maximum=hi), unit=unit,
                caption="value", precision=precision, score=score, moves=moves)


def expo(id, label, default, lo, hi, score, moves, unit="none", precision=0):
    return dict(linear(id, label, default, lo, hi, score, moves, unit, precision),
                mapping=dict(kind="exponential", minimum=lo, maximum=hi))
