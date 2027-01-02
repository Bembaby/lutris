"""Names and paths must be escaped before they are put into Pango markup, or the label stays empty."""

import os
import tempfile
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import MagicMock, patch

from gi.repository import Gdk, Gtk, Pango

from lutris.database.categories import Category
from lutris.game_actions import SingleGameActions
from lutris.gui.config.edit_category_games import EditCategoryGamesDialog
from lutris.gui.config.edit_saved_search import EditSavedSearchDialog
from lutris.gui.config.storage_box import StorageBox
from lutris.gui.dialogs import ErrorDialog, WarningDialog
from lutris.gui.dialogs.cloud_sync import CloudSyncConflictDialog
from lutris.gui.dialogs.cloud_sync_progress import CloudSyncProgressAdapter
from lutris.gui.dialogs.issue import IssueReportWindow
from lutris.gui.widgets.utils import get_widget_children
from lutris.installer.commands import CommandsMixin

NAME = "Might & Magic <Demo>"


class TestDialogMarkup(TestCase):
    def assert_shows(self, text, markup):
        _success, _attributes, shown, _accelerator = Pango.parse_markup(markup, -1, "\0")
        self.assertIn(text, shown)

    @skipUnless(Gdk.Display.get_default(), "needs a display")
    def test_cloud_sync_conflict(self):
        with patch.object(CloudSyncConflictDialog, "run", return_value=Gtk.ResponseType.CANCEL):
            with patch.object(CloudSyncConflictDialog, "destroy"):
                dialog = CloudSyncConflictDialog(NAME, "Saves & Settings")
        self.addCleanup(dialog.destroy)
        labels = [w.get_text() for w in get_widget_children(dialog.get_content_area(), Gtk.Label)]
        self.assertIn(NAME, labels[0])
        self.assertIn("Saves & Settings", labels[1])

    @skipUnless(Gdk.Display.get_default(), "needs a display")
    def test_long_messages(self):
        def get_labels(dialog_class, *args):
            with patch.object(dialog_class, "run", return_value=Gtk.ResponseType.CANCEL):
                with patch.object(dialog_class, "destroy"):
                    dialog = dialog_class(*args)
            self.addCleanup(dialog.destroy)
            return [w.get_text() for w in get_widget_children(dialog.get_message_area(), Gtk.Label)]

        for length in range(250, 257):
            with self.subTest(length=length):
                self.assertEqual(get_labels(ErrorDialog, "x" * length + NAME), [("x" * length + NAME)[:256] + "…"])

        # The warning ends with the question that its buttons answer
        question = "x" * 300 + "\n\nDo you want to change the game location anyway?"
        self.assertEqual(get_labels(WarningDialog, "Warning", question), ["Warning", question])

    def test_cloud_sync_progress(self):
        adapter = CloudSyncProgressAdapter(SimpleNamespace(name=NAME), MagicMock(), "pre-launch")
        adapter.progress_callback(0, 1, "Hearts & Minds.sav")
        self.assert_shows("Hearts & Minds.sav", adapter.get_progress().label_markup)
        adapter._finished = True
        adapter._error = "<urlopen error>"
        self.assert_shows("<urlopen error>", adapter.get_progress().label_markup)

    def test_missing_game_folder(self):
        path = "/no/such/folder/" + NAME
        actions = SimpleNamespace(game=MagicMock(get_browse_dir=lambda: path))
        with patch("lutris.game_actions.dialogs.NoticeDialog") as dialog:
            SingleGameActions.on_browse_files(actions, None)
        self.assert_shows(path, dialog.call_args.args[0])

    def test_issue_path(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = os.path.join(directory, "R&D")
            os.mkdir(folder)
            window = MagicMock(get_issue_info=lambda: {})
            with patch("lutris.gui.dialogs.issue.Gtk.FileDialog") as file_dialog:
                IssueReportWindow.on_save(window, None)
                on_selected = file_dialog.return_value.select_folder.call_args.args[-1]
            chooser = MagicMock()
            chooser.select_folder_finish.return_value.get_path.return_value = folder
            with patch("lutris.gui.dialogs.issue.NoticeDialog") as dialog:
                on_selected(chooser, None)
        self.assert_shows(folder, dialog.call_args.args[0])

    def test_delete_category(self):
        dialog = SimpleNamespace(category=Category(1, NAME, ""))
        with patch("lutris.gui.config.edit_category_games.QuestionDialog") as question:
            EditCategoryGamesDialog.on_delete_clicked(dialog, None)
        self.assert_shows(NAME, question.call_args.args[0]["title"])

    def test_merge_categories(self):
        dialog = MagicMock(category=Category(1, NAME, ""), category_games={})
        dialog.name_entry.get_text.return_value = "Beat & Done"
        dialog.description_entry.get_text.return_value = ""
        categories = [Category(1, NAME, ""), Category(2, "Beat & Done", "")]
        with (
            patch("lutris.gui.config.edit_category_games.QuestionDialog") as question,
            patch("lutris.gui.config.edit_category_games.get_widget_children", return_value=[]),
            patch("lutris.gui.config.edit_category_games.categories_db.get_categories", return_value=categories),
        ):
            EditCategoryGamesDialog.on_save(dialog, None)
        settings = question.call_args.args[0]
        self.assert_shows(NAME, settings["title"])
        self.assert_shows("Beat & Done", settings["title"])
        self.assert_shows("Beat & Done", settings["question"])

    def test_delete_saved_search(self):
        dialog = SimpleNamespace(original_search=SimpleNamespace(name=NAME))
        with patch("lutris.gui.config.edit_saved_search.QuestionDialog") as question:
            EditSavedSearchDialog.on_delete_clicked(dialog, None)
        self.assert_shows(NAME, question.call_args.args[0]["title"])

    def test_missing_cache_path(self):
        path = "/no/such/folder/" + NAME
        box = SimpleNamespace(error_boxes={"pga_cache_path": MagicMock()})
        with patch("lutris.gui.config.storage_box.get_custom_cache_path", return_value=path):
            StorageBox.update_pga_cache_path_warning(box)
        self.assert_shows(path, box.error_boxes["pga_cache_path"].show_markup.call_args.args[0])

    def get_disc_prompt(self, **data):
        interpreter = MagicMock()
        interpreter._check_required_params = MagicMock()
        CommandsMixin.insert_disc(interpreter, data)
        return interpreter.interpreter_ui_delegate.begin_disc_prompt.call_args.args[0]

    def test_insert_disc(self):
        message = "Please insert your Black & White 2 installation disc."
        markup = self.get_disc_prompt(message=message, requires="B&W2.exe")
        self.assert_shows(message, markup)
        self.assert_shows("B&W2.exe", markup)

    def test_insert_disc_keeps_valid_markup(self):
        markup = self.get_disc_prompt(message="Insert <b>disc 2</b>", requires="setup.exe")
        self.assertIn("<b>disc 2</b>", markup)
