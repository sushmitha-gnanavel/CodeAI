
import zipfile

import pytest


def test_duplicate_zip_entries(tmp_path):
    zip_path = tmp_path / "duplicate_files_project.zip"

    with zipfile.ZipFile(zip_path, "w") as z:
        z.writestr("main.py", 'print("first version")')
        z.writestr("utils.py", 'print("helper")')

        with pytest.warns(UserWarning, match="Duplicate name"):
            z.writestr("main.py", 'print("second version")')

    with zipfile.ZipFile(zip_path, "r") as z:
        main_entries = [
            info for info in z.infolist()
            if info.filename == "main.py"
        ]

        assert len(main_entries) == 2
        assert z.read(main_entries[0]).decode() == 'print("first version")'
        assert z.read(main_entries[1]).decode() == 'print("second version")'
