import uuid
from fastapi.responses import StreamingResponse
from datetime import datetime, timezone
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.dependencies import get_model_adapter
from app.ai.model_adapter import ModelGenerationError

from app.api.workflow_dependencies import get_current_owner_id

from app.database.models import (Workflow, UserStory, TestScenario, DevelopmentPlanRecord,)
from app.database.session import get_db

from app.schemas.workflow import (
    WorkflowCreateRequest,
    WorkflowProjectGenerationRequest,
    WorkflowResponse,
    UserStoryCreateRequest,
    UserStoryUpdateRequest,
    UserStoryResponse,
    UserStoryListResponse,
    TestScenarioCreateRequest,
    TestScenarioResponse,
    TestScenarioListResponse,
    TestScenarioUpdateRequest,
)

from app.services.workflow_story_generator import (
    WorkflowStoryGenerator,
    WorkflowStoryGenerationError,
)

from app.services.workflow_scenario_generator import (
    WorkflowScenarioGenerator,
    WorkflowScenarioGenerationError,
)

from app.agents.orchestrator import (
    AIOrchestrator,
    OrchestratorError,
)

from app.schemas.agent import DevelopmentPlan

from app.agents.technology_stack_analyzer import (
    TechnologyStackAnalyzer,
    TechnologyStackAnalysisError,
)
from app.schemas.technology_stack import TechnologyStack

from app.schemas.technology_stack_approval import (
    TechnologyStackApprovalRequest,
)

from app.services.workflow_code_generator import (
    WorkflowCodeGenerationError,
)

from app.services.project_zip_builder import ProjectZipBuilder

from app.services.workflow_orchestrator import (
    WorkflowOrchestrator,
    WorkflowOrchestrationError,
)


router = APIRouter(
    prefix="/api/v1/workflows",
    tags=["Workflow Management"],
)


def get_owned_workflow(db: Session, workflow_id: str, owner_id: str):
    workflow = db.scalar(
        select(Workflow).where(
            Workflow.id == workflow_id,
            Workflow.owner_id == owner_id,
        )
    )

    if workflow is None:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found.",
        )

    return workflow


def get_explicit_technology_choices(stack_data: dict) -> dict:
    """
    Collect explicitly requested technologies so they
    cannot be accidentally replaced during approval.
    """
    explicit_choices = {}

    def collect(value, path=""):
        if isinstance(value, dict):
            if value.get("source") == "explicit":
                explicit_choices[path] = value.get("name")
                return

            for key, child in value.items():
                child_path = f"{path}.{key}" if path else key
                collect(child, child_path)

        elif isinstance(value, list):
            for index, child in enumerate(value):
                if (
                    isinstance(child, dict)
                    and child.get("source") == "explicit"
                ):
                    item_path = f"{path}[{child.get('name')}]"
                    explicit_choices[item_path] = child.get("name")
                else:
                    collect(child, f"{path}[{index}]")

    collect(stack_data)
    return explicit_choices


def validate_stack_for_approval(stack: TechnologyStack):
    choices = [
        stack.backend.language,
        stack.backend.framework,
        stack.frontend.framework,
        *stack.frontend.technologies,
        stack.database,
        stack.orm,
        stack.architecture,
    ]

    unresolved = [
        choice
        for choice in choices
        if choice.source in ("inferred", "unspecified")
    ]

    if unresolved:
        raise HTTPException(
            status_code=400,
            detail=(
                "Review all inferred and unspecified technology "
                "choices before approving the stack."
            ),
        )


def validate_stack_for_autonomous_approval(
    stack: TechnologyStack,
) -> list[str]:
    """
    Validate an AI-recommended stack before automatic approval.

    Explicit and inferred choices are accepted.
    Unspecified choices and conflicts prevent approval.
    """

    issues = []

    if stack.conflicts:
        issues.extend(stack.conflicts)

    if stack.backend.language.source == "unspecified":
        issues.append("Backend programming language is missing.")

    if stack.backend.framework.source == "unspecified":
        issues.append("Backend framework decision is unresolved.")

    if stack.frontend.framework.source == "unspecified":
        issues.append("Frontend framework decision is unresolved.")

    if not stack.frontend.technologies:
        issues.append("No frontend technologies were selected.")

    for technology in stack.frontend.technologies:
        if technology.source == "unspecified":
            issues.append(
                f"Frontend technology decision is unresolved: "
                f"{technology.name or 'unnamed'}."
            )

    if stack.database.source == "unspecified":
        issues.append("Database decision is unresolved.")

    if stack.orm.source == "unspecified":
        issues.append("ORM decision is unresolved.")

    if stack.architecture.source == "unspecified":
        issues.append("Architecture decision is unresolved.")

    if (
        stack.database.source == "not_required"
        and stack.orm.source != "not_required"
    ):
        issues.append(
            "ORM must be marked not_required when no database is used."
        )

    if stack.clarifications:
        issues.extend(stack.clarifications)

    return issues


def ensure_stories_editable(workflow: Workflow):
    if workflow.status != "stories_pending_review":
        raise HTTPException(
            status_code=409,
            detail="Stories can no longer be modified in this workflow stage.",
        )


@router.post(
    "",
    response_model=WorkflowResponse,
    status_code=201,
)
def create_workflow(
    request: WorkflowCreateRequest,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = Workflow(
    owner_id=owner_id,
    requirements=request.requirements,
    programming_language=request.programming_language,
    execution_mode=request.execution_mode,
    status="stories_pending_review",
)

    try:
        db.add(workflow)
        db.commit()
        db.refresh(workflow)
        return workflow

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save the workflow.",
        ) from exc


@router.get(
    "/{workflow_id}",
    response_model=WorkflowResponse,
)
def get_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    return get_owned_workflow(db, workflow_id, owner_id)


@router.post(
    "/{workflow_id}/analyze-stack",
    response_model=TechnologyStack,
)
async def analyze_workflow_stack(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)

    
    # Do not allow re-analysis when a technology stack already exists.
    if workflow.technology_stack:
        raise HTTPException(
            status_code=409,
            detail="A technology stack already exists for this workflow.",
        )

    existing_stories = db.scalars(
        select(UserStory).where(
            UserStory.workflow_id == workflow_id
        )
    ).all()

    # Normal workflow: stack analysis before story generation.
    if workflow.status == "stories_pending_review":
        if existing_stories:
            raise HTTPException(
                status_code=409,
                detail="Technology stack cannot be changed after story generation.",
            )

    # Recovery workflow: allow analysis after approved scenarios
    # only when all existing stories and scenarios are approved.
    elif workflow.status == "scenarios_approved":
        if not existing_stories:
            raise HTTPException(
                status_code=409,
                detail="Approved user stories are required for stack analysis.",
            )

        existing_scenarios = db.scalars(
            select(TestScenario).where(
                TestScenario.workflow_id == workflow_id
            )
        ).all()

        if not existing_scenarios:
            raise HTTPException(
                status_code=409,
                detail="Approved test scenarios are required for stack analysis.",
            )

        if any(not story.approved for story in existing_stories):
            raise HTTPException(
                status_code=409,
                detail="All user stories must be approved before stack analysis.",
            )

        if any(not scenario.approved for scenario in existing_scenarios):
            raise HTTPException(
                status_code=409,
                detail="All test scenarios must be approved before stack analysis.",
            )

    else:
        raise HTTPException(
            status_code=409,
            detail="Technology stack cannot be changed at this workflow stage.",
        )

    
    adapter = get_model_adapter()


    try:
        technology_stack = await TechnologyStackAnalyzer.analyze(
        adapter=adapter,
        requirements=workflow.requirements,
        programming_language=workflow.programming_language,
        execution_mode=workflow.execution_mode,
    )
        if workflow.execution_mode == "autonomous":
            approval_issues = validate_stack_for_autonomous_approval(
                technology_stack
            )

            if approval_issues:
                technology_stack.approved = False
                technology_stack.requires_confirmation = True
            else:
                technology_stack.approved = True
                technology_stack.requires_confirmation = False

        else:
            technology_stack.approved = False
            technology_stack.requires_confirmation = True

    except ModelGenerationError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI model generation failed.",
        ) from exc

    except TechnologyStackAnalysisError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    try:
        workflow.technology_stack = technology_stack.model_dump(
            mode="json"
        )

        db.commit()
        db.refresh(workflow)

        return technology_stack

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save the analyzed technology stack.",
        ) from exc


@router.put(
    "/{workflow_id}/approve-stack",
    response_model=TechnologyStack,
)
def approve_workflow_stack(
    workflow_id: str,
    request: TechnologyStackApprovalRequest,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(
        db,
        workflow_id,
        owner_id,
    )

    
    if workflow.status not in (
        "stories_pending_review",
        "scenarios_approved",
    ):
        raise HTTPException(
            status_code=409,
            detail="Technology stack cannot be modified at this workflow stage.",
        )

    if workflow.status == "scenarios_approved":
        stories = db.scalars(
            select(UserStory).where(
                UserStory.workflow_id == workflow_id
            )
        ).all()

        scenarios = db.scalars(
            select(TestScenario).where(
                TestScenario.workflow_id == workflow_id
            )
        ).all()

        if not stories or any(not story.approved for story in stories):
            raise HTTPException(
                status_code=409,
                detail="All user stories must be approved before stack approval.",
            )

        if not scenarios or any(
            not scenario.approved for scenario in scenarios
        ):
            raise HTTPException(
                status_code=409,
                detail="All test scenarios must be approved before stack approval.",
            )

    if not workflow.technology_stack:
        raise HTTPException(
            status_code=409,
            detail="Analyze the technology stack before approving it.",
        )

    original_stack = TechnologyStack.model_validate(
        workflow.technology_stack
    )

    submitted_stack = request.technology_stack

    original_explicit = get_explicit_technology_choices(
        original_stack.model_dump(mode="json")
    )

    submitted_choices = get_explicit_technology_choices(
        submitted_stack.model_dump(mode="json")
    )

    for path, name in original_explicit.items():
        if submitted_choices.get(path) != name:
            raise HTTPException(
                status_code=400,
                detail=f"Explicit technology cannot be changed: {path}",
            )

    # Verify that all technology choices have been reviewed.
    validate_stack_for_approval(submitted_stack)

    # The user has now confirmed the technology decisions.
    submitted_stack.requires_confirmation = False
    submitted_stack.approved = True

    try:
        workflow.technology_stack = submitted_stack.model_dump(
            mode="json"
        )

        db.commit()
        db.refresh(workflow)

        return submitted_stack

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not approve the technology stack.",
        ) from exc


@router.post("/{workflow_id}/generate-stories")
async def generate_workflow_stories(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)

    existing_stories = db.scalars(
        select(UserStory).where(
            UserStory.workflow_id == workflow_id
        )
    ).all()

    if existing_stories:
        raise HTTPException(
            status_code=409,
            detail="User stories have already been generated for this workflow.",
        )

    ensure_stories_editable(workflow)

    adapter = get_model_adapter()

    try:
        generated_stories = await WorkflowStoryGenerator.generate(
            adapter=adapter,
            requirements=workflow.requirements,
            programming_language=workflow.programming_language,
        )

    except ModelGenerationError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI model generation failed.",
        ) from exc

    except WorkflowStoryGenerationError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    try:
        for position, story in enumerate(generated_stories):
            db.add(
                UserStory(
                    workflow_id=workflow_id,
                    title=story["title"],
                    description=story["description"],
                    priority=story["priority"],
                    approved=False,
                    position=position,
                )
            )

        db.commit()

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save generated user stories.",
        ) from exc

    return get_workflow_stories(
        workflow_id=workflow_id,
        db=db,
        owner_id=owner_id,
    )


@router.get(
    "/{workflow_id}/stories",
    response_model=UserStoryListResponse,
)
def get_workflow_stories(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    get_owned_workflow(db, workflow_id, owner_id)

    stories = db.scalars(
        select(UserStory)
        .where(UserStory.workflow_id == workflow_id)
        .order_by(UserStory.position, UserStory.id)
    ).all()

    return {
        "stories": stories,
        "total": len(stories),
    }


@router.post(
    "/{workflow_id}/stories",
    response_model=UserStoryResponse,
    status_code=201,
)
def add_user_story(
    workflow_id: str,
    request: UserStoryCreateRequest,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)
    ensure_stories_editable(workflow)


    last_story = db.scalar(
        select(UserStory)
        .where(UserStory.workflow_id == workflow_id)
        .order_by(UserStory.position.desc(), UserStory.id.desc())
        .limit(1)
    )

    next_position = last_story.position + 1 if last_story else 0

    story = UserStory(
        workflow_id=workflow_id,
        title=request.title,
        description=request.description,
        priority=request.priority,
        approved=False,
        position=next_position,
    )

    try:
        db.add(story)
        db.commit()
        db.refresh(story)
        return story

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not add the user story.",
        ) from exc


@router.put(
    "/{workflow_id}/stories/{story_id}",
    response_model=UserStoryResponse,
)
def update_user_story(
    workflow_id: str,
    story_id: int,
    request: UserStoryUpdateRequest,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)
    ensure_stories_editable(workflow)

    story = db.scalar(
        select(UserStory).where(
            UserStory.id == story_id,
            UserStory.workflow_id == workflow_id,
        )
    )

    if story is None:
        raise HTTPException(
            status_code=404,
            detail="User story not found.",
        )

    try:
        for field, value in request.model_dump(exclude_unset=True).items():
            setattr(story, field, value)

        db.commit()
        db.refresh(story)
        return story

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update the user story.",
        ) from exc


@router.delete(
    "/{workflow_id}/stories/{story_id}",
)
def delete_user_story(
    workflow_id: str,
    story_id: int,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)
    ensure_stories_editable(workflow)

    story = db.scalar(
        select(UserStory).where(
            UserStory.id == story_id,
            UserStory.workflow_id == workflow_id,
        )
    )

    if story is None:
        raise HTTPException(
            status_code=404,
            detail="User story not found.",
        )

    try:
        db.delete(story)
        db.flush()

        remaining_stories = db.scalars(
            select(UserStory)
            .where(UserStory.workflow_id == workflow_id)
            .order_by(UserStory.position, UserStory.id)
        ).all()

        for position, remaining_story in enumerate(remaining_stories):
            remaining_story.position = position

        db.commit()

        return {
            "message": "User story deleted successfully.",
            "deleted_story_id": story_id,
        }

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not delete the user story.",
        ) from exc


@router.post("/{workflow_id}/approve-stories")
def approve_all_stories(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)
    ensure_stories_editable(workflow)

    stories = db.scalars(
        select(UserStory).where(
            UserStory.workflow_id == workflow_id
        )
    ).all()

    if not stories:
        raise HTTPException(
            status_code=400,
            detail="There are no stories to approve.",
        )

    try:
        for story in stories:
            story.approved = True

        workflow.status = "stories_approved"

        db.commit()

        return {
            "message": "All user stories approved successfully.",
            "total_approved": len(stories),
            "workflow_status": workflow.status,
        }

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not approve user stories.",
        ) from exc



def ensure_scenarios_editable(workflow: Workflow):
    if workflow.status != "scenarios_pending_review":
        raise HTTPException(
            status_code=409,
            detail="Scenarios can no longer be modified in this workflow stage.",
        )


def get_owned_scenario(
    db: Session,
    workflow_id: str,
    scenario_record_id: int,
):
    scenario = db.scalar(
        select(TestScenario).where(
            TestScenario.id == scenario_record_id,
            TestScenario.workflow_id == workflow_id,
        )
    )

    if scenario is None:
        raise HTTPException(
            status_code=404,
            detail="Test scenario not found.",
        )

    return scenario


def get_workflow_scenarios(
    workflow_id: str,
    db: Session,
    owner_id: str,
):
    get_owned_workflow(db, workflow_id, owner_id)

    scenarios = db.scalars(
        select(TestScenario)
        .where(TestScenario.workflow_id == workflow_id)
        .order_by(TestScenario.position, TestScenario.id)
    ).all()

    return {
        "scenarios": scenarios,
        "total": len(scenarios),
    }


@router.post(
    "/{workflow_id}/generate-scenarios",
    response_model=TestScenarioListResponse,
)
async def generate_workflow_scenarios(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)

    if workflow.status != "stories_approved":
        raise HTTPException(
            status_code=409,
            detail="Approve all user stories before generating scenarios.",
        )

    existing_scenarios = db.scalars(
        select(TestScenario).where(
            TestScenario.workflow_id == workflow_id
        )
    ).all()

    if existing_scenarios:
        raise HTTPException(
            status_code=409,
            detail="Scenarios have already been generated for this workflow.",
        )

    stories = db.scalars(
        select(UserStory)
        .where(
            UserStory.workflow_id == workflow_id,
            UserStory.approved.is_(True),
        )
        .order_by(UserStory.position, UserStory.id)
    ).all()

    if not stories:
        raise HTTPException(
            status_code=400,
            detail="No approved user stories are available.",
        )

    story_data = [
        {
            "id": story.id,
            "title": story.title,
            "description": story.description,
            "priority": story.priority,
        }
        for story in stories
    ]

    adapter = get_model_adapter()

    try:
        generated_scenarios = await WorkflowScenarioGenerator.generate(
            adapter=adapter,
            requirements=workflow.requirements,
            programming_language=workflow.programming_language,
            stories=story_data,
        )

    except ModelGenerationError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI model generation failed.",
        ) from exc

    except WorkflowScenarioGenerationError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    try:
        for position, scenario in enumerate(generated_scenarios):
            db.add(
                TestScenario(
                    workflow_id=workflow_id,
                    user_story_id=scenario["user_story_id"],
                    scenario_id=scenario["scenario_id"],
                    title=scenario["title"],
                    description=scenario["description"],
                    priority=scenario["priority"],
                    preconditions=scenario["preconditions"],
                    steps=scenario["steps"],
                    expected_result=scenario["expected_result"],
                    approved=False,
                    position=position,
                )
            )

        workflow.status = "scenarios_pending_review"

        db.commit()

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save generated test scenarios.",
        ) from exc

    return get_workflow_scenarios(
        workflow_id=workflow_id,
        db=db,
        owner_id=owner_id,
    )


@router.get(
    "/{workflow_id}/scenarios",
    response_model=TestScenarioListResponse,
)
def list_workflow_scenarios(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    return get_workflow_scenarios(
        workflow_id=workflow_id,
        db=db,
        owner_id=owner_id,
    )


@router.post(
    "/{workflow_id}/scenarios",
    response_model=TestScenarioResponse,
    status_code=201,
)
def add_test_scenario(
    workflow_id: str,
    request: TestScenarioCreateRequest,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)
    ensure_scenarios_editable(workflow)

    story = db.scalar(
        select(UserStory).where(
            UserStory.id == request.user_story_id,
            UserStory.workflow_id == workflow_id,
            UserStory.approved.is_(True),
        )
    )

    if story is None:
        raise HTTPException(
            status_code=400,
            detail="Select a valid approved user story.",
        )

    last_scenario = db.scalar(
        select(TestScenario)
        .where(TestScenario.workflow_id == workflow_id)
        .order_by(TestScenario.position.desc(), TestScenario.id.desc())
        .limit(1)
    )

    next_position = (
        last_scenario.position + 1 if last_scenario else 0
    )

    scenario = TestScenario(
        workflow_id=workflow_id,
        user_story_id=request.user_story_id,
        scenario_id=f"MANUAL-{uuid.uuid4().hex[:12].upper()}",
        title=request.title,
        description=request.description,
        priority=request.priority,
        preconditions=request.preconditions,
        steps=request.steps,
        expected_result=request.expected_result,
        approved=False,
        position=next_position,
    )

    try:
        db.add(scenario)
        db.commit()
        db.refresh(scenario)
        return scenario

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not add the test scenario.",
        ) from exc


@router.put(
    "/{workflow_id}/scenarios/{scenario_record_id}",
    response_model=TestScenarioResponse,
)
def update_test_scenario(
    workflow_id: str,
    scenario_record_id: int,
    request: TestScenarioUpdateRequest,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)
    ensure_scenarios_editable(workflow)

    scenario = get_owned_scenario(
        db, workflow_id, scenario_record_id
    )

    try:
        for field, value in request.model_dump(exclude_unset=True).items():
            setattr(scenario, field, value)

        db.commit()
        db.refresh(scenario)
        return scenario

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update the test scenario.",
        ) from exc


@router.delete(
    "/{workflow_id}/scenarios/{scenario_record_id}",
)
def delete_test_scenario(
    workflow_id: str,
    scenario_record_id: int,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)
    ensure_scenarios_editable(workflow)

    scenario = get_owned_scenario(
        db, workflow_id, scenario_record_id
    )

    try:
        db.delete(scenario)
        db.flush()

        remaining = db.scalars(
            select(TestScenario)
            .where(TestScenario.workflow_id == workflow_id)
            .order_by(TestScenario.position, TestScenario.id)
        ).all()

        for position, item in enumerate(remaining):
            item.position = position

        db.commit()

        return {
            "message": "Test scenario deleted successfully.",
            "deleted_scenario_id": scenario_record_id,
        }

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not delete the test scenario.",
        ) from exc


@router.post("/{workflow_id}/approve-scenarios")
def approve_all_scenarios(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)
    ensure_scenarios_editable(workflow)

    scenarios = db.scalars(
        select(TestScenario).where(
            TestScenario.workflow_id == workflow_id
        )
    ).all()

    if not scenarios:
        raise HTTPException(
            status_code=400,
            detail="There are no scenarios to approve.",
        )

    try:
        for scenario in scenarios:
            scenario.approved = True

        workflow.status = "scenarios_approved"

        db.commit()

        return {
            "message": "All test scenarios approved successfully.",
            "total_approved": len(scenarios),
            "workflow_status": workflow.status,
        }

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not approve test scenarios.",
        ) from exc


@router.post(
    "/{workflow_id}/plan",
    response_model=DevelopmentPlan,
)
async def create_workflow_development_plan(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    # 1. Verify workflow ownership.
    workflow = get_owned_workflow(
        db,
        workflow_id,
        owner_id,
    )

    # Technology stack must be analyzed and approved first.
    if not workflow.technology_stack:
        raise HTTPException(
            status_code=409,
            detail="Analyze and approve the technology stack before planning.",
        )

    try:
        approved_stack = TechnologyStack.model_validate(
            workflow.technology_stack
        )
    except Exception as exc:
        raise HTTPException(
            status_code=409,
            detail="The saved technology stack is invalid. Analyze it again.",
        ) from exc

    if not approved_stack.approved:
        raise HTTPException(
            status_code=409,
            detail="Approve the technology stack before creating the development plan.",
        )

    if approved_stack.requires_confirmation:
        raise HTTPException(
            status_code=409,
            detail="Technology stack confirmation is still pending.",
        )


    # 2. Planning is allowed only after scenario approval.
    if workflow.status != "scenarios_approved":
        raise HTTPException(
            status_code=409,
            detail="Approve all test scenarios before creating the development plan.",
        )

    # 3. Retrieve all stories.
    stories = db.scalars(
        select(UserStory)
        .where(UserStory.workflow_id == workflow_id)
        .order_by(UserStory.position, UserStory.id)
    ).all()

    # 4. Retrieve all scenarios.
    scenarios = db.scalars(
        select(TestScenario)
        .where(TestScenario.workflow_id == workflow_id)
        .order_by(TestScenario.position, TestScenario.id)
    ).all()

    if not stories:
        raise HTTPException(
            status_code=400,
            detail="No user stories are available.",
        )

    if not scenarios:
        raise HTTPException(
            status_code=400,
            detail="No test scenarios are available.",
        )

    # 5. Verify every record is approved.
    if any(not story.approved for story in stories):
        raise HTTPException(
            status_code=409,
            detail="All user stories must be approved.",
        )

    if any(not scenario.approved for scenario in scenarios):
        raise HTTPException(
            status_code=409,
            detail="All test scenarios must be approved.",
        )

    # 6. Prepare trusted database context for the agent.
    workflow_data = {
        "requirements": workflow.requirements,
        "programming_language": workflow.programming_language,
        "technology_stack": workflow.technology_stack,
    }

    story_data = [
        {
            "id": story.id,
            "title": story.title,
            "description": story.description,
            "priority": story.priority,
        }
        for story in stories
    ]

    scenario_data = [
        {
            "id": scenario.scenario_id,
            "user_story_id": scenario.user_story_id,
            "title": scenario.title,
            "description": scenario.description,
            "priority": scenario.priority,
            "preconditions": scenario.preconditions,
            "steps": scenario.steps,
            "expected_result": scenario.expected_result,
        }
        for scenario in scenarios
    ]

    # 7. Ask the AI orchestrator to create the plan.
    adapter = get_model_adapter()

    orchestrator = AIOrchestrator(
        adapter=adapter,
    )

    
    try:
        development_plan = await orchestrator.create_development_plan(
            workflow=workflow_data,
            stories=story_data,
            scenarios=scenario_data,
        )

        latest_plan = db.scalars(
            select(DevelopmentPlanRecord)
            .where(DevelopmentPlanRecord.workflow_id == workflow_id)
            .order_by(DevelopmentPlanRecord.version.desc())
            .limit(1)
        ).first()

        next_version = (
            latest_plan.version + 1
            if latest_plan
            else 1
        )

        is_autonomous = workflow.execution_mode == "autonomous"

        plan_record = DevelopmentPlanRecord(
            workflow_id=workflow_id,
            version=next_version,
            plan=development_plan.model_dump(mode="json"),
            status="approved" if is_autonomous else "draft",
            approved_at=(
                datetime.now(timezone.utc)
                if is_autonomous
                else None
            ),
        )

        db.add(plan_record)
        db.commit()
        db.refresh(plan_record)

        return development_plan

    except OrchestratorError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to save the development plan.",
        ) from exc



@router.get("/{workflow_id}/plan")
def get_workflow_development_plan(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    get_owned_workflow(db, workflow_id, owner_id)

    plan_record = db.scalars(
        select(DevelopmentPlanRecord)
        .where(DevelopmentPlanRecord.workflow_id == workflow_id)
        .order_by(DevelopmentPlanRecord.version.desc())
        .limit(1)
    ).first()

    if plan_record is None:
        raise HTTPException(
            status_code=404,
            detail="Development plan not found.",
        )

    return {
        "workflow_id": workflow_id,
        "version": plan_record.version,
        "status": plan_record.status,
        "approved_at": plan_record.approved_at,
        "plan": plan_record.plan,
    }

@router.put("/{workflow_id}/approve-plan")
def approve_workflow_development_plan(
    workflow_id: str,
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    workflow = get_owned_workflow(db, workflow_id, owner_id)

    if workflow.execution_mode != "review":
        raise HTTPException(
            status_code=409,
            detail="Manual plan approval is only available in review mode.",
        )

    plan_record = db.scalars(
        select(DevelopmentPlanRecord)
        .where(DevelopmentPlanRecord.workflow_id == workflow_id)
        .order_by(DevelopmentPlanRecord.version.desc())
        .limit(1)
    ).first()

    if plan_record is None:
        raise HTTPException(
            status_code=404,
            detail="Development plan not found.",
        )

    if plan_record.status != "draft":
        raise HTTPException(
            status_code=409,
            detail="The development plan is not awaiting approval.",
        )

    try:
        plan_record.status = "approved"
        plan_record.approved_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(plan_record)

        return {
            "message": "Development plan approved successfully.",
            "workflow_id": workflow_id,
            "version": plan_record.version,
            "status": plan_record.status,
            "approved_at": plan_record.approved_at,
        }

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not approve the development plan.",
        ) from exc


    
@router.post("/{workflow_id}/generate-project")
async def generate_workflow_project(
    workflow_id: str,
    request: WorkflowProjectGenerationRequest = Body(
        default=WorkflowProjectGenerationRequest()
    ),
    db: Session = Depends(get_db),
    owner_id: str = Depends(get_current_owner_id),
):
    # 1. Verify workflow ownership.
    workflow = get_owned_workflow(
        db,
        workflow_id,
        owner_id,
    )

    # 2. Verify the technology stack.
    if not workflow.technology_stack:
        raise HTTPException(
            status_code=409,
            detail="Analyze and approve the technology stack first.",
        )

    try:
        approved_stack = TechnologyStack.model_validate(
            workflow.technology_stack
        )
    except Exception as exc:
        raise HTTPException(
            status_code=409,
            detail="The saved technology stack is invalid.",
        ) from exc

    if not approved_stack.approved or approved_stack.requires_confirmation:
        raise HTTPException(
            status_code=409,
            detail="The technology stack must be approved before generation.",
        )

    # 3. Retrieve the latest development plan.
    plan_record = db.scalars(
        select(DevelopmentPlanRecord)
        .where(
            DevelopmentPlanRecord.workflow_id == workflow_id
        )
        .order_by(DevelopmentPlanRecord.version.desc())
        .limit(1)
    ).first()

    if plan_record is None:
        raise HTTPException(
            status_code=404,
            detail="Development plan not found.",
        )

    if plan_record.status != "approved":
        raise HTTPException(
            status_code=409,
            detail="Approve the latest development plan before generation.",
        )

    # 4. Retrieve user stories.
    stories = db.scalars(
        select(UserStory)
        .where(UserStory.workflow_id == workflow_id)
        .order_by(UserStory.position, UserStory.id)
    ).all()

    # 5. Retrieve test scenarios.
    scenarios = db.scalars(
        select(TestScenario)
        .where(TestScenario.workflow_id == workflow_id)
        .order_by(TestScenario.position, TestScenario.id)
    ).all()

    if not stories:
        raise HTTPException(
            status_code=400,
            detail="No user stories are available.",
        )

    if not scenarios:
        raise HTTPException(
            status_code=400,
            detail="No test scenarios are available.",
        )

    # 6. Verify all stories and scenarios are approved.
    if any(not story.approved for story in stories):
        raise HTTPException(
            status_code=409,
            detail="All user stories must be approved.",
        )

    if any(not scenario.approved for scenario in scenarios):
        raise HTTPException(
            status_code=409,
            detail="All test scenarios must be approved.",
        )

    # 7. Prepare model context.
    story_data = [
        {
            "id": story.id,
            "title": story.title,
            "description": story.description,
            "priority": story.priority,
        }
        for story in stories
    ]

    scenario_data = [
        {
            "id": scenario.scenario_id,
            "user_story_id": scenario.user_story_id,
            "title": scenario.title,
            "description": scenario.description,
            "priority": scenario.priority,
            "preconditions": scenario.preconditions,
            "steps": scenario.steps,
            "expected_result": scenario.expected_result,
        }
        for scenario in scenarios
    ]

    # 8. Generate and validate the project.
    try:
        adapter = get_model_adapter()

        orchestrator = WorkflowOrchestrator(
    model_adapter=adapter,
)

        generation_result = await orchestrator.generate_project(
    requirements=workflow.requirements,
    programming_language=workflow.programming_language,
    technology_stack=approved_stack.model_dump(mode="json"),
    development_plan=plan_record.plan,
    user_stories=story_data,
    test_scenarios=scenario_data,
    project_name="generated_project",
    generate_tests=request.generate_tests,
    run_tests=request.run_tests,
    execute=request.execute,
)

        project = generation_result["project"]
        validation = generation_result["validation"]

        # 9. Build ZIP in memory.
        zip_buffer = ProjectZipBuilder.build(project)

        # 10. Return ZIP with validation status.
        headers = {
            "Content-Disposition": (
                f'attachment; filename="generated_project_{workflow_id[:8]}.zip"'
            ),
            "X-CodeAI-Dependency-Review-Required": (
                str(validation["dependency_review_required"]).lower()
            ),
        }

        unsupported = validation[
            "unsupported_dependency_manifests"
        ]

        if unsupported:
            headers["X-CodeAI-Unsupported-Manifests"] = (
                ", ".join(unsupported)
            )

        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers=headers,
        )

    except WorkflowOrchestrationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    
    except WorkflowCodeGenerationError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": str(exc),
                "details": exc.details,
            },
        ) from exc

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail="Database error during project generation.",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not generate the workflow project.",
        ) from exc
