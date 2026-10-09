import zipfile

zip_name = "large_source_project.zip"

# Approximately 11 MB of text
content = "A" * (11 * 1024 * 1024)

with zipfile.ZipFile(
    zip_name,
    "w",
    compression=zipfile.ZIP_DEFLATED,
) as z:
    z.writestr("large_file.py", content)

print("CREATED:", zip_name)

with zipfile.ZipFile(zip_name, "r") as z:
    info = z.getinfo("large_file.py")

    print("UNCOMPRESSED SIZE:", info.file_size)
    print("COMPRESSED SIZE:", info.compress_size)
