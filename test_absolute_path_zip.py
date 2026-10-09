import zipfile

zip_name = "absolute_path_project.zip"

with zipfile.ZipFile(zip_name, "w") as z:
    z.writestr("C:/outside.txt", "This file must never be extracted.")
    z.writestr("main.py", 'print("safe file")')

print("CREATED:", zip_name)

with zipfile.ZipFile(zip_name, "r") as z:
    print("ZIP CONTENTS:")
    for name in z.namelist():
        print(" -", name)