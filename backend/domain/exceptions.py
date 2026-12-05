"""Domain exceptions for VoiceGuard."""

from __future__ import annotations


class VoiceGuardError(Exception):
    """Base exception for VoiceGuard."""

    def __init__(self, message: str, error_code: str = "VOICEGUARD_ERROR", status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code


class DuplicateConflictError(VoiceGuardError):
    """Raised when an existing conversation ID is re-submitted with different payload content."""

    def __init__(self, conversation_id: str):
        super().__init__(
            message=(
                f"Conversation '{conversation_id}' already exists with a different payload hash. "
                "Conflicting duplicate ingestion rejected safely."
            ),
            error_code="DUPLICATE_PAYLOAD_CONFLICT",
            status_code=409,
        )
        self.conversation_id = conversation_id


class AuditNotFoundError(VoiceGuardError):
    """Raised when a requested audit record does not exist."""

    def __init__(self, conversation_id: str):
        super().__init__(
            message=f"Audit record for conversation '{conversation_id}' was not found.",
            error_code="AUDIT_NOT_FOUND",
            status_code=404,
        )


class PolicyNotFoundError(VoiceGuardError):
    """Raised when a policy rule ID does not exist."""

    def __init__(self, rule_id: str):
        super().__init__(
            message=f"Policy rule '{rule_id}' was not found.",
            error_code="POLICY_NOT_FOUND",
            status_code=404,
        )


class InvariantViolationError(VoiceGuardError):
    """Raised if a mandatory post-audit invariant check fails."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            error_code="INVARIANT_VERIFICATION_FAILED",
            status_code=500,
        )
