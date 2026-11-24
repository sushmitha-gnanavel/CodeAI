from types import SimpleNamespace
from io import BytesIO

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.api import workflows


class FakeScalars:
    def __init__(self, value):
        self.value = value

    def first(self):
        return self.value

    def all(self):
        return self.value


class FakeDatabase:
    def __init__(self, workflow, plan, stories, scenarios):
        self.workflow = workflow
        self.results = [
            FakeScalars(plan),
            FakeScalars(stories),
            FakeScalars(scenarios),
        ]

    def scalar(self, statement):
        return self.workflow

    def scalars(self, statement):
        return self.results.pop(0)


@pytest.mark.asyncio
async def test_generate_workflow_project_returns_zip(monkeypatch):
    workflow = SimpleNamespace(
        id="workflow-12345678",
        owner_id="local-development",
        requirements="Create a simple task management application.",
        programming_language="python",
        technology_stack={
            "approved": True,
            "requires_confirmation": False,
        },
    )

    plan = SimpleNamespace(
        status="approved",
        plan={"steps": ["Create application"]},
    )

    stories = [
        SimpleNamespace(
            id=1,
            title="Create a task",
            description="Users can create tasks.",
            priority="high",
            approved=True,
        )
    ]

    scenarios = [
        SimpleNamespace(
            scenario_id="TS-001",
            user_story_id=1,
            title="Create task successfully",
            description="Verify task creation.",
            priority="high",
            preconditions=[],
            steps=["Open application", "Create task"],
            expected_result="Task is created.",
            approved=True,
        )
    ]

    fake_db = FakeDatabase(
        workflow,
        plan,
        stories,
        scenarios,
    )

    def override_get_db():
        yield fake_db

    async def fake_generate_project(self, **kwargs):
        return {
            "project": {},
            "validation": {
                "dependency_review_required": False,
                "unsupported_dependency_manifests": [],
            },
            "reports": {},
        }

    class FakeOrchestrator:
        def __init__(self, model_adapter):
            pass

        generate_project = fake_generate_project

    monkeypatch.setattr(
        workflows,
        "WorkflowOrchestrator",
        FakeOrchestrator,
    )

    monkeypatch.setattr(
        workflows,
        "get_model_adapter",
        lambda: object(),
    )

    monkeypatch.setattr(
        workflows.ProjectZipBuilder,
        "build",
        lambda project: BytesIO(b"fake zip content"),
    )

    app.dependency_overrides[workflows.get_db] = override_get_db
    app.dependency_overrides[
        workflows.get_current_owner_id
    ] = lambda: "local-development"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/workflows/workflow-12345678/generate-project",
                json={
                    "generate_tests": True,
                    "run_tests": False,
                    "execute": False,
                },
            )

        assert response.status_code == 200
        assert response.headers["content-type"] == "application/zip"
        assert response.content == b"fake zip content"

    finally:
        app.dependency_overrides.pop(workflows.get_db, None)
        app.dependency_overrides.pop(
            workflows.get_current_owner_id,
            None,
        )


@pytest.mark.asyncio
async def test_generate_project_rejects_missing_technology_stack():
    workflow = SimpleNamespace(
        id="workflow-12345678",
        owner_id="local-development",
        technology_stack=None,
    )

    fake_db = FakeDatabase(
        workflow,
        None,
        [],
        [],
    )

    def override_get_db():
        yield fake_db

    app.dependency_overrides[workflows.get_db] = override_get_db
    app.dependency_overrides[
        workflows.get_current_owner_id
    ] = lambda: "local-development"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/workflows/workflow-12345678/generate-project"
            )

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "Analyze and approve the technology stack first."
        )

    finally:
        app.dependency_overrides.pop(workflows.get_db, None)
        app.dependency_overrides.pop(
            workflows.get_current_owner_id,
            None,
        )


@pytest.mark.asyncio
async def test_generate_project_rejects_unapproved_technology_stack():
    workflow = SimpleNamespace(
        id="workflow-12345678",
        owner_id="local-development",
        technology_stack={
            "approved": False,
            "requires_confirmation": True,
        },
    )

    fake_db = FakeDatabase(workflow, None, [], [])

    def override_get_db():
        yield fake_db

    app.dependency_overrides[workflows.get_db] = override_get_db
    app.dependency_overrides[
        workflows.get_current_owner_id
    ] = lambda: "local-development"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/workflows/workflow-12345678/generate-project"
            )

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "The technology stack must be approved before generation."
        )

    finally:
        app.dependency_overrides.pop(workflows.get_db, None)
        app.dependency_overrides.pop(
            workflows.get_current_owner_id,
            None,
        )


@pytest.mark.asyncio
async def test_generate_project_rejects_missing_development_plan():
    workflow = SimpleNamespace(
        id="workflow-12345678",
        owner_id="local-development",
        requirements="Create a task management application.",
        programming_language="python",
        technology_stack={
            "approved": True,
            "requires_confirmation": False,
        },
    )

    fake_db = FakeDatabase(workflow, None, [], [])

    def override_get_db():
        yield fake_db

    app.dependency_overrides[workflows.get_db] = override_get_db
    app.dependency_overrides[
        workflows.get_current_owner_id
    ] = lambda: "local-development"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/workflows/workflow-12345678/generate-project"
            )

        assert response.status_code == 404
        assert response.json()["detail"] == "Development plan not found."

    finally:
        app.dependency_overrides.pop(workflows.get_db, None)
        app.dependency_overrides.pop(
            workflows.get_current_owner_id,
            None,
        )


@pytest.mark.asyncio
async def test_generate_project_rejects_unapproved_development_plan():
    workflow = SimpleNamespace(
        id="workflow-12345678",
        owner_id="local-development",
        requirements="Create a task management application.",
        programming_language="python",
        technology_stack={
            "approved": True,
            "requires_confirmation": False,
        },
    )

    plan = SimpleNamespace(
        status="draft",
        plan={"steps": ["Create application"]},
    )

    fake_db = FakeDatabase(workflow, plan, [], [])

    def override_get_db():
        yield fake_db

    app.dependency_overrides[workflows.get_db] = override_get_db
    app.dependency_overrides[
        workflows.get_current_owner_id
    ] = lambda: "local-development"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/workflows/workflow-12345678/generate-project"
            )

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "Approve the latest development plan before generation."
        )

    finally:
        app.dependency_overrides.pop(workflows.get_db, None)
        app.dependency_overrides.pop(
            workflows.get_current_owner_id,
            None,
        )


@pytest.mark.asyncio
async def test_generate_project_rejects_missing_user_stories():
    workflow = SimpleNamespace(
        id="workflow-12345678",
        owner_id="local-development",
        requirements="Create a task management application.",
        programming_language="python",
        technology_stack={
            "approved": True,
            "requires_confirmation": False,
        },
    )

    plan = SimpleNamespace(
        status="approved",
        plan={"steps": ["Create application"]},
    )

    fake_db = FakeDatabase(workflow, plan, [], [])

    def override_get_db():
        yield fake_db

    app.dependency_overrides[workflows.get_db] = override_get_db
    app.dependency_overrides[
        workflows.get_current_owner_id
    ] = lambda: "local-development"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/workflows/workflow-12345678/generate-project"
            )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "No user stories are available."
        )

    finally:
        app.dependency_overrides.pop(workflows.get_db, None)
        app.dependency_overrides.pop(
            workflows.get_current_owner_id,
            None,
        )


@pytest.mark.parametrize(
    "stories, scenarios, expected_status, expected_detail",
    [
        (
            [
                SimpleNamespace(
                    id=1, title="Task", description="Create task",
                    priority="high", approved=True,
                )
            ],
            [],
            400,
            "No test scenarios are available.",
        ),
        (
            [
                SimpleNamespace(
                    id=1, title="Task", description="Create task",
                    priority="high", approved=False,
                )
            ],
            [
                SimpleNamespace(
                    scenario_id="TS-1", user_story_id=1,
                    title="Test", description="Test task",
                    priority="high", preconditions=[],
                    steps=[], expected_result="Success",
                    approved=True,
                )
            ],
            409,
            "All user stories must be approved.",
        ),
        (
            [
                SimpleNamespace(
                    id=1, title="Task", description="Create task",
                    priority="high", approved=True,
                )
            ],
            [
                SimpleNamespace(
                    scenario_id="TS-1", user_story_id=1,
                    title="Test", description="Test task",
                    priority="high", preconditions=[],
                    steps=[], expected_result="Success",
                    approved=False,
                )
            ],
            409,
            "All test scenarios must be approved.",
        ),
    ],
)
@pytest.mark.asyncio
async def test_generate_project_validation_errors(
    stories, scenarios, expected_status, expected_detail
):
    workflow = SimpleNamespace(
        id="workflow-12345678",
        owner_id="local-development",
        requirements="Create a task application.",
        programming_language="python",
        technology_stack={
            "approved": True,
            "requires_confirmation": False,
        },
    )

    plan = SimpleNamespace(
        status="approved",
        plan={"steps": ["Create application"]},
    )

    fake_db = FakeDatabase(workflow, plan, stories, scenarios)

    def override_get_db():
        yield fake_db

    app.dependency_overrides[workflows.get_db] = override_get_db
    app.dependency_overrides[
        workflows.get_current_owner_id
    ] = lambda: "local-development"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/workflows/workflow-12345678/generate-project"
            )

        assert response.status_code == expected_status
        assert response.json()["detail"] == expected_detail

    finally:
        app.dependency_overrides.pop(workflows.get_db, None)
        app.dependency_overrides.pop(
            workflows.get_current_owner_id,
            None,
        )


@pytest.mark.asyncio
async def test_generate_project_handles_orchestrator_failure(monkeypatch):
    workflow = SimpleNamespace(
        id="workflow-12345678",
        owner_id="local-development",
        requirements="Create a task application.",
        programming_language="python",
        technology_stack={
            "approved": True,
            "requires_confirmation": False,
        },
    )

    plan = SimpleNamespace(
        status="approved",
        plan={"steps": ["Create application"]},
    )

    stories = [
        SimpleNamespace(
            id=1, title="Task", description="Create task",
            priority="high", approved=True,
        )
    ]

    scenarios = [
        SimpleNamespace(
            scenario_id="TS-1", user_story_id=1,
            title="Test", description="Test task",
            priority="high", preconditions=[],
            steps=[], expected_result="Success",
            approved=True,
        )
    ]

    fake_db = FakeDatabase(workflow, plan, stories, scenarios)

    def override_get_db():
        yield fake_db

    class FailingOrchestrator:
        def __init__(self, model_adapter):
            pass

        async def generate_project(self, **kwargs):
            raise workflows.WorkflowOrchestrationError(
                "Test generation failure"
            )

    monkeypatch.setattr(
        workflows,
        "WorkflowOrchestrator",
        FailingOrchestrator,
    )
    monkeypatch.setattr(
        workflows,
        "get_model_adapter",
        lambda: object(),
    )

    app.dependency_overrides[workflows.get_db] = override_get_db
    app.dependency_overrides[
        workflows.get_current_owner_id
    ] = lambda: "local-development"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/workflows/workflow-12345678/generate-project"
            )

        assert response.status_code == 422
        assert response.json()["detail"] == "Test generation failure"

    finally:
        app.dependency_overrides.pop(workflows.get_db, None)
        app.dependency_overrides.pop(
            workflows.get_current_owner_id,
            None,
        )
