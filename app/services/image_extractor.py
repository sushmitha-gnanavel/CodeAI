from io import BytesIO
from typing import Any

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError


class ImageExtractionError(Exception):
    """Raised when image extraction or validation fails."""

    pass


class ImageExtractor:
    """
    Secure image validation and extraction.

    Pillow is used to verify that the uploaded content
    is actually a valid image.

    The filename extension is NOT trusted.
    """

    ALLOWED_EXTENSIONS = {
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
    }

    ALLOWED_FORMATS = {
        "PNG",
        "JPEG",
        "WEBP",
    }

    MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB

    MAX_IMAGE_PIXELS = 25_000_000

    @classmethod
    async def extract(
        cls,
        file: UploadFile,
        extension: str,
    ) -> dict[str, Any]:

        extension = extension.lower()

        # --------------------------------------------------
        # Extension validation
        # --------------------------------------------------

        if extension not in cls.ALLOWED_EXTENSIONS:

            raise ImageExtractionError(
                f"Unsupported image type: {extension}"
            )

        # --------------------------------------------------
        # Read file
        # --------------------------------------------------

        content = await file.read()

        await file.seek(0)

        if not content:

            raise ImageExtractionError(
                "Image file is empty"
            )

        # --------------------------------------------------
        # File size validation
        # --------------------------------------------------

        if len(content) > cls.MAX_IMAGE_SIZE:

            raise ImageExtractionError(
                "Image exceeds maximum allowed size "
                f"of {cls.MAX_IMAGE_SIZE // (1024 * 1024)} MB"
            )

        # --------------------------------------------------
        # Pillow validation
        # --------------------------------------------------

        try:

            image = Image.open(
                BytesIO(content)
            )

            # Force Pillow to read/decode the image.
            image.verify()

        except (
            UnidentifiedImageError,
            OSError,
            SyntaxError,
        ) as exc:

            raise ImageExtractionError(
                "Uploaded file is not a valid image"
            ) from exc

        # --------------------------------------------------
        # Re-open after verify()
        #
        # Pillow documentation requires reopening because
        # verify() invalidates the image object.
        # --------------------------------------------------

        try:

            image = Image.open(
                BytesIO(content)
            )

            image_format = image.format

            width, height = image.size

        except Exception as exc:

            raise ImageExtractionError(
                "Unable to inspect image"
            ) from exc

        # --------------------------------------------------
        # Format validation
        # --------------------------------------------------

        if image_format not in cls.ALLOWED_FORMATS:

            raise ImageExtractionError(
                f"Unsupported image format: "
                f"{image_format}"
            )

        # --------------------------------------------------
        # Pixel bomb protection
        # --------------------------------------------------

        pixel_count = width * height

        if pixel_count > cls.MAX_IMAGE_PIXELS:

            raise ImageExtractionError(
                "Image dimensions exceed the maximum "
                "allowed pixel count"
            )

        # --------------------------------------------------
        # Return sanitized metadata
        # --------------------------------------------------

        return {
            "filename": file.filename,
            "extension": extension,
            "format": image_format,
            "width": width,
            "height": height,
            "size": len(content),
            "content_type": file.content_type,
            "content": content,
        }