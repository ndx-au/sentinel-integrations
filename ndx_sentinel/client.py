"""Small real-route adapter. HTTP 200 is not necessarily an operation success."""

import re
from urllib.parse import quote

from .control import operation
from .models import SentinelError
from .targets import Target, identifier
from .transport import checked
from .transport.http import DirectHttpTransport, LocalHttpTransport
from .transport.mesh import MeshTransport
from .transport.unix import UnixTransport

_PROPOSAL_ID = re.compile(r"^[a-zA-Z0-9_-]{1,128}$")


def _proposal_error(status: str, message: str, *, code: str | None = None) -> SentinelError:
    err = SentinelError(status, message)
    if code is not None:
        err.code = code
    return err


def _check_proposal_response(response, *, mutating: bool = False):
    data = response.data
    if response.status == 200 and isinstance(data, dict) and data.get("ok") is True:
        return data

    code = ""
    msg = ""
    if isinstance(data, dict):
        raw_code = data.get("code") or data.get("err") or ""
        if isinstance(raw_code, str):
            code = raw_code.strip()
        raw_msg = data.get("msg") or data.get("message") or ""
        if isinstance(raw_msg, str):
            msg = raw_msg.strip()

    if code == "APPROVAL_REQUIRED":
        raise _proposal_error(
            "approval_required",
            msg or "APPROVAL_REQUIRED Ask an authorized operator to review this action.",
            code="APPROVAL_REQUIRED",
        )
    if code == "DENIED":
        raise _proposal_error(
            "denied",
            msg or "DENIED Check your access and approval.",
            code="DENIED",
        )
    if code == "STALE_AUTHORITY":
        raise _proposal_error(
            "stale_authority",
            msg or "STALE_AUTHORITY Refresh the target and review its revision.",
            code="STALE_AUTHORITY",
        )
    if code == "OUTCOME_UNCERTAIN":
        raise _proposal_error(
            "unknown_outcome",
            msg or "OUTCOME_UNCERTAIN Check the receipt before any retry.",
            code="OUTCOME_UNCERTAIN",
        )
    if code == "UNSUPPORTED":
        raise _proposal_error(
            "unsupported",
            msg or "UNSUPPORTED Choose a supported capability.",
            code="UNSUPPORTED",
        )
    if code in {"INTENT_CONFLICT", "SOURCE.CONFLICT"} or response.status == 409:
        raise _proposal_error(
            "conflict",
            msg or "Sentinel reported a conflict.",
            code=code or "INTENT_CONFLICT",
        )
    if (
        code in {"RESOURCE_BUSY", "RESOURCE.BUSY", "RATE_LIMITED", "AUTH.RATE_LIMIT"}
        or response.status in {429, 503}
    ):
        raise _proposal_error(
            "unavailable",
            msg or "Sentinel is temporarily unavailable.",
            code=code or "RESOURCE_BUSY",
        )
    if code in {"DEADLINE_EXCEEDED", "SYSTEM.TIMEOUT"} or response.status == 504:
        raise _proposal_error(
            "unknown_outcome" if mutating else "unavailable",
            msg or "Sentinel request timed out.",
            code=code or "DEADLINE_EXCEEDED",
        )
    if code in {"PAYLOAD_TOO_LARGE", "REQUEST.BODY_TOO_LARGE"} or response.status == 413:
        raise _proposal_error(
            "failed",
            msg or "Request payload too large.",
            code=code or "PAYLOAD_TOO_LARGE",
        )
    if code in {"INVALID_REQUEST", "NOT_FOUND"}:
        raise _proposal_error(
            "failed",
            msg or f"Sentinel rejected request ({code}).",
            code=code,
        )
    if response.status in {401, 403}:
        raise _proposal_error(
            "denied",
            msg or "Sentinel rejected target credentials or scope",
            code=code or "DENIED",
        )
    raise _proposal_error(
        "failed",
        msg or "Sentinel proposal request failed",
        code=code or None,
    )


class Client:
    def __init__(self, target: Target, transport=None, *, credentials=None):
        adapters = {
            "local": UnixTransport if target.socket else LocalHttpTransport,
            "direct": DirectHttpTransport,
            "mesh": MeshTransport,
        }
        self.target = target
        self.transport = transport or adapters[target.mode](
            target, **({} if target.mode == "mesh" else {"credentials": credentials})
        )

    def request(self, method: str, path: str, payload=None):
        return checked(self.transport.request(method, path, payload))

    def mutate(self, method, path, payload, operation_id):
        if not operation_id:
            raise SentinelError("denied", "Mutation requires an operation ID")
        return checked(self.transport.request(method, path, payload, operation_id=operation_id))

    def owns_flow_id(self, flow_id):
        if not isinstance(flow_id, str):
            return False
        kit = flow_id.split(":")[0].replace("-", ".") if ":" in flow_id else flow_id.split("/")[0]
        return self.target.owns(kit)

    def mesh_identity(self, service, route):
        data = checked(self.transport.call(service, path="/ops/v1/" + route))
        if (
            not isinstance(data, dict)
            or not data.get("identity")
            or (self.target.identity and data["identity"] != self.target.identity)
        ):
            raise SentinelError("denied", "Mesh peer identity mismatch")
        if type(data.get("generation")) is not int or not isinstance(data["identity"], str):
            raise SentinelError("failed", "Invalid mesh health metadata")
        return data

    def health(self):
        if self.target.mode == "mesh":
            return self.mesh_identity("health-read", "health")
        return self.request("GET", "/v2/health/ready")

    def identity(self):
        data = self.request("GET", "/v2/identity")
        if not data.get("principal") or data.get("edition") not in {"server", "companion"}:
            raise SentinelError("denied", "Invalid Control identity")
        return data

    def capabilities(self):
        data = self.request("GET", "/v2/capabilities")
        if data.get("api_version") != "2":
            raise SentinelError("unsupported", "NDX Sentinel Control v2 required")
        return data

    def operation(self, op_id):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", op_id):
            raise SentinelError("denied", "Invalid operation ID")
        return self.detail("/v2/operations/" + op_id, "operation_id", op_id)

    def detail(self, path, field, expected):
        response = self.transport.request("GET", path, None)
        data = response.data
        if (
            response.status != 200
            or not isinstance(data, dict)
            or ("execution" not in data and "receipt" not in data and "operation" not in data)
        ):
            data = checked(response)
        execution = data.get("execution")
        receipt = data.get("receipt")
        op = data.get("operation")
        if isinstance(execution, dict) and execution:
            if not self.target.owns(execution.get("kit")) or execution.get(field) != expected:
                raise SentinelError(
                    "denied", "Execution does not belong to the configured namespaces or ID"
                )
            return dict(execution, id=execution["execution_id"], receipt=receipt)
        if field == "execution_id":
            raise SentinelError(
                "denied", "Execution does not belong to the configured namespaces or ID"
            )
        if not isinstance(receipt, dict) and not isinstance(op, dict):
            raise SentinelError("failed", "Missing execution or receipt in operation detail")
        kit = (receipt.get("kit") if isinstance(receipt, dict) else None) or (
            op.get("kit") if isinstance(op, dict) else None
        )
        if kit is not None and not self.target.owns(kit):
            raise SentinelError("denied", "Operation does not belong to the configured namespaces")
        actual = (op.get(field) if isinstance(op, dict) else None) or (
            receipt.get(field) if isinstance(receipt, dict) else None
        )
        if actual is not None and actual != expected:
            raise SentinelError("denied", "Operation ID does not match expected ID")
        result = dict(op) if isinstance(op, dict) else {}
        if isinstance(receipt, dict):
            result["receipt"] = receipt
        if "execution_id" in result:
            result["id"] = result["execution_id"]
        elif field == "operation_id":
            result.setdefault("operation_id", expected)
        return result

    def proposal_create(self, payload, operation_id=None):
        op_id = operation_id or (payload.get("operation_id") if isinstance(payload, dict) else None)
        if not op_id:
            raise SentinelError("denied", "Proposal creation requires an operation ID")
        response = self.transport.request("POST", "/v2/proposals", payload, operation_id=op_id)
        data = _check_proposal_response(response, mutating=True)
        proposal = data.get("proposal")
        if not isinstance(proposal, dict):
            raise SentinelError("failed", "Missing proposal in response")
        return proposal

    def proposal_list(self, limit=None):
        path = "/v2/proposals" if limit is None else f"/v2/proposals?limit={int(limit)}"
        response = self.transport.request("GET", path, None)
        data = _check_proposal_response(response, mutating=False)
        proposals = data.get("proposals", [])
        if not isinstance(proposals, list):
            raise SentinelError("failed", "Invalid proposals list")
        return proposals

    def proposal_get(self, proposal_id: str):
        if not isinstance(proposal_id, str) or not _PROPOSAL_ID.fullmatch(proposal_id):
            raise SentinelError("denied", "Invalid proposal ID")
        response = self.transport.request("GET", f"/v2/proposals/{proposal_id}", None)
        data = _check_proposal_response(response, mutating=False)
        proposal = data.get("proposal")
        if not isinstance(proposal, dict):
            raise SentinelError("failed", "Missing proposal in response")
        return proposal

    def proposal_apply(self, proposal_id: str, operation_id: str | None = None):
        if not isinstance(proposal_id, str) or not _PROPOSAL_ID.fullmatch(proposal_id):
            raise SentinelError("denied", "Invalid proposal ID")
        response = self.transport.request(
            "POST",
            f"/v2/proposals/{proposal_id}/apply",
            {},
            operation_id=operation_id or f"apply_{proposal_id}",
        )
        data = _check_proposal_response(response, mutating=True)
        proposal = data.get("proposal")
        if not isinstance(proposal, dict):
            raise SentinelError("failed", "Missing proposal in response")
        return proposal

    def proposal_cancel(self, proposal_id: str, operation_id: str | None = None):
        if not isinstance(proposal_id, str) or not _PROPOSAL_ID.fullmatch(proposal_id):
            raise SentinelError("denied", "Invalid proposal ID")
        response = self.transport.request(
            "POST",
            f"/v2/proposals/{proposal_id}/cancel",
            {},
            operation_id=operation_id or f"cancel_{proposal_id}",
        )
        data = _check_proposal_response(response, mutating=True)
        proposal = data.get("proposal")
        if not isinstance(proposal, dict):
            raise SentinelError("failed", "Missing proposal in response")
        return proposal

    def catalog(self, kind):
        if self.target.mode == "mesh":
            if kind == "kit":
                data = self.mesh_identity("inventory-read", "inventory")
                kits = []
                entries = data.get("kits")
                if entries is not None and not isinstance(entries, list):
                    raise SentinelError("failed", "Invalid mesh kit list")
                for k in entries or []:
                    if self.target.owns(k):
                        ns, kn = k.split(".")
                        kits.append(dict(namespace=ns, kit_name=kn, name=k))
                return dict(
                    kits=kits,
                    name=data.get("name"),
                    identity=data["identity"],
                    generation=data.get("generation"),
                )
            if kind == "flow":
                flows = checked(self.transport.call("flow-list", path="/ops/v1/flows"))
                if flows is None:
                    flows = []
                if not isinstance(flows, list):
                    raise SentinelError("failed", "Invalid mesh flow list")
                return {
                    "flows": [
                        f for f in flows if isinstance(f, dict) and self.owns_flow_id(f.get("flow"))
                    ]
                }
            raise SentinelError("unsupported", "Unsupported mesh catalog")

        path, key = {
            "kit": ("/hl/kt", "kits"),
            "flow": ("/fl", "flows"),
            "execution": ("/v2/executions", "executions"),
            "trigger": ("/tr", "triggers"),
        }[kind]
        data = self.request("GET", path)
        entries = data.get(key, [])
        if kind == "execution":
            entries = [e for e in entries if self.target.owns(e.get("kit"))]
        elif kind == "kit":
            entries = [
                e
                for e in entries
                if self.target.owns(str(e.get("namespace", "")) + "." + str(e.get("kit_name", "")))
            ]
        else:
            field = {"flow": "id", "execution": "fid", "trigger": "flow"}[kind]
            entries = [e for e in entries if self.owns_flow_id(e.get(field))]
        return {key: entries}

    def flow(
        self,
        kit: str,
        name: str,
        *,
        run=False,
        params=None,
        operation_id=None,
        request=None,
        approval=None,
    ):
        if not self.target.owns(kit):
            raise SentinelError("denied", "Flow must belong to an authorized namespace")
        identifier(name)
        if self.target.mode == "mesh":
            if run and not operation_id:
                raise SentinelError("denied", "Mesh invocation requires a journal operation")
            prefixes = (kit + "/", kit.replace(".", "-") + ":")
            matches = [
                f
                for f in self.catalog("flow")["flows"]
                if f["flow"].startswith(prefixes)
                and (f["flow"] in {prefix + name for prefix in prefixes} or f.get("name") == name)
            ]
            if (
                len(matches) != 1
                or not isinstance(matches[0].get("name"), str)
                or not matches[0]["name"]
            ):
                raise SentinelError("denied", "Expected one authorized mesh export")
            if not run:
                return matches[0]
            data = checked(
                self.transport.call(
                    "flow-invoke",
                    action="invoke",
                    method="POST",
                    consequence=2,
                    path="/ops/v1/invocations",
                    operation_id=operation_id,
                    payload=dict(
                        operation_id=operation_id, name=matches[0]["name"], params=params or {}
                    ),
                )
            )
            return self.mesh_execution(data)
        path = f"/fl/{kit}/{name}"
        if not run:
            return self.request("GET", path)
        if not operation_id or (
            request
            and (
                request.get("operation_id") != operation_id
                or request.get("kit") != kit
                or request.get("flow") != name
            )
        ):
            raise SentinelError("denied", "A matching operation ID and flow are required")
        payload = request or operation(operation_id, kit, name, params, "C2")
        if approval:
            payload = {**payload, "approval": approval}
        data = self.request("POST", "/v2/operations", payload)
        execution = data["execution"]
        if (
            execution["operation_id"] != operation_id
            or execution["kit"] != kit
            or execution["flow"] != name
        ):
            raise SentinelError("unknown_outcome", "Unexpected execution receipt")
        return dict(execution, id=execution["execution_id"], receipt=data["receipt"])

    def source(self, path: str, *, text=None, etag=None, operation_id=None):
        route = "/src/" + quote(path, safe="/._-")
        if text is None:
            return self.request("GET", route)
        if not etag:
            raise SentinelError("conflict", "Read source first and supply its ETag")
        before = self.request("GET", route)
        if before.get("etag") != etag:
            raise SentinelError("conflict", "Source changed since it was read")
        result = self.mutate("PUT", route, {"src": text, "etag": etag}, operation_id)
        after = self.request("GET", route)
        if after.get("src") != text or result.get("etag") != after.get("etag"):
            raise SentinelError("unknown_outcome", "Source write could not be verified")
        return result

    @staticmethod
    def mesh_execution(data, expected=None):
        eid = data.get("execution_id") if isinstance(data, dict) else None
        if not isinstance(eid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", eid):
            raise SentinelError("failed", "Invalid mesh execution ID")
        if expected and expected != eid:
            raise SentinelError("denied", "Mesh execution mismatch")
        status = data.get("status", "pending")
        if not isinstance(status, str) or not status.strip():
            raise SentinelError("failed", "Invalid mesh execution status")
        status = status.strip().lower()
        return dict(id=eid, execution_id=eid, status=status)

    def execution(self, execution_id: str, *, logs=False):
        if (
            not execution_id
            or len(execution_id) > 128
            or any(
                c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
                for c in execution_id
            )
        ):
            raise SentinelError("denied", "Invalid execution ID")
        if self.target.mode == "mesh":
            if logs:
                raise SentinelError("unsupported", "Mesh logs unavailable")
            reply = self.transport.call("execution-read", path="/ops/v1/executions/" + execution_id)
            # A successful lookup can report a failed execution. Preserve that
            # evidence for the journal without accepting an error envelope.
            if (
                reply.status == 200
                and isinstance(reply.data, dict)
                and set(reply.data) == {"execution_id", "status"}
                and isinstance(reply.data.get("status"), str)
                and reply.data["status"].lower() in {"failed", "cancelled"}
            ):
                return self.mesh_execution(reply.data, execution_id)
            return self.mesh_execution(checked(reply), execution_id)
        path = "/v2/executions/" + execution_id
        detail = self.detail(path, "execution_id", execution_id)
        return (self.request("GET", path + "/logs").get("logs") or []) if logs else detail
