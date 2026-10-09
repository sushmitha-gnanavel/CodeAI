import random
import zipfile

zip_name = "total_size_limit_project.zip"
rng = random.Random(42)

with zipfile.ZipFile(
    zip_name,
    "w",
    compression=zipfile.ZIP_DEFLATED,
) as z:
    for i in range(12):
        # Deterministic, moderately compressible text
        data = bytearray(rng.choices(
            range(256),
            k=1024 * 1024,
        ))

        # Make it a valid UTF-8 Python source file
        content = (
            "# Generated test file\n"
            + "value = 'test'\n" * 100
            + "data = "
            + repr(bytes(data))
            + "\n"
        )

        z.writestr(f"file_{i:02}.py", content)

with zipfile.ZipFile(zip_name, "r") as z:
    total = sum(info.file_size for info in z.infolist())

    print("CREATED:", zip_name)
    print("ZIP ENTRIES:", len(z.infolist()))
    print("TOTAL UNCOMPRESSED BYTES:", total)
    print("TOTAL UNCOMPRESSED MiB:", round(total / (1024 * 1024), 2))
    print(
        "MAX COMPRESSION RATIO:",
        round(
            max(
                info.file_size / max(info.compress_size, 1)
                for info in z.infolist()
            ),
            2,
        ),
    )
