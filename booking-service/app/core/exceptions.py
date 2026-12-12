class ApplicationError(Exception):
    """Base exception for application-level errors."""


class NotFoundError(ApplicationError):
    pass


class ForbiddenError(ApplicationError):
    pass


class ConflictError(ApplicationError):
    pass


class BadRequestError(ApplicationError):
    pass


class ValidationError(ApplicationError):
    pass
