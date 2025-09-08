# File: backend/main.py
import os
from litestar import Litestar
from litestar.config.cors import CORSConfig
from litestar.di import Provide
from litestar.openapi.config import OpenAPIConfig

# --- Application Imports (Now using relative imports) ---
# The leading '.' tells Python to look inside the current package ('backend').
from .dependencies import get_db_session
from .controller.paper_controller import PaperController
from .controller.comment_controller import CommentController
from .controller.tag_controller import TagController

# --- CORS Configuration ---
ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN", "http://localhost:5173")
cors_config = CORSConfig(allow_origins=[ALLOWED_ORIGIN])

# --- OpenAPI (Swagger/Redoc) Documentation Configuration ---
openapi_config = OpenAPIConfig(
    title="Frontier API",
    version="1.0.0",
    description="API for the Frontier academic paper discovery platform."
)

# --- Application Instance ---
app = Litestar(
    route_handlers=[
        PaperController,
        CommentController,
        TagController
    ],
    dependencies={
        "session": Provide(get_db_session)
    },
    cors_config=cors_config,
    openapi_config=openapi_config
)