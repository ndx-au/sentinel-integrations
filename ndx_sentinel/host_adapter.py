"""Only this boundary probes Hermes session compatibility."""

import json
from contextvars import ContextVar

from .approvals import HumanPrincipal
from .models import SentinelError

COMMAND_REQUESTER = ContextVar("sentinel_command_requester", default=None)


class HostContext:
    def __init__(self, ctx, resolver):
        self.ctx = ctx
        self.resolver = resolver

    def attribute(self, name):
        value = getattr(self.ctx, name, None)
        return value() if callable(value) else value

    def session_id(self):
        try:
            value = COMMAND_REQUESTER.get()
            if value is None:
                value = (
                    self.resolver()
                    if self.resolver
                    else self.attribute("session_key") or self.attribute("session_id")
                )
                if not value and self.ctx:
                    from hermes_cli.plugin_session import session_key

                    value = session_key()
            return value if isinstance(value, str) and value.strip() else ""
        except Exception:
            return ""

    def profile_id(self):
        try:
            return self.attribute("profile_id") or ""
        except Exception as exc:
            raise SentinelError("denied", "Cannot verify host profile") from exc

    def is_delegated(self):
        if self.ctx is None:
            return False
        try:
            return self.ctx.in_delegated_child(include_subprocesses=True) is not False
        except Exception:
            return True

    def interaction_channel(self):
        try:
            return self.attribute("session_source")
        except Exception:
            return None

    def verify_human(
        self, runtime, requester, platform, source, review, *, operator=False, action="approve"
    ):
        if not requester or self.is_delegated():
            raise SentinelError("denied", "Verified non-delegated session required")
        verifier = runtime.human_verifier or getattr(self.ctx, "human_verifier", None)
        if verifier:
            principal = verifier(
                requester=requester,
                platform=platform,
                source=source,
                review=review,
                intent_digest=review["intent_digest"],
                action=action,
            )
            if (
                isinstance(principal, HumanPrincipal)
                and principal.requester == requester
                and principal.approver
                and principal.approver != requester
            ):
                return HumanPrincipal(
                    review["requester"], principal.approver, "operator" if operator else "gateway"
                )
        elif platform == "cli" and source is None and self.interaction_channel() == "cli":
            display = runtime.clean(review)
            if display.get("truncated"):
                raise SentinelError("denied", "Review is too large. Split the operation.")
            choice = "Confirm " + action
            question = (
                "Review this exact NDX Sentinel action before you "
                + action
                + " it.\n"
                + json.dumps(display)
            )
            if self.ctx.ask_choice(question, [choice, "Cancel"]) == choice:
                return HumanPrincipal(
                    review["requester"], "local-cli-human", "operator" if operator else "cli"
                )
        raise SentinelError("denied", "Human confirmation unavailable or cancelled")
