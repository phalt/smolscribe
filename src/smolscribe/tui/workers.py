from collections.abc import Callable

from textual.screen import Screen


def call_screen(screen: Screen, callback: Callable[..., None], *args: object) -> bool:
    """Runs `callback` on the app thread. Returns False, and does not run it, when the screen has closed.

    The check is on the app thread, because a check in the worker can be out of date when the call runs. A closing
    screen stops running before it removes its widgets. On a dismiss, `is_attached` stays true until they are gone.
    """

    def call() -> bool:
        if not screen.is_running:
            return False
        callback(*args)
        return True

    return screen.app.call_from_thread(call)
