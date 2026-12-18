"""Model task fences and supervised fit; artifacts register only in the last transaction."""

import csv
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections import defaultdict
from datetime import timedelta
from uuid import UUID, uuid4

import numpy as np
import psutil
import skops.io as sio
from sklearn.metrics import (
    auc,
    average_precision_score,
    cohen_kappa_score,
    precision_recall_curve,
    roc_curve,
)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from packages.auth.security import require_role
from packages.mining import public_assets as assets
from packages.mining import research_dataset as research
from packages.modeling import data, policy, pool
from packages.modeling.policy import ModelError
from packages.persistence.models import AsyncTask, ModelArtifact, ModelPoolEntry, ModelRun
from packages.tasks.service import TaskService, audit, database_now, key_valid

# 风险列表直接读训练已写出的 probabilities.csv，不另存一份分数。读取必须有界：
# 行数超限或工件体积超限都明确报错，静默截断会让人以为已经看到全部高风险提交。
RISK_ROW_LIMIT = 50000
RISK_BYTE_LIMIT = 64 * 1024**2
RISK_EVAL_PARTITIONS = ("validation", "test")
PROBABILITY_HEADER = (
    "partition",
    "canonical_repository",
    "commit_id",
    "event_epoch",
    "label",
    "probability",
)


def risk_level(probability, threshold):
    """按该次运行自己的阈值分三档；阈值缺失时不臆造等级。"""
    if type(threshold) not in (int, float):
        return None
    if probability >= threshold:
        return "high"
    if probability >= threshold / 2:
        return "medium"
    return "low"


class RiskRows(list):
    """保留下来的行；超过上限时置 truncated，页面据此标注"只显示一部分"。"""

    truncated = False


def risk_rows(reader, partitions, limit=RISK_ROW_LIMIT):
    """解析逐提交概率，丢掉标签列，只保留可对外展示的字段。

    传入的是 csv.DictReader，读文件的工作留给调用方，逻辑本身不碰磁盘。
    """
    if tuple(reader.fieldnames or ()) != PROBABILITY_HEADER:
        raise ModelError("MODEL_ARTIFACT_DRIFT", 409)
    rows = RiskRows()
    for row in reader:
        if row["partition"] not in partitions:
            continue
        if len(rows) >= limit:
            rows.truncated = True
            break
        try:
            probability = float(row["probability"])
            epoch = int(float(row["event_epoch"]))
        except (TypeError, ValueError):
            raise ModelError("MODEL_ARTIFACT_DRIFT", 409) from None
        if not 0.0 <= probability <= 1.0:
            raise ModelError("MODEL_ARTIFACT_DRIFT", 409)
        rows.append(
            {
                "commit_id": row["commit_id"],
                "event_epoch": epoch,
                "partition": row["partition"],
                "probability": probability,
            }
        )
    return rows


def risk_page(rows, page, page_size, threshold, partitions):
    """概率降序、同概率按提交编号升序，保证同一份工件每次顺序一致。"""
    if type(page) is not int or page < 1 or type(page_size) is not int or not 1 <= page_size <= 100:
        raise ModelError("MODEL_INVALID_INPUT")
    ordered = sorted(rows, key=lambda item: (-item["probability"], item["commit_id"]))
    start = (page - 1) * page_size
    items = [dict(item, risk_level=risk_level(item["probability"], threshold))
             for item in ordered[start : start + page_size]]
    return {
        "items": items,
        "total": len(ordered),
        "page": page,
        "page_size": page_size,
        "partitions": list(partitions),
        "threshold": threshold,
        "in_sample": "train" in partitions,
    }


class _RiskCache:
    """风险列表进程级缓存（NFR-03 优化）：键含已校验工件的 sha256，
    工件变更自动失效；TTL 与条目数有界，命中不再重复解析大 CSV。"""

    def __init__(self, ttl=60.0, capacity=8):
        self.ttl, self.capacity, self.lock = ttl, capacity, threading.Lock()
        self.entries = {}

    def get(self, run_id, sha256, path, chosen):
        key = (run_id, sha256, chosen)
        now = time.monotonic()
        with self.lock:
            entry = self.entries.get(key)
            if entry and entry[0] > now:
                return entry[1]
        with path.open(encoding="utf-8", newline="") as stream:
            rows = risk_rows(csv.DictReader(stream), chosen)
        with self.lock:
            self.entries[key] = (now + self.ttl, rows)
            if len(self.entries) > self.capacity:
                oldest = min(self.entries, key=lambda k: self.entries[k][0])
                self.entries.pop(oldest, None)
        return rows


_risk_cache = _RiskCache()


def task_request(payload):
    # Legacy registered requests stay readable; new tasks avoid MySQL JSON doubles.
    if "request_json" in payload:
        return json.loads(payload["request_json"])
    return payload["request"]


def root_request(run, request=None):
    result = {
        "dataset_id": run.dataset_id,
        "plugin": run.plugin,
        "params": run.params_json,
        "seed": run.seed,
    }
    # 特征选择与复用/清洗语义只在训练请求里出现（不新增数据库列）；旧请求没有这些键，
    # 保持原样。
    if request is not None and "features" in request:
        result["features"] = request["features"]
        result["forms"] = request["forms"]
    for name in ("reuse", "reuse_auto_miss", "cleaning", "selector"):
        if request is not None and name in request:
            result[name] = request[name]
    return result


def effective_request(request, report):
    """特征选择会缩小特征合同：报告里的 request 允许只在 features/forms 上不同。

    选择器留下的 kept 必须是原请求特征的子集、且顺序不变；其它字段任何差异仍然算漂移。
    """
    selection = report.get("selection") or {}
    kept = selection.get("kept")
    algorithm = selection.get("algorithm")
    if not kept or algorithm in (None, "none"):
        return request
    original = request.get("features") or []
    forms = request.get("forms") or {}
    if any(name not in original for name in kept):
        return request
    if any(name not in forms for name in kept):
        return request
    return {
        **request,
        "features": list(kept),
        "forms": {name: forms[name] for name in kept},
    }


class ModelStopped(Exception):
    pass


class ModelService:
    def __init__(self, settings, connections, *, output=None, datasets=None):
        self.settings, self.engine = settings, connections.engine
        self.tasks = TaskService(settings, connections)
        self.output, self.datasets = output or policy.OUTPUT, datasets

    def create(self, user, key, request, request_id):
        key_valid(key)
        reuse_from = request.pop("reuse_from", None)
        reuse_policy = request.pop("reuse_policy", None)
        if reuse_policy not in (None, "auto"):
            raise ModelError("MODEL_POOL_INVALID")
        request = request | {
            "params": policy.parameters(request["plugin"], request["params"], request["seed"])
        } | policy.feature_plan(
            request["plugin"], request.get("features"), request.get("forms")
        )
        request["cleaning"] = policy.cleaning_valid(request.get("cleaning"))
        request["selector"] = policy.selector_valid(request.get("selector"))
        scope = user.id + ":model.train"

        def replay(db):
            row = db.scalar(
                select(AsyncTask).where(
                    AsyncTask.type == "model.train",
                    AsyncTask.scope_key == scope,
                    AsyncTask.idempotency_key == key,
                )
            )
            if row and task_request(row.payload) != request:
                raise ModelError("TASK_IDEMPOTENCY_CONFLICT", 409)
            return (
                (self.tasks.acknowledgement(row) | {"model_run_id": row.root_task_id})
                if row
                else None
            )

        try:
            with Session(self.engine) as db, db.begin():
                self.tasks.actor(db, user)
                if reuse_from is not None or reuse_policy == "auto":
                    request = self.bind_reuse(db, request, reuse_from)
                if result := replay(db):
                    return result
                snapshot = {
                    "data": data.reference(db, request["dataset_id"]),
                    "provenance": policy.provenance(),
                }
                task = self.tasks.new_task(
                    db,
                    user.id,
                    key,
                    {
                        "model_version": policy.VERSION,
                        "request_json": assets.canonical(request).decode("utf-8"),
                    },
                    scope,
                    request_id,
                    kind="model.train",
                )
                db.add(
                    ModelRun(
                        id=task.id,
                        latest_task_id=task.id,
                        dataset_id=request["dataset_id"],
                        plugin=request["plugin"],
                        params_json=request["params"],
                        seed=request["seed"],
                        code_sha=snapshot["provenance"]["code_sha"],
                        snapshot_json=snapshot,
                    )
                )
                db.flush()
                return self.tasks.acknowledgement(task) | {"model_run_id": task.id}
        except IntegrityError as exc:
            if exc.orig.args[0] != 1062:
                raise
            with Session(self.engine) as db, db.begin():
                self.tasks.actor(db, user)
                if result := replay(db):
                    return result
            raise

    def bind_reuse(self, db, request, reuse_from):
        """把复用语义解析进请求；显式指定契约不符报错，自动匹配零命中回退从零训练。"""
        if reuse_from is not None:
            entry = db.get(ModelPoolEntry, reuse_from)
            if not entry or entry.status != "active":
                raise ModelError("MODEL_POOL_NOT_FOUND", 404)
            return self.bound(db, entry, request)
        rows = db.execute(
            select(ModelPoolEntry)
            .where(ModelPoolEntry.status == "active", ModelPoolEntry.plugin == request["plugin"])
            .order_by(ModelPoolEntry.created_at.desc(), ModelPoolEntry.id)
            .limit(100)
        ).scalars().all()
        code_sha = policy.provenance()["code_sha"]
        for entry in rows:
            if pool.matches(
                entry, request["plugin"], request["params"], request["features"], request["forms"]
            ) and entry.code_sha == code_sha:
                return self.bound(db, entry, request)
        request["reuse_auto_miss"] = True
        return request

    @staticmethod
    def bound(db, entry, request):
        if not pool.matches(
            entry, request["plugin"], request["params"], request["features"], request["forms"]
        ):
            raise ModelError("MODEL_POOL_CONTRACT_MISMATCH")
        if entry.code_sha != policy.provenance()["code_sha"]:
            raise ModelError("MODEL_POOL_VERSION_CONFLICT", 409)
        request["reuse"] = {
            "pool_entry_id": entry.id,
            "source_kind": entry.source_kind,
            "source_run_id": entry.source_run_id,
            "contract": pool.contract(
                entry.plugin, entry.params_json, entry.features_json, entry.forms_json
            ),
        }
        return request

    @staticmethod
    def pool_visible(entry):
        return {
            "id": entry.id,
            "name": entry.name,
            "source_kind": entry.source_kind,
            "source_run_id": entry.source_run_id,
            "owner_id": entry.owner_id,
            "plugin": entry.plugin,
            "params": entry.params_json,
            "features": entry.features_json,
            "forms": entry.forms_json,
            "created_at": entry.created_at.isoformat() + "Z",
        }

    def pool_list(self, page=1, page_size=20):
        with Session(self.engine) as db:
            total = db.scalar(
                select(func.count())
                .select_from(ModelPoolEntry)
                .where(ModelPoolEntry.status == "active")
            )
            rows = db.execute(
                select(ModelPoolEntry)
                .where(ModelPoolEntry.status == "active")
                .order_by(ModelPoolEntry.created_at.desc(), ModelPoolEntry.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).scalars().all()
            return {
                "items": [self.pool_visible(entry) for entry in rows],
                "total": total,
                "page": page,
                "page_size": page_size,
            }

    def pool_add(self, user, run_id):
        require_role(user, "Member")
        path, _record, report = self.artifact(run_id, "model.skops")
        request = report["request"]
        if not all(name in request for name in ("plugin", "params", "features", "forms")):
            raise ModelError("MODEL_POOL_SOURCE_INVALID", 409)
        estimator = pool.extract_run_estimator(path.parent)
        contract_value = pool.contract(
            request["plugin"], request["params"], request["features"], request["forms"]
        )
        with Session(self.engine) as db, db.begin():
            existing = db.scalar(
                select(ModelPoolEntry).where(
                    ModelPoolEntry.source_run_id == run_id,
                    ModelPoolEntry.status == "active",
                )
            )
            if existing:
                return self.pool_visible(existing)
            entry_id = pool.new_entry_id()
            record = pool.seal_estimator(pool.POOL_ROOT, entry_id, estimator, contract_value)
            row = ModelPoolEntry(
                id=entry_id,
                name=f"run-{run_id[:8]}",
                source_kind="run",
                source_run_id=run_id,
                owner_id=user.id,
                plugin=request["plugin"],
                params_json=request["params"],
                features_json=request["features"],
                forms_json=request["forms"],
                code_sha=report["provenance"]["code_sha"],
                artifact_uri=record["uri"],
                artifact_sha256=record["sha256"],
                artifact_size=record["bytes"],
                status="active",
            )
            db.add(row)
            db.flush()
            return self.pool_visible(row)

    def pool_remove(self, user, entry_id):
        require_role(user, "Member")
        with Session(self.engine) as db, db.begin():
            entry = db.get(ModelPoolEntry, entry_id)
            if not entry or entry.status != "active":
                raise ModelError("MODEL_POOL_NOT_FOUND", 404)
            if user.role != "Admin" and (entry.owner_id is None or entry.owner_id != user.id):
                raise ModelError("MODEL_POOL_FORBIDDEN", 403)
            entry.status = "removed"
            return self.pool_visible(entry)

    def stage_reuse(self, directory, request, check):
        """把池估计器落到工作目录供训练子进程加载；先重验契约与工件摘要。

        复用绑定在创建训练时已经解析，这里在子进程启动前再验一遍：
        池条目被移除、契约被改或工件摘要不符都会让训练失败而不是静默复用。
        """
        reuse = request["reuse"]
        with Session(self.engine) as db:
            entry = db.get(ModelPoolEntry, reuse["pool_entry_id"])
            if not entry or entry.status != "active":
                raise ModelError("MODEL_POOL_NOT_FOUND", 404)
            if not pool.matches(
                entry,
                request["plugin"],
                request["params"],
                request["features"],
                request["forms"],
            ):
                raise ModelError("MODEL_POOL_CONTRACT_MISMATCH")
            record = {
                "id": entry.id,
                "artifact_sha256": entry.artifact_sha256,
                "artifact_size": entry.artifact_size,
            }
            estimator, _manifest = pool.load_estimator(pool.POOL_ROOT, record, tick=check)
        check()
        sio.dump(estimator, directory / "pool-estimator.skops")
        check()

    def fenced(self, db, task_id, token):
        task = self.tasks.locked(db, task_id)
        now = database_now(db)
        if (
            task.type != "model.train"
            or task.execution_token != token
            or task.status not in {"running", "cancel_requested"}
            or task.lease_until is None
            or task.lease_until <= now
        ):
            return None
        if task.status == "cancel_requested":
            self.tasks.terminal(db, task, "cancelled")
            audit(db, task, "task.cancelled")
            return None
        run = db.get(ModelRun, task.root_task_id, with_for_update=True)
        if not run or run.latest_task_id != task.id or run.output_json is not None:
            return None
        if task.payload.get("model_version") != policy.VERSION:
            self.tasks.terminal(db, task, "failed", "MODEL_VERSION_CONFLICT")
            audit(db, task, "model.failed")
            return None
        return task, run, now

    def heartbeat(self, task_id, token, stage="verifying_dataset"):
        with Session(self.engine) as db, db.begin():
            context = self.fenced(db, task_id, token)
            if not context:
                return False
            task, _, now = context
            stages = {
                "verifying_dataset": 5,
                "fitting_train": 20,
                "calibrating_validation": 55,
                "calibrating_train_split": 55,
                "evaluating_test": 70,
                "artifacts_complete": 90,
                "verifying_artifacts": 95,
            }
            task.stage, task.progress = stage, stages.get(stage, 5)
            task.heartbeat_at, task.lease_until = (
                now,
                now + timedelta(seconds=self.settings.task_lease_seconds),
            )
            task.version += 1
            return True

    def publish(self, task_id, token, output, report):
        with Session(self.engine) as db, db.begin():
            context = self.fenced(db, task_id, token)
            if not context:
                return False
            task, run, _ = context
            if (
                output["model_run_id"] != run.id
                or output["attempt_id"] != token
                or output["snapshot"] != run.snapshot_json
                or report["request"] != effective_request(task_request(task.payload), report)
                or report["request"]
                != effective_request(root_request(run, task_request(task.payload)), report)
                or report["provenance"] != run.snapshot_json["provenance"]
            ):
                raise ModelError("MODEL_ARTIFACT_DRIFT", 409)
            if data.reference(db, run.dataset_id) != run.snapshot_json["data"]:
                raise ModelError("MODEL_DATA_DRIFT", 409)
            run.metrics_json, run.output_json = report, output
            for name, record in output["files"].items():
                db.add(
                    ModelArtifact(
                        id=str(uuid4()),
                        model_run_id=run.id,
                        kind=name,
                        uri=f"{run.id}/{token}/{name}",
                        sha256=record["sha256"],
                        size=record["bytes"],
                    )
                )
            task.result_json = {
                "model_run_id": run.id,
                "plugin": run.plugin,
                "manifest_hash": output["content_hash"],
                "candidate_release": False,
            }
            task.progress = 100
            self.tasks.terminal(db, task, "succeeded")
            audit(db, task, "model.register")
            db.flush()
            return True

    def run(self, task_id, token, payload, *, observe=None):
        process, started, last, last_capacity = None, time.monotonic(), 0, 0
        stage = "verifying_dataset"

        def check():
            nonlocal last, last_capacity
            now = time.monotonic()
            if now - started > policy.MAX_SECONDS:
                raise ModelError("MODEL_DEADLINE")
            if now - last_capacity >= 2:
                root = assets.safe_path(self.output)
                if shutil.disk_usage(root if root.exists() else root.parent).free < 2.5 * 1024**3:
                    raise ModelError("MODEL_CAPACITY_UNSAFE")
                last_capacity = now
            if now - last >= min(2, self.settings.task_heartbeat_seconds):
                if not self.heartbeat(task_id, token, stage):
                    raise ModelStopped
                last = now

        try:
            check()
            with Session(self.engine) as db:
                run = db.get(ModelRun, self.tasks.detail(task_id).get("model_run_id"))
                frozen = run.snapshot_json
                run_id = run.id
                request = task_request(payload)
                if request != root_request(run, request):
                    raise ModelError("MODEL_ARTIFACT_DRIFT")
            if frozen["provenance"] != policy.provenance():
                raise ModelError("MODEL_VERSION_CONFLICT")
            directory = assets.safe_path(self.output / str(UUID(run_id)) / str(UUID(token)))
            directory.mkdir(parents=True, mode=0o700, exist_ok=False)
            data.audit_dataset(
                self.engine, frozen["data"], directory, check, source_root=self.datasets
            )
            assets.write_json(directory / "request.json", request)
            if request.get("reuse"):
                self.stage_reuse(directory, request, check)
            environment = {k: v for k, v in os.environ.items() if not k.startswith("DG_")}
            environment.update(
                {
                    k: "1"
                    for k in (
                        "OMP_NUM_THREADS",
                        "OPENBLAS_NUM_THREADS",
                        "MKL_NUM_THREADS",
                        "NUMEXPR_NUM_THREADS",
                    )
                }
            )
            with (directory / "process.log").open("xb") as log:
                parent = psutil.Process()
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "packages.modeling.train",
                        str(directory),
                        str(parent.pid),
                        str(parent.create_time()),
                    ],
                    stdout=log,
                    stderr=log,
                    stdin=subprocess.DEVNULL,
                    env=environment,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
                maximum = 0
                while process.poll() is None:
                    check()
                    try:
                        current = psutil.Process(process.pid)
                        rss = current.memory_info().rss + sum(
                            c.memory_info().rss for c in current.children(recursive=True)
                        )
                        maximum = max(maximum, rss)
                        if rss > policy.MAX_RSS:
                            raise ModelError("MODEL_MEMORY_LIMIT")
                    except (psutil.NoSuchProcess, psutil.ZombieProcess):
                        pass
                    status = directory / "stage.txt"
                    if status.is_file() and status.stat().st_size <= 64:
                        value = status.read_text(encoding="ascii")
                        if value in {
                            "fitting_train",
                            "calibrating_validation",
                            "calibrating_train_split",
                            "evaluating_test",
                            "artifacts_complete",
                        }:
                            stage = value
                    if observe:
                        observe(process, stage)
                    time.sleep(0.5)
                if process.returncode:
                    error = directory / "error.txt"
                    value = (
                        error.read_text(encoding="ascii")
                        if error.is_file() and error.stat().st_size <= 80
                        else ""
                    )
                    known = {
                        "MODEL_CALIBRATION_UNUSABLE",
                        "MODEL_ARTIFACT_UNTRUSTED",
                        "MODEL_PERSISTENCE_DRIFT",
                        "MODEL_NOT_CONVERGED",
                        "MODEL_DATA_INVALID",
                        "MODEL_DATA_LIMIT",
                    }
                    raise ModelError(value if value in known else "MODEL_TRAINING_FAILED")
            stage = "verifying_artifacts"
            check()
            report = assets.read_json(directory / "report.json", check, maximum=2 * 1024**2)
            if (
                report["request"] != effective_request(request, report)
                or report["provenance"] != frozen["provenance"]
            ):
                raise ModelError("MODEL_ARTIFACT_DRIFT")
            records = {name: assets.file_digest(directory / name, check) for name in policy.FILES}
            output = assets.sealed(
                {
                    "model_run_id": run_id,
                    "attempt_id": token,
                    "snapshot": frozen,
                    "files": records,
                    "peak_child_rss_bytes": maximum,
                }
            )
            assets.write_json(directory / "manifest.json", output)
            data.audit_dataset(self.engine, frozen["data"], None, check, source_root=self.datasets)
            self.publish(task_id, token, output, report)
        except ModelStopped:
            pass
        except (ModelError, assets.AssetError, OSError, ValueError, KeyError, TypeError) as exc:
            with Session(self.engine) as db, db.begin():
                context = self.fenced(db, task_id, token)
                if context:
                    task, _, _ = context
                    self.tasks.terminal(
                        db,
                        task,
                        "failed",
                        exc.code
                        if isinstance(exc, ModelError)
                        else "MODEL_DATA_OR_STORAGE_INVALID",
                    )
                    audit(db, task, "model.failed")
        finally:
            if process and process.poll() is None:
                process.kill()
                process.wait(timeout=10)

    @staticmethod
    def visible(run, task, sequence=None):
        ready = run.output_json is not None and task.status == "succeeded"
        result = {
            "id": run.id,
            "dataset_id": run.dataset_id,
            "plugin": run.plugin,
            "params": run.params_json,
            "seed": run.seed,
            "status": task.status,
            "task_id": task.id,
            "registered": ready,
            "candidate_release": False,
            "created_at": run.created_at.isoformat() + "Z",
            "manifest_hash": run.output_json["content_hash"] if ready else None,
        }
        # 反馈口径：历史模型编号有意义，按插件各自递增（LR-001、RF-001……）。
        if sequence is None:
            result["display_number"] = None
        else:
            result["display_number"] = f"{run.plugin.upper()}-{sequence:03d}"
        return result

    @staticmethod
    def _sequence(db, run):
        return db.scalar(
            select(func.count())
            .select_from(ModelRun)
            .where(
                ModelRun.plugin == run.plugin,
                (ModelRun.created_at, ModelRun.id) <= (run.created_at, run.id),
            )
        )

    def listing(self, page=1, page_size=20):
        with Session(self.engine) as db:
            total = db.scalar(select(func.count()).select_from(ModelRun))
            sequence = func.row_number().over(
                partition_by=ModelRun.plugin,
                order_by=(ModelRun.created_at, ModelRun.id),
            )
            rows = db.execute(
                select(ModelRun, AsyncTask, sequence.label("seq"))
                .join(AsyncTask, ModelRun.latest_task_id == AsyncTask.id)
                .order_by(ModelRun.created_at.desc(), ModelRun.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
            return {
                "items": [self.visible(r, t, s) for r, t, s in rows],
                "plugins": policy.PLUGINS,
                "production_models": [],
                "total": total,
                "page": page,
                "page_size": page_size,
            }

    def detail(self, run_id):
        with Session(self.engine) as db:
            run = db.get(ModelRun, run_id)
            if not run:
                raise ModelError("MODEL_NOT_FOUND", 404)
            result = self.visible(
                run, db.get(AsyncTask, run.latest_task_id), self._sequence(db, run)
            )
            result.update(
                snapshot=run.snapshot_json,
                report=run.metrics_json if result["registered"] else None,
                artifacts=run.output_json["files"] if result["registered"] else None,
            )
            return result

    def artifact(self, run_id, kind):
        """定位并校验已发布工件，返回（路径, 工件记录, 运行报告）。"""
        if kind not in policy.FILES:
            raise ModelError("MODEL_INVALID_INPUT")
        with Session(self.engine) as db:
            run = db.get(ModelRun, run_id)
            if not run:
                raise ModelError("MODEL_NOT_FOUND", 404)
            if not self.visible(run, db.get(AsyncTask, run.latest_task_id))["registered"]:
                raise ModelError("MODEL_NOT_READY", 409)
            output = run.output_json
            record = db.scalar(
                select(ModelArtifact).where(
                    ModelArtifact.model_run_id == run_id, ModelArtifact.kind == kind
                )
            )
            if (
                not record
                or {"bytes": record.size, "sha256": record.sha256} != output["files"][kind]
            ):
                raise ModelError("MODEL_ARTIFACT_DRIFT", 409)
            if record.uri != f"{run_id}/{output['attempt_id']}/{kind}":
                raise ModelError("MODEL_ARTIFACT_DRIFT", 409)
            report = run.metrics_json or {}
        assets.verify_seal(output)
        directory = assets.safe_path(
            self.output / str(UUID(run_id)) / str(UUID(output["attempt_id"]))
        )
        budget = assets.Budget(seconds=30)
        if assets.read_json(directory / "manifest.json", budget.check) != output:
            raise ModelError("MODEL_ARTIFACT_DRIFT", 409)
        path = assets.safe_path(directory / kind)
        if assets.file_digest(path, budget.check) != output["files"][kind]:
            raise ModelError("MODEL_ARTIFACT_DRIFT", 409)
        return path, record, report

    def download(self, run_id, kind):
        return self.artifact(run_id, kind)[0]

    @staticmethod
    def _downsample(values, limit=200):
        values = np.asarray(values, dtype=float)
        if len(values) <= limit:
            return values.tolist()
        index = np.linspace(0, len(values) - 1, limit, dtype=int)
        return values[index].tolist()

    def evaluation(self, run_id):
        """评估环节（反馈口径：与预测分开，比较模型效果用）：曲线由 probabilities.csv 重算。"""
        path, record, report = self.artifact(run_id, "probabilities.csv")
        labels, probs = defaultdict(list), defaultdict(list)
        with path.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                labels[row["partition"]].append(int(row["label"]))
                probs[row["partition"]].append(float(row["probability"]))
        curves = {}
        for partition, y in labels.items():
            y, s = np.asarray(y), np.asarray(probs[partition])
            if len(np.unique(y)) < 2:
                curves[partition] = None
                continue
            fpr, tpr, _ = roc_curve(y, s)
            precision, recall, _ = precision_recall_curve(y, s)
            curves[partition] = {
                "auc_roc": float(auc(fpr, tpr)),
                "auc_pr": float(average_precision_score(y, s)),
                "roc": {"fpr": self._downsample(fpr), "tpr": self._downsample(tpr)},
                "pr": {
                    "precision": self._downsample(precision[::-1]),
                    "recall": self._downsample(recall[::-1]),
                },
                "rows": int(len(y)),
            }
        return {
            "threshold": report.get("threshold"),
            "level_definition": report.get("level_definition"),
            "metrics": report.get("metrics"),
            "baseline": report.get("baseline"),
            "importance": report.get("importance"),
            "distribution": report.get("distribution"),
            "cleaning": report.get("cleaning"),
            "selection": report.get("selection"),
            "tree": report.get("tree"),
            "curves": curves,
            "disclaimer": "评估口径与研究训练口径一致；candidate_release 未接入，评估仅用于模型间比较。",
        }

    def consistency(self, left_id, right_id):
        """多模型结论一致性（反馈口径：模型间不一致时的选择策略）。

        本项目融合 LLM 通道（预测页 LLM 对比入口，按可达性提供）与自训模型
        （LR/RF）；自训模型之间不一致采用保守策略：任一模型判高风险即按
        高风险安排审查（宁可多审不漏），队列页可按多数策略切换。本接口给出
        两模型在同一样本上的交叉判定与一致性统计。
        """
        if left_id == right_id:
            raise ModelError("MODEL_INVALID_INPUT")
        rows = {}
        for run_id in (left_id, right_id):
            path, _, report = self.artifact(run_id, "probabilities.csv")
            threshold = report["threshold"]
            rows[run_id] = {}
            with path.open(encoding="utf-8", newline="") as stream:
                for row in csv.DictReader(stream):
                    key = (row["partition"], row["canonical_repository"], row["commit_id"])
                    rows[run_id][key] = (
                        int(row["label"]),
                        float(row["probability"]) >= threshold,
                    )
        common = sorted(set(rows[left_id]) & set(rows[right_id]))
        if len(common) < 2:
            raise ModelError("MODEL_CONSISTENCY_INSUFFICIENT", 409)
        left_high = [rows[left_id][k][1] for k in common]
        right_high = [rows[right_id][k][1] for k in common]
        labels = [rows[left_id][k][0] for k in common]
        return {
            "left": left_id,
            "right": right_id,
            "common_rows": len(common),
            "agree": int(sum(a == b for a, b in zip(left_high, right_high, strict=True))),
            "both_high": int(sum(a and b for a, b in zip(left_high, right_high, strict=True))),
            "both_low": int(
                sum(not a and not b for a, b in zip(left_high, right_high, strict=True))
            ),
            "left_only_high": int(
                sum(a and not b for a, b in zip(left_high, right_high, strict=True))
            ),
            "right_only_high": int(
                sum(not a and b for a, b in zip(left_high, right_high, strict=True))
            ),
            "agreement_rate": float(
                sum(a == b for a, b in zip(left_high, right_high, strict=True)) / len(common)
            ),
            "cohen_kappa": float(cohen_kappa_score(left_high, right_high)),
            "high_precision": {
                "left": float(
                    sum(a and bool(y) for a, y in zip(left_high, labels, strict=True))
                    / max(1, sum(left_high))
                ),
                "right": float(
                    sum(b and bool(y) for b, y in zip(right_high, labels, strict=True))
                    / max(1, sum(right_high))
                ),
            },
            "strategy": {
                "default": "conservative_any_high",
                "explanation": "任一模型判高风险即按高风险安排审查，宁可多审不漏；"
                "仅用于安排审查顺序，不构成自动合并或拒绝结论。",
                "alternative": "majority_vote",
            },
        }

    def risk_items(self, run_id, page=1, page_size=20, partitions=None):
        """历史风险列表：默认只看验证与测试分区，训练分区要显式请求。

        没有验证分区的训练（验证集可选）默认只看测试分区。
        """
        path, record, report = self.artifact(run_id, "probabilities.csv")
        if partitions:
            chosen = tuple(partitions)
        elif report.get("calibration_partition") == "train":
            chosen = ("test",)
        else:
            chosen = RISK_EVAL_PARTITIONS
        if (
            not chosen
            or len(set(chosen)) != len(chosen)
            or any(item not in research.PARTITIONS for item in chosen)
        ):
            raise ModelError("MODEL_INVALID_INPUT")
        if record.size > RISK_BYTE_LIMIT:
            raise ModelError("MODEL_RISK_LIST_LIMIT", 413)
        rows = _risk_cache.get(run_id, record.sha256, path, chosen)
        result = risk_page(rows, page, page_size, report.get("threshold"), chosen)
        # 文件太大时只保留前若干条，页面上标注，而不是整块打不开。
        result["truncated"] = rows.truncated
        return result

    def release(self, user, run_id):
        require_role(user, "Admin")
        self.detail(run_id)
        raise ModelError("MODEL_PURPOSE_INCOMPATIBLE", 409)
