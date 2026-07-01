import sys
import tkinter as tk
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import assign2
import gui_assistant


class SmokeTests(unittest.TestCase):
    def test_assign2_initializes(self):
        assistant = assign2.PersonalAssistant()
        self.assertTrue(hasattr(assistant, "speaker"))
        self.assertTrue(hasattr(assistant, "listener"))
        assistant.running = False
        assistant.save_data()

    def test_gui_initializes(self):
        root = tk.Tk()
        root.withdraw()
        try:
            app = gui_assistant.GUIAssistant(root)
            self.assertTrue(hasattr(app, "text_display"))
            self.assertTrue(hasattr(app, "input_field"))
            app.running = False
            app.on_exit()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
