from typing import Any
class GroundingService:
    """
    Builds structured project/context information that will
    later be supplied to the LLM.

    Grounding is deterministic.

    It does not:
    - generate code
    - perform security validation
    - modify source code
    """

    @classmethod
    def build_context(
        cls,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Build deterministic grounding information from the
        normalized internal payload.
        """
        languages: set[str] = set()
        files: set[str] = set()
        sources: list[dict[str, Any]] = []
        # -------------------------------------------------
        # Normalized source collection
        # -------------------------------------------------

        payload_sources = payload.get(
            "sources",
            [],)
        if isinstance(payload_sources, list):
            for source in payload_sources:
                if not isinstance( source,  dict, ):
                    continue
                # -----------------------------------------
                # Language
                # -----------------------------------------
                language = source.get( "language" )
                if isinstance( language, str,) and language.strip():
                    normalized_language = ( language.strip().lower())
                    languages.add( normalized_language)
                # -----------------------------------------
                # Source path / filename
                # -----------------------------------------
                path = source.get( "path")
                filename = source.get("filename" )
                source_name = None
                if isinstance( path, str,) and path.strip():
                    source_name = path.strip()
                elif isinstance( filename, str, ) and filename.strip():
                    source_name = filename.strip()
                if source_name:
                    files.add(source_name)
                # -----------------------------------------
                # Source context
                # -----------------------------------------
                source_context = {
                    "type": source.get( "type" ),
                    "path": source_name,
                    "language": (
                        normalized_language
                        if isinstance(
                            language,
                            str,
                        )
                        and language.strip()
                        else "unknown"
                    ),
                }
                content = source.get("content" )
                if isinstance( content, str, ) and content.strip():
                    source_context["content"] = content
                sources.append( source_context )


        uploaded_files = payload.get( "files", [], )
        if isinstance( uploaded_files, list,):
            for file_info in uploaded_files:
                if not isinstance( file_info, dict, ):
                    continue
                filename = file_info.get( "filename" )
                if (
                    isinstance( filename, str,) and filename.strip() ):
                    files.add( filename.strip() )
        # -------------------------------------------------
        # Remove duplicate source entries
        # -------------------------------------------------
        unique_sources = []
        seen_sources = set()
        for source in sources:
            key = (
                source.get("type"),
                source.get("path"),
                source.get("language"),
            )
            if key in seen_sources:
                continue
            seen_sources.add(key)
            unique_sources.append( source )


        # -------------------------------------------------
        # Visual context from vision model
        # -------------------------------------------------

        image_context = payload.get("image_context")

        if (
            isinstance(image_context, str)
            and image_context.strip()
        ):
            visual_context = image_context.strip()
        else:
            visual_context = None



        # -------------------------------------------------
        # Grounding result
        # -------------------------------------------------
        return {
            "languages": sorted(
                languages
            ),
            "files": sorted(
                files
            ),
            "sources": unique_sources,
            "image_context": visual_context,
        }
