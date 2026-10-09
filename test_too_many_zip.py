import zipfile

zip_name = "too_many_files_project.zip"

with zipfile.ZipFile(zip_name, "w") as z:
    for i in range(101):
        z.writestr(
            f"file_{i:03}.py",
            f"print('file {i}')"
        )

print("CREATED:", zip_name)

with zipfile.ZipFile(zip_name, "r") as z:
    print("TOTAL ZIP ENTRIES:", len(z.infolist()))
    print("FIRST ENTRY:", z.namelist()[0])
    print("LAST ENTRY:", z.namelist()[-1])
