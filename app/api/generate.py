#import for the sandbox executor
import json
import tempfile
from pathlib import Path
from app.sandbox.docker_executor import DockerSandboxExecutor

from typing import Optional
from uuid import uuid4
from fastapi import (APIRouter,File,Form,HTTPException,UploadFile,)
from fastapi.responses import StreamingResponse
from app.schemas.request import GenerateRequest
from app.security.file_validator import (FileValidator,FileValidationError,)
from app.services.content_extractor import (ContentExtractor,ContentExtractionError,)
from app.services.payload_builder import (PayloadBuilder,)
from app.services.serializer import (PayloadSerializer,)
from app.services.response_sanitizer import (ResponseSanitizer,)
from app.services.code_block_extractor import (CodeBlockExtractor,CodeBlockExtractionError,)
from app.services.generated_code_security import (GeneratedCodeSecurity,)
from app.services.dependency_security import DependencySecurity
from app.services.generated_code_policy import (GeneratedCodePolicy,)
from app.services.output_parser import (OutputParser,OutputParseError,)
from app.services.project_assembler import (ProjectAssembler,ProjectAssemblyError,)
from app.services.project_zip_builder import (ProjectZipBuilder,)
from app.validation.client_validator import ( ClientValidator, ClientValidationError,)
from app.security.security_gateway import ( SecurityGateway,)
from app.policy.policy_checker import ( PolicyChecker,)
from app.policy.grounding import (  GroundingService,)
from app.policy.policy_rules import ( SUPPORTED_LANGUAGES,)
from app.ai.prompt_builder import ( PromptBuilder,)
from app.ai.dependencies import (get_model_adapter,get_vision_adapter,)
from app.ai.model_adapter import ( ModelGenerationError,)
import time
from app.services.existing_project_builder import (ExistingProjectBuilder, ExistingProjectBuilderError,)
from app.services.project_modifier import (ProjectModifier, ProjectModificationError,)
from app.services.project_context_builder import ProjectContextBuilder
from app.services.user_story_scenarios import (
    UserStoryScenarioGenerator,
    UserStoryScenarioError,
)
from app.services.test_generator import (
    TestGenerator,
    TestGenerationError,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["Code Generation"],)
@router.post(
    "/generate",)
async def generate_code(
    prompt: str = Form(...),
    code: Optional[str] = Form(None),
    language: Optional[str] = Form(None),
    file: UploadFile | None = File(None),
    execute: bool = Form(False),
    need_user_story: bool = Form(False),
    run_tests: bool = Form(False),
    user_story: Optional[str] = Form(None)
):
    request_id = str(uuid4())
    # -----------------------------------
    # Validate request schema
    # -----------------------------------
    try:
        request_data = GenerateRequest(
            prompt=prompt,
            code=code,
            language=language,
            need_user_story=need_user_story,
            run_tests=run_tests,
            user_story=user_story,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


# -----------------------------------
# Normalize and validate language
# -----------------------------------

    normalized_language = (
       request_data.language.strip().lower()
       if request_data.language
       else None
    )

    supported_languages = set(
         SUPPORTED_LANGUAGES.values()
    )

# Language is mandatory when existing code is supplied
    if request_data.code and not normalized_language:
       raise HTTPException(
         status_code=400,
         detail={
            "reason": (
                "Language is required "
                "when code is provided"
            ),
        },
    )

# Validate language whenever it is supplied
    if normalized_language and normalized_language not in supported_languages:
       raise HTTPException(
          status_code=400,
          detail={
            "reason": "Unsupported programming language",
            "language": request_data.language,
        },
    )
    # -----------------------------------
    # Application-level client validation
    # -----------------------------------

    try:
        ClientValidator.validate(
            prompt=request_data.prompt,
            code=request_data.code,
        )

    except ClientValidationError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    uploaded_files = []
    file_extension = None
    file_size = None

    # -----------------------------------
    # Validate uploaded file
    # -----------------------------------

    if file is not None:

        try:
            file_extension, file_size = (
                await FileValidator.validate(file)
            )

        except FileValidationError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "filename": file.filename,
                    "reason": str(exc),
                },
            ) from exc

        uploaded_files.append(
            {
                "filename": file.filename,
                "content_type": file.content_type,
                "extension": file_extension,
                "size": file_size,
                "validation": "passed",
            }
        )

    # -----------------------------------
    # Secure content extraction
    # -----------------------------------

    try:
        extracted_content = (
            await ContentExtractor.extract(
                prompt=request_data.prompt,
                code=request_data.code,
                language=normalized_language,
                file=file,
                extension=file_extension,
            )
        )

    except ContentExtractionError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "reason": str(exc),
            },
        ) from exc

    # -----------------------------------
    # Validate extracted content
    # -----------------------------------

    try:
        ClientValidator.validate_extracted_content(
            extracted_content.get("archive")
        )

    except ClientValidationError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc



# -----------------------------------
# BUILD EXISTING PROJECT
# -----------------------------------

    existing_project = None

    archive = extracted_content.get("archive")

    if archive:
      try:
           existing_project = ExistingProjectBuilder.build(
              archive,
              project_name="existing_project",
          )

      except ExistingProjectBuilderError as exc:
          raise HTTPException(
            status_code=422,
            detail={
                "reason": "Failed to build existing project",
                "message": str(exc),
            },
        ) from exc


        # -----------------------------------
    # BUILD EXISTING PROJECT CONTEXT
    # -----------------------------------

    project_context = None

    if existing_project is not None:
        try:
            project_context = ProjectContextBuilder.build(
                existing_project
            )

        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail={
                    "reason": "Failed to build project context",
                    "message": str(exc),
                },
            ) from exc

    # -----------------------------------
    # VISION MODEL PROCESSING
    # -----------------------------------

    image_data = extracted_content.get("image")

    if isinstance(image_data, dict):
        image_bytes = image_data.get("content")

        if not isinstance(image_bytes, bytes) or not image_bytes:
            raise HTTPException(
                status_code=422,
                detail={
                    "reason": "Validated image content is unavailable",
                },
            )

        vision_adapter = get_vision_adapter()

        try:
            vision_start=time.perf_counter()

            image_context = await vision_adapter.analyze_image(
                image_bytes=image_bytes,
                filename=image_data.get("filename"),
                context={
                    "prompt": extracted_content.get("prompt"),
                    "language": extracted_content.get("language"),
                },
            )
            print(f"\nVISION MODEL PROCESSING TIME: {time.perf_counter() - vision_start:.2f} seconds\n")

        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail={
                    "reason": "AI vision model processing failed",
                    "message": str(exc),
                },
            ) from exc

        extracted_content["image_context"] = image_context

        # Raw image bytes must never reach downstream
        # payload serialization or the text model.
        extracted_content["image"] = {
            key: value
            for key, value in image_data.items()
            if key != "content"
        }



    # -----------------------------------
    # INTERNAL PAYLOAD
    # -----------------------------------

    payload = PayloadBuilder.build(
        request_id=request_id,
        extracted_content=extracted_content,
        uploaded_files=uploaded_files,
        existing_project=existing_project,
        project_context=project_context,
    )

    # -----------------------------------
    # INTERNAL PAYLOAD SERIALIZATION
    # -----------------------------------

    try:
        serialized_payload = (
            PayloadSerializer.serialize(
                payload
            )
        )

    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=500,
            detail="Internal payload serialization failed",
        ) from exc

    # -----------------------------------
    # SECURITY GATEWAY
    # -----------------------------------

    try:
        security_result = SecurityGateway.inspect(
            serialized_payload
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=500,
            detail="Internal security inspection failed",
        ) from exc

    if not security_result["allowed"]:
        raise HTTPException(
            status_code=400,
            detail={
                "reason": "Security validation failed",
                "security": security_result,
            },
        )

    # -----------------------------------
    # POLICY CHECK
    # -----------------------------------

    policy_result = PolicyChecker.check(
        payload
    )
    if not policy_result["allowed"]:
        raise HTTPException(
            status_code=400,
            detail={
                "reason": "Coding policy validation failed",
                "policy": policy_result,
            },
     )
    # -----------------------------------
    # GROUNDING CONTEXT
    # -----------------------------------
    grounding_context = (
        GroundingService.build_context(
            payload
        )
    )
    # -----------------------------------
    # BUILD MODEL PROMPT
    # -----------------------------------
    model_prompt = PromptBuilder.build(
        payload["prompt"],
        {
            **grounding_context,
            "sources": payload.get(
                "sources",
                [],
            ),
        },
        project_context=payload.get(
            "project_context",
        ),
    )
    # -----------------------------------
    # AI MODEL GENERATION
    # -----------------------------------
    model_adapter = get_model_adapter()
    try:
        #trial-------
        coder_start = time.perf_counter()
        raw_model_output = await model_adapter.generate(
            prompt=model_prompt,
            context=grounding_context,
        )
        print(
    f"CODER MODEL TIME: "
    f"{time.perf_counter() - coder_start:.2f} seconds"
)
        print("\n========== RAW QWEN RESPONSE ==========")
        print(raw_model_output)
        print("========================================\n")
    except ModelGenerationError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "reason": "AI model generation failed",
                "message": str(exc),
            },
        ) from exc
    # -----------------------------------
    # PARSE MODEL OUTPUT
    # -----------------------------------
    try:
        parsed_output = OutputParser().parse(
            raw_model_output
        )
        print("\n========== PARSED OUTPUT ==========")
        print(parsed_output)
        print("===================================\n")
    except OutputParseError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "reason": "Invalid AI model output",
                "message": str(exc),
            },
        ) from exc
    # -----------------------------------
    # SAFE EXTERNAL RESPONSE
    # Extracted source code is NOT
    # returned to the client.
    # Only generated model output
    # is returned.
    # -----------------------------------
    try:
        safe_response_data = (
            ResponseSanitizer.sanitize_generated_output(
                parsed_output["content"]
            )
        )
        print("\n========== SANITIZED OUTPUT ==========")
        print(safe_response_data)
        print("======================================\n")
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "reason": "Invalid AI model output",
                "message": str(exc),
            },
        ) from exc
    # -----------------------------------
    # CODE BLOCK EXTRACTION
    # -----------------------------------
    try:
        extracted_output = CodeBlockExtractor.extract(
            {
                "content": safe_response_data["generated_code"]
            }
        )
        print("\n========== EXTRACTED OUTPUT ==========")
        print(extracted_output)
        print("======================================\n")
    except CodeBlockExtractionError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "reason": "Failed to extract generated code",
                "message": str(exc),
            },
        ) from exc
    #  GENERATED CODE SECURITY CHECK
    try:
        generated_security_result = (
           GeneratedCodeSecurity.scan(
            extracted_output["code_blocks"]
        )
    )
    except ValueError as exc:
       raise HTTPException(
          status_code=502,
          detail={
            "reason": "Generated code security scan failed",
            "message": str(exc),
        },
        ) from exc
    if not generated_security_result["allowed"]:
       raise HTTPException(
        status_code=422,
        detail={
            "reason": "Generated code failed security checks",
            "threats": generated_security_result["threats"],
        },
    )
    # -----------------------------------
    # STAGE 7 - DEPENDENCY SECURITY
    # -----------------------------------
    try:
        dependency_security_result = (
            DependencySecurity.scan(
                extracted_output["code_blocks"]
            )
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "reason": "Dependency security scan failed",
                "message": str(exc),
            },
        ) from exc
    if not dependency_security_result["allowed"]:
        raise HTTPException(
            status_code=422,
            detail={
                "reason": "Generated dependencies failed security checks",
                "findings": dependency_security_result["findings"],
            },
        )
# -----------------------------------
# GENERATED CODE POLICY
# -----------------------------------
    try:
      generated_policy_result = (
        GeneratedCodePolicy.check(
            extracted_output["code_blocks"]
        )
    )
    except ValueError as exc:
       raise HTTPException(
          status_code=502,
          detail={
            "reason": "Generated code policy check failed",
            "message": str(exc),
        },
    ) from exc
    if not generated_policy_result["allowed"]:
      raise HTTPException(
        status_code=422,
        detail={
            "reason": "Generated code failed policy checks",
            "violations": generated_policy_result["violations"],
        },
    )
    # -----------------------------------
    # PROJECT ASSEMBLY
    # -----------------------------------
    try:
        project = ProjectAssembler.assemble(
            extracted_output["code_blocks"],
            project_name="generated_project",
        )
    except ProjectAssemblyError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "reason": "Failed to assemble generated project",
                "message": str(exc),
            },
        ) from exc
# -----------------------------------
# EXISTING PROJECT MERGE
# -----------------------------------

    if existing_project is not None:
          try:
             project = ProjectModifier.merge(
                 existing_project=existing_project,
              generated_project=project,
               project_name=existing_project.get(
                "project_name",
                "modified_project",
                 ),
           )
          except ProjectModificationError as exc:
               raise HTTPException(
                  status_code=502,
                  detail={
                "reason": "Failed to modify existing project",
                "message": str(exc),
            },
              ) from exc

    # -----------------------------------
    # OPTIONAL USER-STORY TEST SCENARIOS
    # -----------------------------------
    if request_data.need_user_story:
        try:
            scenario_report = (
                await UserStoryScenarioGenerator.generate(
                    adapter=model_adapter,
                    user_story=request_data.user_story,
                    project=project,
                )
            )

            project["files"] = [
                entry
                for entry in project["files"]
                if entry["path"] != "codeai_user_story_report.json"
            ]

            project["files"].append({
                "path": "codeai_user_story_report.json",
                "language": "json",
                "content": json.dumps(
                    scenario_report,
                    indent=2,
                ),
            })

        except UserStoryScenarioError as exc:
            raise HTTPException(
                status_code=502,
                detail={
                    "reason": "User-story scenario generation failed",
                    "message": str(exc),
                },
            ) from exc
                # -----------------------------------
        # GENERATE PYTHON TEST FILES
        # -----------------------------------
        try:
            test_generation_report = await TestGenerator.generate(
                adapter=model_adapter,
                scenarios=scenario_report,
                project=project,
            )

            # Add generated test files to the project.
            project["files"].extend(
                test_generation_report["files"]
            )

            # Add a summary report without duplicating test contents.
            test_report = {
                "report_type": "test_generation",
                "execution_status": "not_executed",
                "file_count": test_generation_report["file_count"],
                "files": [
                    entry["path"]
                    for entry in test_generation_report["files"]
                ],
            }

            project["files"].append({
                "path": "codeai_test_generation_report.json",
                "language": "json",
                "content": json.dumps(
                    test_report,
                    indent=2,
                ),
            })

        except TestGenerationError as exc:
            raise HTTPException(
                status_code=502,
                detail={
                    "reason": "AI test generation failed",
                    "message": str(exc),
                },
            ) from exc


    # -----------------------------------
    # OPTIONAL DOCKER TEST EXECUTION
    # -----------------------------------
    if request_data.run_tests:
        test_execution_result = {
            "report_type": "test_execution",
            "execution_status": "not_executed",
            "success": False,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "timed_out": False,
        }

        try:
            with tempfile.TemporaryDirectory(
                prefix="codeai-test-"
            ) as temp_dir:
                root = Path(temp_dir).resolve()

                # Write project files into the temporary directory.
                for entry in project["files"]:
                    relative_path = entry["path"].replace("\\", "/")
                    parts = relative_path.split("/")

                    if (
                        not relative_path
                        or relative_path.startswith("/")
                        or ".." in parts
                        or (
                            len(relative_path) >= 2
                            and relative_path[1] == ":"
                        )
                    ):
                        raise ValueError("Unsafe project file path.")

                    destination = root.joinpath(*parts).resolve()

                    if root not in destination.parents:
                        raise ValueError(
                            "Project file path escapes temporary directory."
                        )

                    destination.parent.mkdir(
                        parents=True,
                        exist_ok=True,
                    )

                    destination.write_text(
                        entry["content"],
                        encoding="utf-8",
                    )

                # Required for unittest discovery with the project root.
                tests_dir = root / "tests"
                tests_dir.mkdir(parents=True, exist_ok=True)

                init_file = tests_dir / "__init__.py"
                if not init_file.exists():
                    init_file.write_text("", encoding="utf-8")

                # Execute tests inside the isolated Docker container.
                result = await DockerSandboxExecutor().execute_tests(
                    str(root)
                )

                test_execution_result = {
                    "report_type": "test_execution",
                    "execution_status": (
                        "passed"
                        if result.success
                        else "timed_out"
                        if result.timed_out
                        else "failed"
                    ),
                    "success": result.success,
                    "exit_code": result.exit_code,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "timed_out": result.timed_out,
                }

        except Exception:
            # Do not expose internal exception details.
            test_execution_result = {
                "report_type": "test_execution",
                "execution_status": "failed",
                "success": False,
                "exit_code": None,
                "stdout": "",
                "stderr": "Test execution could not be completed.",
                "timed_out": False,
            }

        # Add the test execution report to the generated ZIP.
        report_path = "codeai_test_execution_report.json"

        project["files"] = [
            entry
            for entry in project["files"]
            if entry["path"] != report_path
        ]

        project["files"].append({
            "path": report_path,
            "language": "json",
            "content": json.dumps(
                test_execution_result,
                indent=2,
            ),
        })

    # -----------------------------------
    # OPTIONAL DOCKER SANDBOX EXECUTION
    # -----------------------------------
    if execute:
        execution_result = {
            "success": False,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "timed_out": False,
        }
        try:
            with tempfile.TemporaryDirectory(
                prefix="codeai-run-"
            ) as temp_dir:
                root = Path(temp_dir).resolve()
                # Write validated project files into a temporary directory.
                for entry in project["files"]:
                    relative_path = entry["path"].replace("\\", "/")
                    parts = relative_path.split("/")
                    if (
                        not relative_path
                        or relative_path.startswith("/")
                        or ".." in parts
                        or (
                            len(relative_path) >= 2
                            and relative_path[1] == ":"
                        )
                    ):
                        raise ValueError(
                            "Unsafe project file path."
                        )
                    destination = root.joinpath(*parts).resolve()

                    if root not in destination.parents:
                        raise ValueError(
                            "Project file path escapes the temporary directory."
                        )
                    destination.parent.mkdir(
                        parents=True,
                        exist_ok=True,
                    )
                    destination.write_text(
                        entry["content"],
                        encoding="utf-8",
                    )
                # The current executor requires main.py at the project root.
                if not (root / "main.py").is_file():
                    execution_result["stderr"] = (
                        "Execution requires main.py at the project root."
                    )
                else:
                    result = await DockerSandboxExecutor().execute(
                        str(root)
                    )
                    execution_result = {
                        "success": result.success,
                        "exit_code": result.exit_code,
                        "stdout": result.stdout,
                        "stderr": result.stderr,
                        "timed_out": result.timed_out,
                    }
        except Exception:
            # Do not expose internal exception details to API users.
            execution_result = {
                "success": False,
                "exit_code": None,
                "stdout": "",
                "stderr": "Sandbox execution could not be completed.",
                "timed_out": False,
            }
        # Include the execution report in the downloaded ZIP.
        result_path = "codeai_execution_result.json"
        project["files"] = [
            entry
            for entry in project["files"]
            if entry["path"] != result_path]
        project["files"].append({
            "path": result_path,
            "language": "json",
            "content": json.dumps(
                execution_result,
                indent=2,
            ),
        })
    # -----------------------------------
    # PROJECT ZIP CREATION
    # -----------------------------------
    try:
        project_zip = ProjectZipBuilder.build(
            project
        )
    except ProjectAssemblyError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "reason": "Failed to create project ZIP",
                "message": str(exc),
            },
        ) from exc
    # -----------------------------------
    # ZIP DOWNLOAD RESPONSE
    # -----------------------------------
    return StreamingResponse(
        project_zip,
        media_type="application/zip",
        headers={
            "Content-Disposition": (
                'attachment; filename="generated_project.zip"'
            ),
            "X-Request-ID": request_id,
        },
    )
