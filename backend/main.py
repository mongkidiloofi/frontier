"""
Main application entry point for the Frontier backend API.

This file configures and initializes the Litestar application, including:
- Routing for all controllers.
- CORS (Cross-Origin Resource Sharing) policies.
- OpenAPI (Swagger/Redoc) documentation.
- A comprehensive dependency injection container for database sessions,
  repositories, services, and user authentication.
- A global exception handler for easier debugging.
"""

import os
import traceback

from litestar import Litestar, Request, Response
from litestar.config.cors import CORSConfig
from litestar.di import Provide
from litestar.openapi.config import OpenAPIConfig
from litestar.status_codes import HTTP_500_INTERNAL_SERVER_ERROR

# --- Controller Imports ---
from .controller.paper_controller import PaperController
from .controller.comment_controller import CommentController
from .controller.tag_controller import TagController
from .controller.user_controller import UserController
from .controller.auth_controller import AuthController
# --- ADDED ---
from .controller.list_controller import ReadingListController, ListEntryController

# --- Dependency Provider Imports ---
from .dependencies import (
    provide_db_session,
    provide_paper_repository,
    provide_ranking_repository,
    provide_bookmark_repository,
    provide_comment_repository,
    provide_profile_repository,
    provide_auth_service,
    # --- ADDED ---
    provide_reading_list_repository,
    provide_reading_list_service,
)
from .auth import get_current_profile, get_optional_profile, get_token_user

# --- Configuration ---

ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN", "http://localhost:5173")
cors_config = CORSConfig(allow_origins=[ALLOWED_ORIGIN], allow_credentials=True)

openapi_config = OpenAPIConfig(
    title="Frontier API",
    version="1.0.0",
    description="API for the Frontier academic paper discovery platform."
)

# --- Dependency Injection Container ---
# This dictionary is the single source of truth for your application's dependencies.
# It maps the argument names in your handlers to the functions that provide them.
dependencies = {
    # Core Database Session
    "session": Provide(provide_db_session),

    # Repositories (which depend on "session")
    "paper_repo": Provide(provide_paper_repository),
    "ranking_repo": Provide(provide_ranking_repository),
    "bookmark_repo": Provide(provide_bookmark_repository),
    "comment_repo": Provide(provide_comment_repository),
    "profile_repo": Provide(provide_profile_repository),
    # --- ADDED ---
    "list_repo": Provide(provide_reading_list_repository),

    # Services (which depend on repositories)
    "auth_service": Provide(provide_auth_service),
    # --- ADDED ---
    "list_service": Provide(provide_reading_list_service),

    # --- CORRECTED AUTHENTICATION DEPENDENCIES ---
    # We define a single key, "profile", for the concept of the current user's profile.
    # The application-level default is get_optional_profile, which returns
    # an Optional[Profile]. This makes endpoints public by default.
    # For protected routes that REQUIRE a user, we will override this dependency
    # at the Controller or Router level with `Provide(get_current_profile)`.
    "profile": Provide(get_optional_profile),

    # This dependency provides the raw token data and is a distinct concept.
    # It does not conflict and can remain.
    "token_user": Provide(get_token_user),
}

# --- Global Exception Handler ---
def debug_exception_handler(request: Request, exc: Exception) -> Response:
    """
    Catches any unhandled exception, prints the traceback, and returns a 500 response.
    """
    print("--- GLOBAL EXCEPTION HANDLER CAUGHT AN ERROR ---")
    traceback.print_exc()
    print("------------------------------------------------")
    return Response(
        content={"detail": "An internal server error occurred.", "error": str(exc)},
        status_code=HTTP_500_INTERNAL_SERVER_ERROR,
    )

# --- Application Instance ---
app = Litestar(
    route_handlers=[
        PaperController,
        CommentController,
        TagController,
        UserController,
        AuthController,
        # --- ADDED ---
        ReadingListController,
        ListEntryController,
    ],
    dependencies=dependencies,
    cors_config=cors_config,
    openapi_config=openapi_config,
    debug=os.getenv("APP_DEBUG", "false").lower() == "true",
    exception_handlers={
        # This handler will catch any exception not handled by Litestar's default handlers.
        Exception: debug_exception_handler
    }
)