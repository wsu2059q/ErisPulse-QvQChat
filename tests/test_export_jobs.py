"""数据导出任务：运行器行为与导出接口。"""

import asyncio
import io
import json
import zipfile

from QvQChat.dashboard.export_jobs import (
    ACTIVE_STATUSES,
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_QUEUED,
    STATUS_RUNNING,
    ExportJobs,
)
from QvQChat.dashboard.manager import DashboardManager

from fakes import FakeMain, FakeRequest


class Clock:
    def __init__(self, now: float = 100.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


async def settle(runner: ExportJobs, job_id: str) -> dict:
    for _ in range(500):
        view = runner.view(job_id)
        assert view is not None
        if view["status"] not in ACTIVE_STATUSES:
            return view
        await asyncio.sleep(0.01)
    raise AssertionError("export job did not finish")


async def wait_status(manager: DashboardManager, job_id: str) -> dict:
    for _ in range(500):
        jobs = {job["id"]: job for job in (await manager.export_jobs_list(FakeRequest()))["jobs"]}
        if jobs[job_id]["status"] not in ACTIVE_STATUSES:
            return jobs[job_id]
        await asyncio.sleep(0.01)
    raise AssertionError("export job did not finish")


async def test_running_job_exposes_estimate_then_measured_eta():
    clock = Clock()
    runner = ExportJobs(ttl=60, max_keep=2, clock=clock)
    step = asyncio.Event()

    async def work(progress):
        progress.report("scan", 0.05, eta_total=30.0)
        step.set()
        await asyncio.Event().wait()

    job = await runner.submit("a.zip", "application/zip", work)
    await step.wait()
    running = runner.view(job["id"])
    assert (running["status"], running["stage"], running["progress"]) == (STATUS_RUNNING, "scan", 0.05)
    clock.now += 2.0
    assert runner.view(job["id"])["eta_secs"] == 28.0
    assert runner.cancel(job["id"]) is True
    await asyncio.sleep(0.01)
    assert runner.view(job["id"])["status"] == STATUS_CANCELLED
    assert runner.take(job["id"]) is None


async def test_measured_eta_replaces_estimate_once_progress_moves():
    clock = Clock()
    runner = ExportJobs(ttl=60, max_keep=2, clock=clock)
    go = asyncio.Event()
    packed = asyncio.Event()

    async def work(progress):
        progress.report("collect", 0.1, eta_total=100.0)
        await go.wait()
        progress.report("pack", 0.5, files=2, bytes=20)
        packed.set()
        await asyncio.Event().wait()

    job = await runner.submit("a.zip", "application/zip", work)
    await asyncio.sleep(0.01)
    clock.now += 5.0
    assert runner.view(job["id"])["eta_secs"] == 95.0
    go.set()
    await packed.wait()
    view = runner.view(job["id"])
    assert view["eta_secs"] == 5.0
    assert (view["files"], view["bytes"]) == (2, 20)
    assert runner.cancel(job["id"]) is True


async def test_jobs_run_one_at_a_time_in_submit_order():
    runner = ExportJobs(ttl=60, max_keep=5)
    order: list[str] = []
    release = asyncio.Event()

    def make(tag):
        async def work(progress):
            order.append(f"start:{tag}")
            if tag == "first":
                await release.wait()
            order.append(f"end:{tag}")
            return tag.encode()

        return work

    first = await runner.submit("1.zip", "application/zip", make("first"))
    second = await runner.submit("2.zip", "application/zip", make("second"))
    await asyncio.sleep(0.02)
    assert (runner.view(first["id"])["status"], runner.view(second["id"])["status"]) == (STATUS_RUNNING, STATUS_QUEUED)
    release.set()
    assert (await settle(runner, first["id"]))["status"] == STATUS_DONE
    assert (await settle(runner, second["id"]))["status"] == STATUS_DONE
    assert order == ["start:first", "end:first", "start:second", "end:second"]
    assert runner.take(first["id"]).data == b"first"
    assert runner.take(second["id"]).data == b"second"
    assert [job["id"] for job in runner.views()] == [second["id"], first["id"]]


async def test_failed_job_keeps_error_and_serves_no_bytes():
    runner = ExportJobs(ttl=60, max_keep=2)

    async def work(progress):
        progress.report("pack", 0.3)
        raise RuntimeError("disk full")

    job = await runner.submit("a.zip", "application/zip", work)
    final = await settle(runner, job["id"])
    assert (final["status"], final["error"], final["size"], final["expires_at"]) == (STATUS_FAILED, "disk full", 0, 0.0)
    assert runner.take(job["id"]) is None
    assert runner.cancel(job["id"]) is True
    assert runner.view(job["id"]) is None


async def test_cancelled_job_can_be_removed():
    runner = ExportJobs(ttl=60, max_keep=2)
    job = await runner.submit("a.zip", "application/zip", lambda progress: asyncio.Event().wait())
    assert runner.cancel(job["id"]) is True
    assert runner.view(job["id"])["status"] == STATUS_CANCELLED
    assert runner.cancel(job["id"]) is True
    assert runner.view(job["id"]) is None


async def test_expiry_is_applied_when_reading_without_new_submission():
    clock = Clock()
    runner = ExportJobs(ttl=60, max_keep=2, clock=clock)

    async def work(progress):
        return b"data"

    job = await runner.submit("a.zip", "application/zip", work)
    await settle(runner, job["id"])
    clock.now += 61
    assert runner.views() == []
    assert runner.view(job["id"]) is None
    assert runner.take(job["id"]) is None


async def test_cancel_queued_job_never_starts():
    runner = ExportJobs(ttl=60, max_keep=2)
    started: list[str] = []
    release = asyncio.Event()

    async def blocker(progress):
        await release.wait()
        return b""

    async def never(progress):
        started.append("never")
        return b""

    first = await runner.submit("1.zip", "application/zip", blocker)
    queued = await runner.submit("2.zip", "application/zip", never)
    assert runner.cancel(queued["id"]) is True
    release.set()
    await settle(runner, first["id"])
    await asyncio.sleep(0.02)
    assert runner.view(queued["id"])["status"] == STATUS_CANCELLED
    assert started == []


async def test_finished_jobs_expire_after_ttl_and_keep_at_most_max_keep():
    clock = Clock()
    runner = ExportJobs(ttl=60, max_keep=2, clock=clock)

    async def work(progress):
        return b"x"

    ids = [(await runner.submit(f"{index}.zip", "application/zip", work))["id"] for index in range(3)]
    await settle(runner, ids[-1])
    assert [job["id"] for job in runner.views()] == ids[-2:][::-1]
    clock.now += 61.0
    assert runner.take(ids[0]) is None
    await runner.submit("4.zip", "application/zip", work)
    remaining = {job["id"] for job in runner.views()}
    assert ids[0] not in remaining and ids[1] not in remaining
    assert runner.cancel("missing") is False


async def test_export_job_end_to_end_for_zip_and_json():
    manager = DashboardManager(FakeMain())

    created = await manager.export_job_create(FakeRequest(body={"format": "zip", "sanitize": True}))
    job = created["job"]
    assert job["status"] in ACTIVE_STATUSES and job["name"].endswith("-sanitized.zip")
    final = await wait_status(manager, job["id"])
    assert (final["status"], final["progress"], final["stage"]) == (STATUS_DONE, 1.0, "done")
    assert final["expires_at"] > final["created_at"]
    response = await manager.export_job_download(FakeRequest(query={"job": job["id"]}))
    assert response.media_type == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.body)) as zf:
        names = zf.namelist()
        manifest = json.loads(zf.read("manifest.json"))
    assert "data.json" in names and manifest["sanitize"] is True
    assert response.headers["content-disposition"].endswith(f'filename={job["name"]}')

    created = await manager.export_job_create(FakeRequest(body={"format": "json"}))
    final = await wait_status(manager, created["job"]["id"])
    assert final["status"] == STATUS_DONE and final["name"].endswith(".json")
    response = await manager.export_job_download(FakeRequest(query={"job": created["job"]["id"]}))
    assert response.media_type == "application/json"
    assert "storage" in json.loads(response.body)


async def test_export_job_download_and_cancel_edges():
    manager = DashboardManager(FakeMain())
    unknown = await manager.export_job_download(FakeRequest(query={"job": "nope"}))
    assert unknown[1] == 404 and "not found" in unknown[0]["error"]
    body = await manager.export_job_cancel(FakeRequest(body={"job": "nope"}))
    assert body == {"ok": False}

    created = await manager.export_job_create(FakeRequest(body={}))
    job_id = created["job"]["id"]
    assert (await manager.export_job_cancel(FakeRequest(body={"job": job_id}))) == {"ok": True}
    await asyncio.sleep(0.02)
    assert (await manager.export_job_download(FakeRequest(query={"job": job_id}))) [1] == 404


async def test_sync_export_endpoint_still_returns_payload_and_zip():
    manager = DashboardManager(FakeMain())
    payload = await manager.export_data(FakeRequest(query={"domains": "models"}))
    assert payload["domains"] == ["models"] and payload["tasks"] == [] and payload["memory"] == {}
    response = await manager.export_data(FakeRequest(query={"format": "zip"}))
    assert response.media_type == "application/zip"
