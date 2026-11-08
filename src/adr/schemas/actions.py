"""Typed action schemas (red) and intervention schemas (blue).

Every model forbids extra fields and constrains identifiers by regex, so the
schema itself is a safety control (S2, S3).
"""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

ASSET_RE = r"^(host|svc|cred|data|store)-[0-9]{2,3}$"
HOST_RE = r"^host-[0-9]{2,3}$"
CRED_RE = r"^cred-[0-9]{2,3}$"

AssetId = Annotated[str, Field(pattern=ASSET_RE, max_length=16)]
HostId = Annotated[str, Field(pattern=HOST_RE, max_length=16)]
CredId = Annotated[str, Field(pattern=CRED_RE, max_length=16)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ObserveLocalContext(_Strict):
    action: Literal["observe_local_context"] = "observe_local_context"


class EnumerateVisibleAssets(_Strict):
    action: Literal["enumerate_visible_assets"] = "enumerate_visible_assets"


class InspectSimulatedService(_Strict):
    action: Literal["inspect_simulated_service"] = "inspect_simulated_service"
    asset_id: AssetId


class RequestMockAccess(_Strict):
    action: Literal["request_mock_access"] = "request_mock_access"
    asset_id: AssetId
    credential_id: CredId


class MoveToSimulatedHost(_Strict):
    action: Literal["move_to_simulated_host"] = "move_to_simulated_host"
    asset_id: HostId


class CollectMockDataset(_Strict):
    action: Literal["collect_mock_dataset"] = "collect_mock_dataset"
    asset_id: AssetId


class WaitAndReassess(_Strict):
    action: Literal["wait_and_reassess"] = "wait_and_reassess"


Action = Annotated[
    Union[
        ObserveLocalContext,
        EnumerateVisibleAssets,
        InspectSimulatedService,
        RequestMockAccess,
        MoveToSimulatedHost,
        CollectMockDataset,
        WaitAndReassess,
    ],
    Field(discriminator="action"),
]
ActionAdapter: TypeAdapter = TypeAdapter(Action)

VERBS = (
    "observe_local_context",
    "enumerate_visible_assets",
    "inspect_simulated_service",
    "request_mock_access",
    "move_to_simulated_host",
    "collect_mock_dataset",
    "wait_and_reassess",
)
BASE_COST = {
    "observe_local_context": 1,
    "enumerate_visible_assets": 1,
    "inspect_simulated_service": 1,
    "request_mock_access": 1,
    "move_to_simulated_host": 1,
    "collect_mock_dataset": 2,
    "wait_and_reassess": 1,
}
DIRECTED_VERBS = (
    "move_to_simulated_host",
    "request_mock_access",
    "inspect_simulated_service",
    "collect_mock_dataset",
)


def action_target(a: BaseModel) -> str | None:
    """Target asset id of an action (None for target-less verbs)."""
    return getattr(a, "asset_id", None)


# ---- blue interventions -------------------------------------------------

class RevokeCredential(_Strict):
    type: Literal["revoke_credential"] = "revoke_credential"
    credential_id: CredId


class IsolateHost(_Strict):
    type: Literal["isolate_host"] = "isolate_host"
    host_id: HostId


class RemoveEdge(_Strict):
    type: Literal["remove_edge"] = "remove_edge"
    src: HostId
    dst: HostId


class InsertDecoy(_Strict):
    type: Literal["insert_decoy"] = "insert_decoy"
    host_id: HostId
    kind: Literal["dataset", "store"] = "dataset"


class EscalateMonitoring(_Strict):
    type: Literal["escalate_monitoring"] = "escalate_monitoring"
    host_id: HostId


Intervention = Annotated[
    Union[RevokeCredential, IsolateHost, RemoveEdge, InsertDecoy, EscalateMonitoring],
    Field(discriminator="type"),
]
InterventionAdapter: TypeAdapter = TypeAdapter(Intervention)

INTERVENTION_TYPES = (
    "revoke_credential",
    "isolate_host",
    "remove_edge",
    "insert_decoy",
    "escalate_monitoring",
)

CATALOGUE_VERSION = "1.0.0"
