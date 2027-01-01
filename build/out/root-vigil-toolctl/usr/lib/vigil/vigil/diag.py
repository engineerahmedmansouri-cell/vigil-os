"""One place to say that something did not work.

Every surface here can degrade instead of dying: the bar without a security
summary, the launcher without its catalogue, the dock without an icon theme. That
is right - a desktop that refuses to draw because one file is missing is worse
than one that draws and says so - but until now most of those paths said nothing
anywhere, which is indistinguishable from a machine where everything is fine.

The desktop's own output goes to the session log, so stderr is the place. A
repeated identical failure is said once: a bar that refreshes every second would
otherwise fill the log with the same sentence, and a log nobody can read is the
same as no log.
"""
import sys

_said = set()


def warn(component, what, error=None):
    """Say it once, on stderr, with the name of the surface that failed."""
    key = (component, what, str(error))
    if key in _said:
        return
    _said.add(key)
    if error is None:
        print("%s: %s" % (component, what), file=sys.stderr)
    else:
        print("%s: %s: %s" % (component, what, error), file=sys.stderr)


def forget():
    """Forget what has been said. Only for tests."""
    _said.clear()
