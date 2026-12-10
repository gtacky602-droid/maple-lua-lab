"""Update the legacy packaged test's visual expectations for R506, preserving its full battle replay."""


def current_loom_expectations(source):
    anchor = "body=slot.primary"
    helper = """def live_thread_count(color):
    return sum(d.kind=='rect' and d.color==color and d.h==3 and d.w>=100
               for d in core.frame(state,'sprite','legacy').draws.values())

"""
    changes = [
        (anchor, helper + anchor),
        (
            "assert not gold_threads(None,2)",
            "assert live_thread_count('#f4e7ce')==0 and live_thread_count('#dc424b')==0",
        ),
        (
            "assert len(gold_threads(None,2))==1",
            "assert live_thread_count('#f4e7ce')==0 and live_thread_count('#dc424b')==2",
        ),
        (
            "assert len(gold_threads(None,2))==2",
            "assert live_thread_count('#f4e7ce')==1 and live_thread_count('#dc424b')==2",
        ),
        (
            "assert len(gold_threads(6,3))==12",
            "assert sum(d.kind=='rect' and d.color=='#8c303b' and d.w==10 and d.h==9 for d in core.frame(state,'sprite','legacy').draws.values())==1",
        ),
        ("assert len(gold_threads(12,3))==8", "assert live_thread_count('#dc424b')==2"),
    ]
    for old, new in changes:
        if source.count(old) != 1:
            raise AssertionError("Unexpected original loom regression: " + old)
        source = source.replace(old, new)
    return source
