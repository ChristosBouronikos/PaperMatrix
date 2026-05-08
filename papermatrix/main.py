# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication

from papermatrix.core.utils import setup_logging
from papermatrix.ui.main_window import MainWindow


def main() -> int:
    if sys.version_info < (3, 11):
        raise SystemExit("PaperMatrix requires Python 3.11 or newer.")
    log_path = setup_logging()
    logging.getLogger(__name__).info("PaperMatrix app start. Log: %s", log_path)
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
