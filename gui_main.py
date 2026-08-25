"""Ponto de entrada da GUI: python gui_main.py"""

from gui.app import AstraApp


def main() -> None:
    app = AstraApp()
    app.mainloop()


if __name__ == "__main__":
    main()
