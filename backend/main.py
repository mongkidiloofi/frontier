"""
Main application entry point for the Frontier backend API.

This file configures and initializes the Litestar application, including:
- CORS (Cross-Origin Resource Sharing) policies.
- OpenAPI (Swagger/Redoc) documentation.
- Core dependency injection for the database session.
- A global exception handler for debugging silent errors.
"""

import os
import traceback
from litestar import Litestar, Request, Response  # <-- CORRECTED: Removed exception_handler
from litestar.status_codes import HTTP_500_INTERNAL_SERVER_ERROR
from litestar.config.cors import CORSConfig
from litestar.di import Provide
from litestar.openapi.config import OpenAPIConfig

# --- Application Imports ---
from .dependencies import get_db_session
from .controller.paper_controller import PaperController
from .controller.comment_controller import CommentController
from .controller.tag_controller import TagController
from .controller.user_controller import UserController

# --- CORS Configuration ---
ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN", "http://localhost:5173")
cors_config = CORSConfig(allow_origins=[ALLOWED_ORIGIN])

# --- OpenAPI Configuration ---
openapi_config = OpenAPIConfig(
    title="Frontier API",
    version="1.0.0",
    description="API for the Frontier academic paper discovery platform."
)

# --- Global Exception Handler for Debugging ---
# CORRECTED: Removed the @exception_handler decorator
def debug_exception_handler(request: Request, exc: Exception) -> Response:
    """
    Catches any exception, prints the full traceback to the console,
    and then returns a 500 response. This helps debug silent errors.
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
    ],
    dependencies={
        "session": Provide(get_db_session)
    },
    cors_config=cors_config,
    openapi_config=openapi_config,
    debug=os.getenv("APP_DEBUG", "false").lower() == "true",
    
    # Registering the plain function here is the correct way.
    exception_handlers={
        Exception: debug_exception_handler
    }
)