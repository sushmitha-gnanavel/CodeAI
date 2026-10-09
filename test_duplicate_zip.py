import zipfile

zip_name = "duplicate_files_project.zip"

with zipfile.ZipFile(zip_name, "w") as z:
    z.writestr("main.py", 'print("first version")')
    z.writestr("utils.py", 'print("helper")')
    z.writestr("main.py", 'print("second version")')

print("CREATED:", zip_name)

with zipfile.ZipFile(zip_name, "r") as z:
    print("ZIP CONTENTS:")

    for name in z.namelist():
        print(" -", name)

    print("\nMAIN.PY ENTRIES:")

    for info in z.infolist():
        if info.filename == "main.py":
            print(" -", z.read(info).decode())
